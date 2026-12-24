"""Find repeated utility, decide if it is a pattern, and check it on later maps."""
from __future__ import annotations

import math
from collections import Counter, defaultdict

import numpy as np

from .abilities import CLASS, SMOKE, TELEPORT, TRAP
from .stats import clustered

RADIUS = 450  # cm: casts from within 4.5 m of a spot count as the same spot
PHASES = {"setup": (-1e9, 0), "open": (0, 20), "mid": (20, 40), "late": (40, 1e9)}

# A pattern reaches the brief only if it passes all four.
GATE = {"freq": 0.50, "low": 0.35, "maps": 3, "spread": 0.60}
FLOOR = GATE["low"]


def kind_of(ability: str) -> str:
    if ability in TELEPORT:
        return "teleport"
    if ability in SMOKE:
        return "smoke"
    return "trap" if ability in TRAP else CLASS[ability]


def side_rounds(rows: list, team: str, side: str) -> list:
    return [r for r in rows if r["teams"][team]["side"] == side]


def exposure(rows: list, team: str, agent: str, phase: str) -> dict:
    """{game: rounds} in which the agent was played and the phase was reached."""
    start = PHASES[phase][0]
    out = Counter()
    for r in rows:
        if r["stop"] > start and any(t == team and a == agent for _, t, a in r["players"].values()):
            out[r["game"]] += 1
    return out


def casts_by_key(rows: list, team: str) -> dict:
    """{(phase, agent, ability): [(round index, cast)]}"""
    out = defaultdict(list)
    for i, r in enumerate(rows):
        for c in r["casts"]:
            _, t, agent = r["players"][c[1]]
            if t != team:
                continue
            phase = next(p for p, (a, b) in PHASES.items() if a <= c[0] < b)
            if phase == "setup" or c[2] in CLASS or c[2] in TRAP:
                out[phase, agent, c[2]].append((i, c))
    return out


def clusters(items: list, min_rounds: int = 2) -> list[list]:
    """Greedy: take the spot used in the most distinct rounds, remove its casts, repeat."""
    xy = np.array([(c[3], c[4]) for _, c in items], float)
    rnd = np.array([i for i, _ in items])
    near = ((xy[:, None] - xy[None]) ** 2).sum(2) <= RADIUS ** 2
    live, out = np.ones(len(items), bool), []
    while live.any() and len(out) < 4:
        counts = [len(set(rnd[near[j] & live])) if live[j] else 0 for j in range(len(items))]
        j = int(np.argmax(counts))
        if counts[j] < min_rounds:
            break
        centre = xy[near[j] & live].mean(0)
        pick = live & (((xy - centre) ** 2).sum(1) <= RADIUS ** 2)
        if len(set(rnd[pick])) < min_rounds:
            break
        out.append([items[i] for i in np.nonzero(pick)[0]])
        live &= ~pick
    return out


def score(hits: Counter, expo: dict) -> dict:
    per_map = [(hits.get(g, 0), n) for g, n in expo.items()]
    k, n = sum(a for a, _ in per_map), sum(b for _, b in per_map)
    lo, hi = clustered(per_map)
    maps_hit = sum(a > 0 for a, _ in per_map)
    freq = k / n if n else 0.0
    passed = (freq >= GATE["freq"] and lo >= GATE["low"] and len(per_map) >= GATE["maps"]
              and maps_hit >= GATE["spread"] * len(per_map))
    return {"k": k, "n": n, "lo": lo, "hi": hi, "maps": len(per_map), "maps_hit": maps_hit, "gate": passed}


def find(rows: list, team: str, min_freq: float = 0.0) -> list[dict]:
    out, expo_cache = [], {}
    for (phase, agent, ability), items in casts_by_key(rows, team).items():
        expo = expo_cache.setdefault((agent, phase), exposure(rows, team, agent, phase))
        if sum(expo.values()) < 6:
            continue
        for group in clusters(items):
            seen = {i for i, _ in group}
            s = score(Counter(rows[i]["game"] for i in seen), expo)
            if s["k"] / s["n"] < min_freq:
                continue
            xs = np.array([c[3:7] for _, c in group], float)
            out.append({"phase": phase, "agent": agent, "ability": ability, "kind": kind_of(ability),
                        "x": xs[:, 0].mean(), "y": xs[:, 1].mean(), "ax": xs[:, 2].mean(), "ay": xs[:, 3].mean(),
                        "t": float(np.median([c[0] for _, c in group])), "rounds": sorted(seen),
                        "low_rate": float(np.mean([c[7] for _, c in group])), **s})
    return sorted(out, key=lambda p: -p["lo"])


def recheck(pattern: dict, rows: list, team: str) -> tuple[int, int, int]:
    """(rounds with the pattern, rounds exposed, maps) for the same spot in other rounds."""
    expo = exposure(rows, team, pattern["agent"], pattern["phase"])
    a, b = PHASES[pattern["phase"]]
    k = 0
    for r in rows:
        k += any(a <= c[0] < b and c[2] == pattern["ability"] and r["players"][c[1]][1:] == (team, pattern["agent"])
                 and math.dist(c[3:5], (pattern["x"], pattern["y"])) <= RADIUS for c in r["casts"])
    return k, sum(expo.values()), len(expo)


def status(pattern: dict, rows: list, team: str) -> str:
    """Do the two most recent maps with this agent still show it?"""
    games = list(exposure(rows, team, pattern["agent"], pattern["phase"]))
    if len(games) < GATE["maps"]:
        return "thin"
    k, n, _ = recheck(pattern, [r for r in rows if r["game"] in games[-2:]], team)
    return "holds" if n and k / n >= FLOOR else "fading"


def split_maps(rows: list, share: float = 0.6) -> tuple[list, list]:
    games = list(dict.fromkeys(r["game"] for r in rows))
    cut = set(games[: max(1, round(len(games) * share))])
    return [r for r in rows if r["game"] in cut], [r for r in rows if r["game"] not in cut]
