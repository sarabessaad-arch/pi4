import requests
from bs4 import BeautifulSoup

HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local research)"}
url = "https://artisanat.nat.tn/mc/galerie"
text = requests.get(url, headers=HEADERS, timeout=30).text
index = text.find("YoH.ONA-0716")
print(text[max(0, index - 800): index + 900])
print("\n\nCOUNT sig", text.count("jw_sig"), "jpg", text.lower().count(".jpg"))
