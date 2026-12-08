# Where to train

The counts below are outdated. Use `TRAINING_DATASET_FINAL.md` in the project root. The tables to load are still `TuniAI_Handicrafts_Dataset/for_training/final_train.csv`, `final_val.csv`, and `final_test.csv`.

# Where to train (previous notes)

Open this file when you want the current training tables and the image folders they use. Paths below are relative to `TuniAI_Handicrafts_Dataset/` unless noted. Image paths inside the CSVs are also relative to that folder, not to `for_training/`.

## Tables

| File | Rows | Role |
| --- | ---: | --- |
| `for_training/final_train.csv` | 421 | Fit the model |
| `for_training/final_val.csv` | 32 | Choose the checkpoint |
| `for_training/final_test.csv` | 32 | Score once |
| `for_training/real_world_test.csv` | 25 | Separate check after training. Do not mix it into the fit |
| `for_training/final_split_counts.csv` | — | Row counts by category |

The label column is `category`. Values are `basketry`, `carpets_textiles`, `costumes`, `jewelry`, `leatherwork`, `metalwork`, `pottery_ceramics`, `woodwork`.

`final_train.csv`, `final_val.csv`, and `final_test.csv` store the picture in `image_path`. `real_world_test.csv` stores it in `local_path`.

Train counts: basketry 16, carpets 80, costumes 126, jewelry 90, leather 12, metal 17, pottery 64, wood 16.

Val and test only contain carpets, costumes, and jewelry (10 / 12 / 10 in each). Basketry, leather, metal, pottery, and wood are train-only, so a test score does not cover those five.

`human_verified` is false on these rows. Museum rows in train have `license_status` `rights_unresolved`. Commons rows keep their Commons license. Inventory rows are `restricted_unresolved`.

## Image folders

Join `image_path` or `local_path` to `TuniAI_Handicrafts_Dataset/`.

| Folder | What it is | Used by |
| --- | --- | --- |
| `processed/images_anchor_v2/` | Inventory photos, one file per craft, filed by category | Train, val, test |
| `raw/downloaded_images/` | Wikimedia Commons photos | Train, and every real-world row |
| `raw/quaibranly_candidates/` | Musée du quai Branly photos, country Tunisie | Train only |

`processed/category_labels.json` maps the eight category names to class indexes 0–7. `scripts/train_category_baseline.py` reads that file and the three `for_training/final_*.csv` tables. From the project root:

```
python scripts/train_category_baseline.py
```

## Do not train on these

`processed/final_train.csv` is the older 250-row table from before the museum rows were added. It was open in another program and could not be moved. It has no Quai Branly images.

`processed/images/` is the earlier inventory extract whose pictures were paired with the wrong records. The corrected inventory files are in `processed/images_anchor_v2/`.

Older CSVs (local splits, candidate lists, manifests, the cultural inventory, and review logs) are in `archive/not_for_training/`.
