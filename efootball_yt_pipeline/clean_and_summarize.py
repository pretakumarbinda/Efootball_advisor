#!/usr/bin/env python3
"""Clean collected YouTube subtitles and summarize them with Gemini.

1. Reads raw JSON transcripts from data/raw/*.json.
2. Cleans auto-caption artifacts ([Music], duplicate lines, extra spaces)
   and writes data/cleaned_transcripts.txt.
3. Summarizes each video's tactics/tricks using Google Gemini (google-genai),
   caching per-video summaries in data/summaries/<video_id>.txt and combining
   them into data/summaries.txt plus data/master_playbook.txt.
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import time
from pathlib import Path

DEFAULT_MODEL = "gemini-3.1-flash-lite"

VIDEO_SUMMARY_PROMPT = """You are an expert eFootball tactical analyst.
Analyze the following YouTube video transcript and extract all concrete tricks,
tactics, and gameplay advice in a clear, structured format:

1. **Formation & Playstyle**: (e.g., 4-2-1-3 Quick Counter, Long Ball Counter, Possession)
2. **Player Roles & Individual Instructions**: (specific positions, playstyles, instructions)
3. **Attacking Tricks & Build-Up**: (passing patterns, skill moves, crossing, finishing)
4. **Defending & Pressing Tips**: (match-up, cursor switching, pressing triggers)
5. **Key Takeaways**: (3-5 bullet points a player can apply immediately)

If a section is not discussed in the video, write "Not covered in this video."
Keep it concise, accurate to the transcript, and avoid filler.

Video Title: {title}
Channel: {channel}
URL: {url}

Transcript:
{transcript}
"""

MASTER_PLAYBOOK_PROMPT = """You are an expert eFootball coach.
Below are tactical summaries extracted from multiple eFootball YouTube videos.
Synthesize them into one cohesive **Master eFootball Tactical Playbook**:

1. **Top Formations & Playstyles** (when to use each and why)
2. **Meta Player Roles & Instructions**
3. **Most Effective Attacking Tricks & Skill Moves**
4. **Most Effective Defending & Pressing Habits**
5. **Common Mistakes to Avoid & Pro Tips**

Be concrete, well-organized, and cite video titles where helpful.

Summaries:
{summaries}
"""


def clean_transcript(snippets: list[dict]) -> str:
    """Clean raw subtitle snippets into readable plain text."""
    cleaned_lines: list[str] = []
    prev_norm = ""

    for snip in snippets:
        text = html.unescape(snip.get("text", ""))
        # Remove bracketed sound cues like [Music], [Applause], (Laughter)
        text = re.sub(r"\[[^\]]+\]|\([^\)]+\)", " ", text)
        # Remove speaker chevrons and normalize whitespace
        text = text.replace(">>", " ").replace("\n", " ")
        text = re.sub(r"\s+", " ", text).strip()
        if not text:
            continue

        norm = text.lower()
        if norm == prev_norm:
            continue
        # Skip if current line is a pure prefix/suffix duplicate of the previous line
        if prev_norm and (norm in prev_norm or prev_norm in norm) and abs(len(norm) - len(prev_norm)) < 12:
            if len(norm) > len(prev_norm) and cleaned_lines:
                cleaned_lines[-1] = text
                prev_norm = norm
            continue

        cleaned_lines.append(text)
        prev_norm = norm

    return " ".join(cleaned_lines)


def load_and_clean_all(raw_dir: Path, cleaned_txt: Path) -> list[dict]:
    """Load all raw JSON transcripts, clean them, and write cleaned_transcripts.txt."""
    json_files = sorted(raw_dir.glob("*.json"))
    records: list[dict] = []

    for path in json_files:
        data = json.loads(path.read_text(encoding="utf-8"))
        cleaned = clean_transcript(data.get("snippets", []))
        if not cleaned:
            continue
        records.append(
            {
                "video_id": data["video_id"],
                "title": data.get("title", "Untitled"),
                "channel": data.get("channel", "Unknown"),
                "url": data.get("url", ""),
                "language": data.get("language", "unknown"),
                "cleaned_text": cleaned,
            }
        )

    cleaned_txt.parent.mkdir(parents=True, exist_ok=True)
    with cleaned_txt.open("w", encoding="utf-8") as fh:
        fh.write(f"Cleaned eFootball YouTube Transcripts (Total: {len(records)})\n\n")
        for idx, rec in enumerate(records, start=1):
            fh.write(
                f"================================================================================\n"
                f"[{idx}] {rec['title']}\n"
                f"Channel: {rec['channel']}\n"
                f"URL: {rec['url']}\n"
                f"Language: {rec['language']}\n"
                f"--------------------------------------------------------------------------------\n"
                f"{rec['cleaned_text']}\n\n"
            )

    return records


def summarize_with_gemini(
    records: list[dict],
    summaries_dir: Path,
    summaries_txt: Path,
    playbook_txt: Path,
    api_key: str,
    model: str,
    delay: float = 1.0,
) -> None:
    """Summarize each cleaned transcript and build a master playbook using Gemini."""
    from google import genai

    client = genai.Client(api_key=api_key)
    summaries_dir.mkdir(parents=True, exist_ok=True)

    all_summaries: list[tuple[dict, str]] = []
    for idx, rec in enumerate(records, start=1):
        cache_path = summaries_dir / f"{rec['video_id']}.txt"
        if cache_path.exists():
            summary_text = cache_path.read_text(encoding="utf-8").strip()
            all_summaries.append((rec, summary_text))
            print(f"  [CACHED {idx}/{len(records)}] {rec['title']}")
            continue

        if idx > 1 and delay > 0:
            time.sleep(delay)

        prompt = VIDEO_SUMMARY_PROMPT.format(
            title=rec["title"],
            channel=rec["channel"],
            url=rec["url"],
            transcript=rec["cleaned_text"][:45000],
        )
        print(f"  [GEMINI {idx}/{len(records)}] Summarizing: {rec['title']}")
        try:
            response = client.models.generate_content(model=model, contents=prompt)
            summary_text = (response.text or "").strip()
        except Exception as exc:
            print(f"  [WARN] Gemini failed for {rec['video_id']}: {exc}")
            continue

        if summary_text:
            cache_path.write_text(summary_text, encoding="utf-8")
            all_summaries.append((rec, summary_text))

    with summaries_txt.open("w", encoding="utf-8") as fh:
        fh.write(f"eFootball Video Tactical Summaries (Total: {len(all_summaries)})\n\n")
        for idx, (rec, summary_text) in enumerate(all_summaries, start=1):
            fh.write(
                f"================================================================================\n"
                f"[{idx}] {rec['title']}\n"
                f"URL: {rec['url']}\n"
                f"--------------------------------------------------------------------------------\n"
                f"{summary_text}\n\n"
            )

    if not all_summaries:
        print("[WARN] No summaries generated; skipping master playbook.")
        return

    combined = "\n\n".join(
        f"### {rec['title']} ({rec['url']})\n{summary}" for rec, summary in all_summaries
    )
    print("[GEMINI] Synthesizing Master Tactical Playbook...")
    try:
        playbook_resp = client.models.generate_content(
            model=model,
            contents=MASTER_PLAYBOOK_PROMPT.format(summaries=combined[:120000]),
        )
        playbook_text = (playbook_resp.text or "").strip()
        if playbook_text:
            playbook_txt.write_text(playbook_text + "\n", encoding="utf-8")
            print(f"[DONE] Master playbook saved to: {playbook_txt}")
    except Exception as exc:
        print(f"[WARN] Could not generate master playbook: {exc}")


def parse_args() -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Clean YouTube transcripts and summarize eFootball tactics with Gemini."
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=base_dir / "data" / "raw",
        help="Directory containing raw JSON transcripts.",
    )
    parser.add_argument(
        "--cleaned-txt",
        type=Path,
        default=base_dir / "data" / "cleaned_transcripts.txt",
        help="Output path for cleaned transcripts text file.",
    )
    parser.add_argument(
        "--summaries-dir",
        type=Path,
        default=base_dir / "data" / "summaries",
        help="Cache directory for per-video summaries.",
    )
    parser.add_argument(
        "--summaries-txt",
        type=Path,
        default=base_dir / "data" / "summaries.txt",
        help="Combined per-video summaries output file.",
    )
    parser.add_argument(
        "--playbook-txt",
        type=Path,
        default=base_dir / "data" / "master_playbook.txt",
        help="Master synthesized playbook output file.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default=DEFAULT_MODEL,
        help=f"Gemini model name (default: {DEFAULT_MODEL}).",
    )
    parser.add_argument(
        "--api-key",
        type=str,
        default="",
        help="Gemini API key (defaults to GEMINI_API_KEY or GOOGLE_API_KEY env var).",
    )
    parser.add_argument(
        "--clean-only",
        action="store_true",
        help="Only clean transcripts without calling Gemini.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=1.0,
        help="Delay in seconds between Gemini API calls (default: 1.0).",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if not args.raw_dir.exists():
        print(f"Raw directory not found: {args.raw_dir}. Run collect_subtitles.py first.")
        return 1

    records = load_and_clean_all(args.raw_dir, args.cleaned_txt)
    print(f"[CLEAN] Cleaned {len(records)} transcript(s) -> {args.cleaned_txt}")

    if args.clean_only or not records:
        return 0

    api_key = args.api_key or os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    if not api_key:
        print(
            "[INFO] GEMINI_API_KEY / GOOGLE_API_KEY is not set.\n"
            "Set it with: export GEMINI_API_KEY='your-key'\n"
            "Then re-run: python3 clean_and_summarize.py"
        )
        return 0

    summarize_with_gemini(
        records=records,
        summaries_dir=args.summaries_dir,
        summaries_txt=args.summaries_txt,
        playbook_txt=args.playbook_txt,
        api_key=api_key,
        model=args.model,
        delay=args.delay,
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
