"""
TuniAI Phase 7 — Labels, duplicate groups, and release splits.

Book and institutional images stay out of train/val/test because their
redistribution rights are unresolved. A Commons photograph enters a split
only when its license is reusable and metadata/visual_review_decisions.csv
marks that sha256 as accept.
"""

from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

import imagehash
import pandas as pd
import requests
from PIL import Image

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
TAXONOMY_PATH = OUTPUT_DIR / "metadata" / "taxonomy.json"
ENRICHED_CSV = OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv"
INVENTORY_MANIFEST = OUTPUT_DIR / "metadata" / "image_manifest.csv"
ACQUISITION_LOG = OUTPUT_DIR / "metadata" / "image_acquisition_log.csv"
REVIEW_DECISIONS = OUTPUT_DIR / "metadata" / "visual_review_decisions.csv"
SOURCES_BACKUP = OUTPUT_DIR / "metadata" / "sources_metadata_inventory.csv"
SOURCES_CSV = OUTPUT_DIR / "metadata" / "sources_metadata.csv"

RELEASE_MANIFEST = OUTPUT_DIR / "metadata" / "image_manifest_release.csv"
FULL_MANIFEST = OUTPUT_DIR / "metadata" / "image_manifest_full.csv"
DUP_CSV = OUTPUT_DIR / "metadata" / "duplicate_candidates.csv"
CLASS_MAP = OUTPUT_DIR / "metadata" / "class_mapping.json"
RESTRICTED_CSV = OUTPUT_DIR / "processed" / "restricted_local_index.csv"
LABELS_CSV = OUTPUT_DIR / "processed" / "release_labels.csv"
PAIRS_JSONL = OUTPUT_DIR / "processed" / "image_text_pairs.jsonl"
KB_JSONL = OUTPUT_DIR / "processed" / "craft_knowledge_base.jsonl"

ALLOWED_LICENSES = {"cc0", "public_domain", "cc_by", "cc_by_sa"}
SPLIT_SEED = 42
NEAR_DUP_BITS = 8
API = "https://commons.wikimedia.org/w/api.php"


def load_taxonomy() -> dict:
    return json.loads(TAXONOMY_PATH.read_text(encoding="utf-8"))


def ids_for(taxonomy: dict, category: str, subcategory: str) -> tuple[str, str]:
    block = taxonomy.get(category) or {}
    sub = (block.get("subcategories") or {}).get(subcategory) or {}
    return block.get("id") or "", sub.get("id") or ""


def phash_of(path: Path) -> str | None:
    try:
        with Image.open(path) as image:
            return str(imagehash.phash(image.convert("RGB")))
    except Exception:
        return None


def sha256_of(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def hamming(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


class UnionFind:
    def __init__(self, items: list[str]):
        self.parent = {item: item for item in items}

    def find(self, item: str) -> str:
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[b] = a


def assign_splits(frame: pd.DataFrame) -> pd.DataFrame:
    """Group-aware 70/15/15. Classes with fewer than 5 groups stay in train."""
    out = frame.copy()
    out["split"] = "excluded"
    out["eval_eligible"] = False
    if out.empty:
        return out
    groups = (
        out.groupby("duplicate_group")
        .agg(category=("category", "first"), n=("image_id", "size"))
        .reset_index()
    )
    rng = pd.Series(range(len(groups))).sample(frac=1, random_state=SPLIT_SEED)
    groups = groups.iloc[rng.to_numpy()].reset_index(drop=True)
    assignment = {}
    for category, part in groups.groupby("category"):
        rows = list(part.itertuples(index=False))
        if len(rows) < 5:
            for row in rows:
                assignment[row.duplicate_group] = "train"
            continue
        n = len(rows)
        n_val = max(1, round(n * 0.15))
        n_test = max(1, round(n * 0.15))
        if n_val + n_test >= n:
            n_val, n_test = 1, 1
        for index, row in enumerate(rows):
            if index < n_val:
                assignment[row.duplicate_group] = "val"
            elif index < n_val + n_test:
                assignment[row.duplicate_group] = "test"
            else:
                assignment[row.duplicate_group] = "train"
    out["split"] = out.duplicate_group.map(assignment)
    eligible_categories = {
        category
        for category, part in groups.groupby("category")
        if len(part) >= 5
    }
    out["eval_eligible"] = out.category.isin(eligible_categories) & out.split.isin(["train", "val", "test"])
    return out


def fetch_commons_description(title: str, http: requests.Session) -> str:
    if not title:
        return ""
    try:
        response = http.get(API, params={
            "action": "query",
            "format": "json",
            "titles": title,
            "prop": "imageinfo",
            "iiprop": "extmetadata",
        }, timeout=30)
        response.raise_for_status()
        pages = (response.json().get("query") or {}).get("pages") or {}
        for page in pages.values():
            info = (page.get("imageinfo") or [{}])[0]
            raw = ((info.get("extmetadata") or {}).get("ImageDescription") or {}).get("value") or ""
            text = pd.Series([raw]).str.replace(r"<[^>]+>", " ", regex=True).iloc[0]
            return " ".join(str(text).split())[:800]
    except requests.RequestException:
        return ""
    return ""


def inventory_rows(taxonomy: dict) -> pd.DataFrame:
    enriched = pd.read_csv(ENRICHED_CSV)
    manifest = pd.read_csv(INVENTORY_MANIFEST)
    frame = enriched.merge(
        manifest[["image_id", "image_width", "image_height", "image_status", "image_license", "rights_status"]],
        on="image_id",
        how="left",
    )
    rows = []
    for row in frame.itertuples(index=False):
        category_id, subcategory_id = ids_for(taxonomy, row.category, row.subcategory)
        rows.append({
            "image_id": row.image_id,
            "craft_id": row.craft_id,
            "image_path": row.image_path,
            "category_id": category_id,
            "category": row.category,
            "subcategory_id": subcategory_id,
            "subcategory": row.subcategory,
            "object_type": row.designation_fr,
            "annotation_status": "provisional",
            "image_quality_status": row.image_status,
            "license_status": "restricted_unresolved",
            "source_license": row.image_license,
            "record_origin": "inventory_excel",
            "split": "excluded_license",
            "eval_eligible": False,
            "text": row.description_fr_source if pd.notna(row.description_fr_source) else row.description_fr,
            "text_origin": "inventory_source_description",
        })
    return pd.DataFrame(rows)


def release_rows(taxonomy: dict) -> pd.DataFrame:
    if not ACQUISITION_LOG.exists():
        return pd.DataFrame()
    log = pd.read_csv(ACQUISITION_LOG)
    downloaded = log[log.outcome.eq("downloaded")].copy()
    if downloaded.empty:
        return pd.DataFrame()
    decisions = {}
    notes = {}
    category_override = {}
    subcategory_override = {}
    manual_group = {}
    if REVIEW_DECISIONS.exists():
        review = pd.read_csv(REVIEW_DECISIONS)
        for row in review.itertuples(index=False):
            key = str(row.sha256)
            decisions[key] = str(row.decision).strip().lower()
            notes[key] = "" if pd.isna(getattr(row, "note", "")) else str(getattr(row, "note", ""))
            if getattr(row, "category", None) and not pd.isna(row.category):
                category_override[key] = str(row.category)
            if getattr(row, "subcategory", None) and not pd.isna(row.subcategory):
                subcategory_override[key] = str(row.subcategory)
            if getattr(row, "duplicate_group", None) and not pd.isna(row.duplicate_group):
                manual_group[key] = str(row.duplicate_group)
    http = requests.Session()
    http.headers["User-Agent"] = "TuniAI-Dataset/1.0 (local cultural-heritage curation)"
    rows = []
    downloaded = downloaded.sort_values("sha256")
    for index, row in enumerate(downloaded.itertuples(index=False), start=1):
        path = OUTPUT_DIR / str(row.local_path)
        sha = str(row.sha256)
        decision = decisions.get(sha, "needs_review")
        license_ok = str(row.license_class) in ALLOWED_LICENSES
        category = category_override.get(sha, row.proposed_category)
        subcategory = subcategory_override.get(sha, row.proposed_subcategory)
        category_id, subcategory_id = ids_for(taxonomy, category, subcategory)
        taxonomy_ok = bool(category_id and subcategory_id)
        try:
            with Image.open(path) as image:
                image.verify()
            quality = "valid"
        except Exception:
            quality = "unreadable"
        accepted = decision == "accept" and license_ok and taxonomy_ok and quality == "valid"
        if decision == "accept":
            status = "visually_checked_provisional"
        elif decision == "reject":
            status = "visually_rejected"
        else:
            status = "needs_review"
        time.sleep(0.4)
        description = fetch_commons_description(str(row.commons_title), http)
        title = str(row.commons_title).removeprefix("File:").rsplit(".", 1)[0].replace("_", " ")
        rows.append({
            "image_id": f"IMG_EXT_{index:04d}",
            "craft_id": f"TC_EXT_{index:04d}",
            "image_path": str(row.local_path).replace("\\", "/"),
            "category_id": category_id,
            "category": category,
            "subcategory_id": subcategory_id,
            "subcategory": subcategory,
            "object_type": title,
            "annotation_status": status,
            "manual_group": manual_group.get(sha, ""),
            "image_quality_status": quality,
            "license_status": row.license_class if license_ok else "not_reusable",
            "source_license": row.license_short_name,
            "record_origin": "wikimedia_commons",
            "sha256": row.sha256,
            "phash": row.phash,
            "source_page": row.source_page,
            "creator": row.creator,
            "commons_title": row.commons_title,
            "review_note": notes.get(sha, ""),
            "text": description or title,
            "text_origin": "commons_description" if description else "commons_filename",
            "accepted_for_release": accepted,
        })
    return pd.DataFrame(rows)


def duplicate_groups(release: pd.DataFrame) -> pd.DataFrame:
    if release.empty:
        return release
    hashes = [str(value) for value in release.phash.fillna("") if value]
    finder = UnionFind(list(release.image_id))
    phash_by_id = dict(zip(release.image_id, release.phash.astype(str)))
    ids = list(release.image_id)
    for i, left in enumerate(ids):
        for right in ids[i + 1:]:
            a, b = phash_by_id[left], phash_by_id[right]
            if a and b and a != "nan" and hamming(a, b) <= NEAR_DUP_BITS:
                finder.union(left, right)
    # Exact byte duplicates share a group even if phash failed.
    by_sha: dict[str, list[str]] = {}
    for row in release.itertuples(index=False):
        by_sha.setdefault(str(row.sha256), []).append(row.image_id)
    for members in by_sha.values():
        for other in members[1:]:
            finder.union(members[0], other)
    if "manual_group" in release.columns:
        grouped: dict[str, list[str]] = {}
        for row in release.itertuples(index=False):
            label = str(getattr(row, "manual_group", "") or "")
            if label and label != "nan":
                grouped.setdefault(label, []).append(row.image_id)
        for members in grouped.values():
            for other in members[1:]:
                finder.union(members[0], other)
    out = release.copy()
    out["duplicate_group"] = out.image_id.map(lambda image_id: finder.find(image_id))
    accepted = out[out.accepted_for_release].copy()
    assigned = assign_splits(accepted) if len(accepted) else accepted
    split_map = dict(zip(assigned.image_id, assigned.split)) if len(assigned) else {}
    eligible_map = dict(zip(assigned.image_id, assigned.eval_eligible)) if len(assigned) else {}
    out["split"] = out.image_id.map(lambda image_id: split_map.get(image_id, "excluded_review"))
    out["eval_eligible"] = out.image_id.map(lambda image_id: bool(eligible_map.get(image_id, False)))
    return out


def near_duplicate_report(inventory: pd.DataFrame) -> pd.DataFrame:
    records = []
    paths = []
    for row in inventory.itertuples(index=False):
        path = OUTPUT_DIR / str(row.image_path)
        if path.exists():
            paths.append((row.image_id, path))
    hashed = []
    for image_id, path in paths:
        value = phash_of(path)
        if value:
            hashed.append((image_id, value, sha256_of(path)))
    pairs = []
    for i, (left_id, left_hash, left_sha) in enumerate(hashed):
        for right_id, right_hash, right_sha in hashed[i + 1:]:
            distance = 0 if left_sha == right_sha else hamming(left_hash, right_hash)
            if left_sha == right_sha or distance <= NEAR_DUP_BITS:
                pairs.append({
                    "image_id_a": left_id,
                    "image_id_b": right_id,
                    "sha256_equal": left_sha == right_sha,
                    "phash_distance": distance,
                    "action": "kept_both_same_split_family" if left_sha == right_sha else "review_near_duplicate",
                })
    return pd.DataFrame(pairs)


def write_class_map(taxonomy: dict) -> None:
    categories = []
    subcategories = []
    for key, block in taxonomy.items():
        categories.append({
            "category": key,
            "category_id": block["id"],
            "name_fr": block["name_fr"],
            "name_en": block["name_en"],
        })
        for sub_key, sub in block["subcategories"].items():
            subcategories.append({
                "category": key,
                "category_id": block["id"],
                "subcategory": sub_key,
                "subcategory_id": sub["id"],
                "name_fr": sub["name_fr"],
                "name_en": sub["name_en"],
            })
    CLASS_MAP.write_text(json.dumps({
        "categories": categories,
        "subcategories": subcategories,
    }, ensure_ascii=False, indent=2), encoding="utf-8")


def write_jsonl(path: Path, rows: list[dict]) -> None:
    with path.open("w", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")


def update_sources(release: pd.DataFrame) -> None:
    if not SOURCES_BACKUP.exists():
        SOURCES_BACKUP.write_bytes(SOURCES_CSV.read_bytes())
    base = pd.read_csv(SOURCES_BACKUP)
    extra_rows = []
    if len(release):
        for row in release.itertuples(index=False):
            extra_rows.append({
                "craft_id": row.craft_id,
                "source_title": row.commons_title,
                "source_author": row.creator,
                "source_page": None,
                "source_url": row.source_page,
                "source_type": "wikimedia_commons",
                "image_source_url": row.source_page,
                "image_license": row.source_license,
                "extraction_method": "commons_api_original_file",
                "verification_status": row.annotation_status,
            })
    combined = pd.concat([base, pd.DataFrame(extra_rows)], ignore_index=True) if extra_rows else base
    combined.to_csv(SOURCES_CSV, index=False, encoding="utf-8-sig")


def main() -> None:
    taxonomy = load_taxonomy()
    write_class_map(taxonomy)
    inventory = inventory_rows(taxonomy)
    release = duplicate_groups(release_rows(taxonomy))
    pairs = near_duplicate_report(inventory)
    pairs.to_csv(DUP_CSV, index=False, encoding="utf-8-sig")

    label_columns = [
        "image_id", "craft_id", "image_path", "category_id", "category",
        "subcategory_id", "subcategory", "object_type", "annotation_status",
        "image_quality_status", "license_status", "split", "eval_eligible",
        "record_origin",
    ]
    inventory[label_columns].to_csv(RESTRICTED_CSV, index=False, encoding="utf-8-sig")

    accepted = release[release.accepted_for_release].copy() if len(release) else release
    if len(accepted):
        accepted[label_columns].to_csv(LABELS_CSV, index=False, encoding="utf-8-sig")
    else:
        pd.DataFrame(columns=label_columns).to_csv(LABELS_CSV, index=False, encoding="utf-8-sig")

    for split_name in ("train", "val", "test"):
        part = accepted[accepted.split.eq(split_name)] if len(accepted) else accepted
        columns = label_columns
        (part[columns] if len(part) else pd.DataFrame(columns=columns)).to_csv(
            OUTPUT_DIR / "processed" / f"{split_name}.csv", index=False, encoding="utf-8-sig"
        )

    pair_rows = []
    for row in inventory.itertuples(index=False):
        pair_rows.append({
            "image_id": row.image_id,
            "craft_id": row.craft_id,
            "image_path": row.image_path,
            "text": None if pd.isna(row.text) else str(row.text),
            "text_origin": row.text_origin,
            "license_status": row.license_status,
            "redistributable": False,
            "split": row.split,
        })
    if len(release):
        for row in release.itertuples(index=False):
            pair_rows.append({
                "image_id": row.image_id,
                "craft_id": row.craft_id,
                "image_path": row.image_path,
                "text": row.text,
                "text_origin": row.text_origin,
                "license_status": row.license_status,
                "redistributable": bool(row.accepted_for_release),
                "split": row.split,
            })
    write_jsonl(PAIRS_JSONL, pair_rows)

    enriched = pd.read_csv(ENRICHED_CSV)
    knowledge = []
    keep = [
        "craft_id", "category", "subcategory", "designation_fr", "designation_ar",
        "designation_en", "description_fr", "description_fr_source", "description_en",
        "materials", "techniques", "region", "governorate", "traditional_use",
        "historical_context", "annotation_status", "metadata_confidence", "record_origin",
    ]
    for row in enriched[keep].to_dict(orient="records"):
        cleaned = {key: (None if pd.isna(value) else value) for key, value in row.items()}
        knowledge.append(cleaned)
    write_jsonl(KB_JSONL, knowledge)

    manifest_columns = [
        "image_id", "craft_id", "image_path", "category", "subcategory",
        "license_status", "annotation_status", "image_quality_status",
        "record_origin", "split", "sha256",
    ]
    inventory_manifest = inventory.copy()
    inventory_manifest["sha256"] = None
    if len(release):
        full = pd.concat([inventory_manifest, release], ignore_index=True)
        release[manifest_columns].to_csv(RELEASE_MANIFEST, index=False, encoding="utf-8-sig")
    else:
        full = inventory_manifest
        pd.DataFrame(columns=manifest_columns).to_csv(RELEASE_MANIFEST, index=False, encoding="utf-8-sig")
    keep_manifest = [column for column in manifest_columns if column in full.columns]
    full[keep_manifest].to_csv(FULL_MANIFEST, index=False, encoding="utf-8-sig")
    update_sources(release if len(release) else pd.DataFrame())
    print(f"Restricted inventory images: {len(inventory)}")
    print(f"Commons candidates: {len(release)}")
    print(f"Accepted for release splits: {len(accepted)}")
    if len(accepted):
        print(accepted.split.value_counts().to_string())
    print(f"Near-duplicate inventory pairs: {len(pairs)}")


if __name__ == "__main__":
    main()
