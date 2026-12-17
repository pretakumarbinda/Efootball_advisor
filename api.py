"""FastAPI backend for the eFootball AI Squad Builder & Tactical Advisor."""

from __future__ import annotations

import json
import os
import uuid
from typing import Any, Literal

import requests
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from efootball_store import (
    DEFAULT_DB_PATH,
    get_or_fetch_manager,
    get_or_fetch_player,
    get_players_by_ids,
    init_db,
    load_managers_index,
    load_players_index,
    now_iso,
    parse_manager_row,
    parse_player_row,
)
from squad_ai import EFootballSquadAI, compute_squad_diagnostics

DB_PATH = os.getenv("EFOOTBALL_DB_PATH", DEFAULT_DB_PATH)

app = FastAPI(
    title="eFootball AI Squad Advisor API",
    version="2.0.0",
    description="Squad builder, on-demand efhub player/manager cache, and AI tactical coaching.",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs("card_images", exist_ok=True)
app.mount("/card_images", StaticFiles(directory="card_images"), name="card_images")


# --- Pydantic Models ---


class SquadSlotInput(BaseModel):
    slot_index: int
    role_group: Literal["XI", "BENCH"] = "XI"
    assigned_position: str = ""
    player_id: str
    custom_skills: list[str] = Field(default_factory=list)


class SquadSaveRequest(BaseModel):
    id: str | None = None
    name: str = Field(..., min_length=1, max_length=120)
    manager_id: str | None = None
    formation: str = "4-2-1-3"
    playstyle: str = "Long Ball Counter"
    slots: list[SquadSlotInput] = Field(default_factory=list)
    notes: str = ""


class DiagnosticsRequest(BaseModel):
    manager_id: str | None = None
    player_ids: list[str] = Field(default_factory=list)


class AnalyzeRequest(BaseModel):
    api_key: str | None = None
    manager_id: str | None = None
    player_ids: list[str] = Field(default_factory=list)
    squad_slots: list[SquadSlotInput] = Field(default_factory=list)
    language: Literal["en", "bn_en"] = "bn_en"
    user_focus: str = ""


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str


class ChatRequest(BaseModel):
    api_key: str | None = None
    manager_id: str | None = None
    player_ids: list[str] = Field(default_factory=list)
    squad_slots: list[SquadSlotInput] = Field(default_factory=list)
    user_query: str = Field(..., min_length=1)
    chat_history: list[ChatMessage] = Field(default_factory=list)
    language: Literal["en", "bn_en"] = "bn_en"


def _resolve_api_key(provided: str | None) -> str:
    key = (provided or os.getenv("GEMINI_API_KEY") or "").strip()
    if not key:
        raise HTTPException(
            status_code=400,
            detail="Gemini API key is required (enter it in the top bar or set GEMINI_API_KEY).",
        )
    return key


def _player_image_src(player_id: str, fallback_url: str | None) -> str:
    local = f"card_images/players/{player_id}.png"
    if os.path.exists(local):
        return f"/{local}"
    return f"/api/players/{player_id}/image"


def _manager_image_src(manager_id: str, fallback_url: str | None) -> str:
    local = f"card_images/managers/{manager_id}.png"
    if os.path.exists(local):
        return f"/{local}"
    return f"/api/managers/{manager_id}/image"


def _serve_or_cache_card_image(
    local_path: str, candidate_urls: list[str]
) -> Response:
    if os.path.exists(local_path):
        return FileResponse(local_path, media_type="image/png")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    for url in candidate_urls:
        try:
            res = requests.get(url, headers=headers, timeout=10)
            if res.status_code == 200 and res.content:
                os.makedirs(os.path.dirname(local_path), exist_ok=True)
                with open(local_path, "wb") as f:
                    f.write(res.content)
                return Response(content=res.content, media_type="image/png")
        except requests.RequestException:
            continue

    raise HTTPException(status_code=404, detail="Card image not found.")


# --- Endpoints ---


@app.get("/api/health")
def health():
    conn = init_db(DB_PATH)
    try:
        players_count = conn.execute("SELECT COUNT(*) FROM players").fetchone()[0]
        managers_count = conn.execute("SELECT COUNT(*) FROM managers").fetchone()[0]
        squads_count = conn.execute("SELECT COUNT(*) FROM saved_squads").fetchone()[0]
    finally:
        conn.close()

    return {
        "status": "ok",
        "db_players": players_count,
        "db_managers": managers_count,
        "saved_squads": squads_count,
        "index_players": len(load_players_index()),
        "index_managers": len(load_managers_index()),
        "has_env_gemini_key": bool(os.getenv("GEMINI_API_KEY", "").strip()),
    }


@app.get("/api/filters")
def get_filters():
    conn = init_db(DB_PATH)
    try:
        pos_rows = conn.execute(
            "SELECT DISTINCT position FROM players WHERE position IS NOT NULL AND position != '' ORDER BY position"
        ).fetchall()
        style_rows = conn.execute(
            "SELECT DISTINCT playing_style FROM players WHERE playing_style IS NOT NULL AND playing_style != '' ORDER BY playing_style"
        ).fetchall()
    finally:
        conn.close()

    default_positions = ["CF", "SS", "LWF", "RWF", "AMF", "CMF", "DMF", "LMF", "RMF", "CB", "LB", "RB", "GK"]
    db_positions = {r[0] for r in pos_rows}
    positions = [p for p in default_positions if p in db_positions] + sorted(db_positions - set(default_positions))
    return {
        "positions": positions or default_positions,
        "playing_styles": [r[0] for r in style_rows],
    }


@app.get("/api/managers")
def list_managers(
    q: str = Query(default=""),
    limit: int = Query(default=40, ge=1, le=200),
    include_index: bool = Query(default=True),
):
    query_clean = q.strip()
    conn = init_db(DB_PATH)
    try:
        if query_clean:
            like = f"%{query_clean}%"
            rows = conn.execute(
                "SELECT * FROM managers WHERE name LIKE ? OR id LIKE ? ORDER BY GREATEST(long_ball_counter, quick_counter, possession_game) DESC, name ASC LIMIT ?",
                (like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM managers ORDER BY name ASC LIMIT ?", (limit,)
            ).fetchall()
    except Exception:
        # SQLite <3.44 fallback without GREATEST
        if query_clean:
            like = f"%{query_clean}%"
            rows = conn.execute(
                "SELECT * FROM managers WHERE name LIKE ? OR id LIKE ? ORDER BY MAX(long_ball_counter, quick_counter, possession_game) DESC, name ASC LIMIT ?",
                (like, like, limit),
            ).fetchall()
        else:
            rows = conn.execute(
                "SELECT * FROM managers ORDER BY name ASC LIMIT ?", (limit,)
            ).fetchall()
    finally:
        conn.close()

    results = []
    seen_ids = set()
    for r in rows:
        item = parse_manager_row(dict(r))
        item["in_db"] = True
        item["image_src"] = _manager_image_src(str(item["id"]), item.get("image_url"))
        results.append(item)
        seen_ids.add(str(item["id"]))

    if include_index and query_clean and len(results) < limit:
        ql = query_clean.lower()
        for idx_item in load_managers_index():
            mid = str(idx_item["i"])
            if mid in seen_ids:
                continue
            name = idx_item.get("e") or ""
            if ql in name.lower() or ql in mid:
                results.append(
                    {
                        "id": mid,
                        "name": name,
                        "in_db": False,
                        "possession_game": None,
                        "quick_counter": None,
                        "long_ball_counter": None,
                        "out_wide": None,
                        "long_ball": None,
                        "boosts": [],
                        "linkups": [],
                        "image_src": _manager_image_src(mid, None),
                    }
                )
                seen_ids.add(mid)
                if len(results) >= limit:
                    break

    return {"items": results, "total": len(results)}


@app.get("/api/managers/{manager_id}/image")
def get_manager_image(manager_id: str):
    return _serve_or_cache_card_image(
        f"card_images/managers/{manager_id}.png",
        [f"https://efimg.com/efootballhub22/images/coach_cards/{manager_id}.png"],
    )


@app.get("/api/managers/{manager_id}")
def get_manager(manager_id: str):
    mgr = get_or_fetch_manager(manager_id, db_path=DB_PATH)
    if not mgr:
        raise HTTPException(status_code=404, detail=f"Manager {manager_id} not found.")
    mgr["in_db"] = True
    mgr["image_src"] = _manager_image_src(str(mgr["id"]), mgr.get("image_url"))
    return mgr


@app.get("/api/players")
def list_players(
    q: str = Query(default=""),
    position: str = Query(default="ALL"),
    style: str = Query(default="ALL"),
    limit: int = Query(default=24, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    include_index: bool = Query(default=True),
):
    query_clean = q.strip()
    pos_clean = position.strip().upper()
    style_clean = style.strip()

    where_clauses = []
    params: list[Any] = []
    if pos_clean and pos_clean != "ALL":
        where_clauses.append("position = ?")
        params.append(pos_clean)
    if style_clean and style_clean != "ALL":
        where_clauses.append("playing_style = ?")
        params.append(style_clean)
    if query_clean:
        like = f"%{query_clean}%"
        where_clauses.append("(name LIKE ? OR team LIKE ? OR playing_style LIKE ? OR id LIKE ?)")
        params.extend([like, like, like, like])

    where_sql = f"WHERE {' AND '.join(where_clauses)}" if where_clauses else ""

    conn = init_db(DB_PATH)
    try:
        db_total = conn.execute(
            f"SELECT COUNT(*) FROM players {where_sql}", params
        ).fetchone()[0]
        rows = conn.execute(
            f"SELECT * FROM players {where_sql} ORDER BY ovr DESC, name ASC LIMIT ? OFFSET ?",
            [*params, limit, offset],
        ).fetchall()
    finally:
        conn.close()

    items = []
    seen_ids = set()
    for r in rows:
        item = parse_player_row(dict(r))
        item["in_db"] = True
        item["image_src"] = _player_image_src(str(item["id"]), item.get("image_url"))
        items.append(item)
        seen_ids.add(str(item["id"]))

    # Surface uncached matches from the 51k players_index.json when searching by name/ID
    index_matches_count = 0
    if include_index and query_clean and pos_clean == "ALL" and style_clean == "ALL":
        ql = query_clean.lower()
        for idx_item in load_players_index():
            pid = str(idx_item["i"])
            name = idx_item.get("e") or ""
            if ql in name.lower() or ql in pid:
                if pid not in seen_ids:
                    index_matches_count += 1
                    if len(items) < limit:
                        items.append(
                            {
                                "id": pid,
                                "name": name,
                                "position": "INDEX",
                                "ovr": idx_item.get("o", 0),
                                "playing_style": "Click Add to fetch full profile",
                                "team": "",
                                "skills": [],
                                "additional_positions": [],
                                "stats": {},
                                "in_db": False,
                                "image_src": _player_image_src(pid, None),
                            }
                        )
                        seen_ids.add(pid)

    return {
        "items": items,
        "db_total": db_total,
        "index_extra": index_matches_count,
    }


@app.get("/api/players/{player_id}/image")
def get_player_image(player_id: str):
    return _serve_or_cache_card_image(
        f"card_images/players/{player_id}.png",
        [
            f"https://efimg.com/efootballhub22/images/player_cards/{player_id}_l.png",
            f"https://efimg.com/efootballhub22/images/player_cards/{player_id}.png",
        ],
    )


@app.get("/api/players/{player_id}")
def get_player(player_id: str):
    player = get_or_fetch_player(player_id, db_path=DB_PATH)
    if not player:
        raise HTTPException(status_code=404, detail=f"Player {player_id} not found.")
    player["in_db"] = True
    player["image_src"] = _player_image_src(str(player["id"]), player.get("image_url"))
    return player


# --- Saved Squads CRUD ---


@app.get("/api/squads")
def list_saved_squads():
    conn = init_db(DB_PATH)
    try:
        rows = conn.execute(
            "SELECT * FROM saved_squads ORDER BY updated_at DESC"
        ).fetchall()
    finally:
        conn.close()

    squads = []
    for r in rows:
        item = dict(r)
        try:
            item["slots"] = json.loads(item.pop("slots_json") or "[]")
        except json.JSONDecodeError:
            item["slots"] = []
        squads.append(item)
    return {"items": squads}


@app.post("/api/squads")
def save_squad(payload: SquadSaveRequest):
    squad_id = payload.id or str(uuid.uuid4())[:8]
    timestamp = now_iso()
    slots_serialized = json.dumps([s.model_dump() for s in payload.slots])

    conn = init_db(DB_PATH)
    try:
        existing = conn.execute(
            "SELECT created_at FROM saved_squads WHERE id = ?", (squad_id,)
        ).fetchone()
        created_at = existing[0] if existing else timestamp
        conn.execute(
            """
            INSERT OR REPLACE INTO saved_squads
            (id, name, manager_id, formation, playstyle, slots_json, notes, created_at, updated_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                squad_id,
                payload.name.strip(),
                payload.manager_id,
                payload.formation,
                payload.playstyle,
                slots_serialized,
                payload.notes,
                created_at,
                timestamp,
            ),
        )
        conn.commit()
    finally:
        conn.close()

    return {
        "id": squad_id,
        "name": payload.name.strip(),
        "manager_id": payload.manager_id,
        "formation": payload.formation,
        "playstyle": payload.playstyle,
        "slots": [s.model_dump() for s in payload.slots],
        "notes": payload.notes,
        "created_at": created_at,
        "updated_at": timestamp,
    }


@app.get("/api/squads/{squad_id}")
def get_saved_squad(squad_id: str):
    conn = init_db(DB_PATH)
    try:
        row = conn.execute(
            "SELECT * FROM saved_squads WHERE id = ?", (squad_id,)
        ).fetchone()
    finally:
        conn.close()

    if not row:
        raise HTTPException(status_code=404, detail="Saved squad not found.")

    item = dict(row)
    slots = json.loads(item.pop("slots_json") or "[]")
    pids = [str(s["player_id"]) for s in slots if s.get("player_id")]
    players = get_players_by_ids(pids, db_path=DB_PATH)
    for p in players:
        p["in_db"] = True
        p["image_src"] = _player_image_src(str(p["id"]), p.get("image_url"))
    manager = (
        get_or_fetch_manager(item["manager_id"], db_path=DB_PATH)
        if item.get("manager_id")
        else None
    )
    if manager:
        manager["in_db"] = True
        manager["image_src"] = _manager_image_src(
            str(manager["id"]), manager.get("image_url")
        )

    item["slots"] = slots
    item["players"] = players
    item["manager"] = manager
    return item


@app.delete("/api/squads/{squad_id}")
def delete_saved_squad(squad_id: str):
    conn = init_db(DB_PATH)
    try:
        cur = conn.execute("DELETE FROM saved_squads WHERE id = ?", (squad_id,))
        conn.commit()
        if cur.rowcount == 0:
            raise HTTPException(status_code=404, detail="Saved squad not found.")
    finally:
        conn.close()
    return {"deleted": True, "id": squad_id}


# --- AI Tactical Analysis & Diagnostics ---


@app.post("/api/analyze/diagnostics")
def analyze_diagnostics(payload: DiagnosticsRequest):
    manager = (
        get_or_fetch_manager(payload.manager_id, db_path=DB_PATH)
        if payload.manager_id
        else None
    )
    players = get_players_by_ids(payload.player_ids, db_path=DB_PATH)
    return compute_squad_diagnostics(manager, players)


@app.post("/api/analyze")
def analyze_squad(payload: AnalyzeRequest):
    if not payload.player_ids:
        raise HTTPException(status_code=400, detail="Select at least 1 player first.")
    key = _resolve_api_key(payload.api_key)
    try:
        engine = EFootballSquadAI(api_key=key, db_path=DB_PATH)
        return engine.analyze_squad_structured(
            manager_id=payload.manager_id,
            player_ids=payload.player_ids,
            language=payload.language,
            squad_slots=[s.model_dump() for s in payload.squad_slots],
            user_focus=payload.user_focus,
        )
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/chat")
def chat_with_coach(payload: ChatRequest):
    if not payload.player_ids:
        raise HTTPException(status_code=400, detail="Select at least 1 player first.")
    key = _resolve_api_key(payload.api_key)
    try:
        engine = EFootballSquadAI(api_key=key, db_path=DB_PATH)
        reply = engine.analyze_squad_and_chat(
            manager_id=payload.manager_id,
            player_ids=payload.player_ids,
            user_query=payload.user_query,
            chat_history=[m.model_dump() for m in payload.chat_history],
            language=payload.language,
            squad_slots=[s.model_dump() for s in payload.squad_slots],
        )
        return {"reply": reply}
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# Serve production React bundle if built into frontend/dist
if os.path.isdir("frontend/dist"):
    app.mount("/", StaticFiles(directory="frontend/dist", html=True), name="frontend")
