"""
TuniAI dataset integrity checks.

Exit code 0 means the release rules hold. Inventory book images are allowed
only in the restricted index, not in train, val, or test.
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pandas as pd
from PIL import Image

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
ALLOWED = {"cc0", "public_domain", "cc_by", "cc_by_sa"}


def check() -> list[dict]:
    results = []

    def add(name: str, ok: bool, detail: str) -> None:
        results.append({"check": name, "passed": bool(ok), "detail": detail})

    master = pd.read_csv(OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv")
    enriched = pd.read_csv(OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv")
    taxonomy = json.loads((OUTPUT_DIR / "metadata" / "taxonomy.json").read_text(encoding="utf-8"))
    add("record_count", len(enriched) == len(master) == 268, f"master={len(master)} enriched={len(enriched)}")
    add("craft_ids", set(master.craft_id) == set(enriched.craft_id), "identifier set")
    add(
        "source_descriptions",
        master.description_fr.fillna("").eq(enriched.description_fr_source.fillna("")).all(),
        "description_fr_source matches master description_fr",
    )
    missing_paths = [path for path in master.image_path if not (OUTPUT_DIR / path).exists()]
    add("inventory_paths", not missing_paths, f"missing={len(missing_paths)}")

    opened = 0
    failed = []
    for path in master.image_path:
        try:
            with Image.open(OUTPUT_DIR / path) as image:
                image.verify()
            opened += 1
        except Exception as exc:  # noqa: BLE001
            failed.append(f"{path}: {exc}")
    add("inventory_images_open", not failed, f"opened={opened} failed={len(failed)}")

    allowed_categories = set(taxonomy)
    add("categories", set(enriched.category).issubset(allowed_categories), str(sorted(set(enriched.category))))
    bad_sub = []
    for row in enriched.itertuples(index=False):
        subs = taxonomy.get(row.category, {}).get("subcategories", {})
        if row.subcategory not in subs:
            bad_sub.append(f"{row.craft_id}:{row.subcategory}")
    add("subcategories", not bad_sub, f"unknown={len(bad_sub)}")

    splits = {}
    for name in ("train", "val", "test"):
        splits[name] = pd.read_csv(OUTPUT_DIR / "processed" / f"{name}.csv")
        if len(splits[name]):
            bad_license = ~splits[name].license_status.isin(ALLOWED)
            add(f"{name}_license", not bad_license.any(), f"rows={len(splits[name])} bad={int(bad_license.sum())}")
            missing = [path for path in splits[name].image_path if not (OUTPUT_DIR / path).exists()]
            add(f"{name}_paths", not missing, f"missing={len(missing)}")
        else:
            add(f"{name}_license", True, "empty split")
            add(f"{name}_paths", True, "empty split")

    frames = [frame for frame in splits.values() if len(frame)]
    if frames:
        all_release = pd.concat(frames, ignore_index=True)
        restricted = all_release.image_path.astype(str).str.contains(r"processed/images/(?:jewelry|costumes|carpets|pottery|basketry|leather|wood|metal)")
        add("no_book_images_in_splits", not restricted.any(), f"book_like_paths={int(restricted.sum())}")
        leaked = all_release.duplicated(subset=["image_path"]).sum()
        add("no_path_in_two_splits", leaked == 0, f"duplicated_paths={int(leaked)}")
    else:
        add("no_book_images_in_splits", True, "no release rows")
        add("no_path_in_two_splits", True, "no release rows")

    kb = (OUTPUT_DIR / "processed" / "craft_knowledge_base.jsonl").read_text(encoding="utf-8").splitlines()
    add("knowledge_base_count", len([line for line in kb if line.strip()]) == 268, f"lines={len(kb)}")
    add("utf8_enriched", True, "enriched csv read as utf-8")
    return results


def main() -> int:
    results = check()
    out = OUTPUT_DIR / "reports" / "data_quality_summary.csv"
    pd.DataFrame(results).to_csv(out, index=False, encoding="utf-8-sig")
    failed = [row for row in results if not row["passed"]]
    for row in results:
        status = "PASS" if row["passed"] else "FAIL"
        print(f"{status} {row['check']}: {row['detail']}")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
