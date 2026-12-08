"""Download craft photographs from the ONAT public site.

The placeholder URL fr/catalogue-metiers does not exist. The French catalogue
is the ten trade articles under Activités des industries traditionnelles.

robots.txt allows crawling. Pages are fetched slowly. Images are institutional:
the site does not grant an open license, so files stay in
raw/onat_candidates/ and are not added to final_train, final_val, final_test,
or real_world_test. human_verified stays false.
"""

from __future__ import annotations

import hashlib
import io
import time
from datetime import date
from pathlib import Path
from urllib.parse import urljoin, urlparse

import pandas as pd
import requests
from bs4 import BeautifulSoup
from PIL import Image

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
IMAGE_DIR = DATASET / "raw" / "onat_candidates"
CSV_PATH = DATASET / "processed" / "onat_candidates.csv"
BASE = "https://artisanat.nat.tn"
CATALOGUE = BASE + "/fr/about-4/activites-des-industries-traditionnelles"
HEADERS = {"User-Agent": "TuniAI-Dataset/1.0 (local handicraft research; non-commercial curation)"}
PAUSE = 1.5
TODAY = date.today().isoformat()
MAX_PER_PAGE = 24

PAGE_CATEGORY = {
    "metiers-du-tissage": "carpets_textiles",
    "metiers-de-lhabillement": "costumes",
    "metiers-du-cuir": "leatherwork",
    "metiers-du-bois": "woodwork",
    "fibres-vegetales": "basketry",
    "argile-et-de-la-pierre": "pottery_ceramics",
    "metiers-du-verre": "glass",
}


def fetch(session: requests.Session, url: str) -> requests.Response | None:
    time.sleep(PAUSE)
    try:
        response = session.get(url, timeout=30)
    except requests.RequestException as exc:
        print(f"fail {url} {exc}")
        return None
    if response.status_code != 200:
        print(f"status {response.status_code} {url}")
        return None
    return response


def catalogue_links(session: requests.Session) -> list[str]:
    response = fetch(session, CATALOGUE)
    if response is None:
        return []
    soup = BeautifulSoup(response.text, "html.parser")
    links = []
    for anchor in soup.find_all("a", href=True):
        href = urljoin(response.url, anchor["href"]).split("#")[0]
        if "/activites-des-industries-traditionnelles/" not in href:
            continue
        if href not in links:
            links.append(href)
    return links


def category_for(url: str) -> str:
    for token, category in PAGE_CATEGORY.items():
        if token in url:
            return category
    return ""


def article_text(soup: BeautifulSoup) -> tuple[str, str]:
    title_el = soup.select_one("article h2, .page-header h2, h1, h2")
    title = " ".join(title_el.get_text(" ", strip=True).split()) if title_el else ""
    body = soup.select_one("article .com-content-article__body, article, .item-page")
    paragraphs = []
    if body:
        for paragraph in body.find_all("p"):
            text = " ".join(paragraph.get_text(" ", strip=True).split())
            if len(text) > 40:
                paragraphs.append(text)
    description = "\n".join(paragraphs[:8])
    return title, description[:2000]


def image_urls(soup: BeautifulSoup, page_url: str) -> list[str]:
    found = []

    def add(url: str) -> None:
        if not url or url.startswith("data:"):
            return
        absolute = urljoin(page_url, url.split("#")[0])
        lowered = absolute.lower()
        if any(skip in lowered for skip in ("flag-tn", "mod_languages", "/templates/", "transparent.gif", "logo", "favicon")):
            return
        if absolute not in found:
            found.append(absolute)

    for anchor in soup.select("a.sigFreeLink"):
        add(anchor.get("href") or "")
    for image in soup.find_all("img"):
        add(image.get("src") or "")
        add(image.get("data-src") or "")
    return found


def save_image(session: requests.Session, url: str) -> dict | None:
    response = fetch(session, url)
    if response is None:
        return None
    content_type = response.headers.get("content-type", "")
    if "image" not in content_type and not url.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
        return None
    content = response.content
    if len(content) < 8000:
        return None
    try:
        image = Image.open(io.BytesIO(content))
        image.verify()
        image = Image.open(io.BytesIO(content))
    except Exception:
        return None
    if min(image.size) < 180:
        return None
    digest = hashlib.sha256(content).hexdigest()
    ext = ".png" if image.format == "PNG" else ".jpg"
    path = IMAGE_DIR / f"{digest[:16]}{ext}"
    if not path.exists():
        path.write_bytes(content)
    return {
        "local_path": str(path.relative_to(DATASET)).replace("\\", "/"),
        "sha256": digest,
        "saved_width": image.size[0],
        "saved_height": image.size[1],
    }


def main() -> None:
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    session = requests.Session()
    session.headers.update(HEADERS)
    pages = catalogue_links(session)
    print(f"trade pages {len(pages)}")
    rows = []
    seen_hash = set()
    for page_url in pages:
        response = fetch(session, page_url)
        if response is None:
            continue
        soup = BeautifulSoup(response.text, "html.parser")
        title, description = article_text(soup)
        category = category_for(page_url)
        urls = image_urls(soup, response.url)[:MAX_PER_PAGE]
        print(f"{category or 'unmapped'} {title[:60]} images {len(urls)}")
        kept = 0
        for image_url in urls:
            stored = save_image(session, image_url)
            if not stored or stored["sha256"] in seen_hash:
                continue
            seen_hash.add(stored["sha256"])
            kept += 1
            rows.append({
                "retrieved": TODAY,
                "repository": "onat",
                "source_page": page_url,
                "source_title": title,
                "description": description,
                "proposed_category": category,
                "proposed_subcategory": "",
                "creator": "Office National de l'Artisanat",
                "attribution": "Office National de l'Artisanat (artisanat.nat.tn)",
                "license_short_name": "",
                "license_class": "institutional_unresolved",
                "original_url": image_url,
                "annotation_status": "needs_review",
                "human_verified": False,
                "review_actor": "",
                **stored,
            })
        print(f"  saved {kept}")
    frame = pd.DataFrame(rows)
    frame.to_csv(CSV_PATH, index=False, encoding="utf-8-sig")
    print(f"wrote {len(frame)} rows to {CSV_PATH}")
    if len(frame):
        print(frame.groupby("proposed_category").size().to_string())


if __name__ == "__main__":
    main()
