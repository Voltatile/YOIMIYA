"""Stage 1: stream GRID feeds + ability supplement into compact per-round records.

Output goes to the git-ignored .cache/ directory. It contains licensed match data
and must never be committed or published.

    python -m etl.extract [--workers 4] [--limit N]
"""
from __future__ import annotations

import argparse
import csv
import io
import os
import pickle
import re
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from datetime import datetime
from pathlib import Path

import orjson
import zstandard

from .abilities import ULTIMATE

ROOT = Path(__file__).resolve().parent.parent
DATA_DIR = Path(os.environ.get("STL_DATA_DIR", ROOT.parent / "stl-hackathon-2026-grid-starter"))
CACHE = ROOT / ".cache" / "rounds-3"  # raise the number when the record below changes, so old files are not read

WANTED = (
    "round-started-freezetime", "round-ended-freezetime", "player-used-ability",
    "player-damaged-player", "player-killed-player", "player-selfkilled-player",
    "player-teamkilled-player", "player-revived-player", "player-selfrevived-player",
    "player-completed-plantBomb", "player-completed-defuseBomb", "player-completed-explodeBomb",
    "team-won-round", "player-pickedUp-item", "freezetime-started-timeout",
    "grid-started-feed", "series-!started-game", "game-!started-round", "team-!won-round",
)
# Full-state lines are up to ~1 MB each. Matching the raw bytes first means that the
# many snapshot lines we do not need are never parsed.
WANTED_RE = re.compile(rb'"type":\s*"(?:' + b"|".join(re.escape(w.encode()) for w in WANTED) + rb')"')
SKIP_HEAD_RE = re.compile(rb'"type":\s*"[a-zA-Z]+-![a-zA-Z]+-')
MAX_FRAME_OFFSET_MS = 1250
# Every event of these kinds carries where all ten players stand, which is how we follow a team's movement.
MOVING = {"player-used-ability", "player-damaged-player", "player-killed-player", "player-selfkilled-player",
          "player-teamkilled-player", "player-revived-player", "player-selfrevived-player", "player-pickedUp-item"}
TRACK_S = 12  # seconds kept after the first death


def read_lines(path: Path):
    with open(path, "rb") as fh:
        yield from io.BufferedReader(zstandard.ZstdDecompressor().stream_reader(fh), 1 << 20)


def ts(value: str) -> float:
    return datetime.fromisoformat(value.replace("Z", "+00:00")).timestamp()


def caster_pose(rec: dict):
    """Position and aim of a cast, or None. Never interpolates across a gap."""
    quality = rec["quality"]
    if quality == "missing_both":
        return None
    if quality == "gap_exceeded":
        frames = [f for f in (rec["frame_before"], rec["frame_after"]) if f]
        frame = min(frames, key=lambda f: abs(f["offset_ms"]), default=None)
        if frame is None or abs(frame["offset_ms"]) > MAX_FRAME_OFFSET_MS:
            return None
    else:
        frame = rec["interpolated"]
        if frame is None:
            return None
    p, v = frame["position"], frame["view"]
    return (round(p["x"]), round(p["y"]), round(p["z"]), round(v["x"], 3), round(v["y"], 3), round(v["z"], 3))


def sample_gap_ms(rec: dict):
    b, a = rec["frame_before"], rec["frame_after"]
    return a["offset_ms"] - b["offset_ms"] if a and b else None


def current_game(state: dict) -> dict:
    """The game in progress. A full state lists every game of the series, in order."""
    live = [g for g in state["games"] if g.get("started") and not g.get("finished")]
    return (live or state["games"])[-1]


def positions(state: dict) -> dict:
    out = {}
    for game in state.get("games", []):
        for team in game.get("teams", []):
            for p in team.get("players", []):
                if p.get("position"):
                    out[p["id"]] = (round(p["position"]["x"]), round(p["position"]["y"]))
    return out


def charges_of(game: dict) -> dict:
    return {
        p["id"]: {a["id"]: a.get("charges", 0) for a in p.get("abilities", [])}
        for t in game["teams"] for p in t["players"] if p.get("alive")
    }


def ultimate_ready(player: dict) -> bool:
    return any(a["id"] in ULTIMATE and a.get("ready") and a.get("charges") for a in player.get("abilities", []))


def extract_series(row: dict) -> dict:
    sid = row["series_id"]
    rounds: list[dict] = []
    stats: Counter = Counter()
    rolled_back: set = set()
    cur = None
    freeze_start = None
    timeout_pending = False
    session = 0
    buy_casts: list = []  # (absolute time, cast) between freeze start and freeze end

    for line in read_lines(DATA_DIR / row["file"]):
        if not WANTED_RE.search(line):
            continue
        env = orjson.loads(line)
        now = ts(env["occurredAt"])
        for ev in env["events"]:
            kind = ev["type"]
            if "-!" in kind:
                stats[kind] += 1
            if kind == "grid-started-feed":
                session += 1
                cur = None
            elif kind == "series-!started-game":
                rolled_back.add(ev["target"]["id"])
            elif kind == "game-!started-round":
                cur = None
                gid, rid = ev["actor"]["id"], ev["target"]["id"]
                rounds = [r for r in rounds if not (r["game_id"] == gid and r["round_id"] == rid)]
            elif kind == "team-!won-round":
                if rounds and rounds[-1]["round_id"] == ev["target"]["id"]:
                    rounds[-1]["winner"] = None
            elif kind == "freezetime-started-timeout":
                timeout_pending = True
            elif kind == "round-started-freezetime":
                freeze_start = now
                cur = None
                buy_casts = []
            elif kind == "round-ended-freezetime":
                game = current_game(ev["seriesState"])
                rid = ev["actor"]["id"]
                rounds = [r for r in rounds if not (r["game_id"] == game["id"] and r["round_id"] == rid)]
                cur = {
                    "series_id": sid, "session": session, "game_id": game["id"], "game_no": game["sequenceNumber"],
                    "map": game["map"]["name"].lower(), "bounds": game["map"]["bounds"],
                    "patch": (game.get("titleVersion") or {}).get("name"),
                    "event": row["event"], "date": env["occurredAt"][:10],
                    "round_id": rid, "round": int(rid.rsplit("-", 1)[1]),
                    "t0": now, "freeze_start": freeze_start, "after_timeout": timeout_pending,
                    "teams": {t["id"]: {"name": t["name"], "side": t["side"], "score": t["score"],
                                        "loadout": t["loadoutValue"], "money": t["money"],
                                        "ready": sum(map(ultimate_ready, t["players"]))} for t in game["teams"]},
                    "players": {p["id"]: {
                        "name": p["name"], "team": t["id"], "agent": (p.get("character") or {}).get("id"),
                        "loadout": p.get("loadoutValue", 0),
                        "guns": [i["id"] for i in (p.get("inventory") or {}).get("items", [])],
                        "pos": (round(p["position"]["x"]), round(p["position"]["y"])) if p.get("position") else None,
                    } for t in game["teams"] for p in t["players"]},
                    "charges": charges_of(game),
                    "casts": [], "kills": [], "damage": [], "revives": [], "pickups": [], "track": [],
                    "plant": None, "end": None, "winner": None,
                }
                for at, cast in buy_casts:
                    cast["t"] = round(at - now, 3)
                    cur["casts"].append(cast)
                buy_casts = []
                timeout_pending = False
                rounds.append(cur)
            elif kind == "player-used-ability":
                tgt = ev["target"]
                cast = {
                    "id": ev["id"], "t": None, "player": ev["actor"]["id"],
                    "ability": tgt["id"], "left": (tgt.get("state") or {}).get("charges"),
                    "all_pos": positions(ev["seriesState"]), "pose": None, "gap": None,
                }
                if cur is None:
                    buy_casts.append((now, cast))
                else:
                    cast["t"] = round(now - cur["t0"], 3)
                    cur["casts"].append(cast)
            elif cur is None:
                continue
            elif kind in ("player-killed-player", "player-selfkilled-player", "player-teamkilled-player"):
                delta = ((ev["actor"].get("stateDelta") or {}).get("round") or {}).get("weaponKills") or {}
                cur["kills"].append({
                    "t": round(now - cur["t0"], 3), "killer": ev["actor"]["id"], "victim": ev["target"]["id"],
                    "enemy": kind == "player-killed-player", "weapon": next(iter(delta), None),
                    "all_pos": positions(ev["seriesState"]),
                })
            elif kind == "player-damaged-player":
                src = (((ev["actor"].get("stateDelta") or {}).get("round") or {}).get("damageDealtSources") or [{}])[0]
                cur["damage"].append((
                    round(now - cur["t0"], 3), ev["actor"]["id"], ev["target"]["id"],
                    (src.get("source") or {}).get("name"), src.get("damageAmount", 0),
                ))
            elif kind in ("player-revived-player", "player-selfrevived-player"):
                cur["revives"].append((round(now - cur["t0"], 3), ev["target"]["id"]))
            elif kind == "player-pickedUp-item":
                cur["pickups"].append((round(now - cur["t0"], 3), ev["actor"]["id"], ev["target"]["id"]))
            elif kind == "player-completed-plantBomb":
                game = current_game(ev["seriesState"])
                pos = positions(ev["seriesState"])
                cur["plant"] = {"t": round(now - cur["t0"], 3), "player": ev["actor"]["id"],
                                "pos": pos.get(ev["actor"]["id"]), "snapshot": charges_of(game)}
            elif kind == "team-won-round":
                cur["winner"] = ev["actor"]["id"]
                cur["win_type"] = ((ev["actor"].get("stateDelta") or {}).get("round") or {}).get("winType")
                cur["end"] = round(now - cur["t0"], 3)
            if cur is not None and kind in MOVING and (not cur["kills"] or now - cur["t0"] <= cur["kills"][0]["t"] + TRACK_S):
                cur["track"].append((round(now - cur["t0"], 3), positions(ev["seriesState"])))

    kept = [r for r in rounds if r["game_id"] not in rolled_back and r["winner"]]
    stats["rounds_seen"], stats["rounds_kept"] = len(rounds), len(kept)
    if row["ability_supplement"]:
        attach_supplement(kept, DATA_DIR / row["ability_supplement"], stats)
    return {"series_id": sid, "rounds": kept, "stats": stats}


def attach_supplement(rounds: list[dict], path: Path, stats: Counter) -> None:
    by_event = {c["id"]: c for r in rounds for c in r["casts"]}
    by_game: dict = {}
    for r in rounds:
        by_game.setdefault(r["game_id"], []).append(r)
    for line in read_lines(path):
        rec = orjson.loads(line)
        pose = caster_pose(rec)
        stats["supplement_casts"] += 1
        stats["pose_" + rec["quality"]] += 1
        if rec["in_grid"]:
            cast = by_event.get(rec["grid_event_id"])
            if cast:
                cast["pose"], cast["gap"] = pose, sample_gap_ms(rec)
            continue
        # `in_grid: false` records look like buy-phase setups, but they are not. They fire
        # in the instant before freeze time starts, for several players at once, from the
        # spawn slots, and are mostly smokes and recon. They are round-reset artefacts, so
        # we audit and drop them. Real buy-phase placements are ordinary GRID events.
        stats["offgrid"] += 1
        now = ts(rec["occurred_at"])
        for r in by_game.get(rec["game_id"], ()):
            if r["freeze_start"] is not None and r["freeze_start"] - 1.0 <= now <= r["t0"]:
                stats["offgrid_at_reset" if now <= r["freeze_start"] + 0.05 else "offgrid_in_buy_phase"] += 1
                break
        else:
            stats["offgrid_elsewhere"] += 1
    for r in rounds:
        r["casts"].sort(key=lambda c: c["t"])


def run_one(row: dict):
    out = CACHE / f"{row['series_id']}.pkl"
    if out.exists():
        with open(out, "rb") as fh:
            return row["series_id"], pickle.load(fh)["stats"], None
    try:
        data = extract_series(row)
    except Exception as exc:  # a single damaged feed must not stop the corpus run
        return row["series_id"], Counter(), f"{type(exc).__name__}: {exc}"
    tmp = out.with_suffix(".tmp")
    with open(tmp, "wb") as fh:
        pickle.dump(data, fh, protocol=5)
    tmp.replace(out)
    return row["series_id"], data["stats"], None


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--workers", type=int, default=os.cpu_count())
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()
    CACHE.mkdir(parents=True, exist_ok=True)
    with open(DATA_DIR / "val" / "series.csv", newline="", encoding="utf-8") as fh:
        rows = list(csv.DictReader(fh))[: args.limit]
    total, failed, start = Counter(), [], time.time()
    with ProcessPoolExecutor(args.workers) as pool:
        for i, (sid, stats, err) in enumerate(pool.map(run_one, rows), 1):
            total.update(stats)
            if err:
                failed.append((sid, err))
            if i % 50 == 0:
                print(f"{i}/{len(rows)} series, {time.time() - start:.0f}s", flush=True)
    print(dict(total))
    print("failed:", failed)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
