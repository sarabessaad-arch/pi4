"""
Add Wikimedia Commons photographs for Tunisian handicrafts.

Uses the public Commons API only. Keeps public-domain, CC0, CC BY, and
CC BY-SA still images. Saves a 1280-pixel thumbnail when the upload server
rate-limits original files. New files are candidates with
annotation_status=needs_review. They are not inserted into local_train.csv.

Resumable: a title already logged as downloaded is skipped.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import time
from datetime import date
from pathlib import Path

import imagehash
import pandas as pd
import requests
from PIL import Image

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
DOWNLOAD_DIR = OUTPUT_DIR / "raw" / "downloaded_images"
LOG_CSV = OUTPUT_DIR / "metadata" / "image_acquisition_log.csv"
CANDIDATES_CSV = OUTPUT_DIR / "processed" / "commons_new_candidates.csv"
REPORT_MD = OUTPUT_DIR / "reports" / "scrape_enrichment_report.md"

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TuniAI-Dataset/1.0 (Tunisian handicraft research; local curation; contact: local)"
TODAY = date.today().isoformat()
MAX_NEW = 80
PAUSE = 2.0
THUMB = 1280

# Category pages already scoped to Tunisia or to a Tunisian craft.
CATEGORIES = [
    ("Category:Pottery of Tunisia", "pottery_ceramics", "traditional_pottery"),
    ("Category:Jewellery of Tunisia", "jewelry", "other_jewelry"),
    ("Category:Clothing of Tunisia", "costumes", "other_costume"),
    ("Category:Rugs and carpets of Tunisia", "carpets_textiles", "knotted_carpet"),
    ("Category:Chechias", "costumes", "headwear"),
    ("Category:Sejnane", "pottery_ceramics", "traditional_pottery"),
    ("Category:Handicrafts of Tunisia", "basketry", "other_basketry"),
]

SEARCHES = [
    ("babouche Tunisie", "leatherwork", "shoe"),
    ("mergoum Tunisie", "carpets_textiles", "mergoum"),
    ("margoum Gabès", "carpets_textiles", "mergoum"),
    ("poterie Guellala", "pottery_ceramics", "traditional_pottery"),
    ("poterie Nabeul", "pottery_ceramics", "glazed_ceramic"),
    ("zellige Tunisie", "pottery_ceramics", "tile"),
    ("vannerie Nabeul", "basketry", "basket"),
    ("couffin Tunisie", "basketry", "basket"),
    ("cuivre Tunis souk", "metalwork", "copperware"),
    ("dinanderie Tunis", "metalwork", "copperware"),
    ("bois olivier Sfax", "woodwork", "turned_wood"),
    ("keswa Tunis", "costumes", "bridal"),
    ("fouta Tunisie", "costumes", "female_costume"),
    ("burnous Tunisie", "costumes", "male_costume"),
    ("fibule Djerba", "jewelry", "fibula"),
    ("khamsa Tunisie bijou", "jewelry", "amulet"),
    ("tapis Kairouan", "carpets_textiles", "knotted_carpet"),
    ("chéchia Tunis", "costumes", "headwear"),
    ("jebba Tunisie", "costumes", "male_costume"),
    ("safsari Tunisie", "costumes", "female_costume"),
]

CRAFT_HINTS = (
    "poterie", "pottery", "sejnane", "sejnen", "guellala", "ceramic", "ceramique",
    "chechia", "chéchia", "chachia", "chichiya", "jebba", "jabba", "sefsari",
    "safsari", "fouta", "keswa", "caftan", "burnous", "tapis", "carpet", "rug",
    "mergoum", "margoum", "kilim", "klim", "bijou", "jewel", "fibule", "khamsa",
    "khomsa", "collier", "bracelet", "babouche", "balgha", "cuir", "leather",
    "vannerie", "couffin", "panier", "basket", "natte", "cuivre", "copper",
    "dinanderie", "zellige", "bois", "olivier", "wood", "broder", "artisan",
    "hizam", "kholkhal",
)
REJECT_HINTS = (
    "covid", "affiche", "poster", "festival", "football", "plage", "beach",
    "hotel", "election", "élection", "djvu", "philologie", "chemin de fer",
    "stamp", "timbre", "coin", "monnaie", "map", "carte ", "flag", "drapeau",
    "portrait of", "jebba town", "wikipedia", "logo",
)


def session() -> requests.Session:
    http = requests.Session()
    http.headers["User-Agent"] = USER_AGENT
    return http


def api_get(http: requests.Session, params: dict) -> dict:
    query = {"action": "query", "format": "json", **params}
    last_error = "unknown"
    for attempt in range(4):
        try:
            response = http.get(API, params=query, timeout=45)
            if response.status_code == 429:
                time.sleep(8 * (attempt + 1))
                last_error = "429"
                continue
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            last_error = str(exc)
            time.sleep(3 * (attempt + 1))
    return {"error": last_error}


def license_class(short_name: str) -> str | None:
    text = (short_name or "").lower().replace("_", " ")
    if any(flag in text for flag in ("non-commercial", "noncommercial", "-nc", " nc", "-nd", "no derivatives")):
        return None
    if "cc0" in text:
        return "cc0"
    if "public domain" in text or text.strip() in {"pd", "pdm"}:
        return "public_domain"
    if "cc by-sa" in text or "cc-by-sa" in text:
        return "cc_by_sa"
    if "cc by" in text or "cc-by" in text:
        return "cc_by"
    return None


def meta_value(meta: dict, key: str) -> str:
    raw = ((meta or {}).get(key) or {}).get("value") or ""
    text = pd.Series([raw]).str.replace(r"<[^>]+>", " ", regex=True).iloc[0]
    return " ".join(str(text).split())


def title_ok(title: str, trusted_category: bool) -> bool:
    text = title.lower()
    if any(hint in text for hint in REJECT_HINTS):
        return False
    if any(hint in text for hint in CRAFT_HINTS):
        return True
    return trusted_category


def refine_label(title: str, category: str, subcategory: str) -> tuple[str, str]:
    text = title.lower()
    rules = [
        (("chechia", "chéchia", "chachia", "شاشية"), "costumes", "headwear"),
        (("jebba", "jabba"), "costumes", "male_costume"),
        (("sefsari", "safsari"), "costumes", "female_costume"),
        (("keswa", "caftan"), "costumes", "bridal"),
        (("fouta",), "costumes", "female_costume"),
        (("burnous",), "costumes", "male_costume"),
        (("sejnane", "sejnen", "guellala", "poterie", "pottery"), "pottery_ceramics", "traditional_pottery"),
        (("zellige",), "pottery_ceramics", "tile"),
        (("mergoum", "margoum"), "carpets_textiles", "mergoum"),
        (("kilim", "klim"), "carpets_textiles", "klim"),
        (("tapis", "carpet", "rug"), "carpets_textiles", "knotted_carpet"),
        (("fibule",), "jewelry", "fibula"),
        (("khamsa", "khomsa"), "jewelry", "amulet"),
        (("collier", "necklace"), "jewelry", "necklace"),
        (("bracelet",), "jewelry", "bracelet"),
        (("babouche", "balgha"), "leatherwork", "shoe"),
        (("couffin", "panier", "basket", "vannerie"), "basketry", "basket"),
        (("cuivre", "copper", "dinanderie"), "metalwork", "copperware"),
        (("olivier", "bois"), "woodwork", "turned_wood"),
    ]
    for words, cat, sub in rules:
        if any(word in text for word in words):
            return cat, sub
    return category, subcategory


def load_seen() -> set[str]:
    if not LOG_CSV.exists():
        return set()
    log = pd.read_csv(LOG_CSV)
    if "commons_title" not in log.columns or "outcome" not in log.columns:
        return set()
    done = log[log.outcome.eq("downloaded")]
    return set(done.commons_title.dropna().astype(str))


def append_log(rows: list[dict]) -> None:
    extra = pd.DataFrame(rows)
    current = pd.read_csv(LOG_CSV) if LOG_CSV.exists() else pd.DataFrame()
    combined = pd.concat([current, extra], ignore_index=True) if len(current) else extra
    combined.to_csv(LOG_CSV, index=False, encoding="utf-8-sig")


def category_titles(http: requests.Session, title: str, limit: int = 40) -> list[str]:
    titles = []
    token = None
    while len(titles) < limit:
        params = {
            "list": "categorymembers",
            "cmtitle": title,
            "cmtype": "file",
            "cmlimit": min(50, limit - len(titles)),
        }
        if token:
            params["cmcontinue"] = token
        data = api_get(http, params)
        time.sleep(0.6)
        if "error" in data and "query" not in data:
            break
        members = (data.get("query") or {}).get("categorymembers") or []
        titles.extend(item["title"] for item in members if item.get("title"))
        token = (data.get("continue") or {}).get("cmcontinue")
        if not token:
            break
    return titles


def search_titles(http: requests.Session, query: str, limit: int = 20) -> list[str]:
    data = api_get(http, {
        "list": "search",
        "srsearch": query,
        "srnamespace": 6,
        "srlimit": limit,
    })
    time.sleep(0.6)
    hits = (data.get("query") or {}).get("search") or []
    return [f"File:{item['title']}" if not str(item["title"]).startswith("File:") else item["title"] for item in hits]


def imageinfo_batch(http: requests.Session, titles: list[str]) -> list[dict]:
    pages = []
    for start in range(0, len(titles), 20):
        chunk = titles[start:start + 20]
        data = api_get(http, {
            "titles": "|".join(chunk),
            "prop": "imageinfo",
            "iiprop": "url|size|mime|extmetadata",
            "iiurlwidth": THUMB,
        })
        time.sleep(0.6)
        for page in ((data.get("query") or {}).get("pages") or {}).values():
            pages.append(page)
    return pages


def save_thumb(http: requests.Session, info: dict) -> dict:
    thumb = info.get("thumburl")
    if not thumb:
        return {"outcome": "thumbnail_unavailable", "detail": "no thumburl"}
    time.sleep(PAUSE)
    response = http.get(thumb, timeout=90)
    response.raise_for_status()
    content = response.content
    image = Image.open(io.BytesIO(content))
    image.verify()
    image = Image.open(io.BytesIO(content))
    if min(image.size) < 280:
        return {"outcome": "skipped_small", "detail": f"{image.size[0]}x{image.size[1]}"}
    digest = hashlib.sha256(content).hexdigest()
    ext = {"JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp"}.get(image.format or "", ".jpg")
    path = DOWNLOAD_DIR / f"{digest[:16]}{ext}"
    if not path.exists():
        path.write_bytes(content)
    return {
        "outcome": "downloaded",
        "detail": f"saved {THUMB}px Commons thumbnail; original URL kept; not relabeled into the training split",
        "local_path": str(path.relative_to(OUTPUT_DIR)).replace("\\", "/"),
        "sha256": digest,
        "phash": str(imagehash.phash(image.convert("RGB"))),
        "saved_width": image.size[0],
        "saved_height": image.size[1],
        "pixel_fidelity": "wikimedia_thumbnail_1280",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--focus", choices=["all", "weak"], default="all")
    parser.add_argument("--max-new", type=int, default=MAX_NEW)
    args = parser.parse_args()
    max_new = args.max_new
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    http = session()
    seen = load_seen()
    queue: list[tuple[str, str, str, bool]] = []
    loose = {"Category:Sejnane", "Category:Handicrafts of Tunisia"}
    weak_categories = {
        "Category:Pottery of Tunisia",
        "Category:Sejnane",
        "Category:Handicrafts of Tunisia",
    }
    weak_queries = {
        "babouche Tunisie", "poterie Guellala", "poterie Nabeul", "zellige Tunisie",
        "vannerie Nabeul", "couffin Tunisie", "cuivre Tunis souk", "dinanderie Tunis",
        "bois olivier Sfax", "mergoum Tunisie", "margoum Gabès",
    }
    if args.focus == "all":
        for title, category, subcategory in CATEGORIES:
            for file_title in category_titles(http, title):
                queue.append((file_title, category, subcategory, title not in loose))
        for query, category, subcategory in SEARCHES:
            for file_title in search_titles(http, query):
                queue.append((file_title, category, subcategory, False))
    else:
        for query, category, subcategory in SEARCHES:
            if query not in weak_queries:
                continue
            for file_title in search_titles(http, query, limit=30):
                queue.append((file_title, category, subcategory, False))
        for title, category, subcategory in CATEGORIES:
            if title not in weak_categories:
                continue
            for file_title in category_titles(http, title, limit=30):
                queue.append((file_title, category, subcategory, title not in loose))

    unique = []
    queued_titles = set()
    for item in queue:
        if item[0] in seen or item[0] in queued_titles:
            continue
        queued_titles.add(item[0])
        unique.append(item)

    pages = {page.get("title"): page for page in imageinfo_batch(http, [item[0] for item in unique])}
    saved = 0
    batch: list[dict] = []
    for file_title, category, subcategory, trusted in unique:
        if saved >= max_new:
            batch.append({
                "retrieved": TODAY,
                "query": "scrape_commons_enrich",
                "commons_title": file_title,
                "outcome": "queued_over_global_cap",
                "detail": f"cap {max_new}",
                "proposed_category": category,
                "proposed_subcategory": subcategory,
                "annotation_status": "needs_review",
            })
            continue
        page = pages.get(file_title) or {}
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        short = meta_value(meta, "LicenseShortName")
        lic = license_class(short)
        category, subcategory = refine_label(file_title, category, subcategory)
        base = {
            "retrieved": TODAY,
            "query": "scrape_commons_enrich",
            "commons_title": file_title,
            "source_page": info.get("descriptionurl"),
            "creator": meta_value(meta, "Artist")[:300],
            "license_short_name": short,
            "license_class": lic,
            "credit": meta_value(meta, "Credit")[:300],
            "proposed_category": category,
            "proposed_subcategory": subcategory,
            "mime": info.get("mime"),
            "width": info.get("width"),
            "height": info.get("height"),
            "byte_size": info.get("size"),
            "original_url": info.get("url"),
            "annotation_status": "needs_review",
            "tunisia_mentioned": trusted or "tunis" in file_title.lower(),
        }
        if not lic:
            base.update({"outcome": "skipped_license", "detail": short or "missing license"})
        elif not str(info.get("mime", "")).startswith("image/"):
            base.update({"outcome": "skipped_not_still_image", "detail": info.get("mime")})
        elif not title_ok(file_title, trusted):
            base.update({"outcome": "queued_uncertain_attribution", "detail": "title is not a craft term and the category is not trusted"})
        else:
            try:
                base.update(save_thumb(http, info))
                if base.get("outcome") == "downloaded":
                    saved += 1
            except Exception as exc:  # noqa: BLE001
                base.update({"outcome": "thumbnail_error", "detail": str(exc)[:300]})
        batch.append(base)
        if len(batch) >= 10:
            append_log(batch)
            batch = []
            print(f"saved {saved}", flush=True)
    if batch:
        append_log(batch)

    log = pd.read_csv(LOG_CSV)
    fresh = log[(log["query"] == "scrape_commons_enrich") & (log.outcome == "downloaded")]
    fresh.to_csv(CANDIDATES_CSV, index=False, encoding="utf-8-sig")
    counts = log[log["query"] == "scrape_commons_enrich"].outcome.value_counts().to_dict() if "outcome" in log.columns else {}
    lines = [
        "# Commons enrichment run",
        "",
        f"Date: {TODAY}",
        "",
        "Source: Wikimedia Commons API. Licenses kept: public domain, CC0, CC BY, CC BY-SA.",
        "Files are 1280-pixel thumbnails when that is what Commons served. They are marked needs_review and were not added to local_train.csv.",
        "",
        f"New files downloaded in this run: {len(fresh)}",
        "",
        "## Outcomes for this run",
        "",
    ]
    for key, value in sorted(counts.items()):
        lines.append(f"- {key}: {value}")
    if len(fresh):
        lines += ["", "## By proposed category", ""]
        for name, count in fresh.proposed_category.value_counts().items():
            lines.append(f"- {name}: {count}")
    lines += [
        "",
        "Candidate table: `processed/commons_new_candidates.csv`.",
        "Look at each file before using it as a training label.",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")
    print(f"downloaded_this_run {len(fresh)}")
    print(counts)


if __name__ == "__main__":
    main()
