# eFootball Squad Advisor & Tactical Chatbot (`efootball_data`)

An AI-powered squad analysis and tactical advisory system for **eFootball**, combining structured player/manager data, tactical knowledge bases, vector retrieval (ChromaDB), and LLM-driven coaching explanations.

## Key Features

- **Player & Manager Data Pipeline:** Collects, parses, and indexes player profiles, manager playstyles/proficiencies, and card assets (`build_db.py`, `build_managers.py`, `download_images.py`, `players_index.json`, `managers_index.json`).
- **Tactical & Video Knowledge Base:** Integrates structured tactical notes (`tactics_kb.md`) and video-derived insights (`collect_youtube.py`, `youtube_knowledge.json`) for formation, playstyle, and in-game strategy guidance.
- **Hybrid Storage & Retrieval:** Uses SQLite (`efootball.db`) alongside a persistent ChromaDB vector store (`chroma_efootball_kb/`) for fast lookup and semantic context retrieval.
- **Squad & Tactical Chat Engine:** `EFootballSquadAI` (`squad_ai.py`) handles squad analysis and conversational tactical advice (`analyze_squad_and_chat`) with resilient error/retry handling.

## Project Structure

```text
efootball_data/
├── card_images/
│   ├── managers/
│   └── players/
├── chroma_efootball_kb/
│   └── chroma.sqlite3
├── build_db.py
├── build_managers.py
├── check_manager.py
├── check_status.py
├── collect_youtube.py
├── download_images.py
├── efootball.db
├── extracted_sample.txt
├── managers_index.json
├── parse_test.py
├── player_page.html
├── players_index.json
├── squad_ai.py
├── tactics_kb.md
├── test.py
├── test2.py
├── vinicius_sample.json
└── youtube_knowledge.json
