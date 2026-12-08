import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin

HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local research)"}
URLS = [
    "https://artisanat.nat.tn/fr/about-4/industries-traditionnelles",
    "https://artisanat.nat.tn/fr/about-4/activites-des-industries-traditionnelles",
    "https://artisanat.nat.tn/fr/about-4/decouvrir-lartisanat",
    "https://artisanat.nat.tn/artisanats/regions",
    "https://artisanat.nat.tn/artisanats/villages",
]
for url in URLS:
    response = requests.get(url, headers=HEADERS, timeout=30)
    soup = BeautifulSoup(response.text, "html.parser")
    article = soup.select_one("article, .item-page, #content, .blog")
    text = " ".join((article or soup).get_text(" ", strip=True).split())
    print("\n==", response.status_code, response.url)
    print(text[:700])
    content = article or soup
    for img in content.find_all("img")[:8]:
        src = img.get("src") or ""
        if any(skip in src for skip in ("flag", "mod_languages", "templates/", "logo")):
            continue
        print(" IMG", urljoin(response.url, src.split("#")[0])[:160], "|", (img.get("alt") or "")[:50])
    for anchor in content.select("a.sigFreeLink")[:3]:
        print(" GAL", urljoin(response.url, anchor.get("href")))
    links = []
    for anchor in content.find_all("a", href=True):
        href = urljoin(response.url, anchor["href"])
        label = " ".join(anchor.get_text(" ", strip=True).split())[:60]
        if "artisanat.nat.tn" in href and href.rstrip("/") != response.url.rstrip("/"):
            if any(part in href for part in ("/fr/", "/artisanats/", "/mc/", "/images/")):
                links.append((label, href))
    print("related", len(links))
    for label, href in links[:12]:
        print(" ", label, href)
