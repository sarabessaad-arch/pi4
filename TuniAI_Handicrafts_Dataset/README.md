# TuniAI Handicrafts Dataset

Image and text collection for a future Tunisian handicraft recognition module.
The inventory comes from local Excel workbooks. Additional photographs come from Wikimedia Commons.

## Final tables (2026-11-24)

Use these files. The older `local_train.csv` split is kept only so the previous experiment can be repeated.

- `processed/tuniai_enriched_dataset.csv` — 268 inventory texts. This is the cultural table.
- `processed/final_train.csv` (240), `final_val.csv` (33), `final_test.csv` (41) — image labels for a future category model. Validation and test contain only costumes, carpets, and jewelry. Smaller classes stay in train.
- `processed/real_world_test.csv` — 25 contemporary scenes, kept out of the splits above. It does not reach 20 objects per category.
- `metadata/commons_candidate_review.csv` — the review of 100 Commons files. `human_verified` is false. Twenty rows still need a person: `metadata/needs_confirmation.csv`.

The quality numbers are in `reports/final_dataset_quality_report.md`. No model was trained in this pass.

## What is in this folder

- 268 inventory records, one linked image each, from four Excel sources.
- French descriptions taken from those inventories.
- Materials, techniques, use, and governorate filled only when the inventory sentence states them.
- 22 Wikimedia files downloaded. 16 were accepted after visual review and 6 were rejected.
- Release split: train 13, validation 2, test 1.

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

- costumes: 81 inventory records
- carpets_textiles: 78 inventory records
- jewelry: 67 inventory records
- pottery_ceramics: 10 inventory records
- basketry: 10 inventory records
- metalwork: 9 inventory records
- woodwork: 7 inventory records
- leatherwork: 6 inventory records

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
