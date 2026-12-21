"""Repair incomplete reports without guessing IDs or making another paid call."""
import json
import logging

from pydantic import ValidationError

from backend.report import PRESETS, Report, Reserve, Starter, Training, materialize, skill_key, starter_count

log = logging.getLogger(__name__)

# Position group, training focus, role and skill options.
ROLES = [
    ("GK", "GK Awareness, Reflexes", "Protect the near post and distribute wide.", ["GK Low Punt"]),
    ("CB", "Defending, Aerial Strength", "Cover the channel behind the press.", ["Blocker", "Interception"]),
    ("LB RB", "Stamina, Defending", "Track the winger and overlap only with cover.", ["Interception", "Pinpoint Crossing"]),
    ("DMF CMF", "Defending, Low Pass", "Screen the central lane and offer a short outlet.", ["Interception", "One-touch Pass"]),
    ("LMF RMF LWF RWF", "Dribbling, Acceleration", "Stretch the block and look for a cutback.", ["Double Touch", "Pinpoint Crossing"]),
    ("AMF SS", "Tight Possession, Low Pass", "Receive between the lines on the half-turn.", ["Through Passing", "One-touch Pass"]),
    ("CF", "Offensive Awareness, Finishing", "Run across the last defender.", ["First-time Shot", "Heading"]),
]
ROLE = {pos: row for row in ROLES for pos in row[0].split()}


def fit(card, pos):
    base = card["position"]
    if (base == "GK") != (pos == "GK"):
        return None
    if base == pos:
        return 100
    for other in card.get("additional_positions") or []:
        if other.get("position") == pos:
            return 90 if other.get("familiarity") == 2 else 55
    return 30 if ROLE.get(base) == ROLE.get(pos) else 0


def assign(cards, formation):
    """Maximize position familiarity over all assignments using an 11-bit slot mask."""
    slots = PRESETS[formation]
    states = {0: (0, ())}
    for pid, card in cards.items():
        options = []
        for i, slot in enumerate(slots):
            rating = fit(card, slot["pos"])
            if rating is not None:
                options.append((i, rating + (card.get("ovr") or 0) / 10))
        for mask, (score, picks) in list(states.items()):
            for i, value in options:
                target = mask | (1 << i)
                if target != mask and score + value > states.get(target, (-1, ()))[0]:
                    states[target] = (score + value, picks + ((pid, i),))
    return max(states.values(), key=lambda pair: (len(pair[1]), pair[0]))


def local_plan(cards, style, reason):
    _, picks, shape = max((*assign(cards, fmt), fmt) for fmt in PRESETS)
    xi = []
    for pid, index in picks:
        pos = PRESETS[shape][index]["pos"]
        note = ROLE[pos][2]
        if fit(cards[pid], pos) < 90:
            note += " Check position familiarity before kickoff."
        xi.append(Starter(player_id=pid, slot_index=index, role_note=note))
    leaders = sorted((cards[pid] for pid, _ in picks), key=lambda p: (
        "captaincy" in {skill_key(s) for s in p.get("skills") or []},
        (p.get("stats") or {}).get("stamina") or 0), reverse=True)
    captain = leaders[0]["name"]
    if len(leaders) > 1:
        captain += f". Hand over to {leaders[1]['name']} if the captain leaves."
    return {
        "best_formation": shape, "starting_xi": xi, "captain_plan": captain,
        "alternative_formation": "", "recommended_playstyle": style or "Check manager ratings",
        "playstyle_reasoning": f"Local plan ({reason}). The shape prioritizes familiar positions. Check the manager's strongest style and any gaps before kickoff.",
        "individual_instructions": {"attacking": [], "defensive": []},
        "ingame_techniques": {
            "how_to_play": "Keep one midfielder behind the ball and create a passing triangle on the active flank.",
            "build_up_and_attack": ["Use a fullback to draw pressure, then find the inside midfielder.", "Switch sides if the inside lane closes."],
            "when_to_pass": ["Play through when the runner reaches the defender's shoulder and the lane opens."],
            "defending_and_pressing": ["Screen central passes with a midfielder. Press on a heavy touch."],
            "second_half_plan": "Check tired players around 60 minutes. Protect the middle when ahead and add a runner when behind." if len(cards) > len(xi) else "No substitutes selected. Conserve stamina and press selectively.",
            "opponent_plans": ["High press – bounce back to the keeper and switch flanks.", "Low block – draw a fullback out and cut back.", "Wide attack – close the crosser and track the far post."],
        },
        "suggested_signings": [], "summary_markdown": "",
    }


def entries(model, rows, cards, aliases):
    found = {}
    for row in rows if isinstance(rows, list) else []:
        if not isinstance(row, dict):
            continue
        ref = str(row.get("player_id", "")).strip()
        pid = aliases.get(ref.upper(), ref)
        if pid not in cards or pid in found:
            continue
        try:
            found[pid] = model.model_validate({**row, "player_id": pid})
        except ValidationError:
            continue
    return found


def recover(raw, players, slots, style, failure=None):
    cards = {str(p["id"]): p for p in players}
    aliases = {f"C{i}": pid for i, pid in enumerate(cards, 1)}
    notes = []
    try:
        data = json.loads(raw)
        if not isinstance(data, dict):
            raise ValueError
        shape = str(data.get("best_formation", "")).strip()
        if shape.isdigit():
            shape = "-".join(shape)
        data["best_formation"] = shape
        starters = entries(Starter, data.get("starting_xi"), cards, aliases)
        indices = {s.slot_index for s in starters.values()}
        if (shape not in PRESETS or len(starters) != starter_count(players)
                or len(indices) != len(starters) or any(
                    (s.slot_index == 0) != (cards[pid]["position"] == "GK")
                    for pid, s in starters.items())):
            raise ValueError
        data["starting_xi"] = list(starters.values())
        reserves = entries(Reserve, data.get("bench"), cards, aliases)
        training = entries(Training, data.get("player_skill_advice"), cards, aliases)
        data["bench"], data["player_skill_advice"] = [], []
        data.setdefault("summary_markdown", "")
        data.setdefault("suggested_signings", [])
        data.setdefault("alternative_formation", "")
        Report.model_validate(data)
    except (ValueError, TypeError) as exc:
        if isinstance(exc, ValidationError):
            failure = "incomplete report"
        elif failure is None:
            failure = "invalid JSON" if isinstance(exc, json.JSONDecodeError) else "invalid lineup"
        log.warning("Local coach fallback: %s", failure)
        data = local_plan(cards, style, failure)
        reserves, training = {}, {}
        notes.append(f"Local plan only. Gemini could not supply the full report ({failure}).")
    positions = {s.player_id: PRESETS[data["best_formation"]][s.slot_index]["pos"]
                 for s in data["starting_xi"]}
    bench, advice = [], []
    for pid, card in cards.items():
        pos = positions.get(pid, card["position"])
        if pid not in positions:
            if pid not in reserves:
                replacement = next((cards[k]["name"] for k, p in positions.items() if p == pos), "role cover")
                reserves[pid] = Reserve(player_id=pid, recommended_sub_for=replacement,
                    sub_minute="As needed", reason=f"Local suggestion: cover {pos} if stamina or form drops.")
                notes.append("bench")
            bench.append(reserves[pid])
        if pid not in training:
            _, focus, why, skills = ROLE.get(pos, ("", "Check role", "Confirm card position.", []))
            training[pid] = Training(player_id=pid, recommended_add_skills=skills,
                                      progression_focus=focus, why="Local suggestion: " + why)
            notes.append("training")
        advice.append(training[pid])
    result = materialize(Report.model_validate({**data, "bench": bench, "player_skill_advice": advice}), players, slots)
    if failure:
        result["notice"] = notes[0]
    elif notes:
        result["notice"] = "Gemini plan with local suggestions for missing " + " and ".join(sorted(set(notes))) + " entries."
    return result
