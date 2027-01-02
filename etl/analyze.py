"""Stage 3: aggregate per team, map and side, then write the JSON the web app reads.

    python -m etl.analyze

Covers every team in the data and writes web/public-grid/data, which is git-ignored because it is built from licensed
data. The league-wide findings, which are plain totals, go to etl/findings.json.
The public demo is made by etl/demo.py from invented matches.
"""
from __future__ import annotations

import csv
import json
import math
import shutil
from collections import Counter, defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from .board import matches, score_rounds
from .cards import build_cards
from .extract import CACHE, DATA_DIR, ROOT
from .features import CLOCK, load_all
from .maps import Frame, load_callouts
from .patterns import GATE, PHASES, exposure, find, recheck, side_rounds, split_maps, status
from .plan import build_plans
from .stats import clustered, logit_fit, wilson

MIN_MAPS, MAX_RECEIPTS = 3, 6
FRAMES: dict = {}
MODEL: np.ndarray | None = None


def valid_games() -> set:
    with open(DATA_DIR / "meta" / "games.csv", newline="", encoding="utf-8") as fh:
        return {g["game_id"] for g in csv.DictReader(fh) if g["title"] == "val" and g["session_valid"] == "True"}


def roster(rows: list, team: str) -> dict:
    """The five who played the team's most recent map."""
    return {p: v[0] for p, v in rows[-1]["players"].items() if v[1] == team}


def same_core(rows: list, team: str, five: dict) -> list:
    return [r for r in rows if len(five.keys() & {p for p, v in r["players"].items() if v[1] == team}) >= 4]


def trade_row(o: dict) -> list:
    return [1, min(o["near"], 40), min(o["near2"], 40), min(o["foe"], 50), o["t"] / 10,
            "flash" in o["support"], "stall" in o["support"]]


def lost_openers(rows: list, side: str | None = None) -> list:
    return [o for r in rows for t, o in r["opener"].items()
            if o and not o["won"] and (side is None or r["teams"][t]["side"] == side)]


def fit_trade_model(rows: list) -> tuple[np.ndarray, dict]:
    """How often is a lost opening duel traded, given spacing and nearby utility?"""
    def xy(sel):
        lost = lost_openers(sel)
        return np.array([trade_row(o) for o in lost], float), np.array([o["traded"] for o in lost], float)
    train, test = [r for r in rows if r["date"] < "2026"], [r for r in rows if r["date"] >= "2026"]
    xa, ya = xy(train)
    xb, yb = xy(test)
    held = np.round(1 / (1 + np.exp(-xb @ logit_fit(xa, ya)[0])), 12)
    order = np.argsort(held, kind="stable")
    calib = [{"said": round(float(held[i].mean()), 3), "was": round(float(yb[i].mean()), 3), "n": len(i)}
             for i in np.array_split(order, 5)]
    beta, z = logit_fit(*xy(rows))
    lost = lost_openers(rows)
    curve = []
    for lo, hi in ((0, 5), (5, 10), (10, 15), (15, 25), (25, 999)):
        for label, test_support in (("util", True), ("dry", False)):
            sel = [o["traded"] for o in lost if lo <= o["near"] < hi and bool(o["support"]) == test_support]
            curve.append({"lo": lo, "hi": hi, "support": label, "k": sum(sel), "n": len(sel)})
    return beta, {"calibration": calib, "curve": curve, "n_train": len(ya), "n_test": len(yb),
                  "z": dict(zip(["const", "nearest", "second", "enemy_distance", "time", "flash", "stall"],
                                np.round(z, 1).tolist()))}


def rate(k: int, n: int, per_map=None) -> dict:
    lo, hi = clustered(per_map) if per_map else wilson(k, n)
    return {"k": int(k), "n": int(n), "lo": round(lo, 3), "hi": round(hi, 3)}


def receipts(rows: list, idx: list, team: str) -> list:
    """A few example rounds, newest first, one per map before any map repeats."""
    by_map = defaultdict(list)
    for i in idx:
        by_map[rows[i]["game"]].append(rows[i])
    out, depth = [], 0
    games = list(by_map)[::-1]
    while len(out) < MAX_RECEIPTS and any(len(by_map[g]) > depth for g in games):
        for g in games:
            if len(by_map[g]) > depth and len(out) < MAX_RECEIPTS:
                r = by_map[g][depth]
                foe = next(v["name"] for t, v in r["teams"].items() if t != team)
                out.append({"date": r["date"], "vs": foe, "map_no": r["game_no"], "round": r["round"],
                            "won": r["winner"] == team})
        depth += 1
    return out


def operator(rows: list, team: str, frame: Frame) -> dict:
    with_op = [r for r in rows if team in r["op"]]
    holders = Counter(r["players"][p][0] for r in with_op for p in r["op"][team])
    spots = Counter()
    for r in rows:
        for t, p, pos in r["op_kills"]:
            if pos and p in r["players"] and r["players"][p][1] == team:
                window = "0-20s" if t < 20 else "20-40s" if t < 40 else "40s+"
                spots[frame.place(*pos), window] += 1
    without = [r for r in rows if team not in r["op"]]
    won = lambda sel: sum(r["winner"] == team for r in sel)  # noqa: E731
    return {"start": rate(len(with_op), len(rows), per_game(rows, lambda r: team in r["op"])),
            "holders": holders.most_common(3),
            "win_with": rate(won(with_op), len(with_op)), "win_without": rate(won(without), len(without)),
            "kill_spots": [{"place": p, "window": w, "k": k} for (p, w), k in spots.most_common(5)]}


def per_game(rows: list, test) -> list:
    k, n = Counter(), Counter()
    for r in rows:
        n[r["game"]] += 1
        k[r["game"]] += bool(test(r))
    return [(k[g], n[g]) for g in n]


def entry(rows: list, team: str, frame: Frame) -> dict:
    ops = [(r, r["opener"][team]) for r in rows if r["opener"][team]]
    lost = [(r, o) for r, o in ops if not o["won"]]
    won = [(r, o) for r, o in ops if o["won"]]
    x = np.array([trade_row(o) for _, o in lost], float).reshape(-1, 7)
    p = 1 / (1 + np.exp(-x @ MODEL))
    first = Counter(r["players"][o["player"]][0] for r, o in ops)
    cells = defaultdict(lambda: [0, 0, 0])  # 4 m cells, so the bundle holds counts and not raw positions
    for _, o in ops:
        x, y = frame.to_screen(*o["xy"])
        cells[int(x // 4) * 4 + 2, int(y // 4) * 4 + 2][0 if o["won"] else 1 if o["traded"] else 2] += 1
    points = [[x, y, *v] for (x, y), v in cells.items()]
    places = Counter(frame.place(*o["xy"]) for _, o in lost if not o["traded"])
    return {"won": rate(len(won), len(ops)), "traded": rate(sum(o["traded"] for _, o in lost), len(lost)),
            "expected": round(float(p.mean()), 3) if len(p) else None,
            "expected_sd": round(float(math.sqrt((p * (1 - p)).sum()) / len(p)), 3) if len(p) else None,
            "convert": rate(sum(r["winner"] == team for r, _ in won), len(won)),
            "supported": rate(sum(bool(o["support"]) for _, o in ops), len(ops)),
            "nearest": round(float(np.median([o["near"] for _, o in ops])), 1) if ops else None,
            "first": first.most_common(5), "points": points, "untraded_spots": places.most_common(3)}


def clock(rows: list, team: str) -> list:
    out = []
    for i, t in enumerate(CLOCK):
        v = [r["ledger"][team][i] for r in rows if r["ledger"][team][i] is not None]
        out.append(round(float(np.mean(v)), 2) if len(v) >= 8 else None)
    return out


def build_slice(rows: list, team: str, side: str, frame: Frame, league: dict) -> dict:
    pats = []
    for p in find(rows, team, 0.15):
        x, y = frame.to_screen(p["x"], p["y"])
        norm = math.hypot(p["ax"], p["ay"])
        pats.append({
            "phase": p["phase"], "agent": p["agent"], "ability": p["ability"], "kind": p["kind"], "x": x, "y": y,
            "aim": [round(p["ay"] / norm, 2), round(-p["ax"] / norm, 2)] if norm > 0.35 else None,
            "place": frame.place(p["x"], p["y"]), "t": round(p["t"], 1), "k": p["k"], "n": p["n"],
            "lo": round(p["lo"], 3), "hi": round(p["hi"], 3), "maps": p["maps"], "maps_hit": p["maps_hit"],
            "gate": p["gate"], "status": status(p, rows, team), "low_rate": round(p["low_rate"], 2),
            "receipts": receipts(rows, p["rounds"], team)})
    games = {r["game"] for r in rows}
    plants = Counter(frame.site_of(r["plant"]["pos"]) for r in rows if r["plant"] and r["plant"]["pos"])
    out = {
        "side": side, "rounds": len(rows), "maps": len(games), "won": rate(
            sum(r["winner"] == team for r in rows), len(rows), per_game(rows, lambda r: r["winner"] == team)),
        "from": rows[0]["date"], "to": rows[-1]["date"],
        "agents": Counter(a for r in rows for _, t, a in r["players"].values() if t == team).most_common(7),
        "patterns": pats[:40], "operator": operator(rows, team, frame), "entry": entry(rows, team, frame),
        "clock": clock(rows, team), "league_clock": league[frame.name, side],
        "plants": {k: v for k, v in plants.items() if k},
    }
    out["cards"] = build_cards(out)
    return out


def init_worker(frames, league, model):
    global FRAMES, LEAGUE, MODEL
    FRAMES, LEAGUE, MODEL = frames, league, model


def team_job(args):
    team, rows = args
    five = roster(rows, team)
    kept = same_core(rows, team, five)
    maps, boards = {}, {}
    for name in sorted({r["map"] for r in kept}):
        on_map = [r for r in kept if r["map"] == name]
        if len({r["game"] for r in on_map}) < MIN_MAPS or name not in FRAMES:
            continue
        maps[name] = {s: build_slice(sel, team, s, FRAMES[name], LEAGUE)
                      for s in ("defender", "attacker") if (sel := side_rounds(on_map, team, s))}
        boards[name] = matches(on_map, team)
    if not maps:
        return None
    return {"id": team, "name": rows[-1]["teams"][team]["name"], "roster": sorted(five.values(), key=str.lower),
            "last": rows[-1]["date"], "event": rows[-1]["event"],
            "all_maps": len({r["game"] for r in rows}), "core_maps": len({r["game"] for r in kept}), "maps": maps, "boards": boards}


def backtest_job(args):
    team, rows = args
    out = []
    kept = same_core(rows, team, roster(rows, team))
    for side in ("attacker", "defender"):
        sel = side_rounds(kept, team, side)
        if len({r["game"] for r in sel}) < 5:
            continue
        early, later = split_maps(sel)
        for p in find(early, team, GATE["freq"]):
            k, n, _ = recheck(p, later, team)
            if n >= 8:
                out.append((p["gate"], p["phase"], p["k"] / p["n"], k / n))
    return out


def backtest(pool, by_team_map: dict) -> dict:
    res = [x for part in pool.map(backtest_job, by_team_map.items_(), chunksize=4) for x in part]

    def summary(sel):
        if not sel:
            return {"n": 0, "held": 0, "then": 0.0, "later": 0.0}
        return {"n": len(sel), "held": sum(q[3] >= GATE["low"] for q in sel),
                "then": round(float(np.mean([q[2] for q in sel])), 3), "later": round(float(np.mean([q[3] for q in sel])), 3)}
    return {"passed": summary([q for q in res if q[0]]), "rejected": summary([q for q in res if not q[0]]),
            "setup": summary([q for q in res if q[0] and q[1] == "setup"]),
            "open": summary([q for q in res if q[0] and q[1] == "open"])}


class ByTeamMap(dict):
    def items_(self):
        return [(k[0], v) for k, v in self.items()]


def dry_defence_test(state: list) -> list:
    """Is a defence with less utility left easier to beat? (5v5, spike not planted, both teams bought.)"""
    out = []
    for t in sorted({s[0] for s in state}):
        sel = [s for s in state if s[0] == t]
        x = np.array([[1, s[2], s[1], s[4], s[3], s[5]] for s in sel], float)
        y = np.array([s[6] for s in sel], float)
        _, z = logit_fit(x, y)
        left = x[:, 1]
        low, high = left <= np.quantile(left, 0.25), left >= np.quantile(left, 0.75)
        out.append({"t": t, "n": len(sel), "z": round(float(z[1]), 1),
                    "low": round(float(y[low].mean()), 3), "high": round(float(y[high].mean()), 3)})
    return out


def corpus_stats() -> Counter:
    import pickle
    total = Counter()
    for f in CACHE.glob("*.pkl"):
        with open(f, "rb") as fh:
            total.update(pickle.load(fh)["stats"])
    return total


LEAGUE: dict = {}


def main() -> None:
    rows, audit, occ, state = load_all()
    ok = valid_games()
    rows = [r for r in rows if r["game"] in ok]
    state = [s for s in state if s[7] in ok]
    method = build(rows, audit, occ, state, load_callouts(), corpus_stats(),
                   ROOT / "web" / "public-grid" / "data", {"synthetic": False})
    (ROOT / "etl" / "findings.json").write_text(json.dumps(method, indent=1) + "\n", encoding="utf-8")


def dump(path: Path, data) -> None:
    path.write_text(json.dumps(data, separators=(",", ":"), ensure_ascii=False, allow_nan=False), encoding="utf-8")


def build(rows, audit, occ, state, calls, corpus, out: Path, extra: dict) -> dict:
    """Analyse slim rounds and write the bundle the web app reads. Returns the league findings."""
    global MODEL
    print(f"{len(rows)} rounds on {len({r['game'] for r in rows})} maps")
    MODEL, trade = fit_trade_model(rows)
    chance = score_rounds(rows)  # also adds the chance to every round, for the boards
    for name in sorted({r["map"] for r in rows}):
        sel = [r for r in rows if r["map"] == name]
        FRAMES[name] = Frame(name, sel[0]["bounds"], occ[name],
                             [r["plant"]["pos"] for r in sel if r["plant"] and r["plant"]["pos"]], calls[name])
        for side in ("attacker", "defender"):
            LEAGUE[name, side] = [
                round(float(np.mean(v)), 2) if len(v) >= 30 else None for i in range(len(CLOCK))
                for v in [[r["ledger"][t][i] for r in sel for t, m in r["teams"].items()
                           if m["side"] == side and r["ledger"][t][i] is not None]]]

    by_team, by_team_map = defaultdict(list), ByTeamMap()
    for r in rows:
        for t in r["teams"]:
            by_team[t].append(r)
            by_team_map.setdefault((t, r["map"]), []).append(r)

    with ProcessPoolExecutor(initializer=init_worker, initargs=(FRAMES, LEAGUE, MODEL)) as pool:
        teams = [t for t in pool.map(team_job, [(t, by_team[t]) for t in sorted(by_team)]) if t]
        bt = backtest(pool, by_team_map)
    kept = {t["id"]: {r["game"] for r in same_core(by_team[t["id"]], t["id"], roster(by_team[t["id"]], t["id"]))} for t in teams}
    plans, proof = build_plans(rows, FRAMES, kept, chance["fit_on"])

    openers = {s: [o for r in rows for t, o in r["opener"].items() if o and r["teams"][t]["side"] == s]
               for s in ("attacker", "defender")}
    league = {}
    for s, sel in openers.items():
        lost = [o for o in sel if not o["won"]]
        conv = [r["winner"] == t for r in rows for t, o in r["opener"].items()
                if o and o["won"] and r["teams"][t]["side"] == s]
        league[s] = {"won": round(1 - len(lost) / len(sel), 3), "traded": round(float(np.mean([o["traded"] for o in lost])), 3),
                     "convert": round(float(np.mean(conv)), 3), "supported": round(float(np.mean([bool(o["support"]) for o in sel])), 3),
                     "nearest": round(float(np.median([o["near"] for o in sel])), 1)}
    n_led = sum(v for (k, _), v in audit.items() if k == "n")
    method = {
        "rounds": len(rows), "maps": len({r["game"] for r in rows}), "series": len({r["series"] for r in rows}),
        "teams": len(by_team), "from": rows[0]["date"], "to": rows[-1]["date"], "gate": GATE,
        "ledger": {"n": n_led, "ok": sum(v for (k, _), v in audit.items() if k == "ok")},
        "offgrid": {"n": corpus["offgrid"], "at_reset": corpus["offgrid_at_reset"],
                    "in_buy_phase": corpus["offgrid_in_buy_phase"]},
        "backtest": bt, "trade": trade, "dry": dry_defence_test(state), "board": chance, "plan": proof, "league": league, "clock_t": list(CLOCK),
    }

    shown = {t["id"] for t in teams}
    left_out = sorted((r[-1]["teams"][t]["name"] for t, r in by_team.items() if t not in shown), key=str.lower)
    shutil.rmtree(out, ignore_errors=True)
    (out / "teams").mkdir(parents=True)
    for t in teams:
        dump(out / "teams" / f"{t['id']}.json", t)
    dump(out / "plans.json", plans)
    dump(out / "maps.json", {m: f.export() for m, f in FRAMES.items()})
    index = [{"id": t["id"], "name": t["name"], "last": t["last"], "event": t["event"], "core_maps": t["core_maps"],
              "maps": {m: sum(s["maps"] for s in v.values()) // len(v) for m, v in t["maps"].items()},
              "cards": sum(len(s["cards"]) for v in t["maps"].values() for s in v.values())} for t in teams]
    dump(out / "index.json", {"teams": sorted(index, key=lambda t: t["name"].lower()), "left_out": left_out, "method": method, **extra})
    size = sum(f.stat().st_size for f in out.rglob("*.json"))
    print(f"{len(teams)} teams, {sum(t['cards'] for t in index)} cards -> {out} ({size / 1e6:.1f} MB)")
    return method


if __name__ == "__main__":
    main()
