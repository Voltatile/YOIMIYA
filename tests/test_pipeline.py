import random
from collections import Counter

import pytest

from etl.cards import build_cards, pattern_card, round_clock
from etl.extract import caster_pose
from etl.features import opener, slim_casts
from etl.ledger import audit_at_plant, stopping_left
from etl.patterns import find, recheck, score, status
from etl.stats import clustered, wilson


def frame(offset, x):
    return {"offset_ms": offset, "position": {"x": x, "y": 0, "z": 0}, "view": {"x": 1, "y": 0, "z": 0}}


def test_pose_never_interpolates_across_a_gap():
    rec = {"quality": "gap_exceeded", "frame_before": frame(-40, 100), "frame_after": frame(9000, 9000),
           "interpolated": frame(0, 4000)}
    assert caster_pose(rec)[0] == 100
    rec["frame_before"] = frame(-2000, 100)
    assert caster_pose(rec) is None
    assert caster_pose({"quality": "missing_both"}) is None


def make_round(**kw):
    players = {f"{t}{i}": {"team": t, "agent": "omen" if i else "breach", "name": f"{t}{i}"} for t in "AB" for i in range(5)}
    r = {"players": players, "teams": {"A": {"side": "attacker"}, "B": {"side": "defender"}},
         "charges": {p: {"dark-cover": 2, "from-the-shadows": 1} for p in players},
         "casts": [], "kills": [], "revives": [], "plant": None, "end": 60}
    return {**r, **kw}


def test_ledger_spends_loses_and_restores_charges():
    r = make_round(casts=[{"t": 5, "player": "B1", "ability": "dark-cover", "left": 1}],
                   kills=[{"t": 10, "victim": "B2"}], revives=[(20, "B2")])
    assert [stopping_left(r, "B", t) for t in (0, 6, 11, 21)] == [10, 9, 7, 9]  # ultimates never count


def test_audit_reports_disagreement_with_the_snapshot():
    r = make_round(plant={"t": 30, "snapshot": {"B1": {"dark-cover": 1}}})
    assert list(audit_at_plant(r)) == [("dark-cover", 2, 1)]


def test_opener_support_and_trade():
    pos = {f"{t}{i}": (i * 500, 0 if t == "A" else 2000) for t in "AB" for i in range(5)}
    casts = [{"t": 8, "player": "A1", "ability": "dark-cover", "all_pos": pos},
             {"t": 2, "player": "A2", "ability": "dark-cover", "all_pos": pos}]
    kills = [{"t": 10, "killer": "B0", "victim": "A0", "enemy": True, "weapon": "vandal", "all_pos": pos},
             {"t": 14, "killer": "A1", "victim": "B0", "enemy": True, "weapon": "vandal", "all_pos": pos}]
    o = opener(make_round(casts=casts, kills=kills), "A")
    assert (o["won"], o["traded"], o["near"], o["support"]) == (False, True, 5.0, ["smoke"])
    kills[1]["t"] = 15.5
    assert opener(make_round(casts=casts, kills=kills), "A")["traded"] is False
    assert opener(make_round(kills=kills, plant={"t": 5}), "A") is None  # after the plant


def test_only_the_final_buy_phase_placement_counts():
    cast = lambda t, x: {"t": t, "player": "B0", "ability": "turret", "pose": (x, 0, 0, 1, 0, 0), "all_pos": None, "gap": 200}
    assert [c[3] for c in slim_casts(make_round(casts=[cast(-20, 1), cast(-5, 2)]))] == [2]


def test_intervals():
    assert wilson(0, 0) == (0.0, 1.0)
    assert wilson(5, 10)[0] == pytest.approx(0.2366, abs=1e-3)
    assert clustered([(12, 12)]) == (0.0, 1.0)  # one map proves nothing about the next
    even, streaky = clustered([(6, 12)] * 4), clustered([(12, 12), (12, 12), (0, 12), (0, 12)])
    assert streaky[0] < even[0] and streaky[1] > even[1]


def test_gate_rejects_a_one_map_habit():
    expo = {f"g{i}": 12 for i in range(4)}
    assert score(Counter({g: 10 for g in expo}), expo)["gate"]
    assert not score(Counter({"g0": 12, "g1": 12}), expo)["gate"]


def rows(shares, seed=1):
    rng, out = random.Random(seed), []
    for g, share in enumerate(shares):
        for n in range(12):
            hit = rng.random() < share
            out.append({"game": f"g{g}", "stop": 60, "players": {"p": ("p", "T", "killjoy")},
                        "casts": [(-3.0, "p", "turret", 100 + rng.randint(-90, 90), 50, 1, 0, False)] if hit
                        else [(-3.0, "p", "turret", rng.randint(3000, 90000), 9000, 1, 0, False)]})
    return out


def test_find_recheck_and_status():
    stable = rows([0.9] * 5)
    top = find(stable, "T")[0]
    assert top["gate"] and top["phase"] == "setup" and abs(top["x"] - 100) < 40
    assert status(top, stable, "T") == "holds"
    assert recheck(top, stable, "T")[0] == top["k"]
    faded = rows([1, 1, 1, 1, 0, 0])
    assert status(find(faded, "T")[0], faded, "T") == "fading"


def test_fading_habits_do_not_reach_the_brief():
    p = {"phase": "setup", "agent": "killjoy", "ability": "turret", "kind": "trap", "x": 1, "y": 1, "place": "A Main", "t": -3,
         "k": 30, "n": 40, "lo": .5, "hi": .9, "maps": 4, "maps_hit": 4, "gate": True, "status": "fading", "receipts": []}
    none = {"k": 0, "n": 0, "lo": 0, "hi": 1}
    s = {"patterns": [p], "operator": {"start": none}, "entry": {"traded": none, "expected": None}}
    assert build_cards(s) == []
    p["status"] = "holds"
    assert "Turret placed from near A Main" in build_cards(s)[0]["then"]
    assert round_clock(20) == "1:20"


def test_round_clock_matches_javascript_at_half_seconds_and_zero():
    times = [-0.5, 0, 20, 39.5, 40.499, 40.5, 40.501, 41.5, 98.5, 99.499, 99.5, 99.501, 100, 100.5, 130]
    assert [round_clock(t) for t in times] == [
        "1:41", "1:40", "1:20", "1:01", "1:00", "1:00", "0:59", "0:59", "0:02", "0:01", "0:01", "0:00", "0:00", "0:00", "0:00",
    ]


def test_flash_advice_does_not_claim_the_caster_position_is_the_flash_location():
    p = {"phase": "open", "agent": "breach", "ability": "flashpoint", "kind": "flash", "x": 1, "y": 1,
         "place": "A Main", "t": 10, "k": 30, "n": 40, "lo": .5, "hi": .9, "maps": 4, "maps_hit": 4,
         "status": "holds", "receipts": []}
    assert "A Main" not in pattern_card(p)["do"]
