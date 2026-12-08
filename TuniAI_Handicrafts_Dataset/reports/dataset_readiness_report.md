# Dataset readiness report

This report separates the book-and-catalog inventory from the small set of reusable photographs.
No model was trained. Accuracy, F1, and confusion-matrix numbers are not reported.

## Inventory

- Records: 268
- Unique craft ids: 268
- Linked images: 268
- Images that open from the master paths: see data_quality_summary.csv
- Exact duplicate MD5 prefixes in the original manifest: 0
- Perceptual near-duplicate pairs among inventory images (pHash distance <= 8): 125. None are byte-identical. Most distances are 6 or 8, so this list is a review queue, not a set of confirmed copies.
- French descriptions present: 268 / 268 (100.0%)
- Materials stated in the source text: 59 / 268
- Techniques stated in the source text: 80 / 268
- Region strings that are not obviously vague: -57 / 268
- Governorate parsed from the region string: 116
- English glossary glosses: 23
- Cited historical notes (Sejnane / UNESCO only): 3

### Records by category

- costumes: 81
- carpets_textiles: 78
- jewelry: 67
- pottery_ceramics: 10
- basketry: 10
- metalwork: 9
- woodwork: 7
- leatherwork: 6

Image status in the inventory manifest: valid=266, low_resolution=2
License labels on inventory images: institutional=150, book_reproduction=118
Every inventory image has rights_status needs_review. Mean resolution from the Phase 4 report was about 527 by 570 pixels. These are catalog or book reproductions, not a set of contemporary field photographs.

## Newly collected files

- Acquisition-log rows: 188
- Files downloaded: 22
- Release train / val / test: 13 / 2 / 1

The held-out images are a handful of costume photographs. Pottery and carpet groups were too few to place in validation or test, so those classes are train-only and `eval_eligible` is false. A score on one or two images would not be a meaningful benchmark.
Downloaded files that failed visual review stay out of the release split.
The aspirational 50–100 images per subcategory was not met.

## What the dataset can support

### Cultural retrieval on the inventory

The 268 French descriptions can back a lookup once a craft id is known. They cannot by themselves prove a fine-grained visual prediction. Materials and techniques are filled only where the source sentence states them, so many knowledge-base fields stay null.

### Zero-shot CLIP or SigLIP

A zero-shot category prompt is a reasonable experiment on the inventory images for the three large classes (costumes, carpets, jewelry). It was not run in this pipeline: no CLIP or SigLIP weights were loaded, and the book images are not cleared for redistribution. Subcategory prompts would be unreliable because many classes have fewer than ten images and several labels are broad (`other_jewelry`, `woven_textile`, `other_costume`).

### Supervised transfer learning

A ResNet or EfficientNet fine-tune is not justified on the release split, which contains 16 accepted photographs. The inventory has 268 labeled images, but they are unresolved for rights, often small, and mostly one view per object. Held-out scores on that set would also leak if near-duplicate catalog plates were split apart. Supervised training should wait for a larger set of reviewed, reusable photographs.

### Image retrieval

Embedding search over the 268 plates can help a curator find similar catalog images. It is not a recognition benchmark. Near-duplicate pairs, if any, are listed in `metadata/duplicate_candidates.csv` and were not deleted.

## Unknown-class handling

A production classifier should abstain when the top score is low or the predicted subcategory has fewer than ten reviewed photographs. The current taxonomy's catch-all classes are not specific object types.

## Integrity checks

- pass: record_count — master=268 enriched=268
- pass: craft_ids — identifier set
- pass: source_descriptions — description_fr_source matches master description_fr
- pass: inventory_paths — missing=0
- pass: inventory_images_open — opened=268 failed=0
- pass: categories — ['basketry', 'carpets_textiles', 'costumes', 'jewelry', 'leatherwork', 'metalwork', 'pottery_ceramics', 'woodwork']
- pass: subcategories — unknown=0
- pass: train_license — rows=13 bad=0
- pass: train_paths — missing=0
- pass: val_license — rows=2 bad=0
- pass: val_paths — missing=0
- pass: test_license — rows=1 bad=0
- pass: test_paths — missing=0
- pass: no_book_images_in_splits — book_like_paths=0
- pass: no_path_in_two_splits — duplicated_paths=0
- pass: knowledge_base_count — lines=268
- pass: utf8_enriched — enriched csv read as utf-8
