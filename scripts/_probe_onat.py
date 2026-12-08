import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local research)"}
home = requests.get("https://artisanat.nat.tn/", headers=HEADERS, timeout=30)
soup = BeautifulSoup(home.text, "html.parser")
print("title", soup.title.string if soup.title else None)
seen = set()
for anchor in soup.find_all("a", href=True):
    href = urljoin("https://artisanat.nat.tn/", anchor["href"])
    text = " ".join(anchor.get_text(" ", strip=True).split())[:90]
    key = (text, href)
    if key in seen:
        continue
    seen.add(key)
    blob = (text + " " + href).lower()
    if any(token in blob for token in ("fr", "catalogue", "metier", "artisan", "produit", "galerie", "secteur", "en/")):
        print(text, "|", href)
print("TOTAL LINKS", len(seen))
