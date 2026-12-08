# TuniAI project handoff

Date: 2026-11-24. No model has been trained. Do not treat model visual inspection as human verification. `metadata/human_review_decisions.csv` does not exist yet.

## Anchor repair (2026-11-24, later)

The inventory images in `processed/images/` were paired to the wrong rows. `sorted(xl/media)` orders `image10` before `image2`, and `tradtionnel (1).xlsx` stores in-cell images that openpyxl does not list as drawings. 259 of 268 inventory images were relinked from the real Excel anchors. 9 were already the anchored file. 0 rows lacked a unique anchor.

Use `processed/final_train.csv`, `final_val.csv`, and `final_test.csv`. Their inventory paths now point at `processed/images_anchor_v2/`. The old scrambled files remain in `processed/images/` for the archived CSVs in `archive/before_anchor_repair_2026-11-24/`. `processed/tuniai_master_dataset.csv` was not changed and still points at the scrambled files. `local_train.csv`, `local_val.csv`, and `local_test.csv` were also left unchanged.

Audit: `reports/image_anchor_audit_report.md`. The dataset is still not human-verified and is not ready for a reliable model. Subcategory keywords can still disagree with the designation (a bridal jebba can be tagged `male_costume` because `jebba` is tested before `mari`).

## Authoritative files

Project root: `c:\Users\user\Desktop\dataset`. Dataset folder: `TuniAI_Handicrafts_Dataset`.

| Role | Path | Rows |
| --- | --- | ---: |
| Cultural inventory (final text) | `TuniAI_Handicrafts_Dataset/processed/tuniai_enriched_dataset.csv` | 268 |
| Unmodified master (do not overwrite) | `TuniAI_Handicrafts_Dataset/processed/tuniai_master_dataset.csv` | 268 |
| Image labels for a future model | `processed/final_train.csv`, `final_val.csv`, `final_test.csv` | 240 / 33 / 41 |
| Contemporary test, not in those splits | `processed/real_world_test.csv` | 25 |
| Older local split (kept, do not use as current) | `processed/local_train.csv`, `local_val.csv`, `local_test.csv` | 204 / 40 / 40 |
| Open-license-only split (too small) | `processed/train.csv`, `val.csv`, `test.csv` | 13 / 2 / 1 |
| Taxonomy | `metadata/taxonomy.json` | 8 categories |
| Book/page provenance | `metadata/sources_metadata_inventory.csv` | inventory sources |
| Sources including Commons | `metadata/sources_metadata.csv` | inventory plus later rows |

`final_*.csv` paths are relative to `TuniAI_Handicrafts_Dataset/`. Inventory images are under `processed/images/<category>/` (268 files). Commons files are under `raw/downloaded_images/` (122 files after the first collection plus the later weak-category files; count the directory rather than assuming 122 if more were saved). The 81 plates from the missing 1957 carpet workbook are only in `tuniai_extracted_images/` and `metadata/orphaned_1957_images.csv`. They are not labeled records.

Book and catalog images have `license_status=restricted_unresolved`. They must not go in a redistribution zip. `tuniai_cleared_assets.zip` at the project root contains cleared Commons files only (71 at pack time).

## What is already done

- Phases 1–4: four Excel inventories merged to 268 records; images extracted; taxonomy written. Master CSV was not overwritten by later enrichment.
- Phase 6: `scripts/phase6_enrich.py` fills materials, techniques, use, and governorate only when the French source sentence states them. UNESCO Sejnane note is the only external historical citation (`metadata/enrichment_citations.csv`). Tests: `scripts/test_phase6_enrichment.py` (passed earlier).
- Commons collection: `scripts/scrape_commons_enrich.py` saved 100 candidates (`processed/commons_new_candidates.csv`).
- Those 100 were inspected on contact sheets `reports/contact_sheets/contact_01.jpg`–`contact_09.jpg`. Decisions in `metadata/commons_candidate_review.csv`, actor `model_visual_inspection`, `human_verified=false` on every row: 41 accept_object, 14 accept_real_world, 6 duplicate_hold, 19 reject, 20 needs_confirmation.
- `metadata/approved_commons.csv` has 71 rows (those accepts plus 16 earlier accepts).
- Final splits rebuilt by `scripts/finalize_dataset.py`. Val and test contain only costumes, carpets, and jewelry. Basketry, pottery, leather, wood, and metal are train-only because a tiny held-out set would be misleading.
- `final_split_counts.csv`: train/val/test — basketry 10/0/0, carpets 58/11/19, costumes 63/12/12, jewelry 68/10/10, leather 9/0/0, metal 10/0/0, pottery 15/0/0, wood 7/0/0.
- Human-verified count in `final_train`, `final_val`, and `final_test`: 0.
- Duplicate flagging: `scripts/flag_duplicate_groups.py` wrote `reports/suspicious_duplicate_groups.csv` (300 pairs within pHash distance 10). 14 are `likely_same_or_crop` and do not cross splits. 71 are `suspicious_review` and do cross splits. Nothing was auto-deleted.
- Real-world test image counts: carpets 10, costumes 7, pottery 4, jewelry 3, leather 1. Basketry, metal, and wood are absent. Distinct scenes are slightly lower than these image counts where a duplicate group has more than one frame. Target of 10–20 verified objects per category is not met. No pHash leak was found against the final splits at distance 8 (`reports/duplicate_leakage_report.csv` was empty after the last finalize run).

## Outstanding human review

Review server: `python scripts/review_server.py` then open `http://127.0.0.1:8765`. It was started in the last session; if the port is closed, start it again. It does not modify source CSVs. Decisions append to `metadata/human_review_decisions.csv`.

Queue order (342 when the 8 new files are present):

1. 20 pending Commons rows, `metadata/needs_confirmation.csv`. Sheets: `reports/contact_sheets/needs_confirmation_01.jpg` and `_02.jpg`.
2. 8 new weak-category files, `processed/weak_category_candidates.csv`. Sheet: `reports/contact_sheets/weak_candidates_01.jpg`.
3. `final_val.csv` (33), then `final_test.csv` (41), then `final_train.csv` (240).

Keys: a approve, c correct, u uncertain, r reject. `human_verified` is true only for approve, correct, or reject.

`scripts/rebuild_after_human_review.py` currently refuses to rebuild splits. It only reports how many val/test paths still lack a human decision. Do not point it at `final_*.csv` until the queue for val and test has been saved.

## Weak-category collection still to do

`scripts/collect_weak_categories.py` last result (`processed/weak_category_candidates.csv`): basketry 3, pottery 2, metal 2, leather 1, wood 0. All are `needs_review`, not in any split.

Still needed before any category can be called evaluable:

- Wood: no approved contemporary photograph.
- Leather, metal, basketry, pottery: far below 50 distinct checked photographs, and below 10 real-world test objects.
- Do not add files that lack a craft term plus a Tunisian place or a Tunisia-specific Commons category.
- Do not move candidates into `final_*.csv` or `real_world_test.csv` before a human decision.
- Another 204 Commons matches were left queued by the cap in `image_acquisition_log.csv` (`queued_over_global_cap`). Many are jewelry and carpets, not the weak classes.

## Known bugs and incomplete work

- Inventory images in the final splits are `provisional_inventory` / `not_reinspected_this_pass`. All 268 book pictures were not re-opened in the last review.
- `rebuild_after_human_review.py` does not yet apply decisions. Extending it is future work, after the CSV exists.
- `flag_duplicate_groups.py` distance 8–10 is noisy on catalog plates. Review `suspicious_review` rows; do not merge on that band alone.
- `scrape_commons_enrich.py` can fill its cap with jewelry and carpets before weak classes. Use `collect_weak_categories.py` for those classes.
- Commons original URLs often return HTTP 429. Downloads are 1280px thumbnails (`pixel_fidelity=wikimedia_thumbnail_1280`), not camera originals.
- `review_server.py` loads the queue per request, so new candidates appear after a browser refresh. Decisions already stored are skipped.
- `commons_new_candidates.csv` has 100 data rows; the header makes the file look like 101 lines. It is not the training table.
- Two `Balgha` costume rows (TC0129, TC0138) were kept as separate inventory records.

## Scripts to reuse

| Script | Use |
| --- | --- |
| `scripts/review_server.py` | Human review UI |
| `scripts/collect_weak_categories.py` | More Commons files for the five weak classes |
| `scripts/scrape_commons_enrich.py` | General Commons collector; resumable via the acquisition log |
| `scripts/finalize_dataset.py` | Last split builder. Re-run only if review rules change. It overwrites `final_*.csv` and `real_world_test.csv`. |
| `scripts/rebuild_after_human_review.py` | Gate that currently does not rebuild |
| `scripts/flag_duplicate_groups.py` | pHash bands for human review |
| `scripts/phase6_enrich.py` | Cultural enrichment from source text. Does not overwrite the master. |
| `scripts/test_phase6_enrichment.py` | Enrichment tests |
| `scripts/quality_validation.py` | Path, license, and taxonomy checks for the older open split |
| `scripts/train_category_baseline.py` | Exists. Do not run until labels are human-checked. |

Do not re-run `phase2_3_merge_extract.py` or `phase1_audit.py` unless a source workbook changes. Do not run the old Phase 6 logic that filled every missing material from the category name; that path was removed.

## Exact next steps

1. Start `python scripts/review_server.py` if `http://127.0.0.1:8765` is down.
2. Review the 20 pending Commons images, then the 8 weak-category images, then `final_val.csv` and `final_test.csv`.
3. Confirm or reject rows in `reports/suspicious_duplicate_groups.csv` where `band=suspicious_review` and `crosses_split=true`.
4. Only after `human_review_decisions.csv` covers val and test, extend `rebuild_after_human_review.py` to drop rejects, apply corrections, keep duplicate groups in one split, and leave any category with fewer than 10 human-approved held-out images marked not evaluable.
5. Keep collecting wood, leather, metal, basketry, and pottery from Commons with `collect_weak_categories.py`. Put new files through the review screen before they enter a split or the real-world test.
6. Do not claim the dataset is ready for reliable training while human-verified counts are zero and the five weak categories have no real evaluation set.
