"""The win plan: what a team does at two moments that matter, against teams of its strength, and an opponent's lasting habits.

A wider study compared 28 choices in like situations (METHODOLOGY.md). Two held on matches that were not used to
find them, only one after correcting for the number tried: going to a site at once after losing the first kill. Forcing a buy came out level with saving.
This module reads those choices for every team, repeats the three checks, and tests which habits carry over to later maps.
"""
from __future__ import annotations

import math
from collections import defaultdict

import numpy as np

from .abilities import CLASS
from .board import by_game, group, sides
from .stats import Z, clustered, ols

NEAR, HIT = 30.0, 20.0  # metres from the middle of a site: "at a site", and close enough to count as an attack on it
GUNS, FULL = 10000, 20000  # equipment of a team that did not save, and of a full buy
LIGHT = 7500  # equipment that counts as a force in the round after a lost pistol
KNOTS = (0, 15, 20, 22.5, 25, 27.5, 30)  # thousands of credits: equipment is held equal as a bent line
EQUAL, MIN_MAPS, MIN_PEERS = 75, 5, 5  # Elo points, maps of a team to compare with, and how many such teams it takes
LAST, NEXT, FEWEST = 10, 3, 3  # maps a habit is read from, maps it is checked on, and the fewest maps to read one
# name -> (rounds that pull a habit seen in few rounds towards usual, how far from usual is clear). The second number is
# about one standard deviation between the teams in the official data: shares, casts, or seconds.
HABITS = {"op_attack": (20, 0.08), "op_defence": (20, 0.12), "utility_attack": (20, 0.4), "utility_defence": (20, 0.35),
          "plant": (20, 4.0), "force": (8, 0.12)}
SHOWN = 3  # habits per team


def half(row: dict) -> tuple[int, int]:
    """(half, round of that half). Overtime is half 3."""
    n = row["round"]
    return (1, n) if n <= 12 else (2, n - 12) if n <= 24 else (3, n - 24)


def move(row: dict, sites: list) -> dict | None:
    """Did the attackers go to one site at once after the first death? None when the round says nothing about it.

    Left out: saves and pistol rounds, a team already at a site, and first deaths after 70 seconds.
    """
    d = row["death"]
    if not d or not sites or row["pistol"] or half(row)[0] == 3 or min(v["loadout"] for v in row["teams"].values()) < GUNS:
        return None
    centres = np.array([s[-2:] for s in sites], float)
    gap = np.linalg.norm(d["path"][:, :, None] - centres, axis=3) / 100
    before = int((gap[-1] <= NEAR).sum(0).max())
    if d["t"] >= 70 or before >= 3 or (gap[1:] <= HIT).sum(1).max(initial=0) >= 2:
        return None
    then = np.linalg.norm(d["then"][:, None] - centres, axis=2) / 100
    return {"case": d["case"], "t": d["t"], "before": before, "go": bool((then <= NEAR).sum(0).max() >= 3), "quiet": d["quiet"]}


def buys(games: dict) -> list:
    """Rounds after a loss in which a team could choose to force or save: (row, team, case, forced, details).

    Only rounds where this one and the next three are sure to be played count. Otherwise a losing team would be seen only
    when it won enough to stay in the map, which flatters forcing.
    """
    out = []
    for rounds in games.values():
        score, streak, last = dict.fromkeys(rounds[0]["teams"], 0), {}, None
        for i, r in enumerate(rounds):
            h, n = half(r)
            if n == 1 or not last or last["round"] != r["round"] - 1:
                streak = dict.fromkeys(score, 0)
            after = rounds[i:i + 4]
            sure = h < 3 and 1 < n <= 9 and max(score.values()) <= 9 and last and last["round"] == r["round"] - 1
            if sure and [q["round"] for q in after] == list(range(r["round"], r["round"] + 4)):
                team = next(t for t in score if t != last["winner"])
                foe = last["winner"]
                rich = {t: r["teams"][t]["loadout"] + r["teams"][t]["money"] for t in score}
                force = LIGHT if n == 2 else GUNS
                # too poor to force, or rich enough for a full buy: there was nothing to choose
                case = None if n == 3 or not force <= rich[team] < FULL else "second" if n == 2 else "later"
                if case:
                    out.append((r, team, case, r["teams"][team]["loadout"] >= force,
                                {"wealth": rich[team] / 5000, "theirs": rich[foe] / 5000, "streak": streak[team],
                                 "wins": [q["winner"] == team for q in after]}))
            score[r["winner"]] += 1
            for t in score:
                streak[t] = 0 if t == r["winner"] else streak[t] + 1
            last = r
    return out


def dummies(values: list) -> list:
    """One 0/1 column for every value but the first."""
    return [[v == k for v in values] for k in sorted(set(values))[1:]]


def difference(rows: list, chose: list, y, columns: list) -> dict:
    """What followed the choice minus what followed the other one, with `columns`, map and group held equal."""
    cols = [np.array(c, float) for c in [*columns, *dummies([r["map"] for r in rows]), *dummies([group(r) for r in rows])]]
    x = np.column_stack([np.array(chose, float), *(c for c in cols if c.std() > 0)])
    y, chose = np.array(y, float), np.array(chose, bool)
    b, se = ols(x, y, np.array([r["game"] for r in rows]))
    short = lambda v: round(float(v), 4) + 0.0  # noqa: E731
    return {"n": len(rows), "maps": len({r["game"] for r in rows}), "chose": int(chose.sum()), "did": short(y[chose].mean()),
            "did_not": short(y[~chose].mean()), "gap": short(b[0]), "lo": short(b[0] - Z * se[0]), "hi": short(b[0] + Z * se[0])}


def check_moves(rows: list, fit_on: str) -> dict:
    """Round wins after going at once against not going, on the matches that found the idea and on the others."""
    out = {}
    for case in ("down", "up"):
        out[case] = {}
        for name, keep in (("found", lambda r: group(r) == fit_on), ("new", lambda r: group(r) != fit_on),
                           ("new_quiet", lambda r: group(r) != fit_on and r["move"]["quiet"])):
            sel = [r for r in rows if r["move"] and r["move"]["case"] == case and keep(r)]
            if len({r["game"] for r in sel}) < 20 or len({r["move"]["go"] for r in sel}) < 2:
                continue
            duo = [(r, *sides(r)) for r in sel]
            gear = [[max(0, r["teams"][t[i]]["loadout"] / 1000 - k) for r, *t in duo] for i in (0, 1) for k in KNOTS]
            out[case][name] = difference(sel, [r["move"]["go"] for r in sel], [r["winner"] == a for r, a, _ in duo], [
                [r["move"]["t"] / 10 for r in sel], [r["move"]["before"] for r in sel],
                [r["teams"][a]["ready"] - r["teams"][d]["ready"] for r, a, d in duo],
                [(r["teams"][a]["money"] - r["teams"][d]["money"]) / 10000 for r, a, d in duo],
                [(r["strength"][a][0] - r["strength"][d][0]) / 400 for r, a, d in duo], *gear])
    return out


def check_force(choices: list) -> dict:
    """Rounds won after forcing against saving: this round, the next one, and four together. Money and strength held equal."""
    out = {}
    for case in ("second", "later"):
        sel = [c for c in choices if c[2] == case]
        if len({c[0]["game"] for c in sel}) < 20 or len({c[3] for c in sel}) < 2:
            continue
        rows = [c[0] for c in sel]
        w = np.array([c[4]["wealth"] for c in sel])
        same = [w, [c[4]["theirs"] for c in sel], [(r["strength"][t][0] - r["strength"][next(o for o in r["teams"] if o != t)][0]) / 400
                                                 for r, t, *_ in sel], [r["teams"][t]["side"] == "defender" for r, t, *_ in sel]]
        same += [w ** 2, [c[4]["streak"] >= 2 for c in sel]] if case == "later" else []
        wins = np.array([c[4]["wins"] for c in sel], float)
        out[case] = {k: difference(rows, [c[3] for c in sel], y, same)
                     for k, y in (("now", wins[:, 0]), ("next", wins[:, 1]), ("four", wins.sum(1)))}
    return out


def habit_values(rows: list, choices: list) -> dict:
    """{habit: [(row, team, side, value)]}, one entry per round in which the habit could show."""
    out = {k: [] for k in HABITS}
    for r in rows:
        if half(r)[0] == 3:
            continue
        gunned = not r["pistol"] and min(v["loadout"] for v in r["teams"].values()) >= GUNS
        for t, v in r["teams"].items():
            side = "attack" if v["side"] == "attacker" else "defence"
            if v["loadout"] >= FULL:
                out[f"op_{side}"].append((r, t, side, t in r["op"]))
            if gunned:
                out[f"utility_{side}"].append((r, t, side, sum(0 < c[0] <= 20 and c[2] in CLASS and r["players"][c[1]][1] == t for c in r["casts"])))
            if side == "attack" and r["plant"]:
                out["plant"].append((r, t, side, r["plant"]["t"]))
    out["force"] = [(r, t, r["teams"][t]["side"], forced) for r, t, case, forced, _ in choices if case == "later"]
    return out


def per_map(values: list) -> dict:
    """{team: [(game, rounds, sum, sum of the usual values)]} in order of play.

    The usual value is the average of all teams on that map and side in earlier matches, so it never sees the future.
    """
    seen, wide = defaultdict(lambda: [0.0, 0]), defaultdict(lambda: [0.0, 0])
    games, out = defaultdict(list), defaultdict(list)
    for v in values:
        games[v[0]["game"]].append(v)
    for g, entries in sorted(games.items(), key=lambda e: e[1][0][0]["at"]):
        mine = defaultdict(lambda: [0, 0.0, 0.0])
        for r, team, side, value in entries:
            (s, n), (ws, wn) = seen[r["map"], side], wide[side]
            if wn >= 100:
                m = mine[team]
                m[0] += 1
                m[1] += value
                m[2] += (s + 50 * ws / wn) / (n + 50)
        for team, m in mine.items():
            out[team].append((g, *m))
        for r, _, side, value in entries:
            for cell in (seen[r["map"], side], wide[side]):
                cell[0] += value
                cell[1] += 1
    return out


def lean(maps: list, pull: int) -> float:
    """How far a team is from usual over some maps. Few rounds pull it towards zero."""
    return sum(m[2] - m[3] for m in maps) / (sum(m[1] for m in maps) + pull)


def forecast(table: dict, pull: int, clear: float) -> dict:
    """Does a habit on up to LAST earlier maps carry over to the NEXT ones? Tried at every map of every team.

    `r` is the correlation. `clear` counts the times a team was clearly away from usual, and `held` how many of those
    times it was still on the same side of usual afterwards.
    """
    pairs = [(lean(maps[max(0, i - LAST):i], pull), lean(maps[i:i + NEXT], 0))
             for maps in table.values() for i in range(FEWEST, len(maps) - NEXT + 1)]
    x = np.array(pairs, float).reshape(-1, 2)
    far = x[np.abs(x[:, 0]) >= clear]
    return {"n": len(x), "r": round(float(np.corrcoef(x.T)[0, 1]), 2) if len(x) > 2 and x.std(0).min() > 0 else None,
            "clear": len(far), "held": int((far[:, 0] * far[:, 1] > 0).sum())}


def habits_of(tables: dict, team: str, games: set) -> list:
    """The habits in which a team is clearly away from usual over its last maps, clearest first."""
    out = []
    for name, table in tables.items():
        maps = [m for m in table.get(team, []) if m[0] in games][-LAST:]
        if len(maps) < FEWEST:
            continue
        n, total, usual = (sum(m[i] for m in maps) for i in (1, 2, 3))
        pull, clear = HABITS[name]
        away = lean(maps, pull) / clear
        if abs(away) >= 1:
            out.append({"habit": name, "value": round(total / n, 3), "usual": round(usual / n, 3), "n": n, "maps": len(maps), "away": round(away, 2)})
    return sorted(out, key=lambda h: -abs(h["away"]))[:SHOWN]


def tally(entries: list) -> dict:
    """{(group, team): {game: [times it was done, times it could be]}}"""
    out = defaultdict(lambda: defaultdict(lambda: [0, 0]))
    for r, team, did in entries:
        cell = out[group(r), team][r["game"]]
        cell[0] += did
        cell[1] += 1
    return out


def beside(table: dict, when: str, team: str, games: set, elo: dict) -> dict:
    """How often a team did it in one group of matches, next to teams of its strength in the same group."""
    own = [v for g, v in table.get((when, team), {}).items() if g in games]
    k, n = (sum(v[i] for v in own) for i in (0, 1))
    lo, hi = clustered(own) if own else (0.0, 1.0)
    others = {t: v for (w, t), v in table.items() if w == when and t != team and len(v) >= MIN_MAPS}
    equal = {t: v for t, v in others.items() if abs(elo[when, t] - elo[when, team]) <= EQUAL}
    kind, peers = ("equal", equal) if len(equal) >= MIN_PEERS else ("all", others)
    done, could = (sum(m[i] for v in peers.values() for m in v.values()) for i in (0, 1))
    return {"k": int(k), "n": int(n), "lo": round(lo, 3), "hi": round(hi, 3), "maps": len(own),
            "peers": {"kind": kind, "teams": len(peers), "rate": round(done / could, 3)} if could else None}


def build_plans(rows: list, frames: dict, kept: dict, fit_on: str) -> tuple[dict, dict]:
    """({team: its part of a win plan}, the checks). `kept` holds the maps of each team's current five."""
    for r in rows:
        r["move"] = move(r, frames[r["map"]].sites)
    choices = buys(by_game(rows))
    values = habit_values(rows, choices)
    tables = {k: per_map(v) for k, v in values.items()}
    moves = {case: tally([(r, sides(r)[0], r["move"]["go"]) for r in rows if r["move"] and r["move"]["case"] == case]) for case in ("down", "up")}
    forced = tally([(r, t, f) for r, t, case, f, _ in choices if case == "later"])
    elo = {(group(r), t): v[0] for r in rows for t, v in r["strength"].items()}  # rows are in order, so the last map stays
    last = {t: group(r) for r in rows for t in r["teams"]}
    plans = {}
    for team, games in kept.items():
        see = lambda table: beside(table, last[team], team, games, elo)  # noqa: B023, E731
        plans[team] = {"when": last[team], "down": see(moves["down"]), "up": see(moves["up"]), "force": see(forced),
                       "habits": habits_of(tables, team, games)}
    return plans, {"found_on": fit_on, "moves": check_moves(rows, fit_on), "force": check_force(choices),
                   "habits": {k: forecast(t, *HABITS[k]) for k, t in tables.items()}}
