"""Card-specific position rules shared by the builder, coach and report validator."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PRESETS = json.loads((ROOT / "frontend/src/formations.json").read_text())


def full_positions(card):
    base = card["position"]
    if base == "GK":
        return {"GK"}
    return {base} | {
        other["position"] for other in card.get("additional_positions") or []
        if other.get("familiarity") == 2 and other.get("position") not in (None, "GK")
    }


def assign(cards, formation):
    """Maximize filled slots, then primary positions and card rating. Never guess a position."""
    slots = PRESETS[formation]
    states = {0: (0, ())}
    for pid, card in cards.items():
        allowed = full_positions(card)
        options = [
            (i, (10 if slot["pos"] == card["position"] else 0) + (card.get("ovr") or 0))
            for i, slot in enumerate(slots) if slot["pos"] in allowed
        ]
        for mask, (score, picks) in list(states.items()):
            for i, value in options:
                target = mask | (1 << i)
                if target != mask and score + value > states.get(target, (-1, ()))[0]:
                    states[target] = (score + value, picks + ((pid, i),))
    return max(states.values(), key=lambda pair: (len(pair[1]), pair[0]))


def candidates(cards):
    """Return only shapes that fit the maximum number of fully proficient cards."""
    choices = {shape: assign(cards, shape) for shape in PRESETS}
    count = max(len(picks) for _, picks in choices.values())
    return {shape: picks for shape, (_, picks) in
            sorted(choices.items(), key=lambda item: item[1][0], reverse=True) if len(picks) == count}


def starter_count(players):
    return len(next(iter(candidates({str(p["id"]): p for p in players}).values())))
