"""Build the public demo: invented teams on invented maps, through the real analysis.

    python -m etl.demo        # needs no GRID data; writes web/public/data

Nothing here is sampled from, fitted to or copied from match data. Every probability
below is made up. The generator only has to produce rounds with habits to find, habits
that fade, and noise, so that the same code paths run as on real matches.
"""
from __future__ import annotations

import json
import math
import random
from collections import Counter
from pathlib import Path

import numpy as np

from .abilities import CLASS
from .analyze import build
from .extract import ROOT
from .features import CLOCK

SEED = 7
# Rooms in metres: name -> (left, top, right, bottom). Attackers start at the bottom.
MAPS = {
    "kilnyard": {
        "Defender Spawn": (42, 4, 78, 18), "A Site": (8, 22, 34, 44), "B Site": (84, 20, 110, 42),
        "A Link": (30, 10, 46, 26), "B Link": (74, 10, 90, 24), "Mid Top": (52, 16, 66, 42), "A Main": (12, 42, 24, 74),
        "B Main": (94, 40, 106, 74), "Mid Bottom": (50, 40, 70, 62), "A Lobby": (12, 70, 44, 86), "B Lobby": (74, 70, 106, 86),
        "Mid Window": (32, 32, 54, 38), "Mid Steps": (54, 60, 64, 88), "Attacker Spawn": (40, 80, 80, 98),
    },
    "saltmarsh": {
        "Defender Spawn": (4, 34, 20, 66), "A Site": (28, 6, 56, 28), "B Site": (30, 74, 56, 96), "A Ramp": (14, 14, 32, 38),
        "B Stairs": (14, 62, 34, 86), "Mid Doors": (18, 46, 48, 56), "Mid Dock": (44, 38, 70, 62), "A Main": (54, 10, 86, 20),
        "B Main": (54, 82, 86, 92), "A Lobby": (82, 10, 98, 44), "B Lobby": (82, 58, 98, 92), "Mid Pier": (68, 44, 100, 54),
        "Attacker Spawn": (94, 34, 114, 68), "A Nest": (50, 24, 58, 42),
    },
    "lanternrow": {
        "Defender Spawn": (44, 2, 76, 14), "A Site": (4, 16, 28, 36), "B Site": (48, 22, 72, 40), "C Site": (92, 16, 116, 36),
        "A Link": (24, 8, 50, 20), "C Link": (70, 8, 96, 20), "B Back": (56, 12, 64, 24), "A Main": (8, 34, 20, 66),
        "C Main": (100, 34, 112, 66), "B Main": (54, 38, 66, 66), "A Alley": (18, 48, 56, 56), "C Alley": (64, 48, 102, 56),
        "Attacker Spawn": (30, 74, 90, 90), "A Lobby": (8, 62, 38, 80), "C Lobby": (82, 62, 112, 80), "B Lobby": (50, 62, 70, 78),
    },
}
SIZE_X, SIZE_Y = 104, 120  # metres down and across

LINEUPS = [("omen", "sova", "cypher", "jett", "breach"), ("viper", "fade", "killjoy", "raze", "omen"),
           ("omen", "skye", "vyse", "neon", "kay/o"), ("astra", "sova", "deadlock", "jett", "breach")]
KIT = {
    "omen": ("dark-cover", "paranoia"), "viper": ("toxic-screen", "snake-bite"), "astra": ("nebula-dissipate", "nova-pulse"),
    "sova": ("recon-bolt", "shock-bolt"), "fade": ("haunt", "seize"), "skye": ("guiding-light", "trailblazer"),
    "cypher": ("trapwire", "spycam"), "killjoy": ("turret", "alarmbot"), "vyse": ("shear", "arc-rose"),
    "deadlock": ("sonic-sensor", "barrier-mesh"), "jett": ("cloudburst",), "raze": ("paint-shells", "boom-bot"),
    "neon": ("relay-bolt",), "breach": ("fault-line", "flashpoint"), "kay/o": ("zero-point", "flash-drive"),
}
DEVICES = {"trapwire", "spycam", "turret", "alarmbot", "shear", "arc-rose", "sonic-sensor", "barrier-mesh"}
TEAMS = {
    "9001": ("Paper Comets", ("quill", "marrow", "tansy", "osk", "pilot")),
    "9002": ("Tin Orchard", ("bramble", "ferrow", "wick", "lumen", "dace")),
    "9003": ("Night Ferry", ("harbour", "slate", "mirth", "coil", "vesper")),
    "9004": ("Glass Heron", ("reed", "thimble", "ashlar", "juno8", "pike")),
    "9005": ("Copper Static", ("fuse", "nettle", "grout", "opal", "wren")),
    "9006": ("Low Meridian", ("tarn", "sorrel", "beck", "flint", "ember2")),
}


def world(col: float, row: float) -> tuple[int, int]:
    """Metres across and down -> the centimetre frame of real match data (x up, y right)."""
    return round((SIZE_X - row) * 100), round(col * 100)


def in_room(rng, room, spot=None) -> tuple[int, int]:
    left, top, right, bottom = room
    if spot:  # a rehearsed position: the same place, give or take a step
        return world(left + spot[0] * (right - left) + rng.gauss(0, 0.8), top + spot[1] * (bottom - top) + rng.gauss(0, 0.8))
    return world(rng.uniform(left + 1, right - 1), rng.uniform(top + 1, bottom - 1))


def make_habits(rng, name: str, side: str, agent: str) -> list[dict]:
    rooms = MAPS[name]
    near = [r for r in rooms if ("Site" in r or "Link" in r or r.startswith("Mid") if side == "defender"
                                 else "Main" in r or "Lobby" in r or r == "Mid Bottom")]
    out = []
    for ability in KIT[agent]:
        device = ability in DEVICES
        if device and side == "attacker" and rng.random() < 0.6:
            continue
        rate = rng.choice((0.92, 0.8, 0.66, 0.45, 0.3))
        out.append({"agent": agent, "ability": ability, "room": rng.choice(near), "spot": (rng.uniform(.25, .75), rng.uniform(.25, .75)),
                    "rate": rate, "late": rate if rng.random() < 0.75 else 0.15, "aim": rng.uniform(0, 2 * math.pi),
                    "t": -rng.uniform(4, 20) if device or ability == "toxic-screen" else rng.choice((1.5, 4, 9, 16, 27))})
    return out


def buy(rng, eco: dict, number: int) -> tuple[int, int]:
    """Spend one team's money before a round. Returns (equipment value, ready ultimates). Prices and choices are made up."""
    if number in (1, 13):
        eco.update(bank=4000, gear=0, lost=0, points=[0] * 5)
    elif number > 24:
        eco.update(bank=25000, gear=0, points=[ULTIMATE_COST - 3] * 5)
    full = max(0, rng.randint(21000, 28000) - eco["gear"])
    if number in (1, 13) or (eco["bank"] < full and rng.random() < (0.25 if eco["lost"] else 0.9)):
        spend = eco["bank"] - rng.randrange(0, 500, 50)  # all in: a pistol round, or a light buy
    else:
        spend = full if eco["bank"] >= full else min(eco["bank"], rng.randint(1000, 5000))
    spend = max(0, round(spend / 50) * 50)
    eco["bank"] -= spend
    return eco["gear"] + spend, sum(p >= ULTIMATE_COST for p in eco["points"])


def settle(rng, eco: dict, loadout: int, won: bool) -> int:
    """Pay one team after a round, carry the survivors' gear over and add ultimate points. Returns the survivors."""
    left = rng.choices(range(6), (0, 2, 3, 4, 3, 1) if won else (8, 2, 1, 0, 0, 0))[0]
    eco["lost"] = 0 if won else eco["lost"] + 1
    eco["bank"] = min(45000, eco["bank"] + (16000 if won else 8000 + 2500 * min(3, eco["lost"])))
    eco["gear"] = round(loadout * left / 5 * 0.85 / 50) * 50
    eco["points"] = [0 if p >= ULTIMATE_COST and rng.random() < 0.6 else min(ULTIMATE_COST, p + rng.choice((0, 1, 1, 2, 2, 3)))
                     for p in eco["points"]]
    return left


def form(team: str, loadout: int, ready: int) -> float:
    """A team's made-up odds of winning a round: its own form, its equipment and a little for ready ultimates."""
    gear = loadout / 1000
    return TEAM_FORM[team] ** 2 * math.exp(0.1 * min(gear, 20) + 0.04 * max(0, gear - 20) + 0.1 * ready)


def first_death(ctx: dict, number: int, t: float, up: bool, team: str) -> dict:
    """Where the attackers stand around the first death. Some teams go to a site at once more often than others."""
    rng, rooms = random.Random(f"{ctx['game']}-{number}"), MAPS[ctx["map"]]  # its own dice, so the rest of the round stays as it was
    wait = lambda n: [in_room(rng, rooms["Attacker Spawn"]) for _ in range(n)]  # noqa: E731
    alive = 5 if up else 4
    go = rng.random() < GO_RATE[team][up]
    site = rooms[rng.choice([r for r in rooms if "Site" in r])]
    then = [in_room(rng, site, (.5, .5)) for _ in range(3)] + wait(alive - 3) if go else wait(alive)
    return {"case": "up" if up else "down", "t": t, "path": np.array([wait(alive) for _ in range(3)]), "then": np.array(then), "quiet": rng.random() < 0.6}


def make_round(rng, ctx: dict, number: int) -> dict:
    name, rooms, sides = ctx["map"], MAPS[ctx["map"]], ctx["sides"]
    att = next(t for t, s in sides.items() if s == "attacker")
    bought = {t: buy(rng, ctx["eco"][t], number) for t in sides}
    money = {t: ctx["eco"][t]["bank"] for t in sides}
    winner = rng.choices(list(sides), [form(t, *bought[t]) for t in sides])[0]
    left = {t: settle(rng, ctx["eco"][t], bought[t][0], t == winner) for t in sides}
    end = rng.uniform(35, 98)
    planted = rng.random() < (0.85 if winner == att else 0.4)
    stop = rng.uniform(22, end - 6) if planted else end
    site = rng.choice([r for r in rooms if "Site" in r])

    casts, spent = [], {t: [0] * len(CLOCK) for t in sides}
    for t, side in sides.items():
        for h in ctx["habits"][t, side]:
            pid = ctx["by_agent"][t, h["agent"]]
            hit = rng.random() < (h["late"] if ctx["late"] else h["rate"])
            when = h["t"] + rng.gauss(0, 0.7) if hit else rng.uniform(5, 60)
            if h["t"] < 0:
                when = min(when, -1.0) if hit else -rng.uniform(1, 20)
            if when > stop:
                continue
            x, y = in_room(rng, rooms[h["room"]], h["spot"]) if hit else in_room(rng, rooms[rng.choice(list(rooms))])
            aim = h["aim"] + rng.gauss(0, 0.15) if hit else rng.uniform(0, 6.28)
            casts.append((round(when, 2), pid, h["ability"], x, y, math.cos(aim), math.sin(aim), False))
        start = rng.randint(5, 8)
        pace = rng.uniform(16, 30)
        spent[t] = [round(start * math.exp(-s / pace / 2)) if s < stop else None for s in CLOCK]
    casts.sort(key=lambda c: c[0])

    first_t = rng.uniform(8, 60)
    openers, death = dict.fromkeys(sides), None
    if first_t < stop:
        won = rng.choice(list(sides))
        death = first_death(ctx, number, first_t, won == att, att)
        spot = in_room(rng, rooms[rng.choice([r for r in rooms if "Main" in r or r.startswith("Mid")])])
        for t in sides:
            near = rng.expovariate(1 / 11) + 1.5
            support = [CLASS[c[2]] for c in casts if c[2] in CLASS and ctx["players"][c[1]][1] == t and 0 < first_t - c[0] <= 4]
            chance = max(0.03, 0.42 - near * 0.017 + 0.05 * bool(support) + ctx["trade"][t])
            openers[t] = {"t": first_t, "won": t == won, "player": rng.choices(ctx["five"][t], (6, 3, 2, 2, 1))[0], "xy": spot,
                          "near": near, "near2": near + rng.expovariate(1 / 6), "foe": rng.uniform(6, 34),
                          "support": sorted(set(support)), "traded": None if t == won else rng.random() < chance, "weapon": "vandal"}
    op, op_kills = {}, []
    for t in sides:
        if number not in (1, 2, 13, 14) and rng.random() < ctx["op"][t]:
            holder = ctx["five"][t][0]
            op[t] = [holder]
            if rng.random() < 0.6:
                op_kills.append((rng.uniform(5, 60), holder, in_room(rng, rooms[ctx["op_room"][t]])))
    return {
        "series": ctx["series"], "game": ctx["game"], "game_no": ctx["game_no"], "map": name, "event": "Invented league",
        "date": ctx["date"], "at": ctx["at"] + number, "round": number, "winner": winner, "end": end, "stop": stop,
        "teams": {t: {"name": TEAMS[t][0], "side": s, "loadout": bought[t][0], "money": money[t], "ready": bought[t][1], "left": left[t]}
                  for t, s in sides.items()},
        "players": ctx["players"], "spawn": {}, "bounds": {"min": {"x": 0, "y": 0}, "max": {"x": SIZE_X * 100, "y": SIZE_Y * 100}},
        "plant": {"t": stop, "pos": in_room(rng, rooms[site], (.5, .5))} if planted else None,
        "casts": casts, "op": op, "op_kills": op_kills, "opener": openers, "death": death, "ledger": spent,
    }


ULTIMATE_COST = 7
TEAM_FORM = dict(zip(TEAMS, (1.15, 1.0, 0.95, 1.1, 0.9, 0.9)))
# How often a team goes to a site at once, after losing the first player and after getting the first kill.
GO_RATE = dict(zip(TEAMS, ((0.12, 0.35), (0.3, 0.2), (0.2, 0.25), (0.08, 0.1), (0.2, 0.4), (0.15, 0.2))))


def make_corpus(seed: int = SEED):
    rng = random.Random(seed)
    lineup = {(t, m): rng.choice(LINEUPS) for t in TEAMS for m in MAPS}
    habits = {(t, m, s): [h for a in lineup[t, m] for h in make_habits(rng, m, s, a)]
              for t in TEAMS for m in MAPS for s in ("attacker", "defender")}
    trade = dict(zip(TEAMS, (0.12, 0, -0.12, 0, 0.05, 0)))
    op_rate = dict(zip(TEAMS, (0.1, 0.45, 0.2, 0.6, 0.05, 0.3)))
    op_room = {(t, m): rng.choice([r for r in MAPS[m] if r.startswith("Mid") or "Link" in r or "Main" in r]) for t in TEAMS for m in MAPS}
    rows, ids = [], list(TEAMS)
    pairs = [(a, b) for i, a in enumerate(ids) for b in ids[i + 1:]]
    meetings = [(leg, a, b) for leg in range(2) for a, b in pairs]
    for n, (leg, a, b) in enumerate(meetings):
        month, day = divmod(n * 6, 180)[1] // 30, n * 6 % 30 + 1
        date = f"{2025 + (month + 10 > 12)}-{(month + 9) % 12 + 1:02d}-{min(day, 28):02d}"
        for g, m in enumerate(MAPS, 1):
            five = {t: [f"{t}{i}" for i in range(5)] for t in (a, b)}
            players = {p: (TEAMS[t][1][i], t, lineup[t, m][(i + 3) % 5]) for t in (a, b) for i, p in enumerate(five[t])}
            ctx = {"map": m, "series": f"demo-{n}", "game": f"demo-{n}-{g}", "game_no": g, "date": date, "at": n * 1000 + g * 100, "late": leg == 1 and n > 22,
                   "players": players, "five": five, "by_agent": {(v[1], v[2]): p for p, v in players.items()},
                   "trade": trade, "op": op_rate, "op_room": {t: op_room[t, m] for t in (a, b)}, "eco": {a: {}, b: {}}}
            score, number = {a: 0, b: 0}, 0
            while max(score.values()) < 13 or abs(score[a] - score[b]) < 2:  # first to 13, two clear in overtime
                number += 1
                swapped = number > 12 if number <= 24 else number % 2 == 0
                ctx["sides"] = {a: "defender", b: "attacker"} if swapped else {a: "attacker", b: "defender"}
                ctx["habits"] = {(t, s): habits[t, m, s] for t, s in ctx["sides"].items()}
                rows.append(make_round(rng, ctx, number))
                score[rows[-1]["winner"]] += 1
    rows.sort(key=lambda r: (r["date"], r["series"], r["game_no"], r["round"]))
    return rows


def floor_cells(name: str) -> Counter:
    cells: Counter = Counter()
    for left, top, right, bottom in MAPS[name].values():
        for col in range(left, right):
            for row in range(top, bottom):
                x, y = world(col + 0.5, row + 0.5)
                cells[x // 100, y // 100] += 50
    return cells


def room_names(name: str) -> list:
    return [(n, *world((a + c) / 2, (b + d) / 2)) for n, (a, b, c, d) in MAPS[name].items()]


def main(out: Path = ROOT / "web" / "public" / "data") -> None:
    findings = json.loads((ROOT / "etl" / "findings.json").read_text(encoding="utf-8"))
    build(make_corpus(), Counter(), {m: floor_cells(m) for m in MAPS}, [], {m: room_names(m) for m in MAPS}, Counter(),
          out, {"synthetic": True, "findings": findings})


if __name__ == "__main__":
    main()
