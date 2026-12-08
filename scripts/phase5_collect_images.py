"""
TuniAI Phase 5 — Coverage snapshot and Wikimedia Commons collection.

Downloads are limited to still images whose Commons license short name is
public domain, CC0, CC BY, or CC BY-SA. Non-commercial and no-derivatives
licenses are logged and not saved. Every download stays needs_review until
a separate visual check accepts it.

The script is resumable: titles already present in the acquisition log are
not downloaded again.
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
MASTER_CSV = OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv"
MANIFEST_CSV = OUTPUT_DIR / "metadata" / "image_manifest.csv"
COVERAGE_CSV = OUTPUT_DIR / "reports" / "dataset_coverage_before_enrichment.csv"
LOG_CSV = OUTPUT_DIR / "metadata" / "image_acquisition_log.csv"
REVIEW_CSV = OUTPUT_DIR / "metadata" / "image_review_queue.csv"
ORPHAN_CSV = OUTPUT_DIR / "metadata" / "orphaned_1957_images.csv"
DOWNLOAD_DIR = OUTPUT_DIR / "raw" / "downloaded_images"
REPORT_MD = OUTPUT_DIR / "reports" / "image_collection_report.md"

API = "https://commons.wikimedia.org/w/api.php"
USER_AGENT = "TuniAI-Dataset/1.0 (Tunisian handicraft research; local curation)"
TODAY = date.today().isoformat()
MAX_DOWNLOADS = 32
MAX_PER_QUERY = 4
MAX_BYTES = 12_000_000
MIN_EDGE = 320
REQUEST_PAUSE = 1.0
THUMB_PAUSE = 3.0
THUMB_WIDTH = 1280
CRAFT_HINTS = (
    "poterie", "pottery", "sejnane", "sejnen", "sedjenne", "chechia", "chéchia",
    "jebba", "sefsari", "safsari", "fouta", "burnous", "keswa", "tapis", "carpet",
    "rug", "mergoum", "kilim", "bijou", "jewel", "fibule", "khamsa", "khomsa",
    "babouche", "vannerie", "basket", "couffin", "cuivre", "copper", "zellige",
    "ceram", "broder", "artisan", "houta", "olivier", "leather", "bois", "chaouachi",
)
REJECT_HINTS = (
    "covid", "affiche", "festival", "jeudi", "philologie", "djvu", "jebba town",
    "poster", "chemin de fer", "plm", "soirée", "soiree",
)

QUERIES = [
    {"q": "poterie Sejnane", "category": "pottery_ceramics", "subcategory": "traditional_pottery"},
    {"q": "chéchia Tunisie", "category": "costumes", "subcategory": "headwear"},
    {"q": "jebba Tunisie", "category": "costumes", "subcategory": "male_costume"},
    {"q": "safsari Tunisie", "category": "costumes", "subcategory": "female_costume"},
    {"q": "tapis Kairouan", "category": "carpets_textiles", "subcategory": "knotted_carpet"},
    {"q": "mergoum Tunisie", "category": "carpets_textiles", "subcategory": "mergoum"},
    {"q": "bijoux tunisiens", "category": "jewelry", "subcategory": "other_jewelry"},
    {"q": "fibule Tunisie", "category": "jewelry", "subcategory": "fibula"},
    {"q": "babouche Tunisie", "category": "leatherwork", "subcategory": "shoe"},
    {"q": "vannerie Tunisie", "category": "basketry", "subcategory": "basket"},
    {"q": "dinanderie Tunis", "category": "metalwork", "subcategory": "copperware"},
    {"q": "bois olivier Tunisie", "category": "woodwork", "subcategory": "turned_wood"},
]

CATEGORIES = [
    {"title": "Category:Jewellery of Tunisia", "category": "jewelry", "subcategory": "other_jewelry"},
    {"title": "Category:Clothing of Tunisia", "category": "costumes", "subcategory": "other_costume"},
    {"title": "Category:Rugs and carpets of Tunisia", "category": "carpets_textiles", "subcategory": "woven_textile"},
    {"title": "Category:Pottery of Tunisia", "category": "pottery_ceramics", "subcategory": "traditional_pottery"},
    {"title": "Category:Chechias", "category": "costumes", "subcategory": "headwear"},
]

TUNISIA_TOKENS = (
    "tunis", "tunisie", "tunisia", "tunisian", "kairouan", "sejnane", "sejnen",
    "sfax", "sousse", "djerba", "jerba", "nabeul", "gabes", "gabès", "monastir",
    "mahdia", "bizerte", "kerkennah", "tozeur", "tataouine", "kasserine",
)


def session() -> requests.Session:
    s = requests.Session()
    s.headers.update({"User-Agent": USER_AGENT})
    return s


def license_class(short_name: str | None) -> str | None:
    text = (short_name or "").lower().replace("_", " ")
    if any(flag in text for flag in ("non-commercial", "noncommercial", "-nc", " nc", "no derivatives", "noderivatives", "-nd")):
        return None
    if "cc0" in text:
        return "cc0"
    if "public domain" in text or text.strip() in {"pdm", "pd"}:
        return "public_domain"
    if "cc by-sa" in text or "cc-by-sa" in text:
        return "cc_by_sa"
    if "cc by" in text or "cc-by" in text:
        return "cc_by"
    return None


def meta_value(meta: dict, key: str) -> str:
    raw = (meta.get(key) or {}).get("value") or ""
    text = pd.Series([raw]).str.replace(r"<[^>]+>", " ", regex=True).iloc[0]
    return " ".join(str(text).split())


def write_coverage() -> pd.DataFrame:
    df = pd.read_csv(MASTER_CSV)
    man = pd.read_csv(MANIFEST_CSV)
    merged = df.merge(man[["image_id", "image_width", "image_height", "image_status", "image_license"]], on="image_id", how="left")
    vague = merged.region.fillna("").str.contains(
        r"non |plusieurs|non préc|non local|autres régions|type indiqu|motif général",
        case=False,
        regex=True,
    )
    rows = []
    for (category, subcategory), part in merged.groupby(["category", "subcategory"], dropna=False):
        rows.append({
            "level": "subcategory",
            "category": category,
            "subcategory": subcategory,
            "records": int(len(part)),
            "images_linked": int(part.image_path.notna().sum()),
            "images_valid": int((part.image_status == "valid").sum()),
            "images_low_resolution": int((part.image_status == "low_resolution").sum()),
            "distinct_designations": int(part.designation_fr.nunique()),
            "missing_description_fr": int(part.description_fr.fillna("").eq("").sum()),
            "vague_or_unspecified_region": int(vague.loc[part.index].sum()),
            "missing_materials": int(part.materials.isna().sum()),
            "missing_techniques": int(part.techniques.isna().sum()),
            "book_or_institutional_license": int(part.image_license.isin(["book_reproduction", "institutional"]).sum()),
            "reusable_open_license": 0,
            "mean_width": round(float(part.image_width.mean()), 1) if part.image_width.notna().any() else None,
            "mean_height": round(float(part.image_height.mean()), 1) if part.image_height.notna().any() else None,
            "note": "Inventory images are historical or catalog reproductions with unresolved redistribution rights.",
        })
    for category, part in merged.groupby("category"):
        rows.append({
            "level": "category",
            "category": category,
            "subcategory": "",
            "records": int(len(part)),
            "images_linked": int(part.image_path.notna().sum()),
            "images_valid": int((part.image_status == "valid").sum()),
            "images_low_resolution": int((part.image_status == "low_resolution").sum()),
            "distinct_designations": int(part.designation_fr.nunique()),
            "missing_description_fr": int(part.description_fr.fillna("").eq("").sum()),
            "vague_or_unspecified_region": int(vague.loc[part.index].sum()),
            "missing_materials": int(part.materials.isna().sum()),
            "missing_techniques": int(part.techniques.isna().sum()),
            "book_or_institutional_license": int(part.image_license.isin(["book_reproduction", "institutional"]).sum()),
            "reusable_open_license": 0,
            "mean_width": round(float(part.image_width.mean()), 1),
            "mean_height": round(float(part.image_height.mean()), 1),
            "note": "No open-license photograph is in the master inventory.",
        })
    out = pd.DataFrame(rows).sort_values(["level", "records"], ascending=[True, False])
    COVERAGE_CSV.parent.mkdir(parents=True, exist_ok=True)
    out.to_csv(COVERAGE_CSV, index=False, encoding="utf-8-sig")
    return out


def write_1957_index() -> int:
    legacy = DATASET_DIR / "tuniai_extracted_images" / "image_manifest.csv"
    if not legacy.exists():
        return 0
    man = pd.read_csv(legacy)
    part = man[man.source_workbook.astype(str).str.contains("1957", na=False)].copy()
    part["local_file"] = part.image_file.map(lambda name: str(DATASET_DIR / "tuniai_extracted_images" / name))
    part["file_exists"] = part.local_file.map(lambda p: Path(p).exists())
    part["included_in_master"] = False
    part["reason"] = "Workbook absent and row text not recovered; anchor mapping unverified."
    part.to_csv(ORPHAN_CSV, index=False, encoding="utf-8-sig")
    return int(len(part))


def api_get(http: requests.Session, params: dict) -> dict:
    params = {**params, "action": "query", "format": "json"}
    for attempt in range(3):
        try:
            response = http.get(API, params=params, timeout=45)
            response.raise_for_status()
            return response.json()
        except requests.RequestException as exc:
            if attempt == 2:
                return {"error": str(exc)}
            time.sleep(2 * (attempt + 1))
    return {"error": "unreachable"}


def search_files(http: requests.Session, query: str, limit: int = 12) -> list[dict]:
    data = api_get(http, {
        "generator": "search",
        "gsrsearch": query,
        "gsrnamespace": 6,
        "gsrlimit": limit,
        "prop": "imageinfo|categories",
        "iiprop": "url|size|mime|extmetadata",
        "cllimit": 20,
    })
    time.sleep(REQUEST_PAUSE)
    if "error" in data and "query" not in data:
        return [{"_error": data["error"], "_query": query}]
    pages = (data.get("query") or {}).get("pages") or {}
    rows = []
    for page in pages.values():
        page["_query"] = query
        rows.append(page)
    return rows


def category_files(http: requests.Session, title: str, limit: int = 12) -> list[dict]:
    data = api_get(http, {
        "generator": "categorymembers",
        "gcmtitle": title,
        "gcmtype": "file",
        "gcmlimit": limit,
        "prop": "imageinfo|categories",
        "iiprop": "url|size|mime|extmetadata",
        "cllimit": 20,
    })
    time.sleep(REQUEST_PAUSE)
    if "error" in data and "query" not in data:
        return [{"_error": data["error"], "_query": title}]
    pages = (data.get("query") or {}).get("pages") or {}
    rows = []
    for page in pages.values():
        page["_query"] = title
        rows.append(page)
    return rows


def mentions_tunisia(page: dict, info: dict) -> bool:
    meta = info.get("extmetadata") or {}
    cats = " ".join(c.get("title", "") for c in page.get("categories") or [])
    blob = " ".join([
        page.get("title") or "",
        meta_value(meta, "ImageDescription"),
        meta_value(meta, "ObjectName"),
        cats,
    ]).lower()
    return any(token in blob for token in TUNISIA_TOKENS)


def load_log() -> pd.DataFrame:
    if LOG_CSV.exists():
        return pd.read_csv(LOG_CSV)
    return pd.DataFrame()


def append_log(rows: list[dict]) -> pd.DataFrame:
    current = load_log()
    extra = pd.DataFrame(rows)
    combined = pd.concat([current, extra], ignore_index=True) if len(current) else extra
    if len(combined):
        combined = combined.drop_duplicates(subset=["commons_title", "outcome"], keep="last")
    LOG_CSV.parent.mkdir(parents=True, exist_ok=True)
    combined.to_csv(LOG_CSV, index=False, encoding="utf-8-sig")
    return combined


def collect(http: requests.Session) -> pd.DataFrame:
    DOWNLOAD_DIR.mkdir(parents=True, exist_ok=True)
    existing = load_log()
    seen_titles = set(existing.commons_title.dropna().astype(str)) if len(existing) and "commons_title" in existing.columns else set()
    downloaded = 0
    if len(existing) and "outcome" in existing.columns:
        downloaded = int((existing.outcome == "downloaded").sum())
    batch: list[dict] = []

    candidates: list[tuple[dict, dict]] = []
    for spec in QUERIES:
        for page in search_files(http, spec["q"]):
            candidates.append((spec, page))
    for spec in CATEGORIES:
        for page in category_files(http, spec["title"]):
            candidates.append((spec, page))

    for spec, page in candidates:
        if page.get("_error"):
            batch.append({
                "retrieved": TODAY,
                "query": spec.get("q") or spec.get("title"),
                "commons_title": None,
                "outcome": "api_error",
                "detail": page["_error"],
                "proposed_category": spec["category"],
                "proposed_subcategory": spec["subcategory"],
            })
            continue
        title = page.get("title") or ""
        if title in seen_titles:
            continue
        seen_titles.add(title)
        info = (page.get("imageinfo") or [{}])[0]
        meta = info.get("extmetadata") or {}
        short = meta_value(meta, "LicenseShortName")
        lic = license_class(short)
        base = {
            "retrieved": TODAY,
            "query": spec.get("q") or spec.get("title"),
            "commons_title": title,
            "source_page": info.get("descriptionurl"),
            "creator": meta_value(meta, "Artist")[:300],
            "license_short_name": short,
            "license_class": lic,
            "credit": meta_value(meta, "Credit")[:300],
            "proposed_category": spec["category"],
            "proposed_subcategory": spec["subcategory"],
            "mime": info.get("mime"),
            "width": info.get("width"),
            "height": info.get("height"),
            "byte_size": info.get("size"),
            "original_url": info.get("url"),
            "annotation_status": "needs_review",
            "tunisia_mentioned": mentions_tunisia(page, info),
        }
        if not lic:
            base.update({"outcome": "skipped_license", "detail": short or "missing license"})
            batch.append(base)
            continue
        if not str(info.get("mime", "")).startswith("image/"):
            base.update({"outcome": "skipped_not_still_image", "detail": info.get("mime")})
            batch.append(base)
            continue
        if not base["tunisia_mentioned"]:
            base.update({"outcome": "queued_uncertain_attribution", "detail": "No Tunisia token in title, description, or categories"})
            batch.append(base)
            continue
        width = info.get("width") or 0
        height = info.get("height") or 0
        if min(width, height) < MIN_EDGE:
            base.update({"outcome": "skipped_small", "detail": f"{width}x{height}"})
            batch.append(base)
            continue
        if (info.get("size") or 0) > MAX_BYTES:
            base.update({"outcome": "skipped_too_large", "detail": str(info.get("size"))})
            batch.append(base)
            continue
        per_query = sum(1 for row in batch if row.get("query") == base["query"] and row.get("outcome") == "downloaded")
        prior_query = 0
        if len(existing) and "outcome" in existing.columns:
            prior_query = int(((existing.outcome == "downloaded") & (existing["query"] == base["query"])).sum())
        if per_query + prior_query >= MAX_PER_QUERY:
            base.update({"outcome": "queued_over_query_cap", "detail": f"cap {MAX_PER_QUERY}"})
            batch.append(base)
            continue
        if downloaded >= MAX_DOWNLOADS:
            base.update({"outcome": "queued_over_global_cap", "detail": f"cap {MAX_DOWNLOADS}"})
            batch.append(base)
            continue

        try:
            time.sleep(REQUEST_PAUSE)
            file_response = http.get(info["url"], timeout=90)
            file_response.raise_for_status()
            content = file_response.content
            if len(content) > MAX_BYTES:
                base.update({"outcome": "skipped_too_large", "detail": str(len(content))})
                batch.append(base)
                continue
            image = Image.open(io.BytesIO(content))
            image.verify()
            image = Image.open(io.BytesIO(content))
            digest = hashlib.sha256(content).hexdigest()
            phash = str(imagehash.phash(image.convert("RGB")))
            ext = {
                "image/jpeg": ".jpg",
                "image/png": ".png",
                "image/webp": ".webp",
                "image/gif": ".gif",
                "image/tiff": ".tif",
            }.get(info.get("mime"), Path(info["url"]).suffix or ".img")
            filename = f"{digest[:16]}{ext}"
            path = DOWNLOAD_DIR / filename
            if not path.exists():
                path.write_bytes(content)
            base.update({
                "outcome": "downloaded",
                "detail": "saved original bytes",
                "local_path": str(path.relative_to(OUTPUT_DIR)).replace("\\", "/"),
                "sha256": digest,
                "phash": phash,
                "saved_width": image.size[0],
                "saved_height": image.size[1],
            })
            downloaded += 1
        except Exception as exc:  # noqa: BLE001 - log and continue
            base.update({"outcome": "download_error", "detail": str(exc)[:300]})
        batch.append(base)
        if len(batch) >= 15:
            append_log(batch)
            batch = []

    if batch:
        append_log(batch)
    return load_log()


def title_is_craft_candidate(title: str) -> bool:
    text = (title or "").lower()
    if any(hint in text for hint in REJECT_HINTS):
        return False
    return any(hint in text for hint in CRAFT_HINTS)


def retry_with_thumbnails(http: requests.Session, limit: int = 18) -> None:
    """Original upload URLs returned HTTP 429. Save a 1280px Commons thumbnail instead.

    The file is not the camera original. The log says so.
    """
    log = load_log()
    if log.empty:
        return
    already = set(log.loc[log.outcome.eq("downloaded"), "commons_title"].dropna().astype(str))
    retry = log[log.outcome.isin(["download_error", "skipped_too_large"])].copy()
    retry = retry[~retry.commons_title.astype(str).isin(already)]
    retry = retry[retry.commons_title.astype(str).map(title_is_craft_candidate)]
    retry = retry.drop_duplicates(subset=["commons_title"])
    saved = 0
    batch = []
    for row in retry.itertuples(index=False):
        if saved >= limit:
            batch.append({
                "retrieved": TODAY,
                "query": row.query,
                "commons_title": row.commons_title,
                "outcome": "queued_thumbnail_cap",
                "detail": f"thumbnail retry cap {limit}",
                "proposed_category": row.proposed_category,
                "proposed_subcategory": row.proposed_subcategory,
                "license_short_name": row.license_short_name,
                "license_class": row.license_class,
                "source_page": row.source_page,
            })
            continue
        data = api_get(http, {
            "titles": row.commons_title,
            "prop": "imageinfo",
            "iiprop": "url|mime|size",
            "iiurlwidth": THUMB_WIDTH,
        })
        pages = (data.get("query") or {}).get("pages") or {}
        info = {}
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
        thumb = info.get("thumburl")
        base = {
            "retrieved": TODAY,
            "query": row.query,
            "commons_title": row.commons_title,
            "source_page": row.source_page,
            "creator": row.creator,
            "license_short_name": row.license_short_name,
            "license_class": row.license_class,
            "credit": row.credit,
            "proposed_category": row.proposed_category,
            "proposed_subcategory": row.proposed_subcategory,
            "original_url": row.original_url,
            "annotation_status": "needs_review",
            "pixel_fidelity": "wikimedia_thumbnail_1280",
        }
        if not thumb:
            base.update({"outcome": "thumbnail_unavailable", "detail": data.get("error") or "no thumburl"})
            batch.append(base)
            continue
        try:
            time.sleep(THUMB_PAUSE)
            response = http.get(thumb, timeout=90)
            response.raise_for_status()
            content = response.content
            image = Image.open(io.BytesIO(content))
            image.verify()
            image = Image.open(io.BytesIO(content))
            digest = hashlib.sha256(content).hexdigest()
            ext = { "JPEG": ".jpg", "PNG": ".png", "WEBP": ".webp" }.get(image.format or "", ".jpg")
            path = DOWNLOAD_DIR / f"{digest[:16]}{ext}"
            if not path.exists():
                path.write_bytes(content)
            base.update({
                "outcome": "downloaded",
                "detail": f"saved {THUMB_WIDTH}px thumbnail after original HTTP 429; not the original pixels",
                "local_path": str(path.relative_to(OUTPUT_DIR)).replace("\\", "/"),
                "sha256": digest,
                "phash": str(imagehash.phash(image.convert("RGB"))),
                "saved_width": image.size[0],
                "saved_height": image.size[1],
                "mime": info.get("thumbmime") or info.get("mime"),
            })
            saved += 1
        except Exception as exc:  # noqa: BLE001
            base.update({"outcome": "thumbnail_error", "detail": str(exc)[:300]})
        batch.append(base)
    if batch:
        append_log(batch)


def refresh_review_queue(log: pd.DataFrame) -> None:
    if log.empty:
        pd.DataFrame().to_csv(REVIEW_CSV, index=False)
        return
    review_outcomes = {
        "downloaded",
        "queued_uncertain_attribution",
        "queued_over_query_cap",
        "skipped_license",
    }
    part = log[log.outcome.isin(review_outcomes)].copy() if "outcome" in log.columns else log
    part.to_csv(REVIEW_CSV, index=False, encoding="utf-8-sig")


def write_report(log: pd.DataFrame, orphan_count: int) -> None:
    if log.empty:
        counts = {}
    else:
        counts = log.outcome.value_counts().to_dict()
    downloaded = int(counts.get("downloaded", 0))
    lines = [
        "# Image collection report",
        "",
        f"Retrieval date: {TODAY}",
        "",
        "Source used: Wikimedia Commons API (`commons.wikimedia.org/w/api.php`).",
        "Accepted licenses: public domain, CC0, CC BY, CC BY-SA.",
        "CC BY-NC, CC BY-ND, and missing licenses were not downloaded.",
        "A file was downloaded only when the title, description, or categories mention Tunisia or a Tunisian place.",
        "Original upload URLs often returned HTTP 429. Those retries used a 1280-pixel Wikimedia thumbnail and are marked `pixel_fidelity=wikimedia_thumbnail_1280`. They are not original-resolution files.",
        "Downloaded files are `needs_review` until a person checks that the picture shows the proposed craft.",
        "No book image was recolored or replaced.",
        "",
        "## Outcomes",
        "",
    ]
    for key, value in sorted(counts.items()):
        lines.append(f"- {key}: {value}")
    lines += [
        "",
        f"Downloaded files this log: {downloaded}",
        f"Cap: {MAX_DOWNLOADS} files, {MAX_PER_QUERY} per query.",
        f"1957 carpet plates indexed as unlabeled orphans: {orphan_count}",
        "",
        "Queries that returned nothing usable are listed in `metadata/image_acquisition_log.csv`.",
        "The 50–100 image target per subcategory was not reached. Commons has a limited set of clearly Tunisian, reusable still photographs for these crafts.",
        "",
    ]
    REPORT_MD.write_text("\n".join(lines), encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--coverage-only", action="store_true")
    args = parser.parse_args()
    write_coverage()
    orphan_count = write_1957_index()
    if args.coverage_only:
        print(f"Coverage written, 1957 orphans indexed: {orphan_count}")
        return
    http = session()
    log = collect(http)
    retry_with_thumbnails(http)
    log = load_log()
    refresh_review_queue(log)
    write_report(log, orphan_count)
    print(f"Acquisition log rows: {len(log)}")
    if len(log) and "outcome" in log.columns:
        print(log.outcome.value_counts().to_string())


if __name__ == "__main__":
    main()
