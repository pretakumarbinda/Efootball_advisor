"""Tests for efootball_store, squad_ai, and FastAPI backend endpoints."""

from __future__ import annotations

import json
import os
import sys
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend import api
from backend.efootball_store import init_db, upsert_manager, upsert_player
from backend.squad_ai import (
    EFootballSquadAI,
    TacticalKnowledgeBase,
    compute_squad_diagnostics,
)


def _seed_test_db(db_path: str) -> None:
    conn = init_db(db_path)
    upsert_manager(
        conn,
        {
            "id": "m1",
            "name": "Mikel Arteta",
            "age": 42,
            "possession_game": 75,
            "quick_counter": 65,
            "long_ball_counter": 90,
            "out_wide": 60,
            "long_ball": 55,
            "overload": 50,
            "has_boost": 1,
            "boosts_json": json.dumps([0, 3]),
            "linkup_json": json.dumps([{"name": "Breakthrough Pass C"}]),
            "image_url": "https://example.com/m1.png",
        },
    )
    upsert_player(
        conn,
        {
            "id": "p1",
            "name": "Lionel Messi",
            "position": "SS",
            "ovr": 90,
            "playing_style": "Deep-Lying Forward",
            "team": "Inter Miami",
            "league": "MLS",
            "height": 170,
            "weight": 72,
            "preferred_foot": "Left",
            "weak_foot_usage": 2,
            "weak_foot_accuracy": 3,
            "form": 2,
            "image_url": "https://example.com/p1.png",
            "stats_json": json.dumps(
                {"offensiveAwareness": 92, "finishing": 91, "lowPass": 88, "dribbling": 95}
            ),
            "skills_json": json.dumps(["doubleTouch", "oneTouchPass"]),
            "additional_positions_json": json.dumps([{"position": "AMF", "familiarity": 2}]),
        },
    )
    upsert_player(
        conn,
        {
            "id": "p2",
            "name": "Paolo Maldini",
            "position": "CB",
            "ovr": 89,
            "playing_style": "Build Up",
            "team": "AC Milan",
            "league": "Serie A",
            "height": 186,
            "weight": 85,
            "preferred_foot": "Right",
            "weak_foot_usage": 3,
            "weak_foot_accuracy": 4,
            "form": 2,
            "image_url": "https://example.com/p2.png",
            "stats_json": json.dumps(
                {"defensiveAwareness": 93, "ballWinning": 91, "speed": 84}
            ),
            "skills_json": json.dumps(["interception", "blocker", "manMarking"]),
            "additional_positions_json": json.dumps([{"position": "LB", "familiarity": 2}]),
        },
    )
    conn.close()


class _FakeModels:
    def __init__(self, reply_text: str):
        self.reply_text = reply_text
        self.last_prompt = ""

    def list(self):
        return [SimpleNamespace(name="models/gemini-2.5-flash", supported_actions=["generateContent"])]

    def generate_content(self, model, contents, config=None):
        self.last_prompt = contents
        return SimpleNamespace(text=self.reply_text)


def test_kb_ignores_unsummarized_youtube_noise(tmp_path):
    kb_md = tmp_path / "tactics_kb.md"
    kb_md.write_text("## 1. Skills\nUse One-touch Pass and Double Touch.", encoding="utf-8")

    yt_json = tmp_path / "youtube_knowledge.json"
    yt_json.write_text(
        json.dumps(
            [
                {
                    "video_id": "v1",
                    "title": "Noisy Song Video",
                    "transcript": "I lost my best friend at 23 lyrics",
                    "summary_notes": "",
                },
                {
                    "video_id": "v2",
                    "title": "Clean Tactical Guide",
                    "transcript": "raw",
                    "summary_notes": "Always put Defensive on Offensive Full-back.",
                },
            ]
        ),
        encoding="utf-8",
    )

    kb = TacticalKnowledgeBase(kb_md_path=str(kb_md), youtube_json_path=str(yt_json))
    out = kb.retrieve("Defensive full-back tactics", n_results=5)
    assert "Always put Defensive on Offensive Full-back" in out
    assert "I lost my best friend" not in out


def test_compute_squad_diagnostics(tmp_path):
    db_path = str(tmp_path / "test.db")
    _seed_test_db(db_path)
    from backend.efootball_store import get_or_fetch_manager, get_players_by_ids

    mgr = get_or_fetch_manager("m1", db_path=db_path)
    players = get_players_by_ids(["p1", "p2"], db_path=db_path)
    diag = compute_squad_diagnostics(mgr, players)
    assert diag["recommended_manager_playstyle"] == "Long Ball Counter"
    assert diag["avg_ovr"] == 89.5
    assert any("Goalkeeper" in w for w in diag["warnings"])


def test_squad_ai_structured_and_chat_dedup(tmp_path, monkeypatch):
    db_path = str(tmp_path / "test.db")
    _seed_test_db(db_path)

    fake_json = json.dumps(
        {
            "best_formation": "4-2-1-3",
            "alternative_formation": "4-1-2-3",
            "recommended_playstyle": "Long Ball Counter",
            "playstyle_reasoning": "Matches Arteta 90 LBC.",
            "starting_xi": [
                {
                    "player_id": "p1",
                    "player_name": "Lionel Messi",
                    "assigned_position": "SS",
                    "slot_index": 7,
                    "y": 20,
                    "role_note": "Links midfield and runners.",
                },
                {"player_id": "p2", "slot_index": 2, "role_note": "Cover."}
            ],
            "bench": [],
            "individual_instructions": {
                "defensive": [{"instruction": "Counter Target", "player_name": "Lionel Messi", "reason": "Save stamina"}],
                "attacking": [],
            },
            "player_skill_advice": [
                {
                    "player_id": "p1",
                    "player_name": "Lionel Messi",
                    "assigned_position": "SS",
                    "existing_skills": ["doubleTouch", "oneTouchPass"],
                    "recommended_add_skills": ["First-time Shot", "Through Passing"],
                    "progression_focus": "Dexterity + Shooting",
                    "why": "Boosts finishing and playmaking.",
                },
                {"player_id": "p2", "recommended_add_skills": ["Man Marking", "Heading"],
                 "progression_focus": "Aerial strength", "why": "Crosses"}
            ],
            "ingame_techniques": {
                "how_to_play": "Stay compact and launch vertical counters.",
                "build_up_and_attack": ["Play CB to DMF then vertical."],
                "when_to_pass": ["Trigger L1+Pass only when space is open."],
                "defending_and_pressing": ["Hold Match-up centrally."],
                "opponent_plans": ["Press", "Low block", "Wide"],
                "second_half_plan": "Bring on Super-sub at 60'.",
            },
            "suggested_signings": [],
            "captain_plan": "Maldini, then Messi",
            "summary_markdown": "Ready.",
        }
    )

    fake_models = _FakeModels(fake_json)
    monkeypatch.setattr(
        "backend.squad_ai.genai.Client",
        lambda api_key: SimpleNamespace(models=fake_models),
    )

    engine = EFootballSquadAI(api_key="dummy-key", db_path=db_path)
    res = engine.analyze_squad_structured(
        manager_id="m1",
        player_ids=["p1", "p2"],
        language="en",
        squad_slots=[{"player_id": "p1", "role_group": "XI", "assigned_position": "AMF", "custom_skills": ["First-time Shot"]}],
    )
    assert res["best_formation"] == "4-2-1-3"
    assert res["starting_xi"][1]["assigned_position"] == "AMF"
    assert res["starting_xi"][1]["x"] == 50
    assert res["player_skill_advice"][0]["recommended_add_skills"] == ["Through Passing"]
    assert res["player_skill_advice"][1]["recommended_add_skills"] == ["Heading"]
    assert "Training workflow" in fake_models.last_prompt
    assert "User Added Skills: ['First-time Shot']" in fake_models.last_prompt
    assert "Breakthrough Pass C" in fake_models.last_prompt
    assert "official English" in fake_models.last_prompt or "crisp, practical English" in fake_models.last_prompt

    # Verify duplicate trailing user message in chat_history is stripped
    fake_models.reply_text = "Use Counter Target on Messi."
    reply = engine.analyze_squad_and_chat(
        manager_id="m1",
        player_ids=["p1"],
        user_query="Should I use Counter Target?",
        chat_history=[
            {"role": "assistant", "content": "Hello coach."},
            {"role": "user", "content": "Should I use Counter Target?"},
        ],
        language="bn_en",
    )
    assert "Captain and substitutions" in fake_models.last_prompt
    assert reply == "Use Counter Target on Messi."
    assert fake_models.last_prompt.count("Should I use Counter Target?") == 1


def test_fastapi_endpoints(tmp_path, monkeypatch):
    db_path = str(tmp_path / "api_test.db")
    _seed_test_db(db_path)
    monkeypatch.setattr(api, "DB_PATH", db_path)

    client = TestClient(api.app)

    h = client.get("/api/health")
    assert h.status_code == 200
    assert h.json()["db_players"] == 2
    assert h.json()["db_managers"] == 1

    players = client.get("/api/players?q=Messi&include_index=false")
    assert players.status_code == 200
    assert players.json()["items"][0]["name"] == "Lionel Messi"

    # Save -> List -> Load -> Delete squad
    save_res = client.post(
        "/api/squads",
        json={
            "name": "Weekend League XI",
            "manager_id": "m1",
            "formation": "4-2-1-3",
            "playstyle": "Long Ball Counter",
            "slots": [
                {
                    "slot_index": 7,
                    "role_group": "XI",
                    "assigned_position": "AMF",
                    "player_id": "p1",
                    "custom_skills": ["Through Passing"],
                }
            ],
        },
    )
    assert save_res.status_code == 200
    squad_id = save_res.json()["id"]

    loaded = client.get(f"/api/squads/{squad_id}")
    assert loaded.status_code == 200
    assert loaded.json()["name"] == "Weekend League XI"
    assert loaded.json()["players"][0]["id"] == "p1"

    diag = client.post(
        "/api/analyze/diagnostics",
        json={"manager_id": "m1", "player_ids": ["p1", "p2"]},
    )
    assert diag.status_code == 200
    assert diag.json()["recommended_manager_playstyle"] == "Long Ball Counter"

    deleted = client.delete(f"/api/squads/{squad_id}")
    assert deleted.status_code == 200
    assert deleted.json()["deleted"] is True


def test_index_pages_and_cold_start(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "cold.db"))
    monkeypatch.setattr(api, "load_players_index", lambda: [
        {"i": pid, "e": "Lionel Messi"} for pid in ("p1", "a", "b", "c")
    ])
    client = TestClient(api.app)
    assert client.get("/api/managers").json()["items"]
    assert client.get("/api/players").json()["index_extra"] == 4
    _seed_test_db(api.DB_PATH)
    pages = [client.get(f"/api/players?q=messi&limit=2&offset={i}").json() for i in [0, 2]]
    assert [row["id"] for page in pages for row in page["items"]] == ["p1", "a", "b", "c"]
    assert pages[0]["index_extra"] == 3


def test_coach_errors_and_chat(tmp_path, monkeypatch):
    monkeypatch.delenv("GEMINI_API_KEY", raising=False)
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "coach.db"))
    _seed_test_db(api.DB_PATH)
    models = _FakeModels("not json")
    monkeypatch.setattr("backend.squad_ai.genai.Client", lambda api_key: SimpleNamespace(models=models))
    client = TestClient(api.app)
    body = {"player_ids": ["p1"], "user_focus": "Wide attacks"}
    assert client.post("/api/analyze", json=body).status_code == 400
    body["api_key"] = "dummy-secret"
    recovered = client.post("/api/analyze", json=body)
    assert recovered.status_code == 200
    assert "Local plan only" in recovered.json()["notice"]
    assert recovered.json()["starting_xi"][0]["player_id"] == "p1"
    assert "Wide attacks" in models.last_prompt
    assert "dummy-secret" not in models.last_prompt
    body["user_query"] = "How to train?"
    models.reply_text = "Try tight possession."
    assert client.post("/api/chat", json=body).json()["reply"] == models.reply_text
    assert "Wide attacks" in models.last_prompt
    body["player_ids"] *= 2
    assert client.post("/api/analyze", json=body).status_code == 400


def test_overload_is_ranked():
    result = compute_squad_diagnostics({"overload": 88, "quick_counter": 85}, [])
    assert result["recommended_manager_playstyle"] == "Overload"


def test_full_plan_uses_every_card_once_and_rejects_bad_lineups():
    from backend.report import PRESETS, Report, materialize

    shape = "4-3-3"
    cards = [
        {"id": str(i), "name": f"Card {i}", "position": slot["pos"]}
        for i, slot in enumerate(PRESETS[shape] + [{"pos": "CF"}])
    ]
    report = Report.model_validate({
        "best_formation": shape, "alternative_formation": "4-2-1-3",
        "recommended_playstyle": "Quick Counter", "playstyle_reasoning": "High press",
        "starting_xi": [
            {"slot_index": i, "player_id": str(i), "role_note": "Cover"}
            for i in reversed(range(11))
        ],
        "bench": [{"player_id": "11", "recommended_sub_for": "Card 9",
                   "sub_minute": "65", "reason": "Stamina"}],
        "player_skill_advice": [
            {"player_id": card["id"], "progression_focus": "Stamina",
             "recommended_add_skills": ["Heading", "Super-sub"], "why": "Press"}
            for card in cards
        ],
        "individual_instructions": {"attacking": [], "defensive": []},
        "ingame_techniques": {
            "how_to_play": "Press", "build_up_and_attack": ["Play wide"],
            "when_to_pass": ["On the run"], "defending_and_pressing": ["Screen"],
            "second_half_plan": "Check stamina", "opponent_plans": ["A", "B", "C"],
        },
        "captain_plan": "Card 0", "suggested_signings": [], "summary_markdown": "Ok",
    })
    slots = [{"player_id": "11", "custom_skills": ["A", "B", "C", "D", "E"]}]
    result = materialize(report, cards, slots)
    assert result["starting_xi"][0]["assigned_position"] == "GK"
    assert result["bench"][0]["player_name"] == "Card 11"
    assert result["player_skill_advice"][-1]["recommended_add_skills"] == []
    for bad_id in ("unknown", "0"):
        report.bench[0].player_id = bad_id
        with pytest.raises(ValueError):
            materialize(report, cards, slots)


def test_reviewed_notes_are_searchable():
    context = TacticalKnowledgeBase().retrieve("cursor switching Quick Counter pressure", 3)
    assert "newly selected CB" in context


def test_manager_lookup(tmp_path, monkeypatch):
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "managers.db"))
    _seed_test_db(api.DB_PATH)
    client = TestClient(api.app)

    def search(q):
        return client.get("/api/managers", params={"q": q}).json()

    assert search("Mikel Arteta")["items"][0]["in_db"]
    assert search("jose mourinho")["total"] >= 2
    assert search("Fabio Capelo")["suggested"]
    assert search("Fabio Capelo")["items"][0]["name"] == "Fabio Capello"
    assert search("17601312850052")["total"] == 1
    assert not search("no such manager ever")["items"]


def test_gemini_rejected_schema_then_validated_fallback(monkeypatch):
    from unittest.mock import Mock
    from google.genai.errors import ClientError
    from backend.gemini import generate
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    client = Mock()
    call = client.models.generate_content
    call.side_effect = [
        ClientError(404, {"error": {"message": "model not found"}}),
        ClientError(400, {"error": {"message": "Invalid response schema"}}),
        SimpleNamespace(text="response"),
    ]
    assert generate(client, "squad", True) == "response"
    first, second, third = [c.kwargs for c in call.call_args_list]
    assert first["model"] != second["model"]
    assert third["config"] is None and "player_skill_advice" in third["contents"]


@pytest.mark.parametrize("code,reason,hint", [
    (403, "Permission denied", "permissions"),
    (429, "Quota", "quota"),
    (400, "API_KEY_INVALID", "invalid"),
    (400, "User location is not supported", "location"),
    (400, "Free tier unavailable", "billing"),
])
def test_gemini_failure_is_safe_and_not_retried(tmp_path, monkeypatch, code, reason, hint):
    from unittest.mock import Mock
    from google.genai.errors import ClientError
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "errors.db"))
    _seed_test_db(api.DB_PATH)
    client = Mock()
    call = client.models.generate_content
    call.side_effect = ClientError(code, {"error": {"message": reason + " dummy-secret"}})
    monkeypatch.setattr("backend.squad_ai.genai.Client", lambda api_key: client)
    response = TestClient(api.app).post("/api/analyze", json={"api_key": "dummy-secret", "player_ids": ["p1"]})
    assert response.status_code == code and hint in response.text
    assert "dummy-secret" not in response.text
    call.assert_called_once()


def test_short_ids_and_missing_training_keep_gemini_advice(tmp_path, monkeypatch):
    db_path = str(tmp_path / "short.db")
    _seed_test_db(db_path)
    models = _FakeModels(json.dumps({
        "best_formation": "4213", "recommended_playstyle": "Long Ball Counter",
        "playstyle_reasoning": "Manager rating", "captain_plan": "Maldini",
        "starting_xi": [
            {"slot_index": 7, "player_id": "C1", "role_note": "Play between lines"},
            {"slot_index": 2, "player_id": "C2", "role_note": "Track runs"}],
        "player_skill_advice": [
            {"player_id": "C1", "recommended_add_skills": ["Double Touch", "Heading"],
             "progression_focus": "Acceleration", "why": "Break away."},
            {"player_id": "unknown", "recommended_add_skills": [],
             "progression_focus": "Ignore", "why": "Ignore"}],
        "individual_instructions": {"attacking": [], "defensive": []},
        "ingame_techniques": {"how_to_play": "Use the pivot", "build_up_and_attack": [],
            "when_to_pass": [], "defending_and_pressing": [], "second_half_plan": "Hold",
            "opponent_plans": ["A", "B", "C"]},
    }))
    monkeypatch.setattr("backend.squad_ai.genai.Client", lambda api_key: SimpleNamespace(models=models))
    engine = EFootballSquadAI("dummy", db_path)
    result = engine.analyze_squad_structured("m1", ["p1", "p2"])
    assert "(ID: C1)" in models.last_prompt
    assert result["starting_xi"][0]["player_id"] == "p2"
    assert result["ingame_techniques"]["how_to_play"] == "Use the pivot"
    assert "missing training" in result["notice"]
    assert result["player_skill_advice"][0]["recommended_add_skills"] == ["Heading"]
    assert result["player_skill_advice"][1]["player_id"] == "p2"


@pytest.mark.parametrize("raw", ["", "incomplete {", '{"starting_xi": []}', "null"])
def test_fallback_lineup_is_legal_and_labeled(raw):
    from backend.recovery import recover
    from backend.report import PRESETS
    players = [{"id": str(i), "name": f"Player {i}", "position": slot["pos"]}
               for i, slot in enumerate(PRESETS["4-3-3"] + [{"pos": "GK"}, {"pos": "CF"}])]
    result = recover(raw, players, [], "Quick Counter")
    assert "Local plan only" in result["notice"]
    assert len(result["starting_xi"]) == 11
    assert result["starting_xi"][0]["assigned_position"] == "GK"
    assert len(result["bench"]) == 2
    assert len(result["player_skill_advice"]) == len(players)
    assert {p["player_id"] for p in result["starting_xi"] + result["bench"]} == {p["id"] for p in players}


def test_gemini_outage_recovers_without_exposing_details(tmp_path, monkeypatch):
    from google.genai.errors import ServerError
    db_path = str(tmp_path / "outage.db")
    _seed_test_db(db_path)
    engine = EFootballSquadAI("dummy", db_path)

    def unavailable(*args, **kwargs):
        raise ServerError(503, {"error": {"message": "sensitive provider text"}})

    monkeypatch.setattr(engine, "_call_gemini", unavailable)
    result = engine.analyze_squad_structured("m1", ["p1", "p2"])
    assert "Gemini service error 503" in result["notice"]
    assert "sensitive provider text" not in json.dumps(result)
    assert result["recommended_playstyle"] == "Long Ball Counter"


def test_position_rules_and_best_shape(tmp_path, monkeypatch):
    from backend.positions import PRESETS, candidates, full_positions
    from backend.recovery import recover
    cards = {"d": {"id": "d", "position": "CF", "name": "Drogba"},
             "v": {"id": "v", "position": "CB", "name": "Varane"},
             "m": {"id": "m", "position": "CB", "name": "Maldini",
                   "additional_positions": [{"position": "RB", "familiarity": 1},
                                            {"position": "LB", "familiarity": 2}]}}
    assert full_positions(cards["m"]) == {"CB", "LB"}
    for shape, pairs in candidates(cards).items():
        assert len(pairs) == 3
        assert all(PRESETS[shape][i]["pos"] in full_positions(cards[pid]) for pid, i in pairs)
    bad = json.dumps({"best_formation": "4-2-1-3", "starting_xi": [
        {"player_id": pid, "slot_index": i, "role_note": "wrong"}
        for pid, i in [("d", 1), ("v", 4), ("m", 2)]]})
    corrected = recover(bad, list(cards.values()), [], "Quick Counter")
    assert all(s["assigned_position"] in full_positions(cards[s["player_id"]])
               for s in corrected["starting_xi"])
    assert "invalid lineup" in corrected["notice"]

    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "positions.db"))
    _seed_test_db(api.DB_PATH)
    client = TestClient(api.app)
    slots = [{"player_id": "p1", "slot_index": 1, "custom_skills": ["Heading"]},
             {"player_id": "p2", "slot_index": 4}]
    assert client.post("/api/squads", json={"slots": slots, "name": "Wrong"}).status_code == 400
    fixed = client.post("/api/arrange", json={"slots": slots, "formation": "4-2-1-3"}).json()
    assert fixed["slots"][0]["assigned_position"] == "AMF"
    assert fixed["slots"][0]["custom_skills"] == ["Heading"]
    assert fixed["slots"][1]["assigned_position"] == "CB"
    assert client.post("/api/squads", json={**fixed, "name": "Fixed"}).status_code == 200


def test_insufficient_proficiency_leaves_gaps():
    from backend.recovery import recover
    players = [{"id": str(i), "name": f"CF {i}", "position": "CF"} for i in range(4)]
    result = recover("{}", players, [], None)
    assert len(result["starting_xi"]) == 2
    assert len(result["bench"]) == 2
    assert "slots are open" in result["notice"]


def test_chat_503_failover_and_local_advice(tmp_path, monkeypatch):
    from unittest.mock import Mock
    from google.genai.errors import ServerError
    monkeypatch.delenv("GEMINI_MODEL", raising=False)
    monkeypatch.setattr(api, "DB_PATH", str(tmp_path / "chat.db"))
    _seed_test_db(api.DB_PATH)
    google = Mock()
    call = google.models.generate_content
    error = ServerError(503, {"error": {"message": "private"}})
    call.side_effect = [error, SimpleNamespace(text="Use a pivot."), error, error]
    monkeypatch.setattr("backend.squad_ai.genai.Client", lambda api_key: google)
    monkeypatch.setattr("backend.gemini.time.sleep", lambda delay: None)
    client = TestClient(api.app)
    body = {"api_key":"dummy", "player_ids":["p1", "p2"], "user_query":"How to beat a high press?",
            "language":"en", "squad_slots":[{"player_id":"p1", "assigned_position":"LB", "slot_index":1}]}
    live = client.post("/api/chat", json=body)
    assert live.json() == {"reply":"Use a pivot.", "source":"gemini"}
    assert call.call_args_list[0].kwargs["model"] != call.call_args_list[1].kwargs["model"]
    fallback = client.post("/api/chat", json=body)
    assert fallback.json()["source"] == "local"
    assert "press wide" in fallback.json()["reply"] and "Full proficiency" in fallback.text
    assert "private" not in fallback.text and call.call_count == 4


def test_reserve_cannot_replace_unfamiliar_starter():
    from backend.recovery import recover
    cards = [{"id": f"p{i}", "position": "CF", "name": f"Forward {i}"} for i in range(3)]
    cards.append({"id": "p3", "position": "CB", "name": "Defender"})
    report = {
        "best_formation": "4-2-2-2", "recommended_playstyle": "Quick Counter",
        "playstyle_reasoning": "Runs", "captain_plan": "Defender",
        "starting_xi": [{"slot_index": slot, "player_id": pid, "role_note": "Test"}
                        for slot, pid in [(9, "C1"), (10, "C2"), (2, "C4")]],
        "bench": [{"player_id": "C3", "recommended_sub_for": "Defender", "sub_minute": 65, "reason": "Invalid"}],
        "individual_instructions": {"attacking": [], "defensive": []},
        "ingame_techniques": {"how_to_play": "Move", "build_up_and_attack": [],
            "when_to_pass": [], "defending_and_pressing": [], "second_half_plan": "Hold",
            "opponent_plans": ["A", "B", "C"]},
    }
    result = recover(json.dumps(report), cards, [], "Quick Counter")
    assert result["bench"][0]["cover_position"] == "CF"
    assert result["bench"][0]["recommended_sub_for"].startswith("Forward")
    report["bench"][0]["recommended_sub_for"] = "C2"
    result = recover(json.dumps(report), cards, [], "Quick Counter")
    assert result["bench"][0]["recommended_sub_for"] == "Forward 1"
    assert result["bench"][0]["sub_minute"] == "65"
