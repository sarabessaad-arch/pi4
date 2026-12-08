# TuniAI objective 3: handicraft recognition

Photo, text, voice, or a combination in; a sourced cultural answer out.

| Step in the design | Code |
| --- | --- |
| 1. Input: photo, text, voice | `tuniai/app.py`, `tuniai/voice.py` (Whisper, local) |
| 2A. Image classifier | SigLIP 2 features + logistic regression, `tuniai/train.py` |
| 2B. Visual retrieval | cosine similarity in the same SigLIP 2 space, `tuniai/engine.py` |
| 3. Candidate matching | `Engine.analyse` combines category, similarity and words (`tuniai/text_search.py`) |
| 4. Cultural knowledge base | 1,617 sourced records, `tuniai/build_kb.py` |
| 5. Evidence and uncertainty | `Engine.level`, `Engine.shared_facts` |
| 6. Response | web page in English, French, Arabic; JSON from `POST /api/ask` |

## Run

```
.venv\Scripts\python -m uvicorn tuniai.app:app --port 8000
```

Open http://localhost:8000. Keep it local: most reference photos have no cleared redistribution rights.

## Rebuild

Needed on a new machine, or after changing data. `train` needs the Imagenette photos
(https://s3.amazonaws.com/fast-ai-imageclas/imagenette2-160.tgz) unpacked in `external/`.

```
python -m tuniai.build_kb
python -m tuniai.train
python -m tuniai.evaluate
python -m pytest tests
```

## Results

Corrected labels; test and real-world photos were not used for fitting or for choosing limits.

| Accuracy / macro-F1 | Old ResNet-18 (layer 4) | This module |
| --- | --- | --- |
| Test, 117 photos | 76% / 0.71 | **92% / 0.92** |
| Real-world, 25 photos | 36% / 0.33 | **76% / 0.78** |

- When it names an object type on the test set (84 of 117 photos), the type is right 81% of the time.
  On the 9 real-world photos where it names a type, 6 are right.
- Material statements on the test set: 49 of 53 right.
- Non-craft photos declined: 299 of 300 (Imagenette: dogs, trucks, churches...). Look-alikes such as
  foreign crafts were not tested and will be accepted.
- Text questions: 22 of 25 right and 3 declined when first asked. Missing words were then added (now 24 of 25).
- A one-word material hint neither helps nor hurts the photo result on the test set (94% both ways).

## Richer answers for costumes and details

- Worn costumes are matched on the garment alone (`tuniai/garment.py`). With the same costume pasted into a new
  scene, the right reference comes first 98% of the time, against 86% for the whole photo. On unchanged catalogue
  photos it is not better at finding the town (35% vs 39%; always answering Tunis gives 44%), so no region is claimed
  for a costume photo. Closest styles are listed as possibilities.
- Visible details come from detectors checked against museum text (`tuniai/details.py`): 87 of 96 statements right
  on val+test. Details below 80% precision (lace, fringes, filigree, coral, enamel, handles) were dropped.
- Descriptive words ("flashy design") are used when they fit the photo. They change the order of similar objects
  very little (62.2% vs 61.8% agreement on val).

## Rules worth knowing

- Original CSVs are unchanged. The fixes are in `tuniai/data/label_corrections.csv`, each with its reason.
- Leather shoes (balgha, babouches) are leatherwork. Wooden clogs (qobqab) remain costumes.
- A fact is shown only if at least 80% of the similar records that document it agree (minimum 3 records).
- A new photo of a catalogued object is never reported as that exact object: sibling objects look as similar.
- English record text is machine-translated; the Arabic interface shows records in French.
- Historical notes are in `tuniai/data/context_notes.json`, each with its source link.

## Outside material

- SigLIP 2, multilingual E5, Opus-MT and Whisper: pretrained models.
- SegFormer clothes parser (`mattmdjaga/segformer_b2_clothes`): listed under a non-standard licence ("other").
  Check it before any commercial use.
- Six Wikimedia Commons photos of Moroccan-style slippers, training only; credits in `external/commons/review.csv`.
- Reviewed but not used: MORART-1K (closest dataset, access-restricted on Zenodo),
  idrissalk/moroccan-handicrafts-classification (no licence, no images),
  hamani115/clip-arab-cultural-heritage-retrieval (no licence; same CLIP-style retrieval idea).
