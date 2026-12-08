"""Write documentation, checksums, and a zip that excludes unresolved book images."""

from __future__ import annotations

import hashlib
import zipfile
from pathlib import Path

import pandas as pd

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
ZIP_PATH = DATASET_DIR / "tuniai_handicrafts_final.zip"

REQUIREMENTS = """pandas>=2.0
openpyxl>=3.1
Pillow>=10.0
requests>=2.31
imagehash>=4.3
matplotlib>=3.7
"""


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def write_docs() -> None:
    enriched = pd.read_csv(OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv")
    train = pd.read_csv(OUTPUT_DIR / "processed" / "train.csv")
    val = pd.read_csv(OUTPUT_DIR / "processed" / "val.csv")
    test = pd.read_csv(OUTPUT_DIR / "processed" / "test.csv")
    log = pd.read_csv(OUTPUT_DIR / "metadata" / "image_acquisition_log.csv")
    review = pd.read_csv(OUTPUT_DIR / "metadata" / "visual_review_decisions.csv")
    downloaded = int(log.loc[log.outcome.eq("downloaded"), "sha256"].nunique())
    accepted = int((review.decision == "accept").sum())
    rejected = int((review.decision == "reject").sum())
    materials = int(enriched.materials.notna().sum())
    techniques = int(enriched.techniques.notna().sum())
    gloss = int(enriched.description_en.notna().sum())
    cited = int(enriched.historical_context.notna().sum())
    counts = enriched.category.value_counts()

    readme = f"""# TuniAI Handicrafts Dataset

Image and text collection for a future Tunisian handicraft recognition module.
The inventory comes from local Excel workbooks. Additional photographs come from Wikimedia Commons.

## What is in this folder

- 268 inventory records, one linked image each, from four Excel sources.
- French descriptions taken from those inventories.
- Materials, techniques, use, and governorate filled only when the inventory sentence states them.
- {downloaded} Wikimedia files downloaded. {accepted} were accepted after visual review and {rejected} were rejected.
- Release split: train {len(train)}, validation {len(val)}, test {len(test)}.

Book and catalog photographs stay in `processed/images/` and `raw/extracted_images/` for local study. Their licenses are `book_reproduction` or `institutional`, and every one is `needs_review`. They are not in `train.csv`, `val.csv`, or `test.csv`, and they are not in the redistribution zip.

## Source inventories

| Workbook | Role |
| --- | --- |
| Inventaire bijoux, Clémence Sugier | Jewelry |
| Inventaire costumes traditionnels | Costumes |
| Catalogue de tapis, Office National de l'Artisanat | Carpets |
| tradtionnel (1).xlsx | Mixed crafts |

A duplicate costumes workbook is kept in `raw/excel_sources/` and was not merged a second time.
Eighty-one plates from *Tapis tunisiens* (1957) exist as files in `tuniai_extracted_images/`. The workbook is not in this project, and the plates have no recovered row text, so they are listed in `metadata/orphaned_1957_images.csv` and are not labeled records.

## Categories

{chr(10).join(f"- {name}: {count} inventory records" for name, count in counts.items())}

Stable ids are in `metadata/taxonomy.json` and `metadata/class_mapping.json`.

## Schema

`processed/tuniai_enriched_dataset.csv` is the cultural table for the 268 inventory objects.
`description_fr_source` is the untouched inventory sentence. `description_fr` is the same text with whitespace cleaned.
`description_en` is a glossary gloss when enough words were covered, and the field says so. Otherwise it is empty.
`materials`, `techniques`, `traditional_use`, and `governorate` are empty when the inventory does not name them.
`historical_context` is filled only for Sejnane pottery, with the UNESCO list URL stored in `metadata/enrichment_citations.csv`.

`metadata/sources_metadata.csv` holds authors, pages, URLs, and licenses. Those columns are not model features.
`processed/craft_knowledge_base.jsonl` repeats the cultural fields for retrieval.
`processed/image_text_pairs.jsonl` pairs each image with its source sentence or Commons description. `redistributable` is false for inventory images.

## Images

Inventory images live under `processed/images/<category>/`.
Commons files live under `raw/downloaded_images/`.
Most Commons files saved after the first attempt are 1280-pixel thumbnails because the original upload URLs returned HTTP 429. The acquisition log marks those rows. They were not recolored.

## Cleaning

Phases 1–4 built the 268-row master and extracted embedded images. This continuation did not overwrite that master.
Phase 6 does not assign a material from the category alone. A jewel is not marked silver unless the sentence says argent, or, or another listed material.
Duplicate designation `Balgha` (two costume rows) was kept as two records.
Near-duplicate inventory pairs are listed in `metadata/duplicate_candidates.csv` and were not deleted.

## Collection

`scripts/phase5_collect_images.py` queries the Wikimedia Commons API.
It keeps public domain, CC0, CC BY, and CC BY-SA still images whose title, description, or categories mention Tunisia or a Tunisian place.
CC BY-NC, CC BY-ND, and missing licenses are logged and not saved.
Visual decisions are in `metadata/visual_review_decisions.csv`. Rejected files stay on disk and out of the release split.

## Splits

`scripts/phase7_prepare_ml.py` builds the release split from accepted Commons images only.
The target mix is 70/15/15 by duplicate group, stratified by category.
Groups closer than 8 bits of pHash, identical SHA-256 files, and manually marked scene pairs stay in one split.
A category with fewer than five groups is placed entirely in train and marked `eval_eligible=false`.
Validation and test images are not augmented.

## Reproduce

From the project root, with the packages in `requirements.txt`:

```
python scripts/test_phase6_enrichment.py
python scripts/phase6_enrich.py
python scripts/phase5_collect_images.py
python scripts/phase7_prepare_ml.py
python scripts/phase8_validate_dataset.py
python scripts/quality_validation.py
python scripts/phase9_package.py
```

Phase 5 is resumable. Titles already logged are not downloaded again. Original-file retries use thumbnails after a 429 response.

## Known limits

- Inventory images cannot be redistributed on the evidence in this project.
- Open-license coverage is far below 50–100 images per subcategory. Basketry, leather, wood, metal, jewelry, and most carpet types have no accepted new photograph.
- Many Commons frames show a person, a shop, or several objects. Notes in the review file say when that is the case.
- English text is not a checked translation.
- No classifier was trained, so no accuracy is claimed.
"""
    (OUTPUT_DIR / "README.md").write_text(readme, encoding="utf-8")
    (DATASET_DIR / "README.md").write_text(readme, encoding="utf-8")

    card = f"""# Dataset card — TuniAI Handicrafts

## Intended use

Support experiments for an image classifier and a cultural lookup of Tunisian handicrafts.
Suitable now as a curated inventory plus a small reviewed Commons subset.
Not sufficient for a claim of fine-grained recognition accuracy.

## Composition

- Inventory: {len(enriched)} objects, {len(enriched)} linked images, 8 categories.
- Materials stated in source text: {materials}. Techniques stated: {techniques}. Glossary English glosses: {gloss}. Cited historical notes: {cited}.
- Commons downloads: {downloaded} unique files. Visually accepted: {accepted}. Visually rejected: {rejected}.
- Release images: train {len(train)}, validation {len(val)}, test {len(test)}.

## Provenance

Inventory rows were transcribed from the Excel workbooks named in the README.
Commons rows record the file page, creator string, license short name, and retrieval date in `metadata/image_acquisition_log.csv`.
The Sejnane historical note cites https://ich.unesco.org/en/RL/pottery-skills-of-the-women-of-sejnane-01406 and is marked as external.

## Annotation

Inventory labels were mapped to the taxonomy by the earlier merge and remain `provisional`.
Commons labels were checked by looking at each downloaded file on 2026-11-17.
Files that show the wrong subject, or more than one craft class, were rejected.
Multi-object scenes that stay inside one class were accepted and noted.

## Biases and limits

The inventory is heavy in costumes, carpets, and jewelry, and light in pottery, basketry, leather, wood, and metal.
Regions are often vague. Governorate is recorded only when the region string names one.
Images are mostly one catalog view per object, often small, and not contemporary field photographs.
Commons additions favor Sejnane pottery, the chechia, the jebba, and Kairouan carpet displays because those were the reusable files found.
Shop signs and street scenes were rejected rather than forced into a class.

## Licensing

Release images are CC BY-SA 4.0 in this collection. Attribution is the creator field plus the Commons page URL.
Inventory images are not cleared for redistribution. The 1957 plates are not labeled and are not in the zip.

## Evaluation

Use group-aware splits. Do not score a subcategory that has `eval_eligible=false`.
Prefer an abstain option when the image may be outside the taxonomy.
Do not treat source titles or page numbers as classification features.
"""
    (OUTPUT_DIR / "DATASET_CARD.md").write_text(card, encoding="utf-8")
    (OUTPUT_DIR / "requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")
    (DATASET_DIR / "requirements.txt").write_text(REQUIREMENTS, encoding="utf-8")


def write_checksums() -> None:
    targets = [
        OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv",
        OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv",
        OUTPUT_DIR / "processed" / "train.csv",
        OUTPUT_DIR / "processed" / "val.csv",
        OUTPUT_DIR / "processed" / "test.csv",
        OUTPUT_DIR / "metadata" / "image_acquisition_log.csv",
        OUTPUT_DIR / "metadata" / "visual_review_decisions.csv",
        OUTPUT_DIR / "metadata" / "taxonomy.json",
    ]
    lines = [f"{sha256_file(path)}  {path.relative_to(DATASET_DIR).as_posix()}" for path in targets if path.exists()]
    (OUTPUT_DIR / "reports" / "checksums_sha256.txt").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_zip() -> None:
    exclude_parts = {
        "raw/excel_sources",
        "raw/extracted_images",
        "processed/images",
        "tuniai_master_dataset.csv",
        "tuniai_master_dataset.xlsx",
    }
    with zipfile.ZipFile(ZIP_PATH, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for path in OUTPUT_DIR.rglob("*"):
            if not path.is_file():
                continue
            relative = path.relative_to(OUTPUT_DIR).as_posix()
            if any(relative.startswith(prefix) for prefix in exclude_parts):
                continue
            if path.suffix.lower() in {".xlsx"} and "enriched" not in path.name:
                continue
            archive.write(path, f"TuniAI_Handicrafts_Dataset/{relative}")
        for script in (DATASET_DIR / "scripts").glob("*.py"):
            archive.write(script, f"TuniAI_Handicrafts_Dataset/scripts/{script.name}")
    print(f"Zip bytes: {ZIP_PATH.stat().st_size}")


def main() -> None:
    write_docs()
    write_checksums()
    build_zip()


if __name__ == "__main__":
    main()
