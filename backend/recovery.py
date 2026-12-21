"""Repair incomplete reports without guessing IDs or making another paid call."""
import json
import logging

from pydantic import ValidationError

from backend.positions import PRESETS, candidates, full_positions, starter_count
from backend.report import Report, Reserve, Starter, Training, materialize, skill_key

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


def local_plan(cards, style, reason):
    shape, picks = next(iter(candidates(cards).items()))
    xi = []
    for pid, index in picks:
        pos = PRESETS[shape][index]["pos"]
        note = ROLE[pos][2]
        xi.append(Starter(player_id=pid, slot_index=index, role_note=note))
    leaders = sorted((cards[pid] for pid, _ in picks), key=lambda p: (
        "captaincy" in {skill_key(s) for s in p.get("skills") or []},
        (p.get("stats") or {}).get("stamina") or 0), reverse=True)
    captain = leaders[0]["name"] if leaders else "Add a player with a matching position first."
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
        # Accept numeric minute values and trim excess suggestions before validation.
        if model is Reserve and isinstance(row.get("sub_minute"), int):
            row = {**row, "sub_minute": str(row["sub_minute"])}
        if model is Training and isinstance(row.get("recommended_add_skills"), list):
            row = {**row, "recommended_add_skills": row["recommended_add_skills"][:5]}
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
                    PRESETS[shape][s.slot_index]["pos"] not in full_positions(cards[pid])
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
    bench, advice, cover = [], [], {}
    for pid, card in cards.items():
        pos = positions.get(pid, card["position"])
        if pid not in positions:
            suitable = full_positions(card)
            eligible = [k for k, p in positions.items() if p in suitable]
            target = None
            if pid in reserves:
                ref = reserves[pid].recommended_sub_for.strip()
                matches = [k for k in eligible if aliases.get(ref.upper(), ref) == k
                           or cards[k]["name"].casefold() == ref.casefold()]
                if len(matches) == 1:
                    target = matches[0]
                    reserves[pid].recommended_sub_for = cards[target]["name"]
            if target is None:
                target = next((k for k in eligible if positions[k] == pos), None)
                if target is None and eligible:
                    target = eligible[0]
                if target:
                    replacement = cards[target]["name"]
                    reason = f"Cover {positions[target]} if stamina or form drops."
                else:
                    replacement = "Formation change required"
                    reason = f"No current starter plays a fully proficient position for this card. Use {pos} after changing shape."
                reserves[pid] = Reserve(player_id=pid, recommended_sub_for=replacement,
                    sub_minute="As needed", reason="Local suggestion: " + reason)
                notes.append("bench")
            cover[pid] = positions.get(target)
            if target:
                pos = positions[target]
            bench.append(reserves[pid])
        if pid not in training:
            _, focus, why, skills = ROLE.get(pos, ("", "Check role", "Confirm card position.", []))
            training[pid] = Training(player_id=pid, recommended_add_skills=skills,
                                      progression_focus=focus, why="Local suggestion: " + why)
            notes.append("training")
        advice.append(training[pid])
    result = materialize(Report.model_validate({**data, "bench": bench, "player_skill_advice": advice}), players, slots)
    for sub in result["bench"]:
        sub["cover_position"] = cover[sub["player_id"]]
    if failure:
        result["notice"] = notes[0]
    elif notes:
        result["notice"] = "Gemini plan with local suggestions for missing " + " and ".join(sorted(set(notes))) + " entries."
    if len(positions) < min(11, len(cards)):
        result["notice"] = (result.get("notice", "") +
            " Some slots are open because no preset fits more fully proficient players. Check the bench and position training.").strip()
    return result


def local_chat(players, slots, question, language):
    """Offer a card-specific answer when generation is temporarily unavailable."""
    cards = {str(p["id"]): p for p in players}
    shape, picks = next(iter(candidates(cards).items()))
    lineup = [(cards[pid], PRESETS[shape][i]["pos"]) for pid, i in sorted(picks, key=lambda x: x[1])]
    text = question.casefold()
    bn = language == "bn_en"
    lines = ["Gemini সাময়িকভাবে অনুপলব্ধ। স্থানীয় স্কোয়াড বিশ্লেষণ" if bn else
             "Gemini is temporarily unavailable. Local squad advice"]
    for slot in slots or []:
        card = cards.get(slot["player_id"])
        pos = slot.get("assigned_position")
        if card and slot.get("role_group") == "XI" and pos and pos not in full_positions(card):
            allowed = ", ".join(sorted(full_positions(card)))
            lines.append(f"{card['name']} — {pos} ⚠  Full proficiency: {allowed}")
    mentioned = [p for p in players if p["name"].casefold().split()[-1] in text]
    if mentioned:
        for card in mentioned:
            lines.append(f"{card['name']} • {', '.join(sorted(full_positions(card)))}")
            lines.append(ROLE.get(card["position"], ("", "Check position", "", []))[1])
    if any(word in text for word in ("press", "প্রেস", "build up", "build-up")):
        pivots = [card["name"] for card, pos in lineup if pos in ("DMF", "CMF")]
        lines.append("চাপ এড়াতে ফুলব্যাককে পাস দিয়ে মাঝমাঠে ফেরান। পথ বন্ধ হলে GK দিয়ে পাশ বদলান।" if bn else
                     "Draw the press wide, bounce the pass inside and switch through the keeper if the pivot is screened.")
        if pivots:
            lines.append("Midfield outlets • " + ", ".join(pivots))
    elif any(word in text for word in ("train", "skill", "progress", "ট্রেনিং", "স্কিল")):
        for card in mentioned or players:
            _, focus, _, skills = ROLE.get(card["position"], ("", "Check position", "", []))
            custom = next((s.get("custom_skills", []) for s in slots or [] if s["player_id"] == card["id"]), [])
            owned = {skill_key(s) for s in (card.get("skills") or []) + custom}
            options = [s for s in skills if skill_key(s) not in owned][:max(0, 5-len(custom))]
            lines.append(f"{card['name']} • {focus}" + (" • " + ", ".join(options) if options else ""))
    else:
        lines.append(f"{shape} • {len(lineup)}/11")
        lines.extend(f"{pos} — {card['name']}" for card, pos in lineup)
        if any(word in text for word in ("defend", "counter", "ডিফেন্স")):
            lines.append("DMF দিয়ে পাসের পথ বন্ধ করুন। CB দিয়ে তাড়া করবেন না।" if bn else
                         "Screen the pass with a midfielder and hold the back line until the receiver takes a heavy touch.")
    return "\n".join(lines)
