import json
import os
import sqlite3
import time
import chromadb
from chromadb.utils import embedding_functions
from google import genai
from google.genai.errors import ClientError, ServerError

DB_PATH = "efootball.db"
KB_MD_PATH = "tactics_kb.md"
CHROMA_PATH = "chroma_efootball_kb"


class EFootballSquadAI:
    def __init__(self, api_key: str | None = None):
        key = api_key or os.getenv("GEMINI_API_KEY")
        if not key:
            raise ValueError("GEMINI_API_KEY পাওয়া যায়নি! Environment variable বা UI-তে API Key দাও।")

        self.client = genai.Client(api_key=key)
        self.models = self._get_available_models()

        # ChromaDB (Local Vector Store) সেটআপ
        self.chroma_client = chromadb.PersistentClient(path=CHROMA_PATH)
        self.embed_fn = embedding_functions.DefaultEmbeddingFunction()
        self.collection = self.chroma_client.get_or_create_collection(
            name="efootball_tactics",
            embedding_function=self.embed_fn
        )

        # tactics_kb.md থেকে ক্লিন নলেজ ইনডেক্স করা
        self._sync_tactics_kb()

    def _get_available_models(self) -> list[str]:
        preferred_order = [
            "gemini-3.8-flash",
            "gemini-3.8-flash-lite",
            "gemini-3.8-pro",
            "gemini-3.0-flash",
            "gemini-2.5-flash",
        ]
        available = []
        try:
            for m in self.client.models.list():
                name = getattr(m, "name", "")
                clean_name = name.replace("models/", "") if name else ""
                actions = getattr(m, "supported_actions", None) or []
                if clean_name and ("generateContent" in actions or not actions):
                    available.append(clean_name)
        except Exception:
            pass

        ordered = [m for m in preferred_order if m in available]
        for m in available:
            if "gemini" in m and "embedding" not in m and m not in ordered:
                ordered.append(m)

        return ordered if ordered else ["gemini-3.8-flash"]

    def _split_markdown_sections(self, md_text: str) -> list[dict]:
        """Markdown হেডিং অনুযায়ী পরিষ্কার সেকশন তৈরি করে।"""
        lines = md_text.splitlines()
        sections = []
        current_title = "General Tactics"
        current_lines = []

        for line in lines:
            if line.startswith("## ") or line.startswith("### "):
                content = "\n".join(current_lines).strip()
                if content:
                    sections.append({"title": current_title, "content": content})
                current_title = line.lstrip("#").strip()
                current_lines = [line]
            else:
                current_lines.append(line)

        tail = "\n".join(current_lines).strip()
        if tail:
            sections.append({"title": current_title, "content": tail})

        return sections

    def _sync_tactics_kb(self):
        if not os.path.exists(KB_MD_PATH):
            return

        with open(KB_MD_PATH, "r", encoding="utf-8") as f:
            md_text = f.read().strip()

        if not md_text:
            return

        sections = self._split_markdown_sections(md_text)
        desired_ids = {f"kb_sec_{i}" for i in range(len(sections))}

        existing = self.collection.get(include=[])
        existing_ids = set(existing.get("ids") or [])

        # পুরোনো YouTube chunk বা অব্যবহৃত সেকশন ID মুছে ফেলা
        stale_ids = [eid for eid in existing_ids if eid not in desired_ids]
        if stale_ids:
            self.collection.delete(ids=stale_ids)

        docs, ids, metadatas = [], [], []
        for i, sec in enumerate(sections):
            docs.append(sec["content"])
            ids.append(f"kb_sec_{i}")
            metadatas.append({"source": KB_MD_PATH, "section": sec["title"]})

        if ids:
            self.collection.upsert(documents=docs, ids=ids, metadatas=metadatas)

    def retrieve_tactics(self, query: str, n_results: int = 4) -> str:
        if self.collection.count() == 0:
            return "tactics_kb.md পাওয়া যায়নি (সাধারণ eFootball ট্যাকটিক্যাল নীতি ব্যবহার করো)।"

        results = self.collection.query(
            query_texts=[query],
            n_results=min(n_results, self.collection.count())
        )
        docs = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]

        if not docs:
            return ""

        formatted = []
        for doc, meta in zip(docs, metas):
            sec_title = meta.get("section", "Tactical Guide") if isinstance(meta, dict) else "Tactical Guide"
            formatted.append(f"[{sec_title}]\n{doc}")
        return "\n\n---\n\n".join(formatted)

    def get_manager_details(self, manager_id: str) -> dict | None:
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM managers WHERE id = ?", (str(manager_id),))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else None

    def get_players_details(self, player_ids: list[str]) -> list[dict]:
        if not player_ids:
            return []
        placeholders = ",".join("?" for _ in player_ids)
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute(f"SELECT * FROM players WHERE id IN ({placeholders})", [str(pid) for pid in player_ids])
        rows = [dict(r) for r in cur.fetchall()]
        conn.close()

        order_map = {str(pid): idx for idx, pid in enumerate(player_ids)}
        rows.sort(key=lambda x: order_map.get(str(x["id"]), 999))
        return rows

    def _build_squad_context(self, manager: dict | None, players: list[dict]) -> str:
        lines = []
        if manager:
            lines.append("=== SELECTED MANAGER ===")
            lines.append(
                f"Name: {manager.get('name')} | "
                f"LBC: {manager.get('long_ball_counter')}, "
                f"QC: {manager.get('quick_counter')}, "
                f"Possession: {manager.get('possession_game')}, "
                f"Out Wide: {manager.get('out_wide')}, "
                f"Long Ball: {manager.get('long_ball')}"
            )
        else:
            lines.append("=== SELECTED MANAGER: None ===")

        lines.append("\n=== SELECTED PLAYERS ===")
        for i, p in enumerate(players, 1):
            stats_raw = p.get("stats_json") or "{}"
            skills_raw = p.get("skills_json") or "[]"
            add_pos_raw = p.get("additional_positions_json") or "[]"

            try:
                stats = json.loads(stats_raw)
            except Exception:
                stats = {}

            key_stats = {
                k: stats.get(k) for k in [
                    "offensiveAwareness", "finishing", "speed", "acceleration",
                    "ballControl", "dribbling", "tightPossession", "lowPass",
                    "loftedPass", "physicalContact", "balance", "stamina",
                    "defensiveAwareness", "ballWinning", "defensiveEngagement",
                    "gkAwareness", "gkReflexes"
                ] if stats.get(k) is not None
            }

            lines.append(
                f"{i}. {p.get('name')} (ID: {p.get('id')}) | "
                f"Base Pos: {p.get('position')} | OVR: {p.get('ovr')} | "
                f"Style: {p.get('playing_style') or 'No Style'} | "
                f"Foot: {p.get('preferred_foot')} (WF Acc: {p.get('weak_foot_accuracy')}) | "
                f"Key Stats: {key_stats} | "
                f"Skills: {skills_raw} | "
                f"AddPos: {add_pos_raw}"
            )

        return "\n".join(lines)

    def analyze_squad_and_chat(
        self,
        manager_id: str | None,
        player_ids: list[str],
        user_query: str,
        chat_history: list[dict] | None = None
    ) -> str:
        manager = self.get_manager_details(manager_id) if manager_id else None
        players = self.get_players_details(player_ids)
        squad_context = self._build_squad_context(manager, players)

        tactic_query = f"{manager.get('name', '') if manager else ''} {user_query} efootball formation player training tactics build-up"
        tactics_context = self.retrieve_tactics(tactic_query)

        history_text = ""
        if chat_history:
            recent = chat_history[-6:]
            history_text = "\n".join(
                f"{msg['role'].upper()}: {msg['content']}" for msg in recent
            )

        system_instruction = """
তুমি একজন অভিজ্ঞ eFootball Tactical Coach ও Squad Builder AI।
তোমার কাজ হলো ইউজারের সিলেক্ট করা ম্যানেজার, প্লেয়ারদের stats/playstyle/skills এবং Tactical Knowledge Base (`tactics_kb.md`)-এর ভিত্তিতে নিখুঁত, বাস্তবসম্মত ও সহজ ভাষায় (বাংলা + English mixed, not BANGLISH) পরামর্শ দেওয়া।

নিয়মাবলি:
1. শুধুমাত্র ইউজারের দেওয়া স্কোয়াডের প্লেয়ার ও ম্যানেজারের ভেতর থেকেই Starting XI ও Bench সাজাবে (নতুন কোনো প্লেয়ার নিজের থেকে যোগ করলে তা আলাদাভাবে "Suggested Signings" হিসেবে উল্লেখ করবে)।
2. Playing Style-এর সামঞ্জস্য (যেমন: Goal Poacher, Hole Player, Anchorman, Build Up, Orchestrator) এবং Weak Foot / Stamina / Key Stats মাথায় রেখে পজিশন ঠিক করবে।
3. Knowledge Base (`tactics_kb.md`) রেফারেন্স ও প্রস্তাবিত স্কোয়াডের ওপর ভিত্তি করে ইউজারকে জানাবে কীভাবে প্লেয়ারের playstyle/gameplay আরও ভালোভাবে কাজে লাগানো যায়, কী কী Individual Instructions দেওয়া উচিত, এবং কীভাবে ম্যাচের Attack শুরু (build-up ও attack initiation) করা উচিত।
4. পুরো উত্তর সুন্দর Heading, Bullet Points এবং টেবিল দিয়ে গুছিয়ে দেবে।
"""

        prompt = f"""{system_instruction}

{squad_context}

=== TACTICAL KNOWLEDGE BASE (tactics_kb.md) ===
{tactics_context}

=== RECENT CHAT HISTORY ===
{history_text if history_text else "None"}

=== USER REQUEST ===
{user_query}
"""

        last_error = None
        for model_name in self.models:
            for attempt in range(2):
                try:
                    response = self.client.models.generate_content(
                        model=model_name,
                        contents=prompt,
                    )
                    if response.text:
                        return response.text
                except ServerError as e:
                    last_error = e
                    time.sleep(1.5)
                except ClientError as e:
                    last_error = e
                    break

        raise last_error if last_error else RuntimeError("কোনো উত্তর তৈরি করা যায়নি।")