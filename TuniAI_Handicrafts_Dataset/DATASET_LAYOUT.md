# Dataset layout

This file says where the images are, what each CSV is for, and which table to open first.

## Final tables

There are two final tables, because the cultural inventory and the training split are not the same thing.

**Cultural inventory (final):** `processed/tuniai_enriched_dataset.csv`  
268 craft records. One row per inventory object. French description, and materials, techniques, use, or governorate only when the original sentence states them. This is the table to read for names and cultural text. Do not train an image model on this file alone: it has no split column, and its images are book or catalog reproductions.

**Training labels (final for a local experiment):**  

| File | Rows | Role |
| --- | ---: | --- |
| `processed/local_train.csv` | 204 | Fit the category model |
| `processed/local_val.csv` | 40 | Choose the checkpoint |
| `processed/local_test.csv` | 40 | Score once |

Together these 284 rows are the 268 inventory images plus 16 Commons photographs that were looked at and accepted. The label column is `category`. Paths are relative to `TuniAI_Handicrafts_Dataset/`.

`processed/tuniai_master_dataset.csv` is the same 268 records **before** enrichment. Keep it as the unmodified source. It is not the training file.

`processed/train.csv`, `val.csv`, and `test.csv` are the small open-license split (13 / 2 / 1). They are legally easier to share and too small to train on.

New Commons downloads are listed in `metadata/image_acquisition_log.csv` and `processed/commons_new_candidates.csv` (100 rows, all `needs_review`). They are not copied into `local_train.csv`. Proposed labels on that file: jewelry 38, carpets 32, costumes 11, pottery 9, basketry 8, leather 1, metal 1. Wood got no new file. Some frames are shop signs, streets, or several objects, so do not train on this CSV until the pictures have been checked.

## Where the images are

| Folder | Files | What they are |
| --- | ---: | --- |
| `processed/images/jewelry/` | part of 268 | Inventory jewelry, linked from the enriched CSV |
| `processed/images/costumes/` | part of 268 | Inventory costumes |
| `processed/images/carpets_textiles/` | part of 268 | Inventory carpets and textiles |
| `processed/images/pottery_ceramics/` | part of 268 | Inventory pottery |
| `processed/images/basketry/` | part of 268 | Inventory basketry |
| `processed/images/leatherwork/` | part of 268 | Inventory leather |
| `processed/images/woodwork/` | part of 268 | Inventory wood |
| `processed/images/metalwork/` | part of 268 | Inventory metal |
| `raw/extracted_images/` | 334 | Same embedded extracts, including duplicate copies of the 268 |
| `raw/downloaded_images/` | 122 | Wikimedia downloads. 22 from the first collection, 100 more from `scripts/scrape_commons_enrich.py`. Most of the new files are 1280-pixel thumbnails |
| `../tuniai_extracted_images/` | 349 | Older extract folder. Includes 81 plates from the 1957 carpet book |

The 1957 plates are **not** in the final CSV. The workbook is missing, so those files have no verified captions. The index is `metadata/orphaned_1957_images.csv`.

Every inventory path in `tuniai_enriched_dataset.csv` points at `processed/images/...`. Every accepted Commons path points at `raw/downloaded_images/...`.

## How the rows are distributed

Inventory records by category, from `tuniai_enriched_dataset.csv`:

| Category | Records |
| --- | ---: |
| costumes | 81 |
| carpets_textiles | 78 |
| jewelry | 67 |
| pottery_ceramics | 10 |
| basketry | 10 |
| metalwork | 9 |
| woodwork | 7 |
| leatherwork | 6 |
| **Total** | **268** |

Local split by category (`reports/local_split_counts.csv`):

| Category | Train | Val | Test |
| --- | ---: | ---: | ---: |
| costumes | 64 | 13 | 13 |
| carpets_textiles | 62 | 10 | 10 |
| jewelry | 47 | 10 | 10 |
| pottery_ceramics | 9 | 2 | 2 |
| metalwork | 7 | 1 | 1 |
| basketry | 6 | 2 | 2 |
| woodwork | 5 | 1 | 1 |
| leatherwork | 4 | 1 | 1 |

Images of the same scene stay in one split. Leather, wood, and metal have a single test image, so a score on those classes is not stable.

## Other CSV files

| File | Use |
| --- | --- |
| `metadata/image_manifest.csv` | The 268 inventory images: size, hash, license label |
| `metadata/sources_metadata.csv` | Books, pages, Commons pages, licenses. Not a model feature |
| `metadata/image_acquisition_log.csv` | Every Commons attempt: downloaded, skipped, or error |
| `metadata/visual_review_decisions.csv` | Accept or reject for the first 22 downloads |
| `processed/craft_knowledge_base.jsonl` | One cultural record per inventory craft, for the text answer after classification |
| `processed/image_text_pairs.jsonl` | Image path plus description. `redistributable` is false for book images |

## What is too small

284 category-labeled images can support a rough 8-class experiment. They cannot support subcategory recognition, and the open-license subset cannot support training.

`python scripts/scrape_commons_enrich.py` already ran on 2026-11-24 and saved 80 files. `python scripts/scrape_commons_enrich.py --focus weak --max-new 30` then added pottery, basketry, leather, and metal files. The script stops at the cap, skips titles already downloaded, and only keeps public-domain, CC0, CC BY, and CC BY-SA images from the Commons API. Another 204 matching files were left queued because of that cap.
