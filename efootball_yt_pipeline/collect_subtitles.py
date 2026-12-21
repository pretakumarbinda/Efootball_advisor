#!/usr/bin/env python3
"""Collect YouTube video titles and subtitles for eFootball tactics & analysis.

Lists all videos from configured YouTube channels using yt-dlp, filters for
tactics/analysis/tricks videos (unless --all is set), fetches subtitles via
youtube-transcript-api, and stores raw records in data/raw/<video_id>.json
plus a combined data/raw_subtitles.txt export.
"""

from __future__ import annotations

import argparse
import json
import re
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi
from youtube_transcript_api._errors import (
    NoTranscriptFound,
    TranscriptsDisabled,
    VideoUnavailable,
)

DEFAULT_KEYWORDS = (
    "tactic",
    "tactics",
    "analysis",
    "analyze",
    "breakdown",
    "trick",
    "tricks",
    "formation",
    "playstyle",
    "quick counter",
    "possession",
    "long ball",
    "out wide",
    "dribble",
    "dribbling",
    "skill",
    "skills",
    "defend",
    "defending",
    "attack",
    "attacking",
    "gameplay",
    "guide",
    "tips",
    "meta",
    "manager",
    "how to",
    "review",
    "tutorial",
    "setup",
    "instructions",
    "division",
)


@dataclass
class VideoEntry:
    """Metadata for a YouTube video discovered on a channel."""

    video_id: str
    title: str
    url: str
    channel: str


def normalize_channel_url(raw: str) -> str:
    """Convert @handle or channel URL into a /videos tab URL."""
    item = raw.strip()
    if item.startswith("@"):
        return f"https://www.youtube.com/{item}/videos"
    if "youtube.com" in item and not item.rstrip("/").endswith(("/videos", "/streams", "/shorts")):
        if "/@" in item or "/channel/" in item or "/c/" in item:
            return item.rstrip("/") + "/videos"
    return item


def load_channels(channels_file: Path, cli_channels: list[str]) -> list[str]:
    """Load channel URLs from CLI args or channels.txt."""
    raw_items: list[str] = []
    if cli_channels:
        raw_items.extend(cli_channels)
    elif channels_file.exists():
        for line in channels_file.read_text(encoding="utf-8").splitlines():
            stripped = line.strip()
            if stripped and not stripped.startswith("#"):
                raw_items.append(stripped)

    normalized = [normalize_channel_url(item) for item in raw_items]
    return list(dict.fromkeys(normalized))


def list_channel_videos(channel_url: str, max_videos: int = 0) -> list[VideoEntry]:
    """List videos from a YouTube channel without downloading media."""
    ydl_opts: dict = {
        "extract_flat": "in_playlist",
        "quiet": True,
        "no_warnings": True,
        "ignoreerrors": True,
    }
    if max_videos > 0:
        ydl_opts["playlistend"] = max_videos

    videos: list[VideoEntry] = []
    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        info = ydl.extract_info(channel_url, download=False)

    if not info:
        return videos

    channel_name = info.get("channel") or info.get("uploader") or channel_url
    entries = info.get("entries") or []
    for entry in entries:
        if not entry:
            continue
        vid = entry.get("id")
        title = (entry.get("title") or "").strip()
        if not vid or not title or title in ("[Deleted video]", "[Private video]"):
            continue
        videos.append(
            VideoEntry(
                video_id=vid,
                title=title,
                url=f"https://www.youtube.com/watch?v={vid}",
                channel=str(channel_name),
            )
        )
    return videos


def matches_keywords(title: str, keywords: Iterable[str]) -> list[str]:
    """Return keywords matched in a video title."""
    lowered = title.lower()
    matched = [kw for kw in keywords if re.search(rf"\b{re.escape(kw.lower())}\b", lowered)]
    return sorted(set(matched))


def fetch_transcript(
    api: YouTubeTranscriptApi,
    video_id: str,
    languages: list[str],
    allow_fallback_lang: bool = True,
) -> tuple[str, list[dict]] | None:
    """Fetch transcript snippets for a video, returning (language_code, snippets)."""
    try:
        fetched = api.fetch(video_id, languages=languages)
        return fetched.language_code, [
            {"text": s.text, "start": s.start, "duration": s.duration} for s in fetched
        ]
    except NoTranscriptFound:
        if not allow_fallback_lang:
            return None
        try:
            transcript_list = api.list(video_id)
            for transcript in transcript_list:
                fetched = transcript.fetch()
                return fetched.language_code, [
                    {"text": s.text, "start": s.start, "duration": s.duration}
                    for s in fetched
                ]
        except Exception:
            return None
    except (TranscriptsDisabled, VideoUnavailable):
        return None
    except Exception as exc:
        print(f"  [WARN] Error fetching transcript for {video_id}: {exc}")
        return None
    return None


def write_raw_txt_index(raw_dir: Path, output_txt: Path) -> int:
    """Combine all raw JSON records into a readable raw_subtitles.txt file."""
    json_files = sorted(raw_dir.glob("*.json"))
    output_txt.parent.mkdir(parents=True, exist_ok=True)
    with output_txt.open("w", encoding="utf-8") as fh:
        fh.write(f"Raw YouTube Subtitles Export (Total Videos: {len(json_files)})\n\n")
        for idx, path in enumerate(json_files, start=1):
            data = json.loads(path.read_text(encoding="utf-8"))
            joined = " ".join(s["text"].strip() for s in data.get("snippets", []) if s.get("text"))
            fh.write(
                f"================================================================================\n"
                f"[{idx}] {data.get('title', 'Untitled')}\n"
                f"Channel: {data.get('channel', 'Unknown')}\n"
                f"URL: {data.get('url', '')}\n"
                f"Language: {data.get('language', 'unknown')}\n"
                f"Matched Keywords: {', '.join(data.get('matched_keywords', [])) or 'all'}\n"
                f"--------------------------------------------------------------------------------\n"
                f"{joined}\n\n"
            )
    return len(json_files)


def parse_args() -> argparse.Namespace:
    base_dir = Path(__file__).resolve().parent
    parser = argparse.ArgumentParser(
        description="Collect YouTube titles & subtitles for eFootball analysis/tactics videos."
    )
    parser.add_argument(
        "--channels",
        nargs="*",
        default=[],
        help="YouTube channel URLs or @handles (overrides channels.txt).",
    )
    parser.add_argument(
        "--channels-file",
        type=Path,
        default=base_dir / "channels.txt",
        help="File with one YouTube channel URL or @handle per line.",
    )
    parser.add_argument(
        "--max-videos",
        type=int,
        default=0,
        help="Maximum videos to inspect per channel (0 = all available videos).",
    )
    parser.add_argument(
        "--keywords",
        type=str,
        default="",
        help="Comma-separated title keywords to target (defaults to tactics/analysis list).",
    )
    parser.add_argument(
        "--all",
        action="store_true",
        help="Collect subtitles for all videos on the channel without title filtering.",
    )
    parser.add_argument(
        "--langs",
        type=str,
        default="en,en-US,en-GB",
        help="Preferred subtitle language codes in priority order.",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.75,
        help="Delay in seconds between transcript requests (default: 0.75).",
    )
    parser.add_argument(
        "--raw-dir",
        type=Path,
        default=base_dir / "data" / "raw",
        help="Directory to store per-video raw JSON transcripts.",
    )
    parser.add_argument(
        "--output-txt",
        type=Path,
        default=base_dir / "data" / "raw_subtitles.txt",
        help="Combined raw subtitles text file.",
    )
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    channels = load_channels(args.channels_file, args.channels)
    if not channels:
        print("No channels configured. Add channels to channels.txt or pass --channels.")
        return 1

    keywords = (
        tuple(k.strip() for k in args.keywords.split(",") if k.strip())
        if args.keywords
        else DEFAULT_KEYWORDS
    )
    languages = [lang.strip() for lang in args.langs.split(",") if lang.strip()]
    args.raw_dir.mkdir(parents=True, exist_ok=True)

    api = YouTubeTranscriptApi()
    saved_new = 0
    skipped_existing = 0
    no_subtitles = 0

    for channel_url in channels:
        print(f"[CHANNEL] Listing videos from: {channel_url}")
        videos = list_channel_videos(channel_url, max_videos=args.max_videos)
        print(f"  -> Found {len(videos)} video(s)")

        targets: list[tuple[VideoEntry, list[str]]] = []
        for video in videos:
            matched = [] if args.all else matches_keywords(video.title, keywords)
            if args.all or matched:
                targets.append((video, matched))

        print(f"  -> Matched {len(targets)} target video(s)")

        for idx, (video, matched) in enumerate(targets, start=1):
            out_json = args.raw_dir / f"{video.video_id}.json"
            if out_json.exists():
                skipped_existing += 1
                continue

            if idx > 1 and args.delay > 0:
                time.sleep(args.delay)

            result = fetch_transcript(api, video.video_id, languages=languages)
            if result is None:
                no_subtitles += 1
                print(f"  [NO SUBS] {video.title} ({video.video_id})")
                continue

            lang_code, snippets = result
            payload = {
                "video_id": video.video_id,
                "title": video.title,
                "url": video.url,
                "channel": video.channel,
                "language": lang_code,
                "matched_keywords": matched,
                "snippets": snippets,
            }
            out_json.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
            saved_new += 1
            print(f"  [SAVED {saved_new}] {video.title} ({lang_code}, {len(snippets)} lines)")

    total = write_raw_txt_index(args.raw_dir, args.output_txt)
    print(
        f"\n[DONE] New: {saved_new} | Already saved: {skipped_existing} | "
        f"No subtitles: {no_subtitles} | Total in dataset: {total}"
    )
    print(f"Raw text export: {args.output_txt}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
