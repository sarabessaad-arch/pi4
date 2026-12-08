# TuniAI project resume audit

Inspection date: 2026-11-17. This note records the project state before the continuation run. Counts below were computed from files on disk, not from the previous agent's log.

## What is on disk

| Item | Verified count | Notes |
| --- | --- | --- |
| Master inventory records | 268 | `TuniAI_Handicrafts_Dataset/processed/tuniai_master_dataset.csv` |
| Unique `craft_id` / `image_id` | 268 / 268 | No duplicate identifiers |
| Processed images | 268 | Every master `image_path` exists |
| Manifest rows | 268 | 266 `valid`, 2 `low_resolution` |
| Manifest MD5 prefixes | 268 unique | No exact duplicate in the master manifest |
| Raw extracted files | 334 | Same MD5 prefixes as the 268 manifest rows; extra files are duplicate copies, not new objects |
| Legacy extract folder | 349 images | `tuniai_extracted_images/` |
| 1957 carpet plates | 81 image files | Present only as extracted JPEGs plus manifest rows. The workbook `Inventaire_tapis_tunisiens_livre_Tapis tunisiens (1957)` is not in the project. Those 81 images are not in the 268-record master. |
| Categories | 8 | costumes 81, carpets_textiles 78, jewelry 67, pottery_ceramics 10, basketry 10, metalwork 9, woodwork 7, leatherwork 6 |
| Subcategories in use | 35 | Taxonomy file defines additional unused classes |
| Descriptions (French) | 268 / 268 present | Source text from the inventories |
| Regions | 268 / 268 present | 56 are vague (non localisé, plusieurs régions, and similar) |
| Governorate | 268 missing | Column exists and is empty |
| Materials, techniques, English description, historical context, traditional use | 268 missing each | Phase 6 had not been executed |
| Annotation status | 268 `provisional` | |
| Image rights | 268 `needs_review` | 150 `institutional`, 118 `book_reproduction` |
| Duplicate designations | 1 pair | `Balgha` on TC0129 and TC0138; kept as separate rows |
| Excel sources still present | 5 workbooks | Bijoux; costumes (two near-duplicate files); catalogue de tapis ONAT; `tradtionnel (1).xlsx` |

The earlier claim of 349 inventory records is not the current master. The 81 additional 1957 carpet images exist locally without their spreadsheet and without verified row text, so they are not treated as labeled records.

## Phase status at inspection

| Phase | State | Evidence |
| --- | --- | --- |
| 1 Audit | Completed | `reports/phase1_audit_report.json`, `scripts/phase1_audit.py` |
| 2 Unification | Completed for four inventories | Master CSV/XLSX and `metadata/taxonomy.json`, `metadata/sources_metadata.csv`, `metadata/cleaning_log.csv` |
| 3 Image extraction | Completed for the merged inventories | Processed images match the master. Unmatched folder is empty. 1957 plates were left in the legacy folder. |
| 4 Coverage | Completed | `reports/phase4_coverage_report.json`, `reports/acquisition_plan.json`, `scripts/phase4_coverage.py` |
| 5 Additional collection | Not started | No acquisition log, no downloaded open-license images |
| 6 Enrichment | Not executed; script unsafe to run as written | `scripts/phase6_enrich.py` would overwrite the master and fill missing materials from generic category defaults (for example silver/gold for every jewelry row) |
| 7 ML splits | Not present | No `train.csv` / `val.csv` / `test.csv` |
| 8 Readiness evaluation | Not present | No validation script or readiness report |
| 9 Packaging | Not present | No README, requirements, or final zip |

## Broken or unsafe behavior

- `scripts/phase6_enrich.py` writes back to `tuniai_master_dataset.csv` and `.xlsx`.
- Category-level enrichment invents materials, techniques, English text, and traditional use when the inventory does not state them.
- Keyword matching uses the first substring hit, so a short key can label the wrong object.
- Book and institutional images are all `needs_review`. They must not enter a redistributable training split.
- Two costume workbooks coexist (`Inventaire_costumes_tunisiens_livre1.xlsx` and the `(1)` copy). The merge used one of them; both remain in `raw/excel_sources`.

## Missing

- Open-license contemporary photographs.
- Confirmed redistribution rights for the embedded book and catalog images.
- The 1957 carpet workbook and its inventory text.
- Held-out splits, image-text JSONL, dataset card, and integrity tests.
- English descriptions and cited cultural context, except what can be read from the French source sentences or a checked external citation.

## Continuation rules applied after this audit

- Do not overwrite the master inventory.
- Do not fill materials or techniques unless the inventory sentence states them, or a checked citation supports a specific field.
- Keep the 81 orphaned 1957 images out of labeled training data.
- Collect additional images only from reusable Wikimedia Commons licenses, and keep uncertain labels out of the release split.
