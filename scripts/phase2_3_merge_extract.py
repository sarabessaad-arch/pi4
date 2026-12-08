"""
TuniAI Phase 2+3 — Build Unified Master Dataset + Extract & Organize Images
Merges all Excel inventories, standardizes schema, extracts embedded images,
creates folder structure, produces master dataset + image manifest.
"""

import os, sys, json, hashlib, zipfile, re, shutil, csv
from pathlib import Path
from collections import Counter, defaultdict
from datetime import datetime

import openpyxl
import pandas as pd
from PIL import Image
import io

# ═══════════════════════════════════════════════════════════════════
# CONFIGURATION
# ═══════════════════════════════════════════════════════════════════
DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"

# Create folder structure
DIRS = {
    "raw_excel": OUTPUT_DIR / "raw" / "excel_sources",
    "raw_images": OUTPUT_DIR / "raw" / "extracted_images",
    "proc_images": OUTPUT_DIR / "processed" / "images",
    "metadata": OUTPUT_DIR / "metadata",
    "reports": OUTPUT_DIR / "reports",
    "scripts": OUTPUT_DIR / "scripts",
    "unmatched": OUTPUT_DIR / "raw" / "unmatched_images",
}

CATEGORY_DIRS = {
    "jewelry": "jewelry",
    "costumes": "costumes",
    "carpets_textiles": "carpets_textiles",
    "pottery_ceramics": "pottery_ceramics",
    "basketry": "basketry",
    "leatherwork": "leatherwork",
    "woodwork": "woodwork",
    "metalwork": "metalwork",
}

for d in DIRS.values():
    d.mkdir(parents=True, exist_ok=True)
for cat_dir in CATEGORY_DIRS.values():
    (DIRS["proc_images"] / cat_dir).mkdir(parents=True, exist_ok=True)

# ═══════════════════════════════════════════════════════════════════
# TAXONOMY
# ═══════════════════════════════════════════════════════════════════
TAXONOMY = {
    "jewelry": {
        "id": "CAT01",
        "name_fr": "Bijoux et parures",
        "name_en": "Jewelry and adornments",
        "subcategories": {
            "fibula": {"id": "SUB0101", "name_fr": "Fibules", "name_en": "Fibulae"},
            "necklace": {"id": "SUB0102", "name_fr": "Colliers", "name_en": "Necklaces"},
            "bracelet": {"id": "SUB0103", "name_fr": "Bracelets", "name_en": "Bracelets"},
            "earring": {"id": "SUB0104", "name_fr": "Boucles d'oreilles", "name_en": "Earrings"},
            "pendant": {"id": "SUB0105", "name_fr": "Pendentifs", "name_en": "Pendants"},
            "ring": {"id": "SUB0106", "name_fr": "Bagues", "name_en": "Rings"},
            "headpiece": {"id": "SUB0107", "name_fr": "Parures de tête", "name_en": "Headpieces"},
            "ankle_bracelet": {"id": "SUB0108", "name_fr": "Chevillères (kholkhal)", "name_en": "Ankle bracelets"},
            "brooch": {"id": "SUB0109", "name_fr": "Broches", "name_en": "Brooches"},
            "pectoral": {"id": "SUB0110", "name_fr": "Pectoraux", "name_en": "Pectorals"},
            "diadem": {"id": "SUB0111", "name_fr": "Diadèmes", "name_en": "Diadems"},
            "chain": {"id": "SUB0112", "name_fr": "Chaînes et attaches", "name_en": "Chains"},
            "amulet": {"id": "SUB0113", "name_fr": "Amulettes", "name_en": "Amulets"},
            "other_jewelry": {"id": "SUB0199", "name_fr": "Autres bijoux", "name_en": "Other jewelry"},
        }
    },
    "costumes": {
        "id": "CAT02",
        "name_fr": "Costumes traditionnels",
        "name_en": "Traditional costumes",
        "subcategories": {
            "female_costume": {"id": "SUB0201", "name_fr": "Costumes féminins", "name_en": "Female costumes"},
            "male_costume": {"id": "SUB0202", "name_fr": "Costumes masculins", "name_en": "Male costumes"},
            "headwear": {"id": "SUB0203", "name_fr": "Coiffures et couvre-chefs", "name_en": "Headwear"},
            "footwear": {"id": "SUB0204", "name_fr": "Chaussures traditionnelles", "name_en": "Traditional footwear"},
            "accessory": {"id": "SUB0205", "name_fr": "Accessoires vestimentaires", "name_en": "Clothing accessories"},
            "bridal": {"id": "SUB0206", "name_fr": "Costumes de mariée", "name_en": "Bridal costumes"},
            "other_costume": {"id": "SUB0299", "name_fr": "Autres costumes", "name_en": "Other costumes"},
        }
    },
    "carpets_textiles": {
        "id": "CAT03",
        "name_fr": "Tapis et textiles",
        "name_en": "Carpets and textiles",
        "subcategories": {
            "knotted_carpet": {"id": "SUB0301", "name_fr": "Tapis noués", "name_en": "Knotted carpets"},
            "mergoum": {"id": "SUB0302", "name_fr": "Mergoum", "name_en": "Mergoum"},
            "klim": {"id": "SUB0303", "name_fr": "Klim", "name_en": "Klim (flat-weave)"},
            "embroidery": {"id": "SUB0304", "name_fr": "Broderies", "name_en": "Embroidery"},
            "woven_textile": {"id": "SUB0305", "name_fr": "Tissages", "name_en": "Woven textiles"},
            "blanket": {"id": "SUB0306", "name_fr": "Couvertures", "name_en": "Blankets"},
            "other_textile": {"id": "SUB0399", "name_fr": "Autres textiles", "name_en": "Other textiles"},
        }
    },
    "pottery_ceramics": {
        "id": "CAT04",
        "name_fr": "Poterie et céramique",
        "name_en": "Pottery and ceramics",
        "subcategories": {
            "traditional_pottery": {"id": "SUB0401", "name_fr": "Poterie traditionnelle", "name_en": "Traditional pottery"},
            "figurine": {"id": "SUB0402", "name_fr": "Figurines", "name_en": "Figurines"},
            "tile": {"id": "SUB0403", "name_fr": "Carreaux et zellige", "name_en": "Tiles and zellige"},
            "glazed_ceramic": {"id": "SUB0404", "name_fr": "Céramique émaillée", "name_en": "Glazed ceramics"},
            "other_pottery": {"id": "SUB0499", "name_fr": "Autres poteries", "name_en": "Other pottery"},
        }
    },
    "basketry": {
        "id": "CAT05",
        "name_fr": "Vannerie et fibres végétales",
        "name_en": "Basketry and plant fibers",
        "subcategories": {
            "basket": {"id": "SUB0501", "name_fr": "Paniers", "name_en": "Baskets"},
            "mat": {"id": "SUB0502", "name_fr": "Nattes", "name_en": "Mats"},
            "fan": {"id": "SUB0503", "name_fr": "Éventails", "name_en": "Fans"},
            "other_basketry": {"id": "SUB0599", "name_fr": "Autres vanneries", "name_en": "Other basketry"},
        }
    },
    "leatherwork": {
        "id": "CAT06",
        "name_fr": "Cuir et maroquinerie",
        "name_en": "Leatherwork",
        "subcategories": {
            "bag": {"id": "SUB0601", "name_fr": "Sacs", "name_en": "Bags"},
            "saddle": {"id": "SUB0602", "name_fr": "Selles et harnachements", "name_en": "Saddles and harnesses"},
            "shoe": {"id": "SUB0603", "name_fr": "Babouches et chaussures", "name_en": "Babouche and shoes"},
            "other_leather": {"id": "SUB0699", "name_fr": "Autres cuirs", "name_en": "Other leatherwork"},
        }
    },
    "woodwork": {
        "id": "CAT07",
        "name_fr": "Bois sculpté et objets domestiques",
        "name_en": "Woodwork and domestic objects",
        "subcategories": {
            "carved_wood": {"id": "SUB0701", "name_fr": "Bois sculpté", "name_en": "Carved wood"},
            "turned_wood": {"id": "SUB0702", "name_fr": "Bois tourné", "name_en": "Turned wood"},
            "domestic_utensil": {"id": "SUB0703", "name_fr": "Ustensiles domestiques", "name_en": "Domestic utensils"},
            "furniture": {"id": "SUB0704", "name_fr": "Mobilier", "name_en": "Furniture"},
            "other_wood": {"id": "SUB0799", "name_fr": "Autres bois", "name_en": "Other woodwork"},
        }
    },
    "metalwork": {
        "id": "CAT08",
        "name_fr": "Cuivre, métaux et ferronnerie",
        "name_en": "Metalwork and copperware",
        "subcategories": {
            "copperware": {"id": "SUB0801", "name_fr": "Cuivrerie", "name_en": "Copperware"},
            "ironwork": {"id": "SUB0802", "name_fr": "Ferronnerie", "name_en": "Ironwork"},
            "tinware": {"id": "SUB0803", "name_fr": "Ferblanterie", "name_en": "Tinware"},
            "other_metal": {"id": "SUB0899", "name_fr": "Autres métaux", "name_en": "Other metalwork"},
        }
    },
}

# ═══════════════════════════════════════════════════════════════════
# HELPER: Classify category from sheet name / description
# ═══════════════════════════════════════════════════════════════════
def classify_category(sheet_name, designation="", description=""):
    """Determine category from sheet name and content."""
    text = f"{sheet_name} {designation} {description}".lower()

    if any(w in text for w in ["bijou", "parure", "khlel", "khomsa", "fibule", "collier", "bracelet", "boucle", "bague", "diadème", "pectoral", "amulette", "chevillère", "kholkhal", "pendentif"]):
        return "jewelry"
    if any(w in text for w in ["costume", "vêtement", "jebba", "burnous", "chéchia", "fouta", "blouza", "keswa", "safsari", "haik", "robe", "gilet", "ceinture"]):
        return "costumes"
    if any(w in text for w in ["tapis", "mergoum", "klim", "tissage", "broderie", "moquette", "couverture", "textile"]):
        return "carpets_textiles"
    if any(w in text for w in ["poterie", "céramique", "ceramique", "terre cuite", "zellige", "carreau", "figurine", "sejnane"]):
        return "pottery_ceramics"
    if any(w in text for w in ["vannerie", "panier", "couffin", "natte", "fibre", "jonc", "hsira", "eventail", "alfa"]):
        return "basketry"
    if any(w in text for w in ["cuir", "maroquinerie", "sac en cuir", "babouche", "selle"]):
        return "leatherwork"
    if any(w in text for w in ["bois", "olivier", "mortier", "pilon", "coffre", "moucharabieh", "sculpté"]):
        return "woodwork"
    if any(w in text for w in ["cuivre", "métal", "métaux", "ferronnerie", "plateau", "cafetière", "martelé", "lustre"]):
        return "metalwork"

    return "unknown"


def classify_subcategory(category, designation, description=""):
    """Determine subcategory from designation and description."""
    text = f"{designation} {description}".lower()

    if category == "jewelry":
        if any(w in text for w in ["fibule", "khlel"]):
            return "fibula"
        if any(w in text for w in ["collier", "sautoir", "chaîne pectorale"]):
            return "necklace"
        if any(w in text for w in ["bracelet", "manchette"]):
            return "bracelet"
        if any(w in text for w in ["boucle d'oreille", "pendant d'oreille", "anneau auriculaire"]):
            return "earring"
        if any(w in text for w in ["pendentif", "khomsa", "main"]):
            return "pendant"
        if any(w in text for w in ["bague"]):
            return "ring"
        if any(w in text for w in ["diadème", "tiare", "couronne", "bandeau frontal", "taj", "aissaba"]):
            return "diadem"
        if any(w in text for w in ["chevillère", "kholkhal", "khal"]):
            return "ankle_bracelet"
        if any(w in text for w in ["pectoral", "plastron"]):
            return "pectoral"
        if any(w in text for w in ["amulette", "talisman", "protecteur"]):
            return "amulet"
        if any(w in text for w in ["chaîne", "attache", "crochet"]):
            return "chain"
        if any(w in text for w in ["broche"]):
            return "brooch"
        if any(w in text for w in ["parure de tête", "coiffure", "tempora"]):
            return "headpiece"
        return "other_jewelry"

    if category == "costumes":
        if any(w in text for w in ["féminin", "feminine", "femme", "fouta", "blouza", "keswa", "robe", "mlaya", "safsari", "haik", "jebba feminine"]):
            return "female_costume"
        if any(w in text for w in ["masculin", "homme", "jebba", "burnous", "farmla", "kadroun"]):
            return "male_costume"
        if any(w in text for w in ["chéchia", "coiffe", "turban", "tarbouche", "couvre-chef"]):
            return "headwear"
        if any(w in text for w in ["babouche", "chaussure", "sandale"]):
            return "footwear"
        if any(w in text for w in ["ceinture", "foulard", "accessoire"]):
            return "accessory"
        if any(w in text for w in ["mari", "noce", "nuptial"]):
            return "bridal"
        return "other_costume"

    if category == "carpets_textiles":
        if any(w in text for w in ["noué", "point noué"]):
            return "knotted_carpet"
        if any(w in text for w in ["mergoum"]):
            return "mergoum"
        if any(w in text for w in ["klim", "kilim"]):
            return "klim"
        if any(w in text for w in ["broderie", "brodé"]):
            return "embroidery"
        if any(w in text for w in ["couverture", "bakhnoug"]):
            return "blanket"
        if any(w in text for w in ["tissage", "tissé", "tapis"]):
            return "woven_textile"
        return "other_textile"

    if category == "pottery_ceramics":
        if any(w in text for w in ["figurine", "animal", "sculptée"]):
            return "figurine"
        if any(w in text for w in ["zellige", "carreau", "faïence"]):
            return "tile"
        if any(w in text for w in ["émaillé", "nabeul"]):
            return "glazed_ceramic"
        return "traditional_pottery"

    if category == "basketry":
        if any(w in text for w in ["natte", "hsira"]):
            return "mat"
        if any(w in text for w in ["éventail"]):
            return "fan"
        return "basket"

    if category == "leatherwork":
        if any(w in text for w in ["babouche", "chaussure"]):
            return "shoe"
        if any(w in text for w in ["selle"]):
            return "saddle"
        return "bag"

    if category == "woodwork":
        if any(w in text for w in ["sculpté", "moucharabieh"]):
            return "carved_wood"
        if any(w in text for w in ["tourné", "bol"]):
            return "turned_wood"
        if any(w in text for w in ["meuble", "coffre", "armoire"]):
            return "furniture"
        return "domestic_utensil"

    if category == "metalwork":
        if any(w in text for w in ["fer", "forgé", "ferronn"]):
            return "ironwork"
        if any(w in text for w in ["ferblan"]):
            return "tinware"
        return "copperware"

    return None


# ═══════════════════════════════════════════════════════════════════
# PHASE 2: MERGE ALL INVENTORIES
# ═══════════════════════════════════════════════════════════════════
print("=" * 80)
print("PHASE 2 — Building Unified Master Dataset")
print("=" * 80)

# Source file definitions (skip the duplicate costume file)
SOURCE_FILES = [
    {
        "file": "Inventaire_bijoux_tunisiens_livre_Clémence Sugier, Bijoux tunisiens formes et symboles (1).xlsx",
        "sheet": "Inventaire bijoux",
        "source_title": "Bijoux tunisiens formes et symboles",
        "source_author": "Clémence Sugier",
        "source_type": "book",
        "header_row": 1,
        "col_map": {
            "num": "N°",
            "photo": "Photo intégrée",
            "designation": "Désignation",
            "description": "Description (catégorie et résumé)",
            "region": "Région",
            "source_ref": "Source",
        },
        "default_category": "jewelry",
    },
    {
        "file": "Inventaire_costumes_tunisiens_livre1 (1).xlsx",
        "sheet": "Costumes du livre",
        "source_title": "Costumes traditionnels féminins de Tunisie",
        "source_author": "Non précisé (inventaire livre 1)",
        "source_type": "book",
        "header_row": 1,
        "col_map": {
            "num": "Planche",
            "photo": "Illustration originale",
            "designation": "Désignation (livre)",
            "description": "Description",
            "region": "Région",
            "source_ref": "Source",
        },
        "default_category": "costumes",
    },
    {
        "file": "Inventaire_tapis_couleur_Office National de l'Artisanat, Catalogue de tapis.xlsx",
        "sheet": "Inventaire tapis couleur",
        "source_title": "Catalogue de tapis",
        "source_author": "Office National de l'Artisanat",
        "source_type": "institutional_catalog",
        "header_row": 1,
        "col_map": {
            "num": "N°",
            "photo": "Photo",
            "designation": "Désignation",
            "description": "Description (catégorie incluse)",
            "region": "Région",
            "source_ref": "Source",
        },
        "default_category": "carpets_textiles",
    },
]

# tradtionnel (1).xlsx has 9 sheets with varying header positions
TRADTIONNEL_FILE = "tradtionnel (1).xlsx"
TRADTIONNEL_SHEETS = [
    {"sheet": "Costumes traditionnels féminins", "header_row": 2, "default_category": "costumes", "default_subcategory": "female_costume"},
    {"sheet": "Costumes traditionnelmasculins ", "header_row": 1, "default_category": "costumes", "default_subcategory": "male_costume"},
    {"sheet": "Bijoux et parrures", "header_row": 2, "default_category": "jewelry"},
    {"sheet": "Bois sculpté, objets domestique", "header_row": 2, "default_category": "woodwork"},
    {"sheet": "Cuir et maroquinerie", "header_row": 2, "default_category": "leatherwork"},
    {"sheet": "Tapis et tissages", "header_row": 2, "default_category": "carpets_textiles"},
    {"sheet": "Poterie et céramique", "header_row": 2, "default_category": "pottery_ceramics"},
    {"sheet": "Vannerie et fibres végétales ", "header_row": 2, "default_category": "basketry"},
    {"sheet": "Cuivre, métaux et ferronnerie ", "header_row": 2, "default_category": "metalwork"},
]

all_records = []
cleaning_log = []
sources_metadata = []
craft_id_counter = 0

def next_craft_id():
    global craft_id_counter
    craft_id_counter += 1
    return f"TC{craft_id_counter:04d}"

def clean_text(text):
    """Normalize text: strip whitespace, normalize spaces."""
    if text is None or pd.isna(text):
        return None
    s = str(text).strip()
    s = re.sub(r'\s+', ' ', s)  # collapse multiple spaces
    if s.lower() in ('none', 'nan', '', '#value!', 'n/a', 'non précisé', 'non précisée'):
        return None
    return s

def clean_region(region):
    """Normalize region text."""
    r = clean_text(region)
    if r is None:
        return None
    # Normalize common patterns
    r = r.replace('—', '–').replace('  ', ' ')
    return r

# ── Process 3 specialized Excel files ──
for src in SOURCE_FILES:
    fpath = DATASET_DIR / src["file"]
    if not fpath.exists():
        print(f"  WARNING: {src['file']} not found, skipping")
        continue

    print(f"\n  Processing: {src['file']}")
    wb = openpyxl.load_workbook(str(fpath), data_only=True)
    ws = wb[src["sheet"]]

    cm = src["col_map"]
    # Find column indices
    col_indices = {}
    for r in range(1, 3):
        for c in range(1, ws.max_column + 1):
            val = ws.cell(row=r, column=c).value
            if val:
                val_str = str(val).strip()
                for key, expected in cm.items():
                    if val_str == expected:
                        col_indices[key] = c

    data_start = src["header_row"] + 1
    count = 0
    for row_idx in range(data_start, ws.max_row + 1):
        # Check if row has real data
        designation = clean_text(ws.cell(row=row_idx, column=col_indices.get("designation", 3)).value)
        description = clean_text(ws.cell(row=row_idx, column=col_indices.get("description", 4)).value)
        region = clean_region(ws.cell(row=row_idx, column=col_indices.get("region", 5)).value)
        source_ref = clean_text(ws.cell(row=row_idx, column=col_indices.get("source_ref", 6)).value)
        num = clean_text(ws.cell(row=row_idx, column=col_indices.get("num", 1)).value)

        if designation is None and description is None:
            continue  # truly empty

        category = classify_category(src["sheet"], designation or "", description or "")
        if category == "unknown":
            category = src["default_category"]

        subcategory = classify_subcategory(category, designation or "", description or "")

        craft_id = next_craft_id()
        record = {
            "craft_id": craft_id,
            "category": category,
            "subcategory": subcategory,
            "designation_fr": designation,
            "designation_ar": None,
            "designation_en": None,
            "description_fr": description,
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": region,
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": None,
            # Source tracking
            "source_workbook": src["file"],
            "source_sheet": src["sheet"],
            "source_row": row_idx,
            "source_plate": num,
        }
        all_records.append(record)
        count += 1

        # Add to sources metadata
        sources_metadata.append({
            "craft_id": craft_id,
            "source_title": src["source_title"],
            "source_author": src["source_author"],
            "source_page": num,
            "source_url": None,
            "source_type": src["source_type"],
            "image_source_url": None,
            "image_license": "book_reproduction",
            "extraction_method": "original_excel",
            "verification_status": "not_verified",
        })

    print(f"    Extracted {count} records")
    wb.close()

# ── Process tradtionnel (1).xlsx ──
print(f"\n  Processing: {TRADTIONNEL_FILE}")
trad_path = DATASET_DIR / TRADTIONNEL_FILE
wb = openpyxl.load_workbook(str(trad_path), data_only=True)

for sheet_cfg in TRADTIONNEL_SHEETS:
    sn = sheet_cfg["sheet"]
    ws = wb[sn]
    hr = sheet_cfg["header_row"]

    # Read headers from header_row
    headers = []
    for c in range(1, ws.max_column + 1):
        v = ws.cell(row=hr, column=c).value
        headers.append(clean_text(v) or f"col_{c}")

    print(f"    Sheet: '{sn}' | Headers at row {hr}: {headers}")

    # Map columns
    col_map = {}
    for idx, h in enumerate(headers):
        h_lower = (h or "").lower()
        if "photo" in h_lower:
            col_map["photo"] = idx + 1
        elif "désignation" in h_lower or "designation" in h_lower:
            col_map["designation"] = idx + 1
        elif "description" in h_lower:
            col_map["description"] = idx + 1
        elif "région" in h_lower or "region" in h_lower:
            col_map["region"] = idx + 1
        elif "source" in h_lower:
            col_map["source"] = idx + 1

    count = 0
    for row_idx in range(hr + 1, ws.max_row + 1):
        designation = clean_text(ws.cell(row=row_idx, column=col_map.get("designation", 2)).value)
        description = clean_text(ws.cell(row=row_idx, column=col_map.get("description", 3)).value)
        region = clean_region(ws.cell(row=row_idx, column=col_map.get("region", 4)).value)
        source_ref = clean_text(ws.cell(row=row_idx, column=col_map.get("source", 5)).value)

        if designation is None and description is None:
            continue

        category = sheet_cfg["default_category"]
        subcategory = sheet_cfg.get("default_subcategory") or classify_subcategory(category, designation or "", description or "")

        craft_id = next_craft_id()
        record = {
            "craft_id": craft_id,
            "category": category,
            "subcategory": subcategory,
            "designation_fr": designation,
            "designation_ar": None,
            "designation_en": None,
            "description_fr": description,
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": region,
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": None,
            "source_workbook": TRADTIONNEL_FILE,
            "source_sheet": sn,
            "source_row": row_idx,
            "source_plate": None,
        }
        all_records.append(record)
        count += 1

        sources_metadata.append({
            "craft_id": craft_id,
            "source_title": "Inventaire artisanat traditionnel",
            "source_author": "ONAT / Compilation",
            "source_page": None,
            "source_url": None,
            "source_type": "institutional_catalog",
            "image_source_url": None,
            "image_license": "institutional",
            "extraction_method": "original_excel",
            "verification_status": "not_verified",
        })

    print(f"      → {count} records")

wb.close()

# ── Duplicate detection ──
print(f"\n  Total raw records: {len(all_records)}")

# Check for exact duplicates (same designation + same source)
seen_keys = {}
exact_dups = []
for rec in all_records:
    key = (rec["designation_fr"], rec["source_workbook"], rec["source_sheet"])
    if key in seen_keys:
        exact_dups.append((rec["craft_id"], seen_keys[key]))
        cleaning_log.append({
            "action": "flag_exact_duplicate",
            "craft_id": rec["craft_id"],
            "duplicate_of": seen_keys[key],
            "key": str(key),
        })
    else:
        seen_keys[key] = rec["craft_id"]

print(f"  Exact duplicates (same designation + source): {len(exact_dups)}")

# Check for semantic duplicates (same designation across different sources)
desig_groups = defaultdict(list)
for rec in all_records:
    if rec["designation_fr"]:
        norm_desig = rec["designation_fr"].lower().strip()
        desig_groups[norm_desig].append(rec["craft_id"])

semantic_dups = {k: v for k, v in desig_groups.items() if len(v) > 1}
print(f"  Potential semantic duplicates (same name, different sources): {len(semantic_dups)}")

for desig, ids in semantic_dups.items():
    for cid in ids[1:]:
        cleaning_log.append({
            "action": "flag_semantic_duplicate",
            "craft_id": cid,
            "similar_to": ids[0],
            "shared_designation": desig,
            "note": "Same designation across different sources — may be same or different object. Needs manual review.",
        })

# ═══════════════════════════════════════════════════════════════════
# PHASE 3: EXTRACT AND ORGANIZE IMAGES
# ═══════════════════════════════════════════════════════════════════
print(f"\n{'='*80}")
print("PHASE 3 — Extracting and Organizing Images")
print("="*80)

# Copy raw Excel files
for xlsx_path in DATASET_DIR.glob("*.xlsx"):
    dest = DIRS["raw_excel"] / xlsx_path.name
    if not dest.exists():
        shutil.copy2(str(xlsx_path), str(dest))
        print(f"  Copied raw: {xlsx_path.name}")

image_manifest = []
image_id_counter = 0

def next_image_id():
    global image_id_counter
    image_id_counter += 1
    return f"IMG{image_id_counter:05d}"

# Extract images from each Excel file and try to match to records
EXCEL_IMAGE_MAP = {}  # maps (filename, image_index) -> image_data

for xlsx_path in DATASET_DIR.glob("*.xlsx"):
    fname = xlsx_path.name
    # Skip duplicate costume file
    if fname == "Inventaire_costumes_tunisiens_livre1.xlsx":
        continue

    print(f"\n  Extracting images from: {fname}")
    try:
        with zipfile.ZipFile(str(xlsx_path), 'r') as zf:
            media_files = sorted([n for n in zf.namelist() if n.startswith('xl/media/')])
            print(f"    Found {len(media_files)} embedded media files")

            for idx, mf in enumerate(media_files, 1):
                img_data = zf.read(mf)
                ext = Path(mf).suffix.lower()
                if ext in ('.emf', '.wmf'):
                    ext = '.emf'  # keep as-is, will flag
                elif ext not in ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff'):
                    ext = '.png'

                md5 = hashlib.md5(img_data).hexdigest()[:10]

                # Save raw extracted image
                raw_name = f"{Path(fname).stem}_img{idx:03d}{ext}"
                raw_path = DIRS["raw_images"] / raw_name
                raw_path.write_bytes(img_data)

                EXCEL_IMAGE_MAP[(fname, idx)] = {
                    "raw_path": raw_path,
                    "md5": md5,
                    "ext": ext,
                    "size_bytes": len(img_data),
                }

    except Exception as e:
        print(f"    ERROR extracting: {e}")

# Now match images to records
# Strategy: For the 3 specialized files, images are ordered 1:1 with data rows
# For tradtionnel (1).xlsx, images are spread across 9 sheets

print(f"\n  Matching images to records...")

# Specialized files: bijoux (50 images, 50 records), costumes (68/68), tapis (66/66)
MATCHING_RULES = [
    {
        "file": "Inventaire_bijoux_tunisiens_livre_Clémence Sugier, Bijoux tunisiens formes et symboles (1).xlsx",
        "expected_images": 50,
        "records_filter": lambda r: r["source_workbook"].startswith("Inventaire_bijoux"),
    },
    {
        "file": "Inventaire_costumes_tunisiens_livre1 (1).xlsx",
        "expected_images": 68,
        "records_filter": lambda r: r["source_workbook"].startswith("Inventaire_costumes") and "(1)" in r["source_workbook"],
    },
    {
        "file": "Inventaire_tapis_couleur_Office National de l'Artisanat, Catalogue de tapis.xlsx",
        "expected_images": 66,
        "records_filter": lambda r: r["source_workbook"].startswith("Inventaire_tapis"),
    },
]

for rule in MATCHING_RULES:
    fname = rule["file"]
    matching_records = [r for r in all_records if rule["records_filter"](r)]
    matching_records.sort(key=lambda r: r["source_row"])

    image_keys = sorted([(f, i) for f, i in EXCEL_IMAGE_MAP.keys() if f == fname], key=lambda x: x[1])

    matched = min(len(matching_records), len(image_keys))
    print(f"\n    {fname}:")
    print(f"      Records: {len(matching_records)}, Images: {len(image_keys)}, Matched: {matched}")

    for i in range(matched):
        rec = matching_records[i]
        img_info = EXCEL_IMAGE_MAP[image_keys[i]]
        image_id = next_image_id()

        # Determine category folder
        cat_dir = CATEGORY_DIRS.get(rec["category"], rec["category"])
        safe_desig = re.sub(r'[^\w\s-]', '', rec["designation_fr"] or "unknown")[:40].strip().replace(' ', '_')
        proc_name = f"{rec['craft_id']}_{safe_desig}{img_info['ext']}"
        proc_path = DIRS["proc_images"] / cat_dir / proc_name

        # Copy/convert image
        try:
            if img_info["ext"] in ('.emf', '.wmf'):
                # Can't process EMF easily, keep raw and flag
                shutil.copy2(str(img_info["raw_path"]), str(proc_path))
                img_status = "emf_format_needs_conversion"
                width, height = 0, 0
            else:
                img = Image.open(str(img_info["raw_path"]))
                width, height = img.size
                # Convert to JPEG for ML if not already
                if img_info["ext"] != '.jpg' and img_info["ext"] != '.jpeg':
                    proc_name = proc_name.rsplit('.', 1)[0] + '.jpg'
                    proc_path = DIRS["proc_images"] / cat_dir / proc_name
                    img.convert('RGB').save(str(proc_path), 'JPEG', quality=95)
                else:
                    shutil.copy2(str(img_info["raw_path"]), str(proc_path))

                img_status = "valid"
                if width < 100 or height < 100:
                    img_status = "low_resolution"
        except Exception as e:
            img_status = f"error: {e}"
            width, height = 0, 0

        # Relative path
        rel_path = str(proc_path.relative_to(OUTPUT_DIR)).replace('\\', '/')

        image_manifest.append({
            "image_id": image_id,
            "craft_id": rec["craft_id"],
            "image_path": rel_path,
            "image_width": width,
            "image_height": height,
            "image_format": img_info["ext"].strip('.'),
            "image_status": img_status,
            "source_workbook": fname,
            "source_internal_path": f"xl/media/image{image_keys[i][1]}",
            "extraction_method": "embedded_excel",
            "md5_hash": img_info["md5"],
            "image_license": "book_reproduction",
            "rights_status": "needs_review",
        })

# Handle tradtionnel (1).xlsx images
# 84 images across 9 sheets. The images in openpyxl show 0 anchored to any sheet
# (they're likely floating). We need to match by order within the zip.
trad_records = [r for r in all_records if r["source_workbook"] == TRADTIONNEL_FILE]
trad_records.sort(key=lambda r: (r["source_sheet"], r["source_row"]))
trad_images = sorted([(f, i) for f, i in EXCEL_IMAGE_MAP.keys() if f == TRADTIONNEL_FILE], key=lambda x: x[1])

print(f"\n    {TRADTIONNEL_FILE}:")
print(f"      Records: {len(trad_records)}, Images: {len(trad_images)}")

# Sheet order and record counts per sheet
sheet_order = [s["sheet"] for s in TRADTIONNEL_SHEETS]
records_per_sheet = Counter()
for r in trad_records:
    records_per_sheet[r["source_sheet"]] += 1

print(f"      Records per sheet: {dict(records_per_sheet)}")
print(f"      Total records: {sum(records_per_sheet.values())}")

# Match images in order to records in sheet order
img_idx = 0
matched_trad = 0
for rec in trad_records:
    if img_idx >= len(trad_images):
        break

    img_info = EXCEL_IMAGE_MAP[trad_images[img_idx]]
    image_id = next_image_id()
    img_idx += 1

    cat_dir = CATEGORY_DIRS.get(rec["category"], rec["category"])
    safe_desig = re.sub(r'[^\w\s-]', '', rec["designation_fr"] or "unknown")[:40].strip().replace(' ', '_')
    proc_name = f"{rec['craft_id']}_{safe_desig}{img_info['ext']}"
    proc_path = DIRS["proc_images"] / cat_dir / proc_name

    try:
        if img_info["ext"] in ('.emf', '.wmf'):
            shutil.copy2(str(img_info["raw_path"]), str(proc_path))
            img_status = "emf_format_needs_conversion"
            width, height = 0, 0
        else:
            img = Image.open(str(img_info["raw_path"]))
            width, height = img.size
            if img_info["ext"] != '.jpg' and img_info["ext"] != '.jpeg':
                proc_name = proc_name.rsplit('.', 1)[0] + '.jpg'
                proc_path = DIRS["proc_images"] / cat_dir / proc_name
                img.convert('RGB').save(str(proc_path), 'JPEG', quality=95)
            else:
                shutil.copy2(str(img_info["raw_path"]), str(proc_path))
            img_status = "valid"
            if width < 100 or height < 100:
                img_status = "low_resolution"
    except Exception as e:
        img_status = f"error: {e}"
        width, height = 0, 0

    rel_path = str(proc_path.relative_to(OUTPUT_DIR)).replace('\\', '/')

    image_manifest.append({
        "image_id": image_id,
        "craft_id": rec["craft_id"],
        "image_path": rel_path,
        "image_width": width,
        "image_height": height,
        "image_format": img_info["ext"].strip('.'),
        "image_status": img_status,
        "source_workbook": TRADTIONNEL_FILE,
        "source_internal_path": f"xl/media/image{trad_images[img_idx-1][1]}",
        "extraction_method": "embedded_excel",
        "md5_hash": img_info["md5"],
        "image_license": "institutional",
        "rights_status": "needs_review",
    })
    matched_trad += 1

# Put unmatched images in unmatched folder
for i in range(img_idx, len(trad_images)):
    img_info = EXCEL_IMAGE_MAP[trad_images[i]]
    dest = DIRS["unmatched"] / f"tradtionnel_unmatched_{i+1}{img_info['ext']}"
    shutil.copy2(str(img_info["raw_path"]), str(dest))
    image_manifest.append({
        "image_id": next_image_id(),
        "craft_id": None,
        "image_path": str(dest.relative_to(OUTPUT_DIR)).replace('\\', '/'),
        "image_width": 0,
        "image_height": 0,
        "image_format": img_info["ext"].strip('.'),
        "image_status": "unmatched",
        "source_workbook": TRADTIONNEL_FILE,
        "source_internal_path": f"xl/media/image{trad_images[i][1]}",
        "extraction_method": "embedded_excel",
        "md5_hash": img_info["md5"],
        "image_license": "unknown",
        "rights_status": "needs_review",
    })

print(f"      Matched: {matched_trad}, Unmatched images: {len(trad_images) - img_idx}")

# ═══════════════════════════════════════════════════════════════════
# DETECT IMAGE DUPLICATES
# ═══════════════════════════════════════════════════════════════════
print(f"\n  Detecting image duplicates...")

hash_groups = defaultdict(list)
for entry in image_manifest:
    if entry["md5_hash"]:
        hash_groups[entry["md5_hash"]].append(entry["image_id"])

dup_images = {h: ids for h, ids in hash_groups.items() if len(ids) > 1}
print(f"  Exact image duplicates (by MD5): {len(dup_images)} groups")
for h, ids in dup_images.items():
    cleaning_log.append({
        "action": "flag_duplicate_image",
        "image_ids": ids,
        "md5": h,
    })

# ═══════════════════════════════════════════════════════════════════
# SAVE OUTPUTS
# ═══════════════════════════════════════════════════════════════════
print(f"\n{'='*80}")
print("SAVING OUTPUTS")
print("="*80)

# 1. Master dataset CSV + XLSX
df_master = pd.DataFrame(all_records)
# Add image_id and image_path from manifest
img_lookup = {}
for entry in image_manifest:
    if entry["craft_id"] and entry["image_status"] not in ("unmatched",):
        if entry["craft_id"] not in img_lookup:
            img_lookup[entry["craft_id"]] = []
        img_lookup[entry["craft_id"]].append(entry)

df_master["image_id"] = df_master["craft_id"].apply(lambda cid: img_lookup.get(cid, [{}])[0].get("image_id"))
df_master["image_path"] = df_master["craft_id"].apply(lambda cid: img_lookup.get(cid, [{}])[0].get("image_path"))

# Main dataset columns (ML-focused)
ml_columns = [
    "craft_id", "image_id", "image_path", "category", "subcategory",
    "designation_fr", "designation_ar", "designation_en",
    "description_fr", "description_en",
    "materials", "techniques", "region", "governorate",
    "historical_context", "traditional_use",
    "annotation_status", "metadata_confidence", "notes",
]

df_ml = df_master[ml_columns].copy()

csv_path = OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv"
df_ml.to_csv(str(csv_path), index=False, encoding='utf-8-sig')
print(f"  Saved: {csv_path}")

xlsx_path = OUTPUT_DIR / "processed" / "tuniai_master_dataset.xlsx"
df_ml.to_excel(str(xlsx_path), index=False, engine='openpyxl')
print(f"  Saved: {xlsx_path}")

# Also save to root
df_ml.to_csv(str(OUTPUT_DIR / "tuniai_master_dataset.csv"), index=False, encoding='utf-8-sig')
df_ml.to_excel(str(OUTPUT_DIR / "tuniai_master_dataset.xlsx"), index=False, engine='openpyxl')

# 2. Image manifest
df_manifest = pd.DataFrame(image_manifest)
manifest_path = DIRS["metadata"] / "image_manifest.csv"
df_manifest.to_csv(str(manifest_path), index=False, encoding='utf-8-sig')
print(f"  Saved: {manifest_path}")

# 3. Sources metadata
df_sources = pd.DataFrame(sources_metadata)
sources_path = DIRS["metadata"] / "sources_metadata.csv"
df_sources.to_csv(str(sources_path), index=False, encoding='utf-8-sig')
print(f"  Saved: {sources_path}")

# 4. Cleaning log
cleaning_path = DIRS["metadata"] / "cleaning_log.csv"
df_cleaning = pd.DataFrame(cleaning_log)
df_cleaning.to_csv(str(cleaning_path), index=False, encoding='utf-8-sig')
print(f"  Saved: {cleaning_path}")

# 5. Taxonomy JSON
taxonomy_path = DIRS["metadata"] / "taxonomy.json"
with open(str(taxonomy_path), 'w', encoding='utf-8') as f:
    json.dump(TAXONOMY, f, ensure_ascii=False, indent=2)
print(f"  Saved: {taxonomy_path}")

# ═══════════════════════════════════════════════════════════════════
# SUMMARY
# ═══════════════════════════════════════════════════════════════════
print(f"\n{'='*80}")
print("PHASE 2+3 SUMMARY")
print("="*80)
print(f"  Total craft records: {len(all_records)}")
print(f"  Records with images: {len(img_lookup)}")
print(f"  Total image files: {len(image_manifest)}")
print(f"  Unmatched images: {sum(1 for m in image_manifest if m['image_status']=='unmatched')}")
print(f"  Duplicate image groups: {len(dup_images)}")
print(f"\n  Records by category:")
cat_counts = Counter(r["category"] for r in all_records)
for cat, cnt in sorted(cat_counts.items(), key=lambda x: -x[1]):
    print(f"    {cat}: {cnt}")
print(f"\n  Records by subcategory:")
sub_counts = Counter(r["subcategory"] for r in all_records if r["subcategory"])
for sub, cnt in sorted(sub_counts.items(), key=lambda x: -x[1]):
    print(f"    {sub}: {cnt}")

print(f"\n{'='*80}")
print("PHASE 2+3 COMPLETE")
print("="*80)
