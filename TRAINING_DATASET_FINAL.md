# TuniAI training dataset

This is the file to use for pretrained category classification. No model was trained while these tables were built. No label below is human-verified.

## 1. Project root

`c:\Users\user\Desktop\dataset`

The dataset directory is `c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset`.

## 2. Authoritative splits

| Role | Path | Images |
| --- | --- | ---: |
| Train | `TuniAI_Handicrafts_Dataset\for_training\final_train.csv` | 1388 |
| Validation | `TuniAI_Handicrafts_Dataset\for_training\final_val.csv` | 117 |
| Test | `TuniAI_Handicrafts_Dataset\for_training\final_test.csv` | 117 |

Together: 1622 images. Counts by category are also in `for_training\final_split_counts.csv`.

## 3. Real-world test

`TuniAI_Handicrafts_Dataset\for_training\real_world_test.csv` — 25 contemporary Commons photographs.

This file was not rebuilt and was not mixed into train, validation, or the standard test. Its path column is `local_path`, not `image_path`. The label column is still `category`.

## 4. and 5. Category counts

| Category | Train | Val | Test | Val object groups | Test object groups |
| --- | ---: | ---: | ---: | ---: | ---: |
| jewelry | 254 | 20 | 20 | 20 | 20 |
| costumes | 417 | 20 | 20 | 20 | 20 |
| carpets_textiles | 103 | 20 | 21 | 20 | 20 |
| pottery_ceramics | 472 | 20 | 20 | 20 | 20 |
| basketry | 28 | 10 | 10 | 10 | 10 |
| leatherwork | 17 | 3 | 3 | 3 | 3 |
| woodwork | 46 | 13 | 12 | 10 | 10 |
| metalwork | 51 | 11 | 11 | 11 | 11 |

An object group is one inventory record, one Commons file, or one museum accession, plus any exact or very near duplicate joined to it. Every image from a group is in the same split. Image counts can be higher than group counts when a group contains more than one file.

## 6. Image folders

Paths in the CSVs are relative to `TuniAI_Handicrafts_Dataset\`.

| Folder | What it is |
| --- | --- |
| `processed\images_anchor_v2\` | 268 corrected inventory photographs |
| `raw\downloaded_images\` | 46 Wikimedia Commons photographs in the splits, plus the 25 real-world files |
| `raw\quaibranly_candidates\` | 1308 Musée du quai Branly photographs in the splits. The folder also still holds images that were rejected or left for review |

## 7. Resolving a path

```python
from pathlib import Path
import pandas as pd
from PIL import Image

ROOT = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset")
train = pd.read_csv(ROOT / "for_training" / "final_train.csv")
path = ROOT / train.loc[0, "image_path"]
image = Image.open(path).convert("RGB")
```

Do not join `image_path` to the `for_training` folder. Join it to `TuniAI_Handicrafts_Dataset`.

Real-world files:

```python
real = pd.read_csv(ROOT / "for_training" / "real_world_test.csv")
real_path = ROOT / real.loc[0, "local_path"]
```

## 8. Label and class index

The classification label is `category`. The eight names and their stable indexes are in `processed\category_labels.json`:

| Category | Index |
| --- | ---: |
| basketry | 0 |
| carpets_textiles | 1 |
| costumes | 2 |
| jewelry | 3 |
| leatherwork | 4 |
| metalwork | 5 |
| pottery_ceramics | 6 |
| woodwork | 7 |

`scripts\train_category_baseline.py` already reads `for_training\final_train.csv`, `final_val.csv`, and `final_test.csv`. It was not run.

## 9. Columns that matter

On `final_train.csv`, `final_val.csv`, and `final_test.csv`:

| Column | Meaning |
| --- | --- |
| `image_id` | Unique id. 1622 distinct values |
| `craft_id` | Inventory id (`TC0001` …) or museum object number |
| `image_path` | Path relative to the dataset directory |
| `category` | One of the eight labels |
| `subcategory` | Finer label. Provisional for museum rows |
| `object_type` | Object name. Museum rows keep the catalogue title, including French and Arabic designations |
| `annotation_status` | `provisional_inventory`, `model_visual_review`, or `provisional_museum` |
| `license_status` | See section 11 |
| `record_origin` | `inventory_excel` (268), `wikimedia_commons` (46), or `musee_du_quai_branly` (1308) |
| `duplicate_group` | Object group. One group never crosses splits |
| `split` | `train`, `val`, or `test` |
| `human_verified` | `False` on every row |
| `review_actor` | Who assigned the row. Museum rows say `catalogue_metadata_review` |

Museum credit, materials, region, date, and description are not in the training CSV. They are in `metadata\final_image_manifest.csv`, copied only from the museum record. Empty fields were left empty.

## 10. Human verification

Human-verified labels: **0**.

| Status | Images | In the training tables? |
| --- | ---: | --- |
| Provisionally accepted museum rows | 1308 | Yes. `annotation_status` is `provisional_museum` |
| Previously linked inventory rows | 268 | Yes. `provisional_inventory` |
| Previously linked Commons rows | 46 | Yes. `model_visual_review` |
| Museum rows needing a person | 433 | No. `metadata\pending_human_review.csv` |
| Rejected museum rows | 239 | No. `reports\quaibranly_rejected.csv` |

Catalogue text and a metadata rule assigned the museum categories. That is not a human check. Contact sheets for the provisional museum rows are in `reports\quaibranly_contact_sheets\`.

## 11. Licensing

| license_status | Images | Meaning |
| --- | ---: | --- |
| `rights_unresolved` | 1308 | Musée du quai Branly. Not an open license |
| `restricted_unresolved` | 268 | Inventory book or catalogue photographs |
| `cc_by_sa` | 45 | Wikimedia Commons |
| `cc_by` | 1 | Wikimedia Commons |

1576 of 1622 split images do not have a confirmed open license. Do not put them in a public redistribution bundle. The real-world file has its own Commons license columns.

## 12. Do not use these

| Path | Why |
| --- | --- |
| `processed\images\` | Inventory photos paired with the wrong records |
| `processed\final_train.csv` | Older 250-row table from before this rebuild. It may still be locked by another program |
| `archive\not_for_training\` | Superseded CSVs, candidate logs, and the cultural inventory |
| `archive\before_qb_finalize_2026-11-28\` | The splits from immediately before this rebuild |
| `WHERE_TO_TRAIN.md` | Earlier counts. This file replaces it |

## 13. Can every category be evaluated?

Seven categories have at least 10 distinct object groups in validation and 10 in test.

Leather does not. There are 23 distinct leather groups in the whole pool, so the split keeps 17 for training and only 3 for validation and 3 for test. That is not a 10–20 object evaluation. Do not treat a leather score as reliable.

The pottery test is also narrow: 10 tiles, 6 glazed vessels, and 4 other vessels. A high pottery score can mean the model recognized tiles.

## 14. Remaining weaknesses

- No human has confirmed these labels.
- Museum rows are historical collection objects recorded as Tunisia. They are not contemporary workshop photographs. Rows whose country field also named Morocco, Algeria, or Mauritania were left out of the splits (107 rows).
- 433 museum images were not classified confidently (fragments, missing materials, archaeological finds, unmatched titles) and stay in `metadata\pending_human_review.csv`.
- 239 were rejected as outside the eight crafts (coins, samples, instruments, food, weapons, tools).
- 198 perceptual pairs at distance 5–8 were left as separate objects. They do not cross splits only when they already share an accession or an exact hash. Similar but distinct objects were not deleted.
- Exact duplicates and perceptual distance 0–4 were forced into one group. None of those groups cross splits. No split image matches the real-world test by path, SHA-256, or perceptual distance 4 or less.
- Two inventory jewelry files are under 200 pixels on the short side: `TC0023` and `TC0025`.
- Basketry training is only 28 images because 10 groups were reserved for validation and 10 for test.
- Leather, wood, metal, and basketry remain the thinner classes.

## 15. Load the tables in Jupyter

```python
import json
from pathlib import Path
import pandas as pd

ROOT = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset")
train = pd.read_csv(ROOT / "for_training" / "final_train.csv")
val = pd.read_csv(ROOT / "for_training" / "final_val.csv")
test = pd.read_csv(ROOT / "for_training" / "final_test.csv")
labels = json.loads((ROOT / "processed" / "category_labels.json").read_text(encoding="utf-8"))

print(train.category.value_counts())
print(labels)
print(ROOT / train.loc[0, "image_path"])
```

## 16. PyTorch Dataset and DataLoader

```python
from PIL import Image
import torch
from torch.utils.data import Dataset, DataLoader
from torchvision import transforms

class CraftDataset(Dataset):
    def __init__(self, frame, label_to_index, train=False):
        self.frame = frame.reset_index(drop=True)
        self.label_to_index = label_to_index
        if train:
            self.transform = transforms.Compose([
                transforms.Resize(256),
                transforms.RandomResizedCrop(224, scale=(0.7, 1.0)),
                transforms.RandomHorizontalFlip(),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ])
        else:
            self.transform = transforms.Compose([
                transforms.Resize(256),
                transforms.CenterCrop(224),
                transforms.ToTensor(),
                transforms.Normalize([0.485, 0.456, 0.406], [0.229, 0.224, 0.225]),
            ])

    def __len__(self):
        return len(self.frame)

    def __getitem__(self, index):
        row = self.frame.iloc[index]
        with Image.open(ROOT / row.image_path) as image:
            tensor = self.transform(image.convert("RGB"))
        return tensor, self.label_to_index[row.category]

train_loader = DataLoader(
    CraftDataset(train, labels, train=True),
    batch_size=16, shuffle=True, num_workers=0,
)
val_loader = DataLoader(
    CraftDataset(val, labels, train=False),
    batch_size=16, shuffle=False, num_workers=0,
)
```

`ROOT` is the dataset directory from section 15. Fit on `train_loader`. Use `val_loader` only to choose a checkpoint.

## 17. Leave these untouched while training

- `for_training\final_val.csv` — checkpoint selection only, not a place to add images after you have seen the score
- `for_training\final_test.csv` — one final score. Do not use it to pick augmentation, learning rate, or architecture
- `for_training\real_world_test.csv` — a separate contemporary check after the test score. Do not train on it and do not use it to choose the model

`metadata\pending_human_review.csv` is not a training file.
