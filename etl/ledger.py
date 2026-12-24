"""The utility ledger: what each team can still throw, second by second."""
from __future__ import annotations

from .abilities import STOPPING_COUNTED


def life_events(rnd: dict) -> list[tuple[float, str, bool]]:
    """(time, player, alive_after) for every death and revive, in order."""
    ev = [(k["t"], k["victim"], False) for k in rnd["kills"]] + [(t, p, True) for t, p in rnd["revives"]]
    return sorted(ev, key=lambda e: e[0])


def replay(rnd: dict, until: float, ids=None):
    """Return ({player: {ability: charges left}}, alive set) at time `until`.

    Starts from GRID's full snapshot at the end of freeze time and applies each
    `player-used-ability` event, which carries the charge count after the cast.
    """
    left = {p: dict(ch) for p, ch in rnd["charges"].items()}
    for c in rnd["casts"]:
        if c["t"] < 0 or c["left"] is None:
            continue
        if c["t"] > until:
            break
        left.setdefault(c["player"], {})[c["ability"]] = c["left"]
    alive = set(rnd["charges"])
    for t, p, up in life_events(rnd):
        if t > until:
            break
        alive.add(p) if up else alive.discard(p)
    return left, alive


def stopping_left(rnd: dict, team: str, until: float, classes=STOPPING_COUNTED) -> int:
    """Charges of stopping utility that living members of `team` still hold."""
    left, alive = replay(rnd, until)
    return sum(n for p in alive if rnd["players"][p]["team"] == team
               for a, n in left.get(p, {}).items() if a in classes)


def side_team(rnd: dict, side: str) -> str:
    return next(t for t, v in rnd["teams"].items() if v["side"] == side)


def audit_at_plant(rnd: dict):
    """Compare the replayed ledger with GRID's own snapshot at the plant."""
    if not rnd["plant"]:
        return
    left, _ = replay(rnd, rnd["plant"]["t"])
    for p, truth in rnd["plant"]["snapshot"].items():
        for a, n in truth.items():
            if a in STOPPING_COUNTED:
                yield a, left.get(p, {}).get(a, 0), n
