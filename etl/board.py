"""The round board: a win chance before every round, from both teams' equipment and strength only.

The chance is a logistic model with one shared curve for equipment, one number for team strength and one for
pistol rounds. It is fitted on the largest group of matches (circuit and year) and checked on the other groups.
Ready ultimates are shown beside the chance and are not part of it.
"""
from __future__ import annotations

import math
import re
from collections import defaultdict

import numpy as np

from .stats import auc, logit_fit

KNOTS = (0, 10, 20, 25)  # thousands of credits: the curve bends here, so gear on top of a full buy counts for less
RATING, STEP = 1500.0, 40.0
REPS = 400
# What else is known before a round. Each one is measured on top of equipment and strength, and none is in the chance.
EXTRA = ("ready ultimates", "money left", "map score", "previous round won", "survivors of the previous round", "Operators")


def group(row: dict) -> str:
    """Circuit and year, such as "VCT 2025"."""
    event = row["event"]
    circuit = "VCT" if re.match("VCT|VALORANT", event) else "Game Changers" if event.startswith("Game Changers") else event
    return f"{circuit} {row['date'][:4]}"


def by_game(rows: list) -> dict:
    games = defaultdict(list)
    for r in sorted(rows, key=lambda r: (r["at"], r["round"])):
        games[r["game"]].append(r)
    return games


def ratings(games: dict) -> dict:
    """{game: {team: (rating, maps so far)}} as it stood before the map: Elo that moves more after a wider win."""
    now, out = {}, {}
    for g, rounds in games.items():
        a, b = sorted(rounds[0]["teams"])
        (ra, na), (rb, nb) = (now.get(t, (RATING, 0)) for t in (a, b))
        out[g] = {a: (ra, na), b: (rb, nb)}
        margin = sum(1 if r["winner"] == a else -1 for r in rounds)
        expected = 1 / (1 + 10 ** ((rb - ra) / 400))
        move = STEP * math.log1p(abs(margin)) / math.log(6) * ((margin > 0) - expected)
        now[a], now[b] = (ra + move, na + 1), (rb - move, nb + 1)
    return out


def mark_pistols(rounds: list) -> None:
    """The first round, and the first one after the teams swap sides. A few maps swap one round late."""
    swapped = False
    for i, r in enumerate(rounds):
        r["pistol"] = r["round"] == 1
        if i and not swapped and sides(r) != sides(rounds[i - 1]):
            swapped = True
            r["pistol"] = r["round"] == rounds[i - 1]["round"] + 1  # not when rounds are missing in between


def sides(row: dict) -> tuple[str, str]:
    att, dfn = sorted(row["teams"], key=lambda t: row["teams"][t]["side"])
    return att, dfn


def inputs(row: dict, strength: dict) -> list:
    """What the model sees, as attacker minus defender. Pistol rounds use strength alone."""
    att, dfn = sides(row)
    a, d = (row["teams"][t]["loadout"] / 1000 for t in (att, dfn))
    return [1, row["pistol"], (strength[att][0] - strength[dfn][0]) / 400,
            *(0 if row["pistol"] else max(0, a - k) - max(0, d - k) for k in KNOTS)]


def extras(row: dict, before: dict | None, score: dict) -> list:
    """The EXTRA columns, as attacker minus defender. `before` is the round just played, if it was in the same half."""
    att, dfn = sides(row)
    diff = lambda f: f(att) - f(dfn)  # noqa: E731
    return [diff(lambda t: row["teams"][t]["ready"]), diff(lambda t: row["teams"][t]["money"]) / 10000, diff(lambda t: score[t]),
            before["winner"] == att if before else math.nan,
            diff(lambda t: before["teams"][t]["left"]) if before else math.nan, diff(lambda t: len(row["op"].get(t, ())))]


def short(v: float) -> float:
    return round(float(v), 4) + 0.0  # + 0.0 turns -0.0 into 0.0


def expit(z):
    # Remove platform-dependent last-bit differences so equal chances remain ties.
    return np.round(1 / (1 + np.exp(-z)), 12)


def resample(games: np.ndarray, seed: int = 0):
    """Row numbers of samples that redraw whole maps, since rounds of one map are not independent."""
    rng = np.random.default_rng(seed)
    where = [np.flatnonzero(games == g) for g in np.unique(games)]
    for _ in range(REPS):
        yield np.concatenate([where[i] for i in rng.integers(0, len(where), len(where))])


def score_rounds(rows: list) -> dict:
    """Add each team's chance and strength to every round. Returns how the chance did on matches it was not fitted on."""
    games = by_game(rows)
    strength = ratings(games)
    flat, x, more = [], [], []
    for g, rounds in games.items():
        mark_pistols(rounds)
        score, last = dict.fromkeys(rounds[0]["teams"], 0), None
        for r in rounds:
            same_half = last and last["round"] == r["round"] - 1 and not r["pistol"]
            flat.append(r)
            x.append(inputs(r, strength[g]))
            more.append(extras(r, last if same_half else None, score))
            score[r["winner"]] += 1
            last = r
    x, more = np.array(x, float), np.array(more, float)
    y = np.array([r["winner"] == sides(r)[0] for r in flat], float)
    label, game = np.array([group(r) for r in flat]), np.array([r["game"] for r in flat])
    names, sizes = np.unique(label, return_counts=True)
    fit_on = names[sizes.argmax()]
    fit = label == fit_on
    beta, _ = logit_fit(x[fit], y[fit])
    chance = expit(x @ beta)
    for r, p in zip(flat, chance):
        att, dfn = sides(r)
        r["chance"], r["strength"] = {att: float(p), dfn: float(1 - p)}, strength[r["game"]]

    # Compare what each piece adds. Pistol rounds and overtime are left out: both teams have the same gear there.
    usable = np.array([not r["pistol"] and r["round"] <= 24 for r in flat]) & ~np.isnan(more).any(1)

    def forecast(columns):
        return expit(columns @ logit_fit(columns[fit & usable], y[fit & usable])[0])
    gear = np.delete(x, [1, 2], 1)
    both = np.delete(x, 1, 1)
    steps = {"equipment": forecast(gear), "strength": forecast(both),
             **{name: forecast(np.column_stack([both, more[:, i]])) for i, name in enumerate(EXTRA)}}
    tests = []
    for name in names[np.argsort(-sizes, kind="stable")]:
        if name == fit_on:
            continue
        sel = np.flatnonzero(label == name)
        order = sel[np.argsort(chance[sel], kind="stable")]
        part = np.flatnonzero((label == name) & usable)
        draws = list(resample(game[part]))
        gain = {}
        for k, p in steps.items():
            base = steps["equipment" if k == "strength" else "strength"]
            if k == "equipment":
                continue
            d = [auc(y[part[i]], p[part[i]]) - auc(y[part[i]], base[part[i]]) for i in draws]
            gain[k] = {"gain": short(auc(y[part], p[part]) - auc(y[part], base[part])),
                       "lo": short(np.quantile(d, 0.025)), "hi": short(np.quantile(d, 0.975))}
        # Average change in the round's chance for one more ready ultimate than the other team, fitted in this group alone.
        both_ult = np.column_stack([both, more[:, 0]])[part]
        b, _ = logit_fit(both_ult, y[part])
        p = expit(both_ult @ b)
        tests.append({"group": str(name), "n": len(sel), "maps": len(set(game[sel])),
                      "auc": round(auc(y[sel], chance[sel]), 3), "auc_gear": round(auc(y[part], steps["equipment"][part]), 3),
                      "auc_both": round(auc(y[part], steps["strength"][part]), 3), "gain": gain,
                      "per_ultimate": short(b[-1] * (p * (1 - p)).mean()),
                      "calibration": [{"said": round(float(chance[i].mean()), 3), "was": round(float(y[i].mean()), 3), "n": len(i)}
                                      for i in np.array_split(order, 5)]})
    return {"fit_on": str(fit_on), "n_fit": int(fit.sum()), "maps_fit": len(set(game[fit])),
            "model": dict(zip(["attack", "pistol", "strength_400", *(f"gear_over_{k}k" for k in KNOTS)], np.round(beta, 4).tolist())),
            "tests": tests}


def matches(rows: list, team: str) -> list:
    """One entry per map played, newest first, with every round from `team`'s point of view."""
    out = []
    for rounds in by_game(rows).values():
        first = rounds[0]
        foe = next(t for t in first["teams"] if t != team)
        won = sum(r["winner"] == team for r in rounds)
        (mine, seen), (theirs, foe_seen) = first["strength"][team], first["strength"][foe]
        out.append({
            "date": first["date"], "vs": first["teams"][foe]["name"], "map_no": first["game_no"], "score": [won, len(rounds) - won],
            "edge": round(mine - theirs), "seen": [seen, foe_seen],
            "rounds": [[r["round"], int(r["teams"][team]["side"] == "attacker"), r["teams"][team]["loadout"], r["teams"][foe]["loadout"],
                        r["teams"][team]["ready"], r["teams"][foe]["ready"], round(r["chance"][team], 2), int(r["winner"] == team), int(r["pistol"])]
                       for r in rounds]})
    return out[::-1]
