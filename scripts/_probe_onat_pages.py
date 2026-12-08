import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local research)"}
URLS = [
    "https://artisanat.nat.tn/fr/",
    "https://artisanat.nat.tn/fr/artisanats/artisanat",
    "https://artisanat.nat.tn/artisanats/artisanat",
    "https://artisanat.nat.tn/mc/galerie",
    "https://artisanat.nat.tn/en/about-3/craft-trades-tunisia",
]

for url in URLS:
    response = requests.get(url, headers=HEADERS, timeout=30)
    soup = BeautifulSoup(response.text, "html.parser")
    title = soup.title.string.strip() if soup.title and soup.title.string else ""
    print("\n==", response.status_code, response.url)
    print("title:", title[:120])
    imgs = soup.find_all("img")
    print("imgs", len(imgs))
    for img in imgs[:12]:
        src = img.get("src") or img.get("data-src") or ""
        alt = (img.get("alt") or "")[:60]
        if "logo" in src.lower() or "icon" in src.lower() or "template" in src.lower():
            continue
        print(" IMG", alt, "|", urljoin(response.url, src)[:140])
    links = []
    for anchor in soup.find_all("a", href=True):
        href = urljoin(response.url, anchor["href"])
        text = " ".join(anchor.get_text(" ", strip=True).split())[:70]
        if href == response.url or href.rstrip("/") == response.url.rstrip("/"):
            continue
        if "artisanat.nat.tn" not in href:
            continue
        links.append((text, href))
    print("internal links", len(links))
    for text, href in links[:25]:
        print(" A", text, "|", href)
