import json
import sqlite3
import requests
import time

# ১. SQLite ডেটাবেস এবং টেবিল তৈরি করা
def init_db():
    conn = sqlite3.connect("efootball.db")
    cursor = conn.cursor()
    cursor.execute("""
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
    """)
    conn.commit()
    return conn

# ২. HTML থেকে নিরাপদে JSON অবজেক্ট বের করার ফাংশন
# ২. HTML থেকে নিরাপদে JSON অবজেক্ট বের করার ফাংশন (Fixed)
def extract_json_object(text, marker):
    idx = text.find(marker)
    if idx == -1:
        return None
    
    # মার্কারের ভেতরে প্রথম '{' বা '[' যেখানে আছে, ঠিক সেখান থেকে শুরু করা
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

# ৩. একজন প্লেয়ারের পেজ স্ক্র্যাপ করা
def fetch_player_data(player_id):
    url = f"https://efhub.com/players/{player_id}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }
    res = requests.get(url, headers=headers, timeout=15)
    if res.status_code != 200:
        return None

    # Next.js-এর escaped quotes পরিষ্কার করা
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
        "additional_positions_json": json.dumps(add_pos or [])
    }

# ৪. মেইন এক্সিকিউশন
def main():
    conn = init_db()
    cursor = conn.cursor()

    # ডেটাবেসে আগে থেকে থাকা ID গুলো নেওয়া (Incremental Sync)
    cursor.execute("SELECT id FROM players")
    existing_ids = {row[0] for row in cursor.fetchall()}

    # players_index.json পড়া
    with open("players_index.json", "r", encoding="utf-8") as f:
        players_index = json.load(f)

    print(f"Total players in index: {len(players_index)}")
    print(f"Already in database: {len(existing_ids)}")

    # শুরুতে মাত্র ১০ জন প্লেয়ার দিয়ে টেস্ট করা (সব নামাতে চাইলে None করে দেবে)
    TEST_LIMIT = 200
    count = 0

    for item in players_index:
        p_id = str(item["i"])
        if p_id in existing_ids:
            continue

        print(f"Fetching [{count+1}/{TEST_LIMIT}] -> {item.get('e', 'Unknown')} (ID: {p_id})...")
        data = fetch_player_data(p_id)

        if data:
            cursor.execute("""
                INSERT OR REPLACE INTO players VALUES (
                    :id, :name, :position, :ovr, :playing_style, :team, :league,
                    :height, :weight, :preferred_foot, :weak_foot_usage,
                    :weak_foot_accuracy, :form, :image_url, :stats_json,
                    :skills_json, :additional_positions_json
                )
            """, data)
            conn.commit()
            print(f"  ✓ Saved: {data['name']} | OVR: {data['ovr']} | Style: {data['playing_style']}")
        else:
            print(f"  ✗ Failed to parse ID: {p_id}")

        count += 1
        time.sleep(1.2)  # সার্ভার যাতে ব্লক না করে

        if TEST_LIMIT and count >= TEST_LIMIT:
            break

    conn.close()
    print("\nDone! Check 'efootball.db'.")

if __name__ == "__main__":
    main()