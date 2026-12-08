# Enrichment report

Phase 6 reads the master inventory and writes `processed/tuniai_enriched_dataset.csv`.
The master file is not overwritten.

Materials, techniques, traditional use, and governorate are filled only when those words appear in the inventory text.
English text is a glossary gloss and is labeled as such inside the field. Rows below the coverage threshold stay null.
The only external cultural statement is the UNESCO inscription for Sejnane pottery, stored with its URL.
Generic category defaults from the earlier script (for example assigning silver to every jewel) are not applied.

- Input records: 268
- Output records: 268
- craft_id set unchanged: True
- Source descriptions preserved in description_fr_source: 268
- Materials filled from source text: 59
- Techniques filled from source text: 80
- Traditional use filled from source text: 37
- Governorate names found in region text: 116
- Glossary English glosses: 23
- Cited historical notes: 3

Nulls remain where the inventory does not state the fact.
