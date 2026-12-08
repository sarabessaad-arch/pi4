# Targeted acquisition for the five weak categories

Date: 2026-11-24. No model was trained. `final_train.csv`, `final_val.csv`, `final_test.csv`, and `real_world_test.csv` were not changed. Nothing in this pass is human-verified.

## What changed in the search

The earlier Commons scrape searched broad phrases and filled the cap with jewelry and carpets, plus shop streets. This pass searches only object names that already exist in the inventory.

The list is `TuniAI_Handicrafts_Dataset/metadata/weak_craft_types.csv`. Each row cites the inventory craft ids it comes from. Queries are French, Arabic, and English spellings of that same object, plus a Tunisian place when the object name is not itself a Tunisian place (Sejnane, Guellala). Examples: olive-wood bowl (TC0149), carved chest (TC0152), moucharabieh (TC0154), carved door (TC0153), balgha (TC0160), copper tray (TC0194), mabkhara (TC0197), door knocker (TC0201), Sejnane pottery (TC0174–TC0176), Guellala jar (TC0177), Nabeul ceramic (TC0178–TC0179), gargoulette (TC0180), couffin (TC0184), halfa mat (TC0185–TC0190), palm fan (TC0187), scourtin (TC0192).

A file was downloaded only when the title or description named that object and a Tunisian place, and the license was public domain, CC0, CC BY, or CC BY-SA. NC and ND were skipped. Banknotes, archaeological mixed cases, restaurant dishes, fishing scenes, paintings, and “people at work” / vendor titles were excluded after the download log was inspected. Those files can still sit in the folder; they are not in the candidate table.

Sources actually queried: the Wikimedia Commons API, and Europeana search (`reusability=open`). Europeana returned objects from the Badisches Landesmuseum Karlsruhe. No other museum API returned a file in this run.

## What was kept

Candidate table: `processed/targeted_weak_candidates.csv`  
Files: `raw/targeted_weak_candidates/`  
Contact sheets: `reports/targeted_contact_sheets/`  
Full attempt log, including skips: `metadata/targeted_acquisition_log.csv`

| Category | Candidate photos | Distinct perceptual-hash groups | Toward the aim of 60 |
| --- | ---: | ---: | --- |
| woodwork | 1 | 1 | 59 short. One carved door at Tourbet El Bey, Tunis. No olive-wood bowl, chest, or moucharabieh passed the filter. |
| leatherwork | 0 | 0 | No object photograph. A balgha vendor and a bag-seller scene were excluded as shop scenes. |
| metalwork | 1 | 1 | One door knocker in the Hafsia, Tunis. No copper tray, teapot, lantern, or mabkhara. A coppersmith portrait was excluded. |
| basketry | 2 | 2 | One couffin on a plain background, one palm-leaf fan. A wall of mixed baskets and pottery was excluded. No halfa mat or scourtin. |
| pottery_ceramics | 11 | 11 | Six Sejnane vessels from the Badisches Landesmuseum (CC0, about 400 px on the long side), plus Nabeul plates and cups and one stack of gargoulettes. Guellala did not return a usable file. |

Total candidates: **15 photographs, 15 object groups, 0 human-verified labels.**  
Repositories: Wikimedia Commons (9) and Europeana / Badisches Landesmuseum Karlsruhe (6).

The log records the page URL, creator, license, attribution, object name, proposed category, and the Tunisia evidence string (`object_and_place`). `human_verified` is false and `review_actor` is empty.

## Review, then integration

`scripts/review_server.py` now puts these 15 images first in the queue.

```
python scripts/review_server.py
```

Open `http://127.0.0.1:8765`. Approving a row writes `metadata/human_review_decisions.csv`. That is the only step that sets `human_verified`.

`scripts/integrate_targeted_after_review.py` refuses to run until those decisions exist. It writes `processed/targeted_approved.csv` only. It does not rebuild train, validation, or the real-world test. Group-aware splits for these photos should wait until you have approved them, because 15 images cannot fill a 60-image category or a real held-out test.

## Gaps that are still open

Open-license object photographs are still missing for olive wood, moucharabieh, wooden chests, babouche as an isolated shoe, saddles, bookbinding, copper trays and teapots, incense burners, Guellala jars, halfa mats, and scourtins. Commons searches for those names mostly returned books, maps, and unrelated Tunisia pages. The 60-image aim was not treated as a quota and was not met.
