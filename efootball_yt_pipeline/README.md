# eFootball YouTube Subtitle Scraper & Gemini Summarizer

Two-stage pipeline to collect maximum YouTube video subtitles from eFootball channels (such as `@eFootballab`), clean them, and summarize them into an actionable tactical playbook using Gemini.

## Setup
```bash
pip install -r requirements.txt
export GEMINI_API_KEY="your-gemini-api-key"
```

## 1. Collect Subtitles (`collect_subtitles.py`)
Lists all videos on the channels in `channels.txt`, filters for tactics/analysis/tricks titles, and downloads subtitles:
```bash
python3 collect_subtitles.py
```

Useful options:
- `--channels @eFootballab @AnotherChannel` — specify channels directly
- `--all` — collect subtitles for **every** video on the channel (no keyword filter)
- `--max-videos 50` — limit how many videos to scan (`0` = all available)
- `--langs en,en-US` — preferred subtitle languages (falls back to any available language if English is missing)

Outputs:
- `data/raw/<video_id>.json` (resumable per-video cache)
- `data/raw_subtitles.txt` (combined raw export)

## 2. Clean & Summarize (`clean_and_summarize.py`)
Cleans auto-caption artifacts (`[Music]`, duplicate lines, whitespace) and summarizes with Gemini:
```bash
python3 clean_and_summarize.py
```

Useful options:
- `--clean-only` — only clean transcripts and write `data/cleaned_transcripts.txt`
- `--model gemini-3.1-flash-lite` — choose Gemini model

Outputs:
- `data/cleaned_transcripts.txt`
- `data/summaries.txt` (per-video tactical breakdowns)
- `data/master_playbook.txt` (synthesized playbook across all videos)
