import os
import sqlite3
import requests
import time

# ছবি সেভ করার ফোল্ডার তৈরি
SAVE_DIR = "card_images/players"
os.makedirs(SAVE_DIR, exist_ok=True)

conn = sqlite3.connect("efootball.db")
cursor = conn.cursor()

# ডেটাবেস থেকে সব প্লেয়ারের ID ও Image URL নেওয়া
cursor.execute("SELECT id, name, image_url FROM players WHERE image_url != ''")
players = cursor.fetchall()
conn.close()

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

print(f"Total players with image URL: {len(players)}")

downloaded = 0
for p_id, name, img_url in players:
    file_path = os.path.join(SAVE_DIR, f"{p_id}.png")
    
    # আগে থেকে ডাউনলোড করা থাকলে স্কিপ করবে
    if os.path.exists(file_path):
        continue

    try:
        res = requests.get(img_url, headers=headers, timeout=15)
        if res.status_code == 200:
            with open(file_path, "wb") as f:
                f.write(res.content)
            downloaded += 1
            print(f"✓ Downloaded: {name} ({p_id}.png)")
        else:
            print(f"✗ Failed ({res.status_code}): {name}")
    except Exception as e:
        print(f"✗ Error for {name}: {e}")
    
    time.sleep(0.5)  # ইমেজ সার্ভারের জন্য ০.৫ সেকেন্ড বিরতি যথেষ্ট

print(f"\nDone! Newly downloaded images: {downloaded}")