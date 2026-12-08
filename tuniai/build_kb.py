"""Merge the book inventory and the museum catalogue into one sourced knowledge base.

Every fact is copied from its source record. Nothing is inferred from the category.
English descriptions are machine translations and are stored as such.

    python -m tuniai.build_kb
"""
import json
import re

import pandas as pd

from .config import ARTIFACTS, DATA, DATASET, TRANSLATOR
from .data_loading import load_records

ARCHIVE = DATASET / "archive" / "not_for_training" / "metadata"
MUSEUM = "Musée du quai Branly – Jacques Chirac"


def clean(text) -> str:
    text = re.sub(r"<br\s*/?>", " ; ", str(text or ""))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip(" ;-")


def split_materials(raw: str):
    """Museum field: 'materials<br>technique<br>notes'. Returns (materials list, technique note)."""
    first, _, rest = str(raw or "").partition("<br>")
    parts = [p.strip(" .?").lower() for p in re.split(r",|;| et ", clean(first))]
    return [p for p in parts if 1 < len(p) <= 40], clean(rest)


# (word in the French source, wrong English, right English): systematic translator mistakes.
REPAIRS = [(r"argent", r"\bmoney\b", "silver"), (r"paillette", r"\bglitters?\b", "sequins"),
           (r"verniss", r"\bvarnished\b", "glazed"), (r"coiffe", r"\bhairstyles?\b", "headdress"),
           (r"\blames?\b", r"\bblades?\b", "metal strip"), (r"cannetille", r"\bcandles?\b", "coiled metal thread"),
           (r"fils? d'(or|argent)", r"\bsons?\b", "thread")]


def repair(french: str, english: str) -> str:
    if re.search(r"[ṭḍṣẓġḥāūī]", french) or re.search(r"[一-鿿]|-{5}", english):
        return ""  # the translator garbles transliterated Arabic: show the French original instead
    for source, wrong, right in REPAIRS:
        if re.search(source, french, re.I):
            english = re.sub(wrong, lambda m: right.capitalize() if m[0][0].isupper() else right, english, flags=re.I)
    return english


def context_for(record, notes):
    haystack = " ".join(str(record[k]) for k in ("name", "local_name", "description", "region", "materials", "techniques"))
    return [n["id"] for n in notes
            if record["category"] in n["match"]["category"] and re.search(n["match"]["text"], haystack, re.I)]


def build() -> list[dict]:
    notes = json.loads((DATA / "context_notes.json").read_text(encoding="utf-8"))
    df = load_records()
    with open(DATASET / "processed" / "craft_knowledge_base.jsonl", encoding="utf-8") as f:
        inventory = {r["craft_id"]: r for r in map(json.loads, f)}
    books = pd.read_csv(ARCHIVE / "sources_metadata_inventory.csv", encoding="utf-8-sig", dtype=str).fillna("")
    books = books.drop_duplicates("craft_id").set_index("craft_id")
    commons = pd.read_csv(ARCHIVE / "approved_commons.csv", encoding="utf-8-sig", dtype=str).fillna("")
    commons = commons.drop_duplicates("local_path").set_index("local_path")

    records = []
    for row in df.itertuples():
        name, _, local = row.object_type.partition("|")
        rec = dict(id=row.image_id, image=row.image_path.replace("\\", "/"), split=row.split, origin=row.record_origin,
                   category=row.category, subcategory=row.subcategory, name=clean(name), local_name=clean(local),
                   description="", description_en="", materials=[], techniques="", region="", date="", use="",
                   license=row.license_status)
        if row.record_origin == "musee_du_quai_branly":
            rec["materials"], rec["techniques"] = split_materials(row.materials)
            region = clean(row.region).replace(" | ", ", ")
            rec.update(description=clean(row.description), region="" if region == "Tunisie" else region,
                       date=clean(row.date), use=clean(row.credit),
                       source=dict(title=MUSEUM, ref=row.museum_object_number, url=row.source_page, type="museum"))
        elif row.record_origin == "inventory_excel":
            inv, book = inventory[row.craft_id], books.loc[row.craft_id]
            page = book.source_page.removesuffix(".0")
            rec.update(description=clean(inv["description_fr"]), region=clean(inv["governorate"]),
                       materials=[m.strip().lower() for m in re.split(r"[,;]", inv["materials"] or "") if m.strip()],
                       techniques=clean(inv["techniques"]),
                       use=clean(re.sub(r",? d'après la description source", "", inv["traditional_use"] or "")),
                       source=dict(title=", ".join(x for x in (book.source_author, book.source_title) if x),
                                   ref=f"p. {page}" if page else row.craft_id, url=book.source_url, type="book"))
        else:
            info = commons.loc[row.image_path] if row.image_path in commons.index else {}
            rec.update(name=re.sub(r"\.(jpe?g|png)$", "", rec["name"], flags=re.I),
                       source=dict(title="Wikimedia Commons", ref=row.craft_id,
                                   url=info.get("source_page", ""), type="commons"))
        rec["context"] = context_for(rec, notes)
        records.append(rec)
    return records


def translate(records, batch=24):
    import torch
    from transformers import MarianMTModel, MarianTokenizer
    device = "cuda" if torch.cuda.is_available() else "cpu"
    tok = MarianTokenizer.from_pretrained(TRANSLATOR)
    model = MarianMTModel.from_pretrained(TRANSLATOR).to(device).eval()
    materials = json.loads((DATA / "materials_en.json").read_text(encoding="utf-8"))
    titles = json.loads((DATA / "titles_en.json").read_text(encoding="utf-8"))
    cache_file = ARTIFACTS / "translations.json"
    cache = json.loads(cache_file.read_text(encoding="utf-8")) if cache_file.exists() else {}
    wanted = {r[k] for r in records for k in ("name", "description", "use", "techniques", "date") if r[k]}
    # Split into sentences: Marian truncates long inputs.
    pieces = {t: [s for s in re.split(r"(?<=[.;!?])\s+", t) if s.strip()] for t in wanted if t not in cache}
    todo = sorted({s for p in pieces.values() for s in p}, key=len)
    done = {}
    for i in range(0, len(todo), batch):
        enc = tok(todo[i:i + batch], return_tensors="pt", padding=True, truncation=True, max_length=300).to(device)
        with torch.no_grad():
            out = model.generate(**enc, num_beams=2, max_new_tokens=300)
        done.update(zip(todo[i:i + batch], tok.batch_decode(out, skip_special_tokens=True)))
    cache.update({t: " ".join(done[s] for s in p) for t, p in pieces.items()})
    cache_file.write_text(json.dumps(cache, ensure_ascii=False), encoding="utf-8")
    for r in records:
        for k in ("name", "description", "use", "techniques", "date"):
            r[f"{k}_en"] = repair(r[k], cache.get(r[k], ""))
        r["name_en"] = titles.get(r["id"], r["name_en"])
        # Hand-written glossary: the translator renders "argent" as "money". Unlisted terms stay French.
        r["materials_en"] = [materials.get(m, m) for m in r["materials"]]


def main():
    ARTIFACTS.mkdir(exist_ok=True)
    records = build()
    translate(records)
    with open(ARTIFACTS / "knowledge_base.jsonl", "w", encoding="utf-8") as f:
        f.writelines(json.dumps(r, ensure_ascii=False) + "\n" for r in records)
    filled = {k: sum(bool(r[k]) for r in records)
              for k in ("description", "materials", "techniques", "region", "date", "use", "context")}
    print(f"{len(records)} records. Filled: {filled}")


if __name__ == "__main__":
    main()
