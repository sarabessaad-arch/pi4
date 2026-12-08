# Dataset card — TuniAI Handicrafts

## Intended use

Support experiments for an image classifier and a cultural lookup of Tunisian handicrafts.
Suitable now as a curated inventory plus a small reviewed Commons subset.
Not sufficient for a claim of fine-grained recognition accuracy.

## Review status

A model looked at 100 additional Commons photographs on 2026-11-24. That inspection is not human verification. 19 were rejected, 20 still need a person, and the accepted frames are split between `final_train.csv` and `processed/real_world_test.csv`. See `reports/final_dataset_quality_report.md`.

## Composition

- Inventory: 268 objects, 268 linked images, 8 categories.
- Materials stated in source text: 59. Techniques stated: 80. Glossary English glosses: 23. Cited historical notes: 3.
- Commons downloads: 22 unique files. Visually accepted: 16. Visually rejected: 6.
- Release images: train 13, validation 2, test 1.

## Provenance

Inventory rows were transcribed from the Excel workbooks named in the README.
Commons rows record the file page, creator string, license short name, and retrieval date in `metadata/image_acquisition_log.csv`.
The Sejnane historical note cites https://ich.unesco.org/en/RL/pottery-skills-of-the-women-of-sejnane-01406 and is marked as external.

## Annotation

Inventory labels were mapped to the taxonomy by the earlier merge and remain `provisional`.
Commons labels were checked by looking at each downloaded file on 2026-11-17.
Files that show the wrong subject, or more than one craft class, were rejected.
Multi-object scenes that stay inside one class were accepted and noted.

## Biases and limits

The inventory is heavy in costumes, carpets, and jewelry, and light in pottery, basketry, leather, wood, and metal.
Regions are often vague. Governorate is recorded only when the region string names one.
Images are mostly one catalog view per object, often small, and not contemporary field photographs.
Commons additions favor Sejnane pottery, the chechia, the jebba, and Kairouan carpet displays because those were the reusable files found.
Shop signs and street scenes were rejected rather than forced into a class.

## Licensing

Release images are CC BY-SA 4.0 in this collection. Attribution is the creator field plus the Commons page URL.
Inventory images are not cleared for redistribution. The 1957 plates are not labeled and are not in the zip.

## Evaluation

Use group-aware splits. Do not score a subcategory that has `eval_eligible=false`.
Prefer an abstain option when the image may be outside the taxonomy.
Do not treat source titles or page numbers as classification features.
