"""Targeted open-license collection for the five weak craft categories.

Craft names come from the inventory rows listed in CRAFTS. A download is kept
only when the file title or description names that object and a Tunisian place,
the license is public domain, CC0, CC BY, or CC BY-SA, and the frame is not an
exact duplicate of a file already saved.

New files go to raw/targeted_weak_candidates/. They are not added to
final_train.csv, final_val.csv, final_test.csv, or real_world_test.csv.
human_verified stays false.
"""

from __future__ import annotations

import hashlib
import io
import time
from datetime import date
from pathlib import Path

import imagehash
import pandas as pd
import requests
from PIL import Image, ImageDraw, ImageFont

import importlib.util

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
OUT_DIR = DATASET / "raw" / "targeted_weak_candidates"
CANDIDATES = DATASET / "processed" / "targeted_weak_candidates.csv"
LOG_CSV = DATASET / "metadata" / "targeted_acquisition_log.csv"
TYPES_CSV = DATASET / "metadata" / "weak_craft_types.csv"
OLD_LOG = DATASET / "metadata" / "image_acquisition_log.csv"
SHEETS = DATASET / "reports" / "targeted_contact_sheets"
TODAY = date.today().isoformat()
PER_TYPE = 8
PER_CATEGORY = 40
PAUSE = 1.2

SPEC = importlib.util.spec_from_file_location("scrape", ROOT / "scripts" / "scrape_commons_enrich.py")
scrape = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scrape)

# inventory_ids are the rows that justify the object name. Queries are
# spellings of that same name, not new craft types.
CRAFTS = [
    {"craft_type": "bol_olivier", "category": "woodwork", "subcategory": "turned_wood", "inventory_ids": "TC0149",
     "object_tokens": ("bol", "bowl", "صحن", "olive", "olivier", "زيتون"),
     "queries": ["bol bois olivier Tunisie filetype:bitmap", "olive wood bowl Tunisia filetype:bitmap", "olive wood Sfax filetype:bitmap", "bois olivier Sfax artisan filetype:bitmap"]},
    {"craft_type": "mortier_bois", "category": "woodwork", "subcategory": "domestic_utensil", "inventory_ids": "TC0150",
     "object_tokens": ("mortier", "pilon", "mortar", "pestle", "مهراس"),
     "queries": ["mortier bois Tunisie", "wooden mortar Tunisia", "مهراس خشب تونس"]},
    {"craft_type": "coffre_bois", "category": "woodwork", "subcategory": "furniture", "inventory_ids": "TC0152",
     "object_tokens": ("coffre", "chest", "صندوق"),
     "queries": ["coffre bois sculpté Tunis filetype:bitmap", "carved chest Tunis medina filetype:bitmap", "wooden chest Tunisia filetype:bitmap"]},
    {"craft_type": "moucharabieh", "category": "woodwork", "subcategory": "carved_wood", "inventory_ids": "TC0154",
     "object_tokens": ("moucharabieh", "mashrabiya", "mashrabiyya", "claustra", "مشربية"),
     "queries": ["moucharabieh Tunis filetype:bitmap", "mashrabiya Tunis filetype:bitmap", "intitle:moucharabieh Tunisie"]},
    {"craft_type": "porte_bois", "category": "woodwork", "subcategory": "carved_wood", "inventory_ids": "TC0153",
     "object_tokens": ("porte", "door", "باب"),
     "queries": ["porte sculptée médina Tunis filetype:bitmap", "carved door Tunis medina filetype:bitmap", "intitle:porte bois Tunis"]},
    {"craft_type": "babouche", "category": "leatherwork", "subcategory": "shoe", "inventory_ids": "TC0160",
     "object_tokens": ("babouche", "balgha", "belgha", "slipper", "بلغة"),
     "queries": ["babouche Tunis filetype:bitmap", "balgha Tunisie filetype:bitmap", "intitle:babouche Tunisie", "intitle:balgha Tunis"]},
    {"craft_type": "sac_cuir", "category": "leatherwork", "subcategory": "bag", "inventory_ids": "TC0156;TC0157",
     "object_tokens": ("sac", "pochette", "bag", "maroquin", "حقيبة"),
     "queries": ["sac cuir Tunis", "maroquinerie Tunis", "leather bag Tunisia"]},
    {"craft_type": "selle", "category": "leatherwork", "subcategory": "saddle", "inventory_ids": "TC0158",
     "object_tokens": ("selle", "saddle", "سرج"),
     "queries": ["selle cuir Tunisie", "leather saddle Tunisia", "سرج تونسي"]},
    {"craft_type": "reliure", "category": "leatherwork", "subcategory": "other_leather", "inventory_ids": "TC0161",
     "object_tokens": ("reliure", "binding", "تجليد", "coran", "quran", "mushaf"),
     "queries": ["reliure cuir Kairouan", "Quran binding Kairouan leather", "تجليد قيروان"]},
    {"craft_type": "plateau_cuivre", "category": "metalwork", "subcategory": "copperware", "inventory_ids": "TC0194",
     "object_tokens": ("plateau", "tray", "صينية", "siniya"),
     "queries": ["plateau cuivre Tunis filetype:bitmap", "copper tray Tunisia filetype:bitmap", "intitle:plateau cuivre Tunisie"]},
    {"craft_type": "theiere_cuivre", "category": "metalwork", "subcategory": "copperware", "inventory_ids": "TC0195;TC0196",
     "object_tokens": ("théière", "theiere", "cafetière", "cafetiere", "teapot", "kettle", "إبريق"),
     "queries": ["théière cuivre Tunisie", "copper teapot Tunisia", "إبريق نحاس تونس"]},
    {"craft_type": "mabkhara", "category": "metalwork", "subcategory": "copperware", "inventory_ids": "TC0197",
     "object_tokens": ("mabkhara", "encens", "incense", "مبخرة"),
     "queries": ["mabkhara Tunisie", "brûle parfum cuivre Tunis", "مبخرة تونس"]},
    {"craft_type": "lanterne", "category": "metalwork", "subcategory": "copperware", "inventory_ids": "TC0198",
     "object_tokens": ("lanterne", "lantern", "fanous", "فانوس"),
     "queries": ["lanterne cuivre Tunis", "metal lantern Tunis medina", "فانوس تونس"]},
    {"craft_type": "heurtoir", "category": "metalwork", "subcategory": "ironwork", "inventory_ids": "TC0201",
     "object_tokens": ("heurtoir", "knocker", "door knocker", "مقرعة"),
     "queries": ["heurtoir porte Tunis", "door knocker Tunis medina", "مقرعة باب تونس"]},
    {"craft_type": "poterie_sejnane", "category": "pottery_ceramics", "subcategory": "traditional_pottery", "inventory_ids": "TC0174;TC0175;TC0176",
     "object_tokens": ("sejnane", "sejnen", "سجنان", "poterie", "pottery", "فخار"),
     "queries": ["poterie Sejnane", "Sejnane pottery", "فخار سجنان", "Category:Sejnane"]},
    {"craft_type": "jarre_guellala", "category": "pottery_ceramics", "subcategory": "traditional_pottery", "inventory_ids": "TC0177;TC0183",
     "object_tokens": ("guellala", "gallala", "قلالة", "jarre", "jar", "amphora"),
     "queries": ["poterie Guellala", "jarre Guellala Djerba", "فخار قلالة"]},
    {"craft_type": "ceramique_nabeul", "category": "pottery_ceramics", "subcategory": "glazed_ceramic", "inventory_ids": "TC0178;TC0179",
     "object_tokens": ("nabeul", "نابل", "assiette", "plate", "céramique", "ceramique", "ceramic"),
     "queries": ["céramique Nabeul", "Nabeul pottery plate", "خزف نابل"]},
    {"craft_type": "gargoulette", "category": "pottery_ceramics", "subcategory": "traditional_pottery", "inventory_ids": "TC0180",
     "object_tokens": ("gargoulette", "gargoulette", "briq", "water jug", "قارورة"),
     "queries": ["gargoulette Tunisie", "clay water jug Tunisia", "قارورة فخار تونس"]},
    {"craft_type": "couffin", "category": "basketry", "subcategory": "basket", "inventory_ids": "TC0184",
     "object_tokens": ("couffin", "koffa", "qoffa", "قفة", "basket"),
     "queries": ["couffin Tunisie", "couffin Nabeul", "قفة تونسية"]},
    {"craft_type": "natte_halfa", "category": "basketry", "subcategory": "mat", "inventory_ids": "TC0185;TC0186;TC0190",
     "object_tokens": ("natte", "hsira", "halfa", "alfa", "mat", "حصيرة", "حلفاء"),
     "queries": ["natte halfa Nabeul", "hsira Tunisie", "حصيرة الحلفاء نابل"]},
    {"craft_type": "eventail_palmier", "category": "basketry", "subcategory": "fan", "inventory_ids": "TC0187",
     "object_tokens": ("éventail", "eventail", "fan", "palmier", "palm", "مروحة"),
     "queries": ["éventail palmier Tunisie", "palm fan Tunisia", "مروحة سعف تونس"]},
    {"craft_type": "scourtin", "category": "basketry", "subcategory": "basket", "inventory_ids": "TC0192",
     "object_tokens": ("scourtin", "scourtins"),
     "queries": ["scourtin Sfax", "scourtin olives Tunisie"]},
]

PLACES = (
    "tunis", "tunisia", "tunisie", "tunisian", "sfax", "sejnane", "sejnen", "guellala",
    "gallala", "djerba", "jerba", "nabeul", "kairouan", "qayrawan", "bizerte", "sousse",
    "mahdia", "monastir", "gabes", "gabès", "tozeur", "تونس", "سجنان", "قلالة", "نابل", "صفاقس", "القيروان",
)
HARD_REJECT = (
    "dinar", "banknote", "billet", "necropole", "nécropole", "pêche", "peche au",
    "people at work", "potières", "potieres", "potter in", "ceramist", "sellers of",
    "creator of", "golla",
)
SCENE_REJECT = (
    "logo", "enseigne", "poster", "affiche", "stamp", "timbre", "map", "carte de",
    "drapeau", "flag", "hotel", "plage", "beach", "covid", "football", "portrait of",
    "wikipedia", "shop sign", "boutique", "market street", "rue de", "street scene",
    "atelier", "workshop", "artisan at", "souk des", "souk du", "souk el",
)


def text_has(text: str, tokens: tuple[str, ...]) -> bool:
    folded = text.lower()
    return any(token.lower() in folded for token in tokens)


def acceptable(title: str, description: str, craft: dict) -> tuple[bool, str]:
    blob = f"{title} {description}"
    if text_has(title, HARD_REJECT) or text_has(description[:180], HARD_REJECT):
        return False, "not_an_object_photograph"
    if text_has(blob, SCENE_REJECT) and not text_has(title, craft["object_tokens"]):
        return False, "scene_or_non_object"
    if text_has(title, SCENE_REJECT):
        return False, "title_is_scene"
    if not text_has(blob, craft["object_tokens"]):
        return False, "object_not_named"
    tunisia_specific = {"sejnane", "sejnen", "guellala", "gallala", "سجنان", "قلالة"}
    if text_has(blob, tunisia_specific) or text_has(blob, PLACES):
        return True, "object_and_place"
    return False, "place_not_named"


def known_hashes() -> set[str]:
    found = set()
    for path in (OLD_LOG, LOG_CSV):
        if not path.exists():
            continue
        frame = pd.read_csv(path)
        if "sha256" in frame.columns:
            found.update(frame.sha256.dropna().astype(str))
    return found


def known_titles() -> set[str]:
    found = set()
    if OLD_LOG.exists():
        frame = pd.read_csv(OLD_LOG)
        if "commons_title" in frame.columns and "outcome" in frame.columns:
            found.update(frame.loc[frame.outcome.eq("downloaded"), "commons_title"].dropna().astype(str))
    if LOG_CSV.exists():
        frame = pd.read_csv(LOG_CSV)
        if "source_title" in frame.columns:
            found.update(frame.source_title.dropna().astype(str))
    return found


def save_image(http: requests.Session, url: str) -> dict:
    time.sleep(PAUSE)
    response = http.get(url, timeout=90)
    response.raise_for_status()
    content = response.content
    image = Image.open(io.BytesIO(content))
    image.verify()
    image = Image.open(io.BytesIO(content))
    if min(image.size) < 280:
        return {"outcome": "skipped_small", "detail": f"{image.size}"}
    digest = hashlib.sha256(content).hexdigest()
    ext = {".jpg": ".jpg", ".jpeg": ".jpg", ".png": ".png", ".webp": ".webp"}.get(Path(url.split("?")[0]).suffix.lower(), ".jpg")
    if image.format == "PNG":
        ext = ".png"
    path = OUT_DIR / f"{digest[:16]}{ext}"
    if not path.exists():
        path.write_bytes(content)
    return {
        "outcome": "downloaded",
        "local_path": str(path.relative_to(DATASET)).replace("\\", "/"),
        "sha256": digest,
        "phash": str(imagehash.phash(image.convert("RGB"))),
        "saved_width": image.size[0],
        "saved_height": image.size[1],
    }


def commons_candidates(http, craft, seen_titles) -> list[dict]:
    rows = []
    for query in craft["queries"]:
        if query.startswith("Category:"):
            titles = scrape.category_titles(http, query, limit=25)
        else:
            titles = scrape.search_titles(http, query, limit=15)
        pages = {page.get("title"): page for page in scrape.imageinfo_batch(http, titles)}
        for title in titles:
            if title in seen_titles:
                continue
            page = pages.get(title) or {}
            info = (page.get("imageinfo") or [{}])[0]
            meta = info.get("extmetadata") or {}
            description = scrape.meta_value(meta, "ImageDescription")
            ok, reason = acceptable(title, description, craft)
            short = scrape.meta_value(meta, "LicenseShortName")
            lic = scrape.license_class(short)
            creator = scrape.meta_value(meta, "Artist")[:300]
            credit = scrape.meta_value(meta, "Credit")[:300]
            base = {
                "retrieved": TODAY,
                "repository": "wikimedia_commons",
                "query": query,
                "craft_type": craft["craft_type"],
                "inventory_ids": craft["inventory_ids"],
                "proposed_category": craft["category"],
                "proposed_subcategory": craft["subcategory"],
                "object_name": craft["craft_type"],
                "source_title": title,
                "source_page": info.get("descriptionurl"),
                "creator": creator,
                "license_short_name": short,
                "license_class": lic or "",
                "attribution": credit or creator,
                "tunisia_evidence": reason,
                "description_excerpt": description[:400],
                "original_url": info.get("url") or "",
                "thumb_url": info.get("thumburl") or "",
                "annotation_status": "needs_review",
                "human_verified": False,
                "review_actor": "",
            }
            if not ok:
                base["outcome"] = "skipped_filter"
                base["detail"] = reason
                rows.append(base)
                seen_titles.add(title)
                continue
            if not lic or not str(info.get("mime", "")).startswith("image/"):
                base["outcome"] = "skipped_license"
                base["detail"] = short or info.get("mime") or "no license"
                rows.append(base)
                seen_titles.add(title)
                continue
            rows.append(base)
            seen_titles.add(title)
    return rows


def europeana_candidates(http, craft) -> list[dict]:
    rows = []
    for query in craft["queries"]:
        if query.startswith("Category:") or any("\u0600" <= ch <= "\u06ff" for ch in query):
            continue
        try:
            response = http.get(
                "https://api.europeana.eu/record/v2/search.json",
                params={
                    "wskey": "api2demo",
                    "query": query,
                    "reusability": "open",
                    "media": "true",
                    "qf": "TYPE:IMAGE",
                    "rows": 8,
                    "profile": "rich",
                },
                timeout=45,
            )
            time.sleep(PAUSE)
            if response.status_code != 200:
                rows.append({
                    "retrieved": TODAY, "repository": "europeana", "query": query,
                    "craft_type": craft["craft_type"], "outcome": "api_error",
                    "detail": f"HTTP {response.status_code}", "proposed_category": craft["category"],
                    "human_verified": False,
                })
                continue
            items = response.json().get("items") or []
        except requests.RequestException as exc:
            rows.append({
                "retrieved": TODAY, "repository": "europeana", "query": query,
                "craft_type": craft["craft_type"], "outcome": "api_error", "detail": str(exc)[:200],
                "proposed_category": craft["category"], "human_verified": False,
            })
            continue
        for item in items:
            title = " ".join(item.get("title") or [])
            provider = " ".join(item.get("dataProvider") or [])
            rights = " ".join(item.get("rights") or [])
            ok, reason = acceptable(title, provider, craft)
            short = rights
            lic = None
            lowered = rights.lower()
            if "publicdomain" in lowered or "/publicdomain/" in lowered:
                lic = "public_domain"
            elif "cc0" in lowered or "zero/1.0" in lowered:
                lic = "cc0"
            elif "by-sa" in lowered:
                lic = "cc_by_sa"
            elif "by/" in lowered or "licenses/by" in lowered:
                lic = "cc_by"
            if "nc" in lowered or "nd" in lowered:
                lic = None
            preview = (item.get("edmPreview") or [None])[0]
            shown = item.get("edmIsShownBy") or []
            url = shown[0] if shown else preview
            rows.append({
                "retrieved": TODAY,
                "repository": "europeana",
                "query": query,
                "craft_type": craft["craft_type"],
                "inventory_ids": craft["inventory_ids"],
                "proposed_category": craft["category"],
                "proposed_subcategory": craft["subcategory"],
                "object_name": craft["craft_type"],
                "source_title": title[:300],
                "source_page": item.get("guid") or item.get("link"),
                "creator": " ".join(item.get("dcCreator") or [])[:300],
                "license_short_name": short[:200],
                "license_class": lic or "",
                "attribution": provider[:300],
                "tunisia_evidence": reason if ok else reason,
                "description_excerpt": provider[:400],
                "original_url": url or "",
                "thumb_url": preview or "",
                "data_provider": provider[:200],
                "annotation_status": "needs_review",
                "human_verified": False,
                "review_actor": "",
                "outcome": "candidate" if ok and lic and url else "skipped_filter",
                "detail": reason if not ok else ("" if lic else "license"),
            })
    return rows


def group_objects(frame: pd.DataFrame) -> pd.DataFrame:
    if frame.empty or "phash" not in frame.columns:
        return frame
    kept = frame[frame.outcome.eq("downloaded")].copy()
    if kept.empty:
        return frame
    hashes = []
    for row in kept.itertuples(index=False):
        try:
            hashes.append((row.sha256, imagehash.hex_to_hash(str(row.phash))))
        except Exception:
            hashes.append((row.sha256, None))
    parent = {item[0]: item[0] for item in hashes}

    def find(item):
        while parent[item] != item:
            parent[item] = parent[parent[item]]
            item = parent[item]
        return item

    for left in range(len(hashes)):
        for right in range(left + 1, len(hashes)):
            if hashes[left][1] is None or hashes[right][1] is None:
                continue
            if hashes[left][1] - hashes[right][1] <= 6:
                parent[find(hashes[right][0])] = find(hashes[left][0])
    mapping = {sha: find(sha) for sha, _ in hashes}
    frame["object_group"] = frame.sha256.map(mapping)
    return frame


def contact_sheets(frame: pd.DataFrame) -> None:
    kept = frame[frame.outcome.eq("downloaded")] if "outcome" in frame.columns else frame
    if kept.empty:
        return
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 13)
    SHEETS.mkdir(parents=True, exist_ok=True)
    for category, part in kept.groupby("proposed_category"):
        rows = list(part.itertuples(index=False))
        for page, start in enumerate(range(0, len(rows), 12)):
            chunk = rows[start:start + 12]
            canvas = Image.new("RGB", (4 * 360, 36 + 3 * 320), (245, 245, 245))
            draw = ImageDraw.Draw(canvas)
            draw.text((8, 8), f"{category} candidates {page + 1} — not human-verified", fill=(0, 0, 0), font=font)
            for index, row in enumerate(chunk):
                x = (index % 4) * 360
                y = 36 + (index // 4) * 320
                try:
                    image = Image.open(DATASET / row.local_path).convert("RGB")
                except Exception:
                    image = Image.new("RGB", (200, 200), (180, 180, 180))
                image.thumbnail((340, 230))
                canvas.paste(image, (x + 8, y + 6))
                draw.rectangle((x, y + 250, x + 360, y + 320), fill=(255, 255, 255))
                draw.text((x + 6, y + 254), str(row.craft_type)[:40], fill=(0, 0, 0), font=font)
                draw.text((x + 6, y + 272), str(row.repository)[:40], fill=(0, 0, 0), font=font)
                draw.text((x + 6, y + 290), str(row.source_title)[:42], fill=(40, 40, 40), font=font)
            canvas.save(SHEETS / f"{category}_{page + 1:02d}.jpg", quality=85)


def main() -> None:
    import sys
    only = set()
    if "--categories" in sys.argv:
        only = set(sys.argv[sys.argv.index("--categories") + 1].split(","))
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    pd.DataFrame(CRAFTS).to_csv(TYPES_CSV, index=False, encoding="utf-8-sig")
    http = scrape.session()
    seen_titles = known_titles()
    seen_hash = known_hashes()
    saved = {craft["category"]: 0 for craft in CRAFTS}
    saved_type = {craft["craft_type"]: 0 for craft in CRAFTS}
    log_rows = []
    for craft in CRAFTS:
        if only and craft["category"] not in only:
            continue
        commons = commons_candidates(http, craft, seen_titles)
        europeana = europeana_candidates(http, craft)
        for row in commons + europeana:
            if row.get("outcome") in {"skipped_filter", "skipped_license", "api_error"}:
                log_rows.append(row)
                continue
            if saved[craft["category"]] >= PER_CATEGORY or saved_type[craft["craft_type"]] >= PER_TYPE:
                row["outcome"] = "queued_over_cap"
                row["detail"] = "per-type or per-category cap"
                log_rows.append(row)
                continue
            url = row.get("thumb_url") or row.get("original_url")
            if not url:
                row["outcome"] = "skipped_no_url"
                log_rows.append(row)
                continue
            try:
                stored = save_image(http, url)
            except Exception as exc:
                row["outcome"] = "download_error"
                row["detail"] = str(exc)[:200]
                log_rows.append(row)
                continue
            row.update(stored)
            if row.get("outcome") != "downloaded":
                log_rows.append(row)
                continue
            if row["sha256"] in seen_hash:
                row["outcome"] = "exact_duplicate"
                row["detail"] = "sha256 already stored"
                log_rows.append(row)
                continue
            seen_hash.add(row["sha256"])
            saved[craft["category"]] += 1
            saved_type[craft["craft_type"]] += 1
            log_rows.append(row)
    frame = pd.DataFrame(log_rows)
    frame = group_objects(frame)
    if LOG_CSV.exists() and len(frame):
        previous = pd.read_csv(LOG_CSV)
        frame = pd.concat([previous, frame], ignore_index=True)
    elif LOG_CSV.exists():
        frame = pd.read_csv(LOG_CSV)
    frame.to_csv(LOG_CSV, index=False, encoding="utf-8-sig")
    downloaded = frame[frame.outcome.eq("downloaded")].copy()
    if len(downloaded):
        titles = downloaded.source_title.fillna("").str.lower()
        bad = titles.apply(lambda text: any(token in text for token in HARD_REJECT))
        downloaded = group_objects(downloaded.loc[~bad].copy())
    downloaded.to_csv(CANDIDATES, index=False, encoding="utf-8-sig")
    contact_sheets(downloaded)
    print(downloaded.groupby("proposed_category").size().to_string() if len(downloaded) else "no downloads")
    print("downloaded", len(downloaded), "logged", len(frame))


if __name__ == "__main__":
    main()
