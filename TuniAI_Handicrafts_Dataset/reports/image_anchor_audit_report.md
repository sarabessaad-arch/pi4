# Image anchor audit

Inspected inventory records: 268

| Status | Rows |
| --- | ---: |
| Already linked to the anchored image | 9 |
| Relinked to the anchored image | 259 |
| Left unchanged for manual review | 0 |

## Root cause

`scripts/phase2_3_merge_extract.py` and `scripts/phase2_3_fix_tapis.py` listed `xl/media` with `sorted()`, which orders `image1`, `image10`, `image11` before `image2`. They then assigned that list to data rows in row order. Drawing anchors were not read.

For the three book workbooks the anchors are `oneCellAnchor` elements in `xl/drawings/drawing1.xml`. Each image sits on the photo cell of one inventory row, and the relationship target is `xl/media/imageN` with N in numeric order.

`tradtionnel (1).xlsx` has no drawing part. Its 84 pictures are in-cell images (`xl/richData`). openpyxl reports no anchors, which is why the merge comment said the images were floating. The cell `vm` attribute points at the rich-value block, and that block points at the media file. The merge also sorted those records by sheet name, so a jewelry photograph could be written into a wood or costume folder.

Cultural text was not moved. Each craft id keeps the designation and description from its Excel row. Only the image file attached to that row changed, and only when that row had exactly one anchor.

## What was written

- Corrected files: `processed/images_anchor_v2/`
- Previous CSVs: `archive/before_anchor_repair_2026-11-24/`
- `processed/tuniai_master_dataset.csv` was not modified. It still has the old image paths.
- Working copies updated: enriched CSV, image manifests, `restricted_local_index.csv`, `craft_knowledge_base.jsonl`, `image_text_pairs.jsonl`, `final_train.csv`, `final_val.csv`, `final_test.csv`.
- Audit table: `reports/image_anchor_audit.csv`
- Side-by-side sheets: `reports/anchor_audit_sheets/`
- Samples from the corrected splits: `reports/corrected_contact_sheets/`

Final split counts after the rebuild:

```
category  basketry  carpets_textiles  costumes  jewelry  leatherwork  metalwork  pottery_ceramics  woodwork
split                                                                                                      
test             0                10        12       10            0          0                 0         0
train           10                68        63       68            9         10                15         7
val              0                10        12       10            0          0                 0         0
```

Real-world leakage pairs at pHash distance 8 or less: 0
Cross-split near duplicates at distance 8 or less: 25

Unresolved rows: 0

None.

These labels are still not human-verified. The anchor repair makes the inventory image follow its Excel row. It does not make the dataset ready for a reliable recognition model.
