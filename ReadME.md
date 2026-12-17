# eFootball AI Squad Builder & Tactical Advisor

An AI-powered squad builder and tactical coaching website for **eFootball**. Users build and save their squad on an interactive 2D football pitch (searching across 51,000+ players and 1,000 managers with on-demand `efhub.com` caching), and an AI coach recommends the best formation, team playstyle, Starting XI & Bench roles, Individual Instructions (2 Attacking + 2 Defensive), per-player Additional Skills & progression focus, and in-game passing/build-up/defending techniques.

## Features

- **Full-Stack Web App (`api.py` + `frontend/`):**
  - **FastAPI Backend (`api.py`):** REST API for players, managers, on-demand efhub caching (`efootball_store.py`), saved squads CRUD (`saved_squads` table in `efootball.db`), instant squad diagnostics, structured AI tactical reports (`/api/analyze`), and conversational follow-up coaching (`/api/chat`).
  - **React + TypeScript + Tailwind Frontend (`frontend/`):** Interactive drag-and-drop 2D football pitch, AI formation overlay toggle, custom added-skills modal (up to 5 slots), saved squads management, English / বাংলা+English output toggle, and tabbed tactical playbook.
- **Upgraded Tactical Knowledge Base & AI Engine (`tactics_kb.md`, `squad_ai.py`):**
  - Covers team playstyles (`LBC`, `QC`, `Possession Game`, `Out Wide`, `Long Ball`), player style synergy, 5-slot skill recommendations, Individual Instructions limits, progression allocation, and in-game passing/pressing mechanics.
  - BM25 section retriever over `tactics_kb.md` and distilled `summary_notes` from `youtube_knowledge.json` (`collect_youtube.py --summarize`).

## Setup & Run

### 1. Backend (`.venv`)
```bash
pip --python .venv/bin/python install -r requirements.txt
.venv/bin/python build_db.py --limit 60
.venv/bin/python build_managers.py --limit 30
.venv/bin/uvicorn api:app --reload --port 8000
```

### 2. Frontend (`frontend/`)
```bash
cd frontend
npm install
npm run dev
```
Open `http://localhost:5173` (or build `npm run build` in `frontend/` and serve everything directly from `uvicorn api:app --port 8000`).

### 3. Tests
```bash
.venv/bin/pytest -v
```
