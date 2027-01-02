import json
import random
from pathlib import Path

import numpy as np
import pytest

from etl import board, demo
from etl.board import by_game, inputs, mark_pistols, matches, ratings, score_rounds
from etl.extract import ultimate_ready
from etl.features import survivors
from etl.stats import auc

ROOT = Path(__file__).resolve().parent.parent


def row(game, number, winner="A", gear=(25000, 25000), date="2025-01-01", event="VCT Americas", at=0):
    a_attacks = number <= 12
    side = {"A": "attacker" if a_attacks else "defender", "B": "defender" if a_attacks else "attacker"}
    return {"game": game, "game_no": 1, "round": number, "winner": winner, "date": date, "event": event, "at": at + number, "op": {}, "pistol": number in (1, 13),
            "teams": {t: {"name": t, "side": side[t], "loadout": g, "money": 0, "ready": 1, "left": 3} for t, g in zip("AB", gear)}}


def test_ratings_use_earlier_maps_only():
    rows = [row("g1", n, "A", at=100) for n in range(1, 14)] + [row("g2", n, "B", at=200) for n in range(1, 14)]
    r = ratings(by_game(rows[::-1]))  # the order of the rows must not matter
    assert r["g1"] == {"A": (1500, 0), "B": (1500, 0)}
    assert r["g2"]["A"][0] > 1500 > r["g2"]["B"][0] and r["g2"]["A"][1] == 1
    assert sum(v[0] for v in r["g2"].values()) == pytest.approx(3000)


def test_a_wider_win_moves_the_rating_more():
    close = [row("g1", n, "AB"[n % 2]) for n in range(1, 24)] + [row("g2", 1, at=99)]
    wide = [row("g1", n, "A") for n in range(1, 14)] + [row("g2", 1, at=99)]
    gap = lambda rows: abs(ratings(by_game(rows))["g2"]["A"][0] - 1500)  # noqa: E731
    assert gap(wide) > gap(close) > 0


def test_equipment_does_not_count_in_pistol_rounds():
    level = {"A": (1500, 0), "B": (1500, 0)}
    assert inputs(row("g", 1, gear=(9000, 3000)), level) == [1, True, 0, 0, 0, 0, 0]
    assert inputs(row("g", 2, gear=(22000, 3000)), level) == [1, False, 0, 19, 12, 2, 0]
    # The same gear gap has the opposite sign once A defends.
    assert inputs(row("g", 14, gear=(22000, 3000)), level)[3:] == [-19, -12, -2, 0]


def test_pistol_rounds_follow_the_side_swap():
    late = [row("g", n) for n in range(1, 18)]
    for r in late:  # thirteen rounds in the first half, as on a few real maps
        for t in "AB":
            r["teams"][t]["side"] = "attacker" if (t == "A") == (r["round"] <= 13) else "defender"
    mark_pistols(late)
    assert [r["round"] for r in late if r["pistol"]] == [1, 14]
    gap = [row("g", n) for n in range(2, 27) if n != 13] + [row("g", 27)]
    gap[-1]["teams"]["A"]["side"], gap[-1]["teams"]["B"]["side"] = "attacker", "defender"
    mark_pistols(gap)  # rounds 1 and 13 are missing, and the overtime swap is no pistol round
    assert [r["round"] for r in gap if r["pistol"]] == []


@pytest.fixture(scope="module")
def corpus():
    rng, rows = random.Random(3), []
    for g in range(160):
        year = 2025 if g < 100 else 2026
        for n in range(1, 25):
            gear = tuple(rng.choice((4000, 15000, 26000)) for _ in "AB")
            lift = 0 if n in (1, 13) else (gear[0] - gear[1]) / 10000
            rows.append(row(f"g{g}", n, "A" if rng.random() < 1 / (1 + np.exp(-lift)) else "B", gear, f"{year}-01-01", at=g * 100))
    return rows, score_rounds(rows)


def test_chance_is_shared_between_the_teams_and_follows_equipment(corpus):
    rows, _ = corpus
    assert all(r["chance"]["A"] + r["chance"]["B"] == pytest.approx(1) for r in rows)
    mean = lambda gear: np.mean([r["chance"]["A"] for r in rows if not r["pistol"]  # noqa: E731
                                 and (r["teams"]["A"]["loadout"], r["teams"]["B"]["loadout"]) == gear])
    assert mean((26000, 4000)) > 0.8 > mean((26000, 15000)) > mean((15000, 15000)) > mean((4000, 26000))


def test_the_check_uses_matches_the_chance_was_not_fitted_on(corpus):
    _, found = corpus
    assert found["fit_on"] == "VCT 2025" and [t["group"] for t in found["tests"]] == ["VCT 2026"]
    t = found["tests"][0]
    assert found["n_fit"] == 2400 and t["n"] == 1440 and t["auc"] > 0.65
    assert all(abs(c["said"] - c["was"]) < 0.1 for c in t["calibration"])


def test_a_match_reads_the_same_from_both_sides(corpus):
    rows, _ = corpus
    a, b = matches(rows[:24], "A")[0], matches(rows[:24], "B")[0]
    assert a["score"] == b["score"][::-1] and a["edge"] == -b["edge"] and (a["vs"], b["vs"]) == ("B", "A")
    for x, y in zip(a["rounds"], b["rounds"]):
        assert (x[0], x[2], x[4]) == (y[0], y[3], y[5]) and x[1] + y[1] == 1 and x[7] + y[7] == 1
        assert x[6] + y[6] == pytest.approx(1, abs=0.011)
    assert [m["rounds"][0][0] for m in matches(rows[:48], "A")] == [1, 1]


def test_auc_counts_ties_as_half():
    y = np.array([1, 1, 0, 0.0])
    assert auc(y, np.array([0.9, 0.8, 0.2, 0.1])) == 1
    assert auc(y, np.array([0.5] * 4)) == 0.5
    assert auc(y, np.array([0.9, 0.3, 0.3, 0.1])) == 0.875


def test_auc_ties_chances_with_last_bit_differences():
    chance = board.expit(np.array([1.0, 1.000000000000001]))
    assert auc(np.array([1, 0]), chance) == 0.5


def test_only_a_charged_ultimate_is_ready():
    ability = lambda i, **kw: {"abilities": [{"id": i, "charges": 1, "ready": True, **kw}]}  # noqa: E731
    assert ultimate_ready(ability("overdrive"))
    assert not ultimate_ready(ability("overdrive", ready=False)) and not ultimate_ready(ability("overdrive", charges=0))
    assert not ultimate_ready(ability("relay-bolt")) and not ultimate_ready({})


def test_survivors_follow_deaths_and_revives():
    players = {f"{t}{i}": {"team": t, "agent": "sage"} for t in "AB" for i in range(5)} | {"A9": {"team": "A", "agent": None}}
    r = {"players": players, "end": 50, "kills": [{"t": 5, "victim": "A0"}, {"t": 6, "victim": "A1"}, {"t": 60, "victim": "A2"}],
         "revives": [(9, "A0")]}
    assert (survivors(r, "A"), survivors(r, "B")) == (4, 5)  # the bench and kills after the round do not count


def test_demo_matches_follow_the_rules_of_the_game():
    for games in by_game(demo.make_corpus()).values():
        won = sorted(sum(r["winner"] == t for r in games) for t in games[0]["teams"])
        assert won[1] >= 13 and won[1] - won[0] >= 2 and (won[1] == 13 or won[1] - won[0] == 2)
        assert [r["round"] for r in games] == list(range(1, len(games) + 1))
        assert all(0 <= v["ready"] <= 5 and v["loadout"] >= 0 for r in games for v in r["teams"].values())
        assert all(v["ready"] == 0 for r in games if r["round"] in (1, 13) for v in r["teams"].values())


def test_the_demo_shows_the_current_findings():
    index = json.loads((ROOT / "web/public/data/index.json").read_text())
    assert index["findings"] == json.loads((ROOT / "etl/findings.json").read_text())
