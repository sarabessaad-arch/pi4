"""Download Tunisia records from the musée du quai Branly catalogue.

The public site is a React app. Records come from the same JSON API the
site uses (ccProxy.ashx), filtered to country Tunisie. The catalogue has
7910 Tunisia records, 24 per page, 330 pages. This walks that whole range
in the same order as the site (ccRelevance).

Photographs, postcards, albums, periodicals, manuscripts, prints, and
paintings are skipped. Those classes are most of the 7910 rows and are not
object photographs. Every other class is saved, including tools and vessels
that appear after page 200.

Already saved object numbers, remote image paths, filenames, and file hashes
are skipped. New files are candidates only: they are not added to the
training tables and they are not marked human-verified. Museum photographs
are not an open license (license_status=rights_unresolved).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import time
from pathlib import Path

import requests

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
IMAGE_DIR = DATASET / "raw" / "quaibranly_candidates"
CSV_PATH = DATASET / "processed" / "quaibranly_candidates.csv"
PRIOR_CSV = DATASET / "archive" / "not_for_training" / "processed" / "quaibranly_candidates.csv"
API = "https://collections.quaibranly.fr/ccProxy.ashx"
QUERY = "and(not(isnull(CCObjectID));/Record/Country/Term=[Tunisie])"
# Flat media. The remaining classes are physical objects, including the
# tools on the later catalogue pages.
SKIP_CLASSES = {
    "Photographie",
    "Carte postale",
    "Album",
    "Périodique",
    "Manuscrit",
    "Arts graphiques",
    "Peinture",
}
HEADERS = {
    "User-Agent": "TuniAI-Dataset/1.0 (Tunisian handicraft research; local curation)",
    "Accept": "application/json",
    "Content-Type": "application/json",
}
PAUSE = 0.35
PAGE = 100
COLUMNS = [
    "object_number",
    "title",
    "museum_category",
    "description",
    "materials",
    "region",
    "country",
    "date",
    "credit",
    "department",
    "image_remote_path",
    "source_page",
    "source_query",
    "license_status",
    "human_verified",
    "repository",
    "local_path",
    "image_sha256",
]


def as_list(value):
    if value is None:
        return []
    if isinstance(value, list):
        return value
    return [value]


def text_of(value) -> str:
    if value is None:
        return ""
    if isinstance(value, str):
        return " ".join(value.split())
    if isinstance(value, dict):
        for key in ("Title", "Term", "text", "value"):
            if value.get(key):
                return text_of(value[key])
        return " ".join(
            text_of(item) for item in value.values() if not isinstance(item, (dict, list))
        )
    if isinstance(value, list):
        parts = [text_of(item) for item in value]
        return " | ".join(part for part in parts if part)
    return str(value)


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_rows() -> list[dict]:
    rows = []
    seen_keys = set()
    for path in (PRIOR_CSV, CSV_PATH):
        if not path.is_file():
            continue
        with path.open(encoding="utf-8-sig", newline="") as handle:
            for row in csv.DictReader(handle):
                key = (row.get("object_number", ""), row.get("image_remote_path", ""))
                if key in seen_keys:
                    continue
                seen_keys.add(key)
                row.setdefault("image_sha256", "")
                rows.append({column: row.get(column, "") for column in COLUMNS})
    return rows


def write_rows(rows: list[dict]) -> None:
    CSV_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=COLUMNS, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def search_page(http: requests.Session, start: int, end: int) -> list[dict]:
    body = {
        "action": "get",
        "command": "search",
        "query": QUERY,
        "range": f"{start}-{end}",
        "fields": "*",
        "sort": "ccRelevance",
        "responseformat": "json",
    }
    last_error = None
    for attempt in range(4):
        try:
            response = http.post(API, json=body, timeout=90)
            response.raise_for_status()
            payload = response.json()
            record = (payload.get("records") or {}).get("record")
            return as_list(record)
        except (requests.RequestException, ValueError) as exc:
            last_error = exc
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"search {start}-{end} failed: {last_error}")


def image_paths(record: dict) -> list[str]:
    paths = []
    seen = set()
    for image in as_list(record.get("Image")):
        if not isinstance(image, dict):
            continue
        raw = (image.get("image2") or "").replace("\\", "/")
        if raw.lower().endswith((".jpg", ".jpeg", ".png", ".tif", ".tiff")) and raw not in seen:
            seen.add(raw)
            paths.append(raw)
    return paths


def proxy_url(path: str, width: int = 800) -> str:
    return (
        "https://collections.quaibranly.fr/cc/imageproxy.ashx"
        f"?server=localhost&port=15012&filename={path}"
        f"&width={width}&bg=ffffff&cache=yes"
    )


def stem_for(object_number: str) -> str:
    return "".join(ch if ch.isalnum() or ch in "-_" else "_" for ch in object_number)[:80]


def download(http: requests.Session, url: str, dest: Path) -> bool:
    last_error = None
    for attempt in range(3):
        try:
            response = http.get(url, timeout=60)
            content = response.content
            is_image = response.headers.get("content-type", "").startswith("image/") or content[:3] == b"\xff\xd8\xff" or content[:8] == b"\x89PNG\r\n\x1a\n"
            if response.status_code == 200 and is_image and len(content) > 2000:
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(content)
                return True
            return False
        except requests.RequestException as exc:
            last_error = exc
            time.sleep(1.5 * (attempt + 1))
    print(f"download failed {url[:80]} {last_error}")
    return False


def record_rows(record: dict) -> list[dict]:
    classification = text_of(record.get("Classification"))
    if classification in SKIP_CLASSES:
        return []
    paths = image_paths(record)
    if not paths:
        return []
    places = []
    for place in as_list(record.get("Toponyme")):
        if isinstance(place, dict) and place.get("Term"):
            places.append(str(place["Term"]))
    countries = [text_of(item) for item in as_list(record.get("Country"))]
    number = text_of(record.get("ObjectNumber")) or text_of(record.get("ccObjectID"))
    if not number:
        return []
    base = {
        "object_number": number,
        "title": text_of(record.get("Title")) or text_of(record.get("SortTitle")),
        "museum_category": classification,
        "description": text_of(record.get("Description"))[:2000],
        "materials": text_of(record.get("Medium")),
        "region": " | ".join(places) or " | ".join(countries) or "Tunisie",
        "country": " | ".join(countries) or "Tunisie",
        "date": text_of(record.get("Dated")) or f"{text_of(record.get('DateBegin'))}-{text_of(record.get('DateEnd'))}",
        "credit": text_of(record.get("Creditline")),
        "department": text_of(record.get("Department")),
        "source_page": "https://collections.quaibranly.fr/",
        "source_query": "Pays=Tunisie",
        "license_status": "rights_unresolved",
        "human_verified": False,
        "repository": "musee_du_quai_branly",
    }
    built = []
    for path in paths:
        row = dict(base)
        row["image_remote_path"] = path
        built.append(row)
    return built


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--max", type=int, default=0, help="Stop after this many new images. 0 means the full catalogue.")
    args = parser.parse_args()
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    rows = load_rows()
    seen_keys = {(row["object_number"], row["image_remote_path"]) for row in rows}
    seen_remote = {row["image_remote_path"] for row in rows if row["image_remote_path"]}
    sha_to_path: dict[str, str] = {}
    for row in rows:
        local = DATASET / row["local_path"] if row.get("local_path") else None
        if local and local.is_file():
            digest = row.get("image_sha256") or sha256_file(local)
            row["image_sha256"] = digest
            sha_to_path.setdefault(digest, row["local_path"])
    for image in IMAGE_DIR.glob("*.jpg"):
        relative = str(image.relative_to(DATASET)).replace("\\", "/")
        if relative not in sha_to_path.values():
            sha_to_path.setdefault(sha256_file(image), relative)

    http = requests.Session()
    http.headers.update(HEADERS)
    start = 1
    added = 0
    scanned = 0
    print(f"already saved {len(rows)} images, {len(sha_to_path)} distinct files")
    while True:
        batch = search_page(http, start, start + PAGE - 1)
        time.sleep(PAUSE)
        if not batch:
            break
        print(f"page records {start}-{start + len(batch) - 1}")
        for item in batch:
            scanned += 1
            record = (item.get("data") or {}).get("Record") or {}
            for index, built in enumerate(record_rows(record)):
                key = (built["object_number"], built["image_remote_path"])
                if key in seen_keys or built["image_remote_path"] in seen_remote:
                    continue
                stem = stem_for(built["object_number"])
                suffix = 0 if index == 0 else index + 1
                dest = IMAGE_DIR / (f"{stem}.jpg" if suffix == 0 else f"{stem}_{suffix}.jpg")
                while True:
                    relative = str(dest.relative_to(DATASET)).replace("\\", "/")
                    owner = next((row["object_number"] for row in rows if row["local_path"] == relative), None)
                    if owner in (None, built["object_number"]):
                        break
                    suffix += 1
                    dest = IMAGE_DIR / f"{stem}_{suffix}.jpg"
                downloaded_now = False
                if not dest.exists():
                    ok = download(http, proxy_url(built["image_remote_path"]), dest)
                    time.sleep(PAUSE)
                    downloaded_now = True
                    if not ok:
                        continue
                digest = sha256_file(dest)
                relative = str(dest.relative_to(DATASET)).replace("\\", "/")
                if digest in sha_to_path and sha_to_path[digest] != relative:
                    if downloaded_now:
                        dest.unlink(missing_ok=True)
                    seen_remote.add(built["image_remote_path"])
                    seen_keys.add(key)
                    print(f"duplicate bytes {built['object_number']} == {sha_to_path[digest]}")
                    continue
                sha_to_path[digest] = relative
                built["local_path"] = relative
                built["image_sha256"] = digest
                rows.append(built)
                seen_keys.add(key)
                seen_remote.add(built["image_remote_path"])
                added += 1
                print(f"{len(rows)} {built['object_number']} {built['title'][:70]}", flush=True)
                if args.max and added >= args.max:
                    write_rows(rows)
                    print(f"stopped at --max {args.max}; saved {len(rows)} -> {CSV_PATH}")
                    return
        write_rows(rows)
        start += PAGE
        if len(batch) < PAGE:
            break
    write_rows(rows)
    print(f"scanned {scanned} records, added {added}, saved {len(rows)} -> {CSV_PATH}")


if __name__ == "__main__":
    main()
