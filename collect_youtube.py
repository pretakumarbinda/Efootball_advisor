import json
import os
import re
import time
import yt_dlp
from youtube_transcript_api import YouTubeTranscriptApi

OUTPUT_JSON = "youtube_knowledge.json"

# এখানে নতুন eFootball ফরমেশন, প্লেয়ার রিভিউ, ট্রেনিং বা ট্যাকটিক্স ভিডিও/প্লেলিস্টের লিংক যোগ করো
YOUTUBE_URLS = [
    "https://youtu.be/Fam6kiLXnuA",
    "https://www.youtube.com/watch?v=XySMU7xDg6g",
    "https://www.youtube.com/watch?v=l6rr42P6BFQ",
    "https://www.youtube.com/watch?v=vXtLb59MWUI",
    "https://www.youtube.com/watch?v=zzu73Sy2DJI",
    "https://www.youtube.com/watch?v=9XooEZldGvM",
    "https://www.youtube.com/watch?v=BkM111_toiE",
    "https://www.youtube.com/watch?v=7Lm9pj34H68"
    
]

PREFERRED_LANGS = ["en", "en-US", "en-GB", "bn", "hi"]


def get_video_info(urls: list[str]) -> list[dict]:
    videos = []
    seen_ids = set()
    ydl_opts = {"quiet": True, "extract_flat": True}

    with yt_dlp.YoutubeDL(ydl_opts) as ydl:
        for url in urls:
            try:
                info = ydl.extract_info(url, download=False)
            except Exception as e:
                print(f"✗ URL error ({url}): {e}")
                continue

            entries = info.get("entries") if isinstance(info, dict) and "entries" in info else [info]
            for entry in entries or []:
                if not entry:
                    continue
                vid_id = entry.get("id")
                if vid_id and vid_id not in seen_ids:
                    seen_ids.add(vid_id)
                    videos.append({
                        "id": str(vid_id),
                        "title": entry.get("title", "Unknown eFootball Video")
                    })
    return videos


def _extract_text_from_fetched(fetched) -> str:
    if hasattr(fetched, "snippets"):
        return " ".join(s.text for s in fetched.snippets if getattr(s, "text", ""))
    if isinstance(fetched, list):
        return " ".join(
            item.text if hasattr(item, "text") else item.get("text", "")
            for item in fetched
        )
    return " ".join(snippet.text for snippet in fetched)


def fetch_clean_transcript(video_id: str) -> tuple[str | None, str | None]:
    try:
        api = YouTubeTranscriptApi()

        # ১. পছন্দের ভাষায় সরাসরি চেষ্টা
        if hasattr(api, "fetch"):
            try:
                fetched = api.fetch(video_id, languages=PREFERRED_LANGS)
                raw_text = _extract_text_from_fetched(fetched)
                lang_used = getattr(fetched, "language_code", "auto/preferred")
            except Exception:
                # ২. লিস্ট থেকে যেকোনো অ্যাভেইলেবল ট্রান্সক্রিপ্ট খুঁজে নেওয়া
                if hasattr(api, "list"):
                    t_list = api.list(video_id)
                    transcript_obj = None
                    for t in t_list:
                        if getattr(t, "language_code", "") in PREFERRED_LANGS:
                            transcript_obj = t
                            break
                    if transcript_obj is None:
                        for t in t_list:
                            transcript_obj = t
                            break
                    if transcript_obj is None:
                        return None, None
                    fetched = transcript_obj.fetch()
                    raw_text = _extract_text_from_fetched(fetched)
                    lang_used = getattr(transcript_obj, "language_code", "unknown")
                else:
                    raise
        else:
            fetched = YouTubeTranscriptApi.get_transcript(video_id, languages=PREFERRED_LANGS)
            raw_text = _extract_text_from_fetched(fetched)
            lang_used = "preferred"

        clean_text = re.sub(r"\[.*?\]", "", raw_text)
        clean_text = re.sub(r">>", " ", clean_text)
        clean_text = re.sub(r"\s+", " ", clean_text).strip()
        return (clean_text if clean_text else None), lang_used
    except Exception as e:
        print(f"  ✗ Transcript error: {str(e).splitlines()[0] if str(e) else 'Unknown error'}")
        return None, None


def load_existing_knowledge() -> list[dict]:
    if not os.path.exists(OUTPUT_JSON):
        return []
    try:
        with open(OUTPUT_JSON, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, list) else []
    except Exception:
        return []


def main():
    if not YOUTUBE_URLS:
        print("আগে YOUTUBE_URLS লিস্টে নতুন eFootball রিভিউ বা ফরমেশন ভিডিওর লিংক যোগ করো।")
        return

    existing_data = load_existing_knowledge()
    existing_map = {str(item.get("video_id")): item for item in existing_data if item.get("video_id")}

    videos = get_video_info(YOUTUBE_URLS)
    print(f"Found {len(videos)} unique video(s) from URLs. Already in JSON: {len(existing_map)}\n")

    added_count = 0
    for i, vid in enumerate(videos, 1):
        vid_id = str(vid["id"])
        print(f"[{i}/{len(videos)}] {vid['title']} ({vid_id})")

        if vid_id in existing_map:
            print("  ↷ Already saved, skipping.")
            continue

        text, lang_used = fetch_clean_transcript(vid_id)
        if text:
            entry = {
                "video_id": vid_id,
                "title": vid["title"],
                "url": f"https://www.youtube.com/watch?v={vid_id}",
                "language": lang_used,
                "transcript": text
            }
            existing_data.append(entry)
            existing_map[vid_id] = entry
            added_count += 1
            print(f"  ✓ Saved [lang: {lang_used}] ({len(text.split())} words)")

        time.sleep(3.0)

    with open(OUTPUT_JSON, "w", encoding="utf-8") as f:
        json.dump(existing_data, f, indent=2, ensure_ascii=False)

    print(f"\nDone! Newly added: {added_count} | Total transcripts in '{OUTPUT_JSON}': {len(existing_data)}")


if __name__ == "__main__":
    main()