"""Shared SQLite persistence, index search, and efhub.com on-demand fetcher."""

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timezone
from threading import Lock
from typing import Any

import requests

DEFAULT_DB_PATH = "efootball.db"
PLAYERS_INDEX_PATH = "data/players_index.json"
MANAGERS_INDEX_PATH = "data/managers_index.json"
MANAGER_IMG_DIR = "card_images/managers"
PLAYER_IMG_DIR = "card_images/players"

EFHUB_HEADERS = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

_index_lock = Lock()
_players_index_cache: list[dict[str, Any]] | None = None
_managers_index_cache: list[dict[str, Any]] | None = None


def get_connection(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def init_db(db_path: str = DEFAULT_DB_PATH) -> sqlite3.Connection:
    """Initialize all SQLite tables for players, managers, and saved squads."""
    conn = get_connection(db_path)
    cur = conn.cursor()
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS players (
            id TEXT PRIMARY KEY,
            name TEXT,
            position TEXT,
            ovr INTEGER,
            playing_style TEXT,
            team TEXT,
            league TEXT,
            height INTEGER,
            weight INTEGER,
            preferred_foot TEXT,
            weak_foot_usage INTEGER,
            weak_foot_accuracy INTEGER,
            form INTEGER,
            image_url TEXT,
            stats_json TEXT,
            skills_json TEXT,
            additional_positions_json TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS managers (
            id TEXT PRIMARY KEY,
            name TEXT,
            age INTEGER,
            possession_game INTEGER,
            quick_counter INTEGER,
            long_ball_counter INTEGER,
            out_wide INTEGER,
            long_ball INTEGER,
            overload INTEGER,
            has_boost INTEGER,
            boosts_json TEXT,
            linkup_json TEXT,
            image_url TEXT
        )
        """
    )
    cur.execute(
        """
        CREATE TABLE IF NOT EXISTS saved_squads (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            manager_id TEXT,
            formation TEXT,
            playstyle TEXT,
            slots_json TEXT NOT NULL,
            notes TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            updated_at TEXT NOT NULL
        )
        """
    )
    conn.commit()
    return conn


def extract_json_object(text: str, marker: str) -> Any:
    """Safely decode the first JSON object or array after `marker`."""
    idx = text.find(marker)
    if idx == -1:
        return None

    brace_idx = text.find("{", idx)
    bracket_idx = text.find("[", idx)

    if brace_idx != -1 and (bracket_idx == -1 or brace_idx < bracket_idx):
        start = brace_idx
    elif bracket_idx != -1:
        start = bracket_idx
    else:
        return None

    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(text, start)
        return obj
    except json.JSONDecodeError:
        return None


def fetch_player_from_efhub(player_id: str, timeout: int = 15) -> dict[str, Any] | None:
    """Scrape one player profile from efhub.com."""
    url = f"https://efhub.com/players/{player_id}"
    try:
        res = requests.get(url, headers=EFHUB_HEADERS, timeout=timeout)
    except requests.RequestException:
        return None
    if res.status_code != 200:
        return None

    clean_html = res.text.replace('\\"', '"')
    base_stats = extract_json_object(clean_html, '"baseStats":{')
    skills = extract_json_object(clean_html, '"playerSkills":[')
    add_pos = extract_json_object(clean_html, '"additionalPositions":[')
    player_info = extract_json_object(clean_html, '"player":{"id":')

    if not player_info or not base_stats:
        return None

    return {
        "id": str(player_id),
        "name": player_info.get("name", ""),
        "position": player_info.get("position", ""),
        "ovr": player_info.get("overallRating", 0),
        "playing_style": player_info.get("playingStyle", ""),
        "team": player_info.get("team", ""),
        "league": player_info.get("league", ""),
        "height": player_info.get("height", 0),
        "weight": player_info.get("weight", 0),
        "preferred_foot": player_info.get("preferredFoot", ""),
        "weak_foot_usage": player_info.get("weakFootUsage", 0),
        "weak_foot_accuracy": player_info.get("weakFootAccuracy", 0),
        "form": player_info.get("form", 0),
        "image_url": player_info.get("imageUrl", ""),
        "stats_json": json.dumps(base_stats),
        "skills_json": json.dumps(skills or []),
        "additional_positions_json": json.dumps(add_pos or []),
    }


def fetch_manager_from_efhub(
    manager_id: str, download_image: bool = True, timeout: int = 15
) -> dict[str, Any] | None:
    """Scrape one manager profile from efhub.com and optionally cache card image."""
    url = f"https://efhub.com/managers/{manager_id}"
    try:
        res = requests.get(url, headers=EFHUB_HEADERS, timeout=timeout)
    except requests.RequestException:
        return None
    if res.status_code != 200:
        return None

    clean_html = res.text.replace('\\"', '"')
    coach = extract_json_object(clean_html, '"coach":{"id":')
    if not coach:
        return None

    skills = coach.get("skills", {})
    img_url = f"https://efimg.com/efootballhub22/images/coach_cards/{manager_id}.png"

    if download_image:
        os.makedirs(MANAGER_IMG_DIR, exist_ok=True)
        img_path = os.path.join(MANAGER_IMG_DIR, f"{manager_id}.png")
        if not os.path.exists(img_path):
            try:
                img_res = requests.get(img_url, headers=EFHUB_HEADERS, timeout=timeout)
                if img_res.status_code == 200:
                    with open(img_path, "wb") as f:
                        f.write(img_res.content)
            except requests.RequestException:
                pass

    linkups = [l for l in (coach.get("linkup"), coach.get("linkup2")) if l is not None]
    return {
        "id": str(manager_id),
        "name": coach.get("name", ""),
        "age": coach.get("age", 0),
        "possession_game": skills.get("possessionGame", 0),
        "quick_counter": skills.get("quickCounter", 0),
        "long_ball_counter": skills.get("longBallCounter", 0),
        "out_wide": skills.get("outWide", 0),
        "long_ball": skills.get("longBall", 0),
        "overload": skills.get("overload", 0),
        "has_boost": 1 if coach.get("hasBoost") else 0,
        "boosts_json": json.dumps(coach.get("boosts", [])),
        "linkup_json": json.dumps(linkups),
        "image_url": img_url,
    }


def upsert_player(conn: sqlite3.Connection, data: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO players VALUES (
            :id, :name, :position, :ovr, :playing_style, :team, :league,
            :height, :weight, :preferred_foot, :weak_foot_usage,
            :weak_foot_accuracy, :form, :image_url, :stats_json,
            :skills_json, :additional_positions_json
        )
        """,
        data,
    )
    conn.commit()


def upsert_manager(conn: sqlite3.Connection, data: dict[str, Any]) -> None:
    conn.execute(
        """
        INSERT OR REPLACE INTO managers VALUES (
            :id, :name, :age, :possession_game, :quick_counter,
            :long_ball_counter, :out_wide, :long_ball, :overload,
            :has_boost, :boosts_json, :linkup_json, :image_url
        )
        """,
        data,
    )
    conn.commit()


def load_players_index(path: str = PLAYERS_INDEX_PATH) -> list[dict[str, Any]]:
    global _players_index_cache
    with _index_lock:
        if _players_index_cache is None:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    _players_index_cache = json.load(f)
            else:
                _players_index_cache = []
        return _players_index_cache


def load_managers_index(path: str = MANAGERS_INDEX_PATH) -> list[dict[str, Any]]:
    global _managers_index_cache
    with _index_lock:
        if _managers_index_cache is None:
            if os.path.exists(path):
                with open(path, "r", encoding="utf-8") as f:
                    _managers_index_cache = json.load(f)
            else:
                _managers_index_cache = []
        return _managers_index_cache


def parse_player_row(row: dict[str, Any]) -> dict[str, Any]:
    """Expand JSON columns of a player row into structured Python fields."""
    parsed = dict(row)
    for src_key, dest_key, default in (
        ("stats_json", "stats", {}),
        ("skills_json", "skills", []),
        ("additional_positions_json", "additional_positions", []),
    ):
        try:
            parsed[dest_key] = json.loads(parsed.get(src_key) or json.dumps(default))
        except (TypeError, json.JSONDecodeError):
            parsed[dest_key] = default
    return parsed


def parse_manager_row(row: dict[str, Any]) -> dict[str, Any]:
    """Expand JSON columns of a manager row into structured Python fields."""
    parsed = dict(row)
    for src_key, dest_key, default in (
        ("boosts_json", "boosts", []),
        ("linkup_json", "linkups", []),
    ):
        try:
            parsed[dest_key] = json.loads(parsed.get(src_key) or json.dumps(default))
        except (TypeError, json.JSONDecodeError):
            parsed[dest_key] = default
    return parsed


def get_or_fetch_player(
    player_id: str, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Return a player from SQLite, fetching from efhub on demand if missing."""
    conn = init_db(db_path)
    try:
        cur = conn.execute("SELECT * FROM players WHERE id = ?", (str(player_id),))
        row = cur.fetchone()
        if row:
            return parse_player_row(dict(row))

        data = fetch_player_from_efhub(str(player_id))
        if not data:
            return None
        upsert_player(conn, data)
        return parse_player_row(data)
    finally:
        conn.close()


def get_or_fetch_manager(
    manager_id: str, db_path: str = DEFAULT_DB_PATH
) -> dict[str, Any] | None:
    """Return a manager from SQLite, fetching from efhub on demand if missing."""
    conn = init_db(db_path)
    try:
        cur = conn.execute("SELECT * FROM managers WHERE id = ?", (str(manager_id),))
        row = cur.fetchone()
        if row:
            return parse_manager_row(dict(row))

        data = fetch_manager_from_efhub(str(manager_id))
        if not data:
            return None
        upsert_manager(conn, data)
        return parse_manager_row(data)
    finally:
        conn.close()


def get_players_by_ids(
    player_ids: list[str], db_path: str = DEFAULT_DB_PATH
) -> list[dict[str, Any]]:
    """Fetch requested players in order, auto-fetching any missing IDs from efhub."""
    if not player_ids:
        return []
    conn = init_db(db_path)
    try:
        placeholders = ",".join("?" for _ in player_ids)
        rows = conn.execute(
            f"SELECT * FROM players WHERE id IN ({placeholders})",
            [str(pid) for pid in player_ids],
        ).fetchall()
        by_id = {str(r["id"]): parse_player_row(dict(r)) for r in rows}

        missing = [str(pid) for pid in player_ids if str(pid) not in by_id]
        for pid in missing:
            fetched = fetch_player_from_efhub(pid)
            if fetched:
                upsert_player(conn, fetched)
                by_id[pid] = parse_player_row(fetched)

        return [by_id[str(pid)] for pid in player_ids if str(pid) in by_id]
    finally:
        conn.close()


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()
