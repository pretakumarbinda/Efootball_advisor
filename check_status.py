import requests

url = "https://efhub.com/players/106801341253943"
headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
}

response = requests.get(url, headers=headers)
print("Status Code:", response.status_code)

if response.status_code == 200:
    html_text = response.text
    
    # HTML-এর ভেতরে stats-এর নামগুলো আছে কি না চেক করা
    print("offensiveAwareness found?", "offensiveAwareness" in html_text)
    print("finishing found?", "finishing" in html_text)
    print("Attacking Awareness found?", "Attacking Awareness" in html_text)
    
    # পুরো HTML ফাইলটি সেভ করে রাখা যাতে দরকার হলে পরে দেখা যায়
    with open("player_page.html", "w", encoding="utf-8") as f:
        f.write(html_text)
    print("Saved player_page.html successfully!")