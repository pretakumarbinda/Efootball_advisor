import requests
import re

manager_id = "17610708192989"  # Mikel Arteta
url = f"https://efhub.com/managers/{manager_id}"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

res = requests.get(url, headers=headers)
clean_html = res.text.replace('\\"', '"')

# ম্যানেজারের নাম "Mikel Arteta" যেখানে JSON-এর ভেতর আছে, সেটা খোঁজা
matches = re.findall(r'.{0,300}"Mikel Arteta".{0,1200}', clean_html)

print(f"Total JSON matches found: {len(matches)}")
for i, m in enumerate(matches):
    print(f"\n--- Match {i+1} ---\n")
    print(m[:1000])