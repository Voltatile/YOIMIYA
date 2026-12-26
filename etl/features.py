"""Stage 2: reduce each cached series to slim round rows (parallel, seconds for the corpus)."""
from __future__ import annotations

import math
import os
import pickle
from bisect import bisect_right
from collections import Counter
from concurrent.futures import ProcessPoolExecutor

import numpy as np

from .abilities import CLASS, TRAP
from .extract import CACHE
from .ledger import audit_at_plant, life_events, replay, side_team, stopping_left

CLOCK = tuple(range(0, 85, 5))
SUPPORT_S, SUPPORT_M, TRADE_S = 4.0, 25.0, 5.0
WINDOWS = ((15, 25, 35, 45, 55, 65))
MOVE_S = 5.0  # a move is read this long after the first death: later, new kills start to open the way


def metres(a, b) -> float:
    return math.dist(a, b) / 100


def opener(rnd: dict, team: str) -> dict | None:
    """The first enemy kill before the plant, from `team`'s point of view."""
    kills = [k for k in rnd["kills"] if k["enemy"]]
    if not kills or (rnd["plant"] and kills[0]["t"] > rnd["plant"]["t"]):
        return None
    k, players = kills[0], rnd["players"]
    if k["killer"] not in players or k["victim"] not in players:
        return None
    won = players[k["killer"]]["team"] == team
    me, foe = (k["killer"], k["victim"]) if won else (k["victim"], k["killer"])
    pos = k["all_pos"]
    mates = [p for p in players if players[p]["team"] == team and p != me and p in pos]
    if me not in pos or foe not in pos or len(mates) < 4:
        return None
    dists = sorted(metres(pos[me], pos[m]) for m in mates)
    support = {CLASS[c["ability"]] for c in rnd["casts"]
               if k["t"] - SUPPORT_S <= c["t"] < k["t"] and c["player"] in mates and c["ability"] in CLASS
               and c["all_pos"] and c["player"] in c["all_pos"]
               and metres(c["all_pos"][c["player"]], pos[me]) <= SUPPORT_M}
    traded = None if won else any(x["victim"] == k["killer"] and x["t"] - k["t"] <= TRADE_S for x in kills[1:])
    return {"t": k["t"], "won": won, "player": me, "xy": pos[me], "near": dists[0], "near2": dists[1],
            "foe": metres(pos[me], pos[foe]), "support": sorted(support), "traded": traded, "weapon": k["weapon"]}


def slim_casts(rnd: dict) -> list[tuple]:
    """(t, player, ability, x, y, aim x, aim y, 1 Hz?) for every cast before the plant.

    Devices can be picked up and placed again in the buy phase, so only the last N
    buy-phase casts of each device are kept, where N is how many can be out at once.
    """
    stop = rnd["plant"]["t"] if rnd["plant"] else rnd["end"]
    placed, out = Counter(), []
    for c in reversed(rnd["casts"]):
        if c["t"] > stop or c["player"] not in rnd["players"]:
            continue
        ability = c["ability"]
        if c["t"] < 0:
            if ability not in TRAP or placed[c["player"], ability] >= TRAP[ability]:
                continue
            placed[c["player"], ability] += 1
        elif ability not in CLASS and ability not in TRAP:
            continue
        pose = c["pose"]
        xy = pose[:2] if pose else (c["all_pos"] or {}).get(c["player"])
        if xy is None:
            continue
        aim = pose[3:5] if pose else (0.0, 0.0)
        out.append((c["t"], c["player"], ability, xy[0], xy[1], aim[0], aim[1], (c["gap"] or 0) > 600))
    return out[::-1]


def survivors(rnd: dict, team: str) -> int:
    alive = {p for p, v in rnd["players"].items() if v["team"] == team and v["agent"]}
    for t, p, up in life_events(rnd):
        if t <= rnd["end"] and rnd["players"].get(p, {}).get("team") == team:
            alive.add(p) if up else alive.discard(p)
    return len(alive)


def where(track: list, t: float) -> dict | None:
    """Positions at `t`, between the two events around it. None when no event is close enough in time."""
    i = bisect_right(track, t, key=lambda f: f[0]) - 1
    if i < 0:
        return None
    (a, now), later = track[i], track[i + 1] if i + 1 < len(track) else None
    if later and later[0] - a <= 6:
        w = (t - a) / (later[0] - a)
        return {p: tuple(now[p][j] + w * (later[1][p][j] - now[p][j]) for j in (0, 1)) for p in now if p in later[1]}
    if later and later[0] - t <= 3 and later[0] - t < t - a:
        return later[1]
    return now if t - a <= 3 else None


def first_death(rnd: dict) -> dict | None:
    """Where the attackers stand up to the first death of the round and MOVE_S after it, if that death comes before a plant.

    `path` holds the living attackers at every event up to the death, and `then` those alive MOVE_S later. `case` is
    "down" when the attackers lost the player (4v5) and "up" when the defenders did (5v4).
    """
    players = {p: v for p, v in rnd["players"].items() if v["agent"]}
    lives = [e for e in life_events(rnd) if e[1] in players and e[0] <= rnd["end"]]
    if len(players) != 10 or not lives or lives[0][2] or (rnd["plant"] and lives[0][0] >= rnd["plant"]["t"]):
        return None
    t0, dead, _ = lives[0]
    att = side_team(rnd, "attacker")
    mine = [p for p in players if players[p]["team"] == att]
    track = [(0.0, {p: v["pos"] for p, v in players.items() if v["pos"]})]
    for t, pos in rnd["track"]:
        if len(pos) >= 8 and track[-1][0] < t <= rnd["end"]:
            track.append((t, pos))
    until = min(t0 + MOVE_S, rnd["end"])
    alive = set(mine)
    for t, p, up in lives:
        if t <= until and p in mine:
            alive.add(p) if up else alive.discard(p)
    then = where(track, until)
    at = [p for p in mine if p != dead]
    if not where(track, t0) or not then or not any(p in then for p in alive):
        return None
    far = (10 ** 7, 10 ** 7)  # stands in for a player without a position
    return {"case": "down" if dead in mine else "up", "t": t0,
            "path": np.array([[pos.get(p, far) for p in at] for t, pos in track if t <= t0], np.int32),
            "then": np.array([then[p] for p in alive if p in then], np.int32),
            "quiet": len([e for e in lives if e[0] <= t0 + MOVE_S]) == 1 and rnd["end"] > t0 + MOVE_S
            and not (rnd["plant"] and rnd["plant"]["t"] <= t0 + MOVE_S)}


def reduce_series(path: str):
    with open(path, "rb") as fh:
        rounds = pickle.load(fh)["rounds"]
    rows, audit, occ, state = [], Counter(), {}, []
    for r in rounds:
        try:
            att, dfn = side_team(r, "attacker"), side_team(r, "defender")
        except StopIteration:
            continue
        for ability, mine, truth in audit_at_plant(r):
            audit["n", ability] += 1
            audit["ok", ability] += mine == truth
        cells = occ.setdefault(r["map"], Counter())
        for item in r["casts"] + r["kills"]:
            for x, y in (item["all_pos"] or {}).values():
                cells[x // 100, y // 100] += 1
        stop = r["plant"]["t"] if r["plant"] else r["end"]
        first = min((k["t"] for k in r["kills"]), default=1e9)
        load = {t: v["loadout"] for t, v in r["teams"].items()}
        for t in WINDOWS:  # inputs of the "is a dry defence easier to beat?" test: 5v5, both teams bought
            if t < min(stop, first) and min(load.values()) > 15000:
                state.append((t, stopping_left(r, dfn, 0), stopping_left(r, dfn, t), stopping_left(r, att, 0),
                              stopping_left(r, att, t), (load[att] - load[dfn]) / 1000, r["winner"] == att, r["game_id"]))
        op = {}
        for p, v in r["players"].items():
            if "operator" in v["guns"]:
                op.setdefault(v["team"], []).append(p)
        # GRID's round ids skip a number on 25 maps. The score is what the scoreboard and the VOD show.
        number = sum(v["score"] for v in r["teams"].values()) + 1
        rows.append({
            "series": r["series_id"], "game": r["game_id"], "game_no": r["game_no"], "map": r["map"],
            "event": r["event"], "date": r["date"], "at": r["t0"], "round": number, "winner": r["winner"],
            "end": r["end"], "stop": stop,
            "teams": {t: {**{k: v[k] for k in ("name", "side", "loadout", "money", "ready")}, "left": survivors(r, t)}
                      for t, v in r["teams"].items()},
            "players": {p: (v["name"], v["team"], v["agent"]) for p, v in r["players"].items()},
            "spawn": {p: v["pos"] for p, v in r["players"].items() if v["pos"]},
            "bounds": r["bounds"], "plant": r["plant"] and {"t": r["plant"]["t"], "pos": r["plant"]["pos"]},
            "casts": slim_casts(r), "op": op,
            "op_kills": [(k["t"], k["killer"], k["all_pos"].get(k["killer"])) for k in r["kills"]
                         if k["enemy"] and k["weapon"] == "operator"],
            "opener": {t: opener(r, t) for t in r["teams"]}, "death": first_death(r),
            "ledger": {t: [stopping_left(r, t, s) if s < stop else None for s in CLOCK] for t in r["teams"]},
        })
    return rows, audit, occ, state


def load_all(workers: int | None = None):
    rows, audit, occ, state = [], Counter(), {}, []
    with ProcessPoolExecutor(workers or os.cpu_count()) as pool:
        for a, b, c, d in pool.map(reduce_series, sorted(map(str, CACHE.glob("*.pkl"))), chunksize=8):
            rows += a
            audit.update(b)
            for m, cells in c.items():
                occ.setdefault(m, Counter()).update(cells)
            state += d
    rows.sort(key=lambda r: (r["date"], r["series"], r["game_no"], r["round"]))
    return rows, audit, occ, state
