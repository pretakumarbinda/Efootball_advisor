import os
import json
import sqlite3
import requests
import time

IMAGE_DIR = "card_images/managers"
os.makedirs(IMAGE_DIR, exist_ok=True)

# ১. SQLite-এ managers টেবিল তৈরি
def init_manager_table():
    conn = sqlite3.connect("efootball.db")
    cursor = conn.cursor()
    cursor.execute("""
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
    """)
    conn.commit()
    return conn

# ২. HTML থেকে JSON অবজেক্ট বের করার ফাংশন
def extract_json_object(text, marker):
    idx = text.find(marker)
    if idx == -1:
        return None
    start = text.find("{", idx)
    if start == -1:
        return None
    decoder = json.JSONDecoder()
    try:
        obj, _ = decoder.raw_decode(text, start)
        return obj
    except json.JSONDecodeError:
        return None

# ৩. ম্যানেজারের পেজ স্ক্র্যাপ ও ছবি ডাউনলোড
def fetch_manager_data(manager_id, headers):
    url = f"https://efhub.com/managers/{manager_id}"
    res = requests.get(url, headers=headers, timeout=15)
    if res.status_code != 200:
        return None

    clean_html = res.text.replace('\\"', '"')
    coach = extract_json_object(clean_html, '"coach":{"id":')
    if not coach:
        return None

    skills = coach.get("skills", {})
    img_url = f"https://efimg.com/efootballhub22/images/coach_cards/{manager_id}.png"

    # ছবি ডাউনলোড করা
    img_path = os.path.join(IMAGE_DIR, f"{manager_id}.png")
    if not os.path.exists(img_path):
        img_res = requests.get(img_url, headers=headers, timeout=15)
        if img_res.status_code == 200:
            with open(img_path, "wb") as f:
                f.write(img_res.content)

    linkups = [coach.get("linkup"), coach.get("linkup2")]
    linkups = [l for l in linkups if l is not None]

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
        "image_url": img_url
    }

def main():
    conn = init_manager_table()
    cursor = conn.cursor()

    cursor.execute("SELECT id FROM managers")
    existing_ids = {row[0] for row in cursor.fetchall()}

    with open("managers_index.json", "r", encoding="utf-8") as f:
        managers_index = json.load(f)

    print(f"Total managers in index: {len(managers_index)}")
    print(f"Already in database: {len(existing_ids)}")

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
    }

    TEST_LIMIT = 80  # টেস্ট সফল হলে পরে None বা 200 করে দেবে
    count = 0

    for item in managers_index:
        m_id = str(item["i"])
        if m_id in existing_ids:
            continue

        print(f"Fetching [{count+1}/{TEST_LIMIT}] -> {item.get('e', 'Unknown')} (ID: {m_id})...")
        data = fetch_manager_data(m_id, headers)

        if data:
            cursor.execute("""
                INSERT OR REPLACE INTO managers VALUES (
                    :id, :name, :age, :possession_game, :quick_counter,
                    :long_ball_counter, :out_wide, :long_ball, :overload,
                    :has_boost, :boosts_json, :linkup_json, :image_url
                )
            """, data)
            conn.commit()
            print(f"  ✓ Saved: {data['name']} | LBC: {data['long_ball_counter']} | QC: {data['quick_counter']} | Poss: {data['possession_game']}")
        else:
            print(f"  ✗ Failed to parse ID: {m_id}")

        count += 1
        time.sleep(1.0)

        if TEST_LIMIT and count >= TEST_LIMIT:
            break

    conn.close()
    print("\nDone! Managers & images saved.")

if __name__ == "__main__":
    main()