import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local research)"}
url = "https://artisanat.nat.tn/fr/about-4/activites-des-industries-traditionnelles"
response = requests.get(url, headers=HEADERS, timeout=30)
soup = BeautifulSoup(response.text, "html.parser")
seen = []
for anchor in soup.find_all("a", href=True):
    href = urljoin(response.url, anchor["href"])
    if "/activites-des-industries-traditionnelles/" not in href:
        continue
    if href not in seen:
        seen.append(href)
        print(href)
print("count", len(seen))
# pagination
for anchor in soup.select("a"):
    text = anchor.get_text(strip=True)
    href = anchor.get("href") or ""
    if "start=" in href or text.isdigit() or "page" in href:
        print("PAGE", text, urljoin(response.url, href))
