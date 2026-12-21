"""Shared pitch geometry and Gemini structured output contract."""

import json
import re
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
PRESETS = json.loads((ROOT / "frontend/src/formations.json").read_text())


class Starter(BaseModel):
    player_id: str
    slot_index: int = Field(ge=0, le=10)
    role_note: str


class Reserve(BaseModel):
    player_id: str
    recommended_sub_for: str
    sub_minute: str
    reason: str


class Assignment(BaseModel):
    player_name: str
    reason: str


class Attack(Assignment):
    instruction: Literal["Defensive", "Anchoring"]


class Defense(Assignment):
    instruction: Literal["Counter Target", "Tight Marking", "Man Marking"]


class Instructions(BaseModel):
    attacking: list[Attack] = Field(max_length=2)
    defensive: list[Defense] = Field(max_length=2)


class Training(BaseModel):
    player_id: str
    recommended_add_skills: list[str] = Field(max_length=5)
    progression_focus: str
    why: str


class Playbook(BaseModel):
    how_to_play: str
    build_up_and_attack: list[str]
    when_to_pass: list[str]
    defending_and_pressing: list[str]
    second_half_plan: str
    opponent_plans: list[str] = Field(min_length=3)


class Signing(BaseModel):
    position: str
    playing_style: str
    reason: str


class Report(BaseModel):
    best_formation: str
    alternative_formation: str
    recommended_playstyle: str
    playstyle_reasoning: str
    starting_xi: list[Starter]
    bench: list[Reserve]
    individual_instructions: Instructions
    player_skill_advice: list[Training]
    ingame_techniques: Playbook
    captain_plan: str
    suggested_signings: list[Signing]
    summary_markdown: str


def skill_key(name):
    key = re.sub(r"[^a-z0-9]", "", name.lower())
    return {"longrangedrive": "longrangecurler"}.get(key, key)


def starter_count(players):
    keepers = sum(p.get("position") == "GK" for p in players)
    return min(10, len(players) - keepers) + min(1, keepers)


def materialize(report, players, slots):
    """Validate roster coverage and supply canonical names, coordinates and owned skills."""
    cards = {str(p["id"]): p for p in players}
    added = {s["player_id"]: s.get("custom_skills", []) for s in slots or []}
    data = report.model_dump()
    xi, bench = data["starting_xi"], data["bench"]
    training = data["player_skill_advice"]
    preset = PRESETS.get(report.best_formation)
    if not preset or len(xi) != starter_count(players) or len({s["slot_index"] for s in xi}) != len(xi):
        raise ValueError("Invalid formation")
    for group in (xi + bench, training):
        if len(group) != len(cards) or {s["player_id"] for s in group} != set(cards):
            raise ValueError("Incomplete or duplicate roster")
        for item in group:
            item["player_name"] = cards[item["player_id"]]["name"]

    positions = {pid: p["position"] for pid, p in cards.items()}
    for item in xi:
        slot = preset[item["slot_index"]]
        pid = item["player_id"]
        if (slot["pos"] == "GK") != (cards[pid]["position"] == "GK"):
            raise ValueError("Invalid goalkeeper assignment")
        positions[pid] = slot["pos"]
        item.update(assigned_position=slot["pos"], x=slot["x"], y=slot["y"])
    xi.sort(key=lambda item: item["slot_index"])
    for item in training:
        pid = item["player_id"]
        custom = added.get(pid, [])
        owned = (cards[pid].get("skills") or []) + custom
        seen = {skill_key(s) for s in owned}
        options = []
        for skill in item["recommended_add_skills"]:
            key = skill_key(skill)
            if key and key not in seen:
                seen.add(key)
                options.append(skill)
        item.update(existing_skills=owned, assigned_position=positions[pid],
                    recommended_add_skills=options[:max(0, 5 - len(custom))])
    return data
