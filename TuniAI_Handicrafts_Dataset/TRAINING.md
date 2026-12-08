# Training the category classifier

The model to train first predicts the **main category** only:

`basketry`, `carpets_textiles`, `costumes`, `jewelry`, `leatherwork`, `metalwork`, `pottery_ceramics`, `woodwork`.

Do not train subcategory or object type yet. Many of those classes have one to ten pictures, and several Commons frames contain more than one object.

## Which files to use

| File | What it is | Use for training? |
| --- | --- | --- |
| `processed/local_train.csv` | 204 images | Yes |
| `processed/local_val.csv` | 40 images | Yes, for model selection |
| `processed/local_test.csv` | 40 images | Yes, once, after you pick the checkpoint |
| `processed/category_labels.json` | Category name to index | Yes |
| `processed/train.csv` | 13 open-license photos | No. Too small. |
| `processed/craft_knowledge_base.jsonl` | Names and descriptions | After classification, for the text answer. Not an image feature. |

`local_train.csv` mixes two pools:

- Inventory photographs extracted from the Excel books. They are labeled, but their redistribution rights are **not** cleared. Keep them on this machine.
- 16 Wikimedia photographs that were looked at and accepted. Those are CC BY-SA.

Paths in the CSV are relative to `TuniAI_Handicrafts_Dataset/`.

The same physical scene is kept in one split. Groups are built from pHash distance of 4 or less, and from the manual pairs (the two jebba-embroiderer frames, and the two Kairouan showroom frames). No image path is in more than one split.

## Counts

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

Leather, wood, and metal have a single test image. A hit or miss there is not a stable score. Treat macro-F1 with caution, and look at costumes, carpets, and jewelry first.

## Command

From `c:\Users\user\Desktop\dataset`, with the packages in `requirements.txt`:

```
python scripts/train_category_baseline.py --epochs 8 --batch-size 16
```

The script:

1. Loads a pretrained ResNet-18.
2. Replaces the final layer with 8 categories.
3. Uses class weights because costumes, carpets, and jewelry dominate.
4. Augments **training** images only (crop, flip, color jitter). Validation and test are center-cropped.
5. Keeps the epoch with the best validation accuracy.
6. Writes `models/category_resnet18.pt` and `reports/training_baseline.json`.

This machine has CPU PyTorch. Eight epochs is a first baseline, not a tuned model.

## What the model should not do

- Do not feed source title, author, page, or URL into the classifier.
- Do not treat a subcategory prediction as reliable.
- If you add an “unknown” decision later, abstain when the top softmax score is low. The current script always picks one of the eight classes.
- Do not publish the inventory images, or a demo that serves those files, until the book and catalog rights are cleared.

## Cultural answer after the image prediction

Once the category (and, later, a craft id) is known, read `processed/craft_knowledge_base.jsonl`.
Use `description_fr_source` as the inventory wording.
Use `materials`, `techniques`, `governorate`, and `historical_context` only when they are non-null. Empty means the source did not state the fact. The only external historical note is the UNESCO line for Sejnane pottery.

## If you train again

Change `--epochs` or `--seed` and keep the same three CSV files so the test set stays untouched.
Do not move images between `local_train.csv`, `local_val.csv`, and `local_test.csv` after you have reported a test score.
