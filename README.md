# eFootball Squad Advisor · V1

Build a squad from your own cards, choose a manager and describe the opponent. Get a formation, starting XI, bench, captain handover, individual instructions, match scenarios and training suggestions. Ask follow-up questions in English or বাংলা with English game terms.

## Run locally

Use Python 3.11+ and Node.js 22. Run these commands from the repository root.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
npm --prefix frontend ci
npm --prefix frontend run build
.venv/bin/python -m uvicorn backend.api:app --host 127.0.0.1 --port 8000
```

Open [Squad Advisor](http://127.0.0.1:8000). For frontend development, run `npm --prefix frontend run dev` in another terminal and open [Vite](http://localhost:5173). Restart FastAPI after the first frontend build or changes to the match guide.

The bundled indexes contain 51,453 player cards and 1,000 managers. Uncached profiles and images require network access to efhub.com and efimg.com. Search by name or ID. Position and style filters use cached profiles. Index ratings may differ from profile base ratings. Optional cache warmup commands are `.venv/bin/python -m scripts.build_db --limit 60` and `.venv/bin/python -m scripts.build_managers --limit 30`.

## Use the coach

1. Select the manager card with the right ratings. Add players to the pitch or bench, drag to swap slots, and click cards to record additional skills. Save a named squad. Squad checks work without Gemini.
2. In [Google AI Studio](https://aistudio.google.com/apikey), sign in and copy a key or choose **Create API key** and select a project. Paste it into the password field above the manager panel. A server operator can instead set `GEMINI_API_KEY` before running FastAPI. [Google setup guide](https://ai.google.dev/gemini-api/docs/get-started).
3. Choose an opponent and enter a focus such as “I concede cutbacks after my right back overlaps”. Include your control scheme or current training budget if relevant. Use **Analyze Squad & Generate Plan**. Partial squads get a partial lineup. Include a GK for a full XI. Use Coach Chat for individual cards.
4. Review the AI pitch, match plan and skill suggestions. Applying the plan rearranges the pitch and keeps custom skills. Save again to persist the changes. A bench plan offers alternatives depending on stamina and score.

**Privacy and hosting** — Run this version on a trusted private server. All callers share saved squads and can use any configured server key. Add authentication, per-user ownership, rate limits and HTTPS before public deployment. Typed keys are kept in page memory and sent through FastAPI for AI requests. Gemini receives the squad, manager, relevant notes and chat context. Quotas or charges may apply. Never commit a key. Analysis starts with `gemini-3.1-flash-lite` and Coach Chat with `gemini-3.5-flash-lite`. On temporary service errors the app tries the other model once. During an outage, chat offers labeled local advice and a retry button. If Gemini rejects the structured response format, the coach retries with the schema in the prompt and validates the result locally. Set `GEMINI_MODEL` to override it with a compatible structured-output model.

## Check position proficiency

Open a card on the pitch or bench to see full and partial positions. **Arrange by proficiency** considers the bench and all six shapes. The formation selector limits the search to one shape. Both prioritize filling slots, then consider primary positions and rating. The app only assigns a card to its registered position or an additional position with familiarity 2. Partial positions (1) and unlisted positions stay out of automatic lineups and substitutions. Check the in-game card if you applied position training, since the catalog reflects the original profile.

Older saves open with warnings for mismatches. Rearrange and save to update one. The app leaves slots open if it cannot fill them with fully proficient cards.

## Report recovery

Analysis uses short card references and maps them back to your selected cards. A valid Gemini lineup stays intact if a bench or training entry is missing. The coach labels any local suggestions it adds. For an unusable lineup, unreadable reply, or service outage, the app displays a labeled English fallback. It matches positions across six formations and uses cached manager ratings with general coaching tips. It cannot tailor those tips to your focus like a Gemini report. Key, permission and quota errors remain visible.

## Repository guide

| Path | Responsibility |
| --- | --- |
| `backend/` | FastAPI routes, SQLite cache, retrieval, Gemini calls and report validation |
| `frontend/` | React UI and six pitch presets shared with Python in `src/formations.json` |
| `data/` | Player and manager indexes |
| `knowledge/` | Sourced match guide, searchable tactical sections and reviewed video notes |
| `scripts/` | Optional cache and video collection tools |
| `efootball_yt_pipeline/` | Optional channel collection and subtitle processing, with local outputs ignored |
| `tests/` | API, SQLite, retrieval and simulated Gemini tests |

Existing `efootball.db` and `card_images/` stay in place. Set `EFOOTBALL_DB_PATH` to use a different database.

## How advice is generated

Both analysis and chat include [the match guide](knowledge/match_guide.md). BM25 ranks additional tactical sections and reviewed summaries. The guide distinguishes [Konami development mechanics](https://www.konami.com/efootball/en/page/overview) and [v6 changes](https://www.konami.com/efootball/en-us/page/v6/versioninfo_v6-00) from practical suggestions. Treat builds as experiments. Base profiles cannot establish remaining progression points, live form or every link-up requirement.

To update context, verify patch rules, edit the guide and add focused Markdown sections or reviewed JSON records with `video_id`, `url`, `title` and `summary_notes`. The optional `python -m scripts.collect_youtube --summarize` writes local drafts to `data/video_drafts.json`. Review those or the channel pipeline output before copying summaries into `knowledge/youtube_knowledge.json`. Raw transcripts stay out of the coach context.

Run `.venv/bin/python -m pytest -q` and `npm --prefix frontend run build`. Automated tests use simulated Gemini output. For a live check, generate a plan with a valid key, confirm the chosen XI and bench match the selected cards, then ask about a substitution.

Independent fan tool. The [eFootball emblem](https://www.konami.com/efootball/en/) is a KONAMI trademark. Player data and images come from third-party services. This project is unaffiliated with those services and KONAMI.
