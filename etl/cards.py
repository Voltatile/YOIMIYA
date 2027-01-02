"""If-then cards. Fixed rules over counts: no language model writes tactics here."""
from __future__ import annotations

import math

from .patterns import GATE

NAMES = {"kay/o": "KAY/O"}
MAX_CARDS = 5


def title(s: str) -> str:
    return NAMES.get(s, s.replace("-", " ").title())


def round_clock(t: float) -> str:
    left = max(0, math.floor(100 - t + 0.5))
    return f"{left // 60}:{left % 60:02d}"


# kind -> (what to do when scouting them, what to do when it is your own habit)
ADVICE = {
    "trap": ("Clear or trigger it before the group commits, or send the group elsewhere.",
             "Move the device or swap the side it covers in some rounds."),
    "teleport": ("Expect a flank or a quick exit. Watch it or destroy it.",
                 "Set the teleport somewhere else in some rounds."),
    "smoke": ("Hold contact until it fades, or fight the area it leaves open.",
              "Delay it or smoke the other side in some rounds."),
    "recon": ("Stay out of its line at that time, then move once it is spent.",
              "Change the timing or the spot in some rounds."),
    "flash": ("Be ready to turn away {at}. Swing after it pops.",
              "Hold it for the second contact in some rounds."),
    "stall": ("Wait it out, then go: that charge is spent.",
              "Keep the charge for the retake in some rounds."),
}


# what to do when the scouted team is attacking, so the reader is the one defending
DEFENDING = {
    "trap": "It covers their flank or back. Time a flank for after it is cleared or spent.",
    "smoke": "Hold your angle until it fades, or move so it does not cut you off.",
    "flash": "Do not hold an exposed angle {at}. Turn away, or have a teammate ready to trade.",
    "stall": "Fall back until it ends, then retake the position: that charge is spent.",
}


def pattern_card(p: dict, side: str = "defender") -> dict:
    who, what = title(p["agent"]), title(p["ability"])
    if p["phase"] == "setup":
        when = f"{who} is on the map"
        then = f"expect {what} placed from near {p['place']} before the round starts"
    else:
        when = f"{who} is on the map and the clock reads about {round_clock(p['t'])}"
        then = f"expect {what} cast from near {p['place']}"
    do, own = ADVICE[p["kind"]]
    at = "before the round" if p["phase"] == "setup" else f"around {round_clock(p['t'])}"
    if side == "attacker":
        do = DEFENDING.get(p["kind"], do)
        own = own.replace("for the retake", "for after the plant")
    do = do.format(at=at, place=p["place"])
    return {"type": "pattern", "kind": p["kind"], "phase": p["phase"], "agent": p["agent"], "ability": p["ability"],
            "x": p["x"], "y": p["y"], "if": when, "then": then, "do": do, "own": own,
            "k": p["k"], "n": p["n"], "lo": p["lo"], "hi": p["hi"], "maps": p["maps"], "maps_hit": p["maps_hit"],
            "status": p["status"], "receipts": p["receipts"],
            "drop": f"Drop this card if it shows in under {GATE['low']:.0%} of rounds over their next two maps."}


def operator_card(op: dict) -> dict | None:
    s = op["start"]
    if s["n"] < 20 or s["k"] / s["n"] < 0.30 or s["lo"] < 0.15:
        return None
    who = op["holders"][0]
    return {"type": "operator", "kind": "operator", "if": "they can afford it",
            "then": f"expect an Operator at round start, usually on {who[0]} ({who[1]} of {s['k']})",
            "do": "Do not dry-peek long lanes. An empty trap map does not mean an empty lane.",
            "own": "Opponents will plan for it. Show the same lane without it in some rounds.",
            **{k: s[k] for k in ("k", "n", "lo", "hi")}, "status": None, "receipts": [],
            "drop": "Drop this card if the holder leaves the roster."}


def trade_card(e: dict) -> dict | None:
    t = e["traded"]
    if t["n"] < 25 or e["expected"] is None:
        return None
    gap = t["k"] / t["n"] - e["expected"]
    if abs(gap) < 2 * e["expected_sd"]:
        return None
    slow = gap < 0
    return {"type": "trade", "kind": "trade", "if": "you win the first duel" if slow else "you win the first duel near their group",
            "then": f"they trade it less than their spacing predicts ({e['expected']:.0%} expected)" if slow
            else f"they trade it more than their spacing predicts ({e['expected']:.0%} expected)",
            "do": "Look for the second fight straight away." if slow else "Fall back after the kill. Do not hold for a second.",
            "own": "Work on the second player's timing, not only the distance." if slow else "Keep it: this is a strength.",
            **{k: t[k] for k in ("k", "n", "lo", "hi")}, "status": None, "receipts": [],
            "drop": "Drop this card if the gap closes once more maps are added."}


def build_cards(s: dict) -> list[dict]:
    cards, seen = [], set()
    for p in s["patterns"]:
        if p["gate"] and p["status"] != "fading" and (p["agent"], p["ability"], p["phase"]) not in seen:
            seen.add((p["agent"], p["ability"], p["phase"]))
            cards.append(pattern_card(p, s.get("side", "defender")))
    extra = [c for c in (operator_card(s["operator"]), trade_card(s["entry"])) if c]
    return cards[: MAX_CARDS - len(extra)] + extra
