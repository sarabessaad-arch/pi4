"""Append Quai Branly Tunisia objects to final_train.csv.

Images stay in raw/quaibranly_candidates/. The training table already points
at more than one image folder (inventory under processed/images_anchor_v2/,
Commons under raw/downloaded_images/). Copying museum files into the repaired
inventory folders would mix two sources.

Rows go to train only. They are not human-verified, license_status stays
rights_unresolved, and eval_eligible is false, so they are not added to
final_val.csv or final_test.csv. Records whose title and materials do not
match a taxonomy category are left out of the training table.
"""

from __future__ import annotations

import csv
import shutil
import unicodedata
from pathlib import Path

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
QB = DATASET / "processed" / "quaibranly_candidates.csv"
TRAIN = DATASET / "processed" / "final_train.csv"
COUNTS = DATASET / "reports" / "final_split_counts.csv"
BACKUP = DATASET / "archive" / "before_quaibranly_merge_2026-11-28"

TAXONOMY = {
    "jewelry": ("CAT01", {
        "fibula": "SUB0101", "necklace": "SUB0102", "bracelet": "SUB0103",
        "earring": "SUB0104", "pendant": "SUB0105", "ring": "SUB0106",
        "headpiece": "SUB0107", "ankle_bracelet": "SUB0108", "brooch": "SUB0109",
        "pectoral": "SUB0110", "diadem": "SUB0111", "chain": "SUB0112",
        "amulet": "SUB0113", "other_jewelry": "SUB0199",
    }),
    "costumes": ("CAT02", {
        "female_costume": "SUB0201", "male_costume": "SUB0202", "headwear": "SUB0203",
        "footwear": "SUB0204", "accessory": "SUB0205", "bridal": "SUB0206",
        "other_costume": "SUB0299",
    }),
    "carpets_textiles": ("CAT03", {
        "knotted_carpet": "SUB0301", "mergoum": "SUB0302", "klim": "SUB0303",
        "embroidery": "SUB0304", "woven_textile": "SUB0305", "blanket": "SUB0306",
        "other_textile": "SUB0399",
    }),
    "pottery_ceramics": ("CAT04", {
        "traditional_pottery": "SUB0401", "figurine": "SUB0402", "tile": "SUB0403",
        "glazed_ceramic": "SUB0404", "other_pottery": "SUB0499",
    }),
    "basketry": ("CAT05", {
        "basket": "SUB0501", "mat": "SUB0502", "fan": "SUB0503", "other_basketry": "SUB0599",
    }),
    "leatherwork": ("CAT06", {
        "bag": "SUB0601", "saddle": "SUB0602", "shoe": "SUB0603", "other_leather": "SUB0699",
    }),
    "woodwork": ("CAT07", {
        "carved_wood": "SUB0701", "turned_wood": "SUB0702", "domestic_utensil": "SUB0703",
        "furniture": "SUB0704", "other_wood": "SUB0799",
    }),
    "metalwork": ("CAT08", {
        "copperware": "SUB0801", "ironwork": "SUB0802", "tinware": "SUB0803", "other_metal": "SUB0899",
    }),
}


def fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def has_any(text: str, words: tuple[str, ...]) -> bool:
    return any(word in text for word in words)


def classify(title: str, materials: str) -> tuple[str, str] | None:
    title_l = fold(title.split("|")[0])
    full = fold(title)
    materials_l = fold(materials)
    if "fragment" in title_l or has_any(title_l, (
        "echantillon", "lithographie", "image populaire", "piastre", "stele",
        "sabre", "faucille", "briquet", "tribulum", "creuset",
    )):
        return None
    both = f"{full} {materials_l}"

    if has_any(title_l, ("babouche", "balgha", "blighi")):
        return "leatherwork", "shoe"
    if has_any(title_l, ("selle", "harnachement", "bride de cheval")):
        return "leatherwork", "saddle"
    if "sac" in title_l and has_any(materials_l, ("cuir",)):
        return "leatherwork", "bag"

    if has_any(title_l, ("collier", "skhab")):
        return "jewelry", "necklace"
    if has_any(title_l, ("khamsa", "khomsa", "khoumsa")):
        return "jewelry", "pendant"
    if "pendentif" in title_l:
        return "jewelry", "pendant"
    if "fibule" in title_l:
        return "jewelry", "fibula"
    if has_any(title_l, ("kholkhal", "khalkhal", "khelkhal", "khlakhel", "chevillere", "anneau de cheville", "anneaux de cheville")):
        return "jewelry", "ankle_bracelet"
    if "bracelet" in title_l:
        return "jewelry", "bracelet"
    if "bague" in title_l:
        return "jewelry", "ring"
    if has_any(title_l, ("boucle d'oreille", "boucles d'oreilles", "pendentif d'oreille")):
        return "jewelry", "earring"
    if "diademe" in title_l:
        return "jewelry", "diadem"
    if has_any(title_l, ("parure de tete", "couronne")):
        return "jewelry", "headpiece"
    if has_any(title_l, ("amulette", "phylactere")):
        return "jewelry", "amulet"
    if has_any(title_l, ("bijou", "parure", "nesiyat", "ornement de tempe")):
        return "jewelry", "other_jewelry"

    if has_any(title_l, ("panier", "couffin", "cabas", "scourt")):
        return "basketry", "basket"
    if "natte" in title_l:
        return "basketry", "mat"
    if "eventail" in title_l:
        return "basketry", "fan"
    if "vannerie" in title_l or "vannerie" in materials_l or "osier" in materials_l:
        return "basketry", "other_basketry"
    if "balai" in title_l and has_any(materials_l, ("palmier", "alfa", "fibre", "feuille")):
        return "basketry", "other_basketry"

    if has_any(title_l, ("carreau", "zellige", "carreaux")):
        return "pottery_ceramics", "tile"
    vessel = has_any(title_l, (
        "theiere", "gargoulette", "jarre", "cruche", "vase", "pot ", "pot,",
        "plat", "assiette", "ceramique", "poterie", "kanoun", "canoun", "brasero",
        "amphore", "marmite", "borma", "jatte", "tasse", "couscoussier", "brik",
        "bassin", "recipient", "couvercle", "lampe", "flacon", "mortier",
    )) or title_l.strip() in {"pot", "pots"}
    clay = has_any(materials_l, ("terre", "poterie", "ceramique", "faience", "email"))
    metal_body = has_any(materials_l, ("cuivre", "laiton", "bronze", "fer ", "metal"))
    wood_body = "bois" in materials_l
    if vessel:
        if clay and not (wood_body and not has_any(materials_l, ("terre", "poterie", "ceramique"))):
            return "pottery_ceramics", "traditional_pottery"
        if metal_body and not clay:
            return "metalwork", "copperware"
        if wood_body and not clay:
            return "woodwork", "domestic_utensil"
        if not materials_l.strip() and has_any(title_l, ("gargoulette", "amphore", "theiere", "jarre", "cruche")):
            return "pottery_ceramics", "traditional_pottery"
    if clay and has_any(title_l, ("bol", "coupe", "bouteille", "gulla", "golla", "figurine", "poupee", "dromadaire")):
        if has_any(title_l, ("figurine", "poupee", "dromadaire")):
            return "pottery_ceramics", "figurine"
        return "pottery_ceramics", "traditional_pottery"
    if has_any(title_l, ("poitrail",)) and "cuir" in materials_l:
        return "leatherwork", "saddle"

    if has_any(title_l, ("tapis",)):
        return "carpets_textiles", "knotted_carpet"
    if "mergoum" in title_l or "mergum" in title_l:
        return "carpets_textiles", "mergoum"
    if has_any(title_l, ("klim", "kilim")):
        return "carpets_textiles", "klim"
    if "couverture" in title_l:
        return "carpets_textiles", "blanket"
    if "broderie" in title_l or "brodee" in title_l or "brodees" in title_l:
        return "carpets_textiles", "embroidery"
    if has_any(title_l, ("rideau", "oriflamme", "tissu", "etoffe")):
        return "carpets_textiles", "other_textile"
    if has_any(title_l, ("sacoche", "sac pour")) and not has_any(materials_l, ("cuir",)):
        return "carpets_textiles", "woven_textile"

    if has_any(title_l, ("coffret", "coffre", "sanduq", "sandouq", "meuble", "bahut", "table")):
        if has_any(materials_l, ("cuir",)):
            return "leatherwork", "other_leather"
        if has_any(materials_l, ("cuivre", "laiton", "metal", "bronze")) and not has_any(materials_l, ("bois",)):
            return "metalwork", "copperware"
        if has_any(materials_l, ("bois",)) or has_any(title_l, ("coffret", "coffre", "sanduq", "sandouq", "meuble")):
            return "woodwork", "furniture"
    if "monoxyle" in materials_l:
        return "woodwork", "domestic_utensil"
    if has_any(title_l, ("bol", "cuillere", "cuiller", "mortier")) and "bois" in materials_l:
        return "woodwork", "domestic_utensil"
    if "bois" in materials_l and has_any(title_l, ("bois", "moucharabieh", "sculpture")):
        return "woodwork", "carved_wood"

    if has_any(both, ("cuivre", "laiton", "dinanderie", "ferblan")) and has_any(
        title_l, ("plateau", "theiere", "encensoir", "lampe", "lanterne", "aiguiere", "cafetiere", "brule")
    ):
        return "metalwork", "copperware"
    if has_any(title_l, ("heurtoir", "ferronnerie", "fer forge", "grille")) or "fer forge" in materials_l:
        return "metalwork", "ironwork"
    if "moulin" in title_l and metal_body:
        return "metalwork", "copperware"

    if "mariee" in full or "mariage" in full:
        return "costumes", "bridal"
    if has_any(title_l, (
        "voile", "coiffe", "chechia", "chachia", "chapeau", "turban", "calotte",
        "bonnet", "bandeau", "fichu",
    )):
        return "costumes", "headwear"
    if has_any(title_l, ("chale", "echarpe", "plastron")):
        return "costumes", "accessory"
    if has_any(title_l, ("socque", "qabqab")):
        return "costumes", "footwear"
    if "ceinture" in title_l:
        return "costumes", "accessory"
    if has_any(title_l, (
        "burnous", "jebba", "djebba", "jellaba", "gandoura", "kaftan", "caftan",
        "robe", "costume", "haik", "sefseri", "fouta", "melia", "blousa", "gilet",
        "chemise", "tunique", "manteau", "cape", "jupe", "pantalon", "seroual",
        "corsage", "bolero",
    )):
        if has_any(full, ("femme", "femin", "fille")):
            return "costumes", "female_costume"
        if has_any(full, ("homme", "mascul")):
            return "costumes", "male_costume"
        return "costumes", "other_costume"
    return None


def main() -> None:
    with QB.open(encoding="utf-8-sig", newline="") as handle:
        source_rows = list(csv.DictReader(handle))
    with TRAIN.open(encoding="utf-8-sig", newline="") as handle:
        train_rows = list(csv.DictReader(handle))
        fieldnames = list(train_rows[0].keys()) if train_rows else []

    existing_ids = {row["craft_id"] for row in train_rows}
    accepted = []
    skipped = []
    for row in source_rows:
        image = DATASET / row["local_path"]
        if not image.is_file():
            skipped.append((row["object_number"], row["title"], "missing_file"))
            continue
        craft_id = row["object_number"].replace(".", "_").replace("/", "_")
        if craft_id in existing_ids:
            skipped.append((row["object_number"], row["title"], "already_in_train"))
            continue
        label = classify(row["title"], row["materials"])
        if label is None:
            skipped.append((row["object_number"], row["title"], "unclassified"))
            continue
        category, subcategory = label
        category_id, sub_ids = TAXONOMY[category]
        accepted.append({
            "image_id": f"IMG_QB_{len(accepted) + 1:04d}",
            "craft_id": craft_id,
            "image_path": row["local_path"].replace("\\", "/"),
            "category_id": category_id,
            "category": category,
            "subcategory_id": sub_ids[subcategory],
            "subcategory": subcategory,
            "object_type": row["title"].split("|")[0].strip(),
            "annotation_status": "provisional_museum",
            "image_quality_status": "valid",
            "license_status": "rights_unresolved",
            "record_origin": "musee_du_quai_branly",
            "pool": "quaibranly_candidate",
            "duplicate_group": craft_id,
            "split": "train",
            "eval_eligible": "False",
            "review_actor": "catalogue_keyword_map",
            "human_verified": "False",
        })

    BACKUP.mkdir(parents=True, exist_ok=True)
    if not (BACKUP / "final_train.csv").exists():
        shutil.copy2(TRAIN, BACKUP / "final_train.csv")
        if COUNTS.exists() and not (BACKUP / "final_split_counts.csv").exists():
            shutil.copy2(COUNTS, BACKUP / "final_split_counts.csv")

    target = TRAIN
    try:
        handle = TRAIN.open("w", encoding="utf-8", newline="")
    except PermissionError:
        target = TRAIN.with_name("final_train_with_quaibranly.csv")
        handle = target.open("w", encoding="utf-8", newline="")
        print(f"final_train.csv is open elsewhere; wrote {target}")
    with handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(train_rows)
        writer.writerows(accepted)

    from collections import Counter
    counts = Counter(row["category"] for row in train_rows if row["split"] == "train")
    added = Counter(row["category"] for row in accepted)
    for category in added:
        counts[category] += added[category]
    categories = [
        "basketry", "carpets_textiles", "costumes", "jewelry",
        "leatherwork", "metalwork", "pottery_ceramics", "woodwork",
    ]
    # Keep val and test rows from the existing counts file and replace train.
    existing_counts = []
    if COUNTS.exists():
        with COUNTS.open(encoding="utf-8", newline="") as handle:
            existing_counts = [row for row in csv.DictReader(handle) if row["split"] != "train"]
    with COUNTS.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=["split", *categories])
        writer.writeheader()
        writer.writerow({"split": "test", **{key: next(r[key] for r in existing_counts if r["split"] == "test") for key in categories}})
        writer.writerow({"split": "train", **{key: counts.get(key, 0) for key in categories}})
        writer.writerow({"split": "val", **{key: next(r[key] for r in existing_counts if r["split"] == "val") for key in categories}})

    print(f"appended {len(accepted)} rows to {target}")
    print("added by category:")
    for name, count in sorted(added.items()):
        print(f"  {name}: {count}")
    print(f"left out: {len(skipped)}")
    reasons = Counter(reason for _, _, reason in skipped)
    for reason, count in reasons.items():
        print(f"  {reason}: {count}")
    print("unclassified titles:")
    for number, title, reason in skipped:
        if reason == "unclassified":
            print(f"  {number} | {title}")


if __name__ == "__main__":
    main()
