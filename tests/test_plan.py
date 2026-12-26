import json
import math
import random
from pathlib import Path

import numpy as np
import pytest

from etl import demo
from etl.board import by_game, score_rounds
from etl.features import first_death, where
from etl.plan import beside, buys, forecast, habits_of, move, per_map, tally
from etl.stats import ols

SITES = [("A", 0, 0), ("B", 20000, 0)]


def test_positions_between_events():
    track = [(0.0, {"p": (0, 0)}), (4.0, {"p": (400, 0)}), (20.0, {"p": (2000, 0)})]
    assert where(track, 2)["p"] == (200, 0)
    assert where(track, 6.5)["p"] == (400, 0)  # the next event is too far away to draw a line to it
    assert where(track, 18)["p"] == (2000, 0)
    assert where(track, 12) is None and where(track, -1) is None


def feed(**kw):
    players = {f"{t}{i}": {"team": t, "agent": "omen", "pos": (5000, i * 100)} for t in "AD" for i in range(5)}
    stay = {p: v["pos"] for p, v in players.items()}
    near = {**stay, "A1": (100, 0), "A2": (200, 0), "A3": (300, 0)}
    r = {"players": players, "teams": {"A": {"side": "attacker"}, "D": {"side": "defender"}}, "plant": None, "end": 80, "revives": [],
         "kills": [{"t": 20, "victim": "A0"}], "track": [(10, stay), (20, stay), (25, near), (40, stay)]}
    return {**r, **kw}


def test_first_death_reads_the_attackers_five_seconds_later():
    d = first_death(feed())
    assert (d["case"], d["t"], d["quiet"]) == ("down", 20, True)
    assert d["path"].shape == (3, 4, 2) and d["then"].shape == (4, 2)
    assert sorted(d["then"][:, 0]) == [100, 200, 300, 5000]
    assert first_death(feed(kills=[{"t": 20, "victim": "D0"}]))["case"] == "up"
    assert first_death(feed(kills=[{"t": 20, "victim": "A0"}, {"t": 23, "victim": "A4"}]))["then"].shape == (3, 2)
    assert not first_death(feed(kills=[{"t": 20, "victim": "A0"}, {"t": 23, "victim": "D4"}]))["quiet"]
    assert first_death(feed(plant={"t": 15})) is None  # after the plant it is another situation
    assert first_death(feed(kills=[])) is None


def row(death, **kw):
    teams = {"A": {"side": "attacker", "loadout": 22000}, "D": {"side": "defender", "loadout": 22000}}
    return {"death": death, "pistol": False, "round": 5, "teams": teams, **kw}


def test_move_counts_only_rounds_with_a_choice():
    d = first_death(feed())
    assert move(row(d), SITES) == {"case": "down", "t": 20, "before": 0, "go": True, "quiet": True}
    assert move(row({**d, "then": d["path"][-1]}), SITES)["go"] is False
    split = np.array([[0, 0], [100, 0], [20000, 0], [20100, 0]])
    assert move(row({**d, "then": split}), SITES)["go"] is False  # two at each site is not a move to one
    there = np.concatenate([d["path"], split[None]])
    assert move(row({**d, "path": there}), SITES) is None  # already at a site
    assert move(row({**d, "t": 75}), SITES) is None and move(row(d, pistol=True), SITES) is None and move(row(d, round=25), SITES) is None
    poor = {"A": {"side": "attacker", "loadout": 5000}, "D": {"side": "defender", "loadout": 22000}}
    assert move(row(d, teams=poor), SITES) is None and move(row(None), SITES) is None


def half_of(winners, loadout=12000, money=2000):
    return [{"game": "g", "at": n, "round": n, "winner": w, "teams": {
        "A": {"side": "attacker", "loadout": loadout, "money": money}, "D": {"side": "defender", "loadout": 25000, "money": 0}}}
        for n, w in enumerate(winners, 1)]


def test_buys_need_a_loss_and_four_rounds_that_are_sure_to_be_played():
    found = buys(by_game(half_of("DDDDADDADDDD")))
    assert [(r["round"], team, case, forced) for r, team, case, forced, _ in found if team == "A"] == [
        (2, "A", "second", True), (4, "A", "later", True), (5, "A", "later", True), (7, "A", "later", True), (8, "A", "later", True)]
    details = {r["round"]: more for r, team, *_, more in found if team == "A"}
    assert details[5]["streak"] == 4 and details[7]["streak"] == 1 and details[4]["wins"] == [False, True, False, False]
    assert details[4]["wealth"] == pytest.approx(2.8)
    late = [{**r, "round": r["round"] + 12, "at": r["at"] + 12} for r in half_of("DDDDDDDDDDDD")]
    first = [{**r, "winner": "D" if r["round"] <= 7 else "A"} for r in half_of("DDDDDDDDDDDD")]
    assert max(r["round"] for r, *_ in buys(by_game(first + late))) <= 15  # from 10 rounds won on, the map can end within four


def values(teams, maps=30, rounds=12, seed=2):
    rng, out = random.Random(seed), []
    for g in range(maps):
        for t, share in teams.items():
            out += [({"game": f"g{g}", "map": "m", "at": g}, t, "attack", rng.random() < share) for _ in range(rounds)]
    return out


def test_lasting_habits_are_found_and_carry_over():
    table = per_map(values({"X": 0.9, "Y": 0.5, "Z": 0.1, "W": 0.5}))
    f = forecast(table, 20, 0.12)
    assert f["r"] > 0.9 and f["n"] > 60 and f["held"] > 0.95 * f["clear"] > 40
    seen = {m[0] for m in table["X"]}
    tables = {"op_attack": table}
    top = habits_of(tables, "X", seen)[0]
    assert top["value"] > 0.8 and 0.4 < top["usual"] < 0.6 and top["maps"] == 10 and top["away"] > 1
    assert habits_of(tables, "Z", seen)[0]["away"] < -1
    assert habits_of(tables, "Y", seen) == []
    assert habits_of(tables, "X", set()) == []  # maps of another line-up do not count


def test_the_usual_value_never_sees_the_future():
    past = values({"X": 0.2, "Y": 0.2}, maps=10)
    future = [({"game": "late", "map": "m", "at": 99}, "Y", "attack", True)] * 500
    assert per_map(past)["X"] == per_map(past + future)["X"]


def test_teams_are_compared_with_equals_when_there_are_enough():
    entries = [({"event": "VCT 2025: X", "date": "2025-02-01", "game": f"{t}{g}"}, t, t == "me" or g % 2 == 0)
               for t in ("me", *"abcdef") for g in range(6)]
    elo = {("VCT 2025", t): 1500 for t in ("me", *"abcdef")}
    games = {f"me{g}" for g in range(6)}
    got = beside(tally(entries), "VCT 2025", "me", games, elo)
    assert (got["k"], got["n"], got["maps"]) == (6, 6, 6) and got["peers"] == {"kind": "equal", "teams": 6, "rate": 0.5}
    far = {**elo, ("VCT 2025", "a"): 1700, ("VCT 2025", "b"): 1200}
    assert beside(tally(entries), "VCT 2025", "me", games, far)["peers"]["kind"] == "all"
    assert beside({}, "VCT 2025", "me", games, elo) == {"k": 0, "n": 0, "lo": 0.0, "hi": 1.0, "maps": 0, "peers": None}


def test_least_squares_with_clustered_errors():
    rng = np.random.default_rng(0)
    x, game = rng.normal(size=2000), np.repeat(np.arange(100), 20)
    y = 2 * x + 1 + rng.normal(size=100)[game] + rng.normal(size=2000)
    b, se = ols(x[:, None], y, game)
    assert b[0] == pytest.approx(2, abs=0.1) and b[1] == pytest.approx(1, abs=0.4)
    assert se[1] > 3 * math.sqrt(2 / 2000) / math.sqrt(2)  # maps differ, so the constant is far less certain than 2,000 rows suggest


def test_demo_teams_go_to_a_site_as_often_as_they_were_told():
    rows = demo.make_corpus()
    score_rounds(rows)
    sites = {m: [(n[0], *demo.world((a + c) / 2, (b + d) / 2)) for n, (a, b, c, d) in rooms.items() if "Site" in n] for m, rooms in demo.MAPS.items()}
    seen = [(m, next(t for t, v in r["teams"].items() if v["side"] == "attacker")) for r in rows if (m := move(r, sites[r["map"]]))]
    for team, rates in demo.GO_RATE.items():
        for case, rate in zip(("down", "up"), rates):
            hits = [m["go"] for m, t in seen if t == team and m["case"] == case]
            assert abs(sum(hits) / len(hits) - rate) < 4 * math.sqrt(rate * (1 - rate) / len(hits))


def test_the_evidence_labels_still_fit_the_findings():
    """The app calls these strong, medium and neutral. New data that changes the picture must change the words too."""
    found = json.loads((Path(__file__).resolve().parent.parent / "etl/findings.json").read_text())["plan"]
    down, up = found["moves"]["down"], found["moves"]["up"]
    assert down["found"]["lo"] > 0 and down["new"]["lo"] > 0 and down["new_quiet"]["lo"] > 0  # strong
    assert up["found"]["lo"] > 0 and up["new"]["lo"] > 0 > up["new_quiet"]["lo"]  # medium: gone when no other kill follows
    assert all(case["four"]["lo"] < 0 < case["four"]["hi"] for case in found["force"].values())  # neutral
    assert all(h["held"] / h["clear"] > 0.65 for h in found["habits"].values())  # repeats
