"""
TuniAI Phase 2+3 Fix — Add tapis records that were missed due to unicode apostrophe.
Appends tapis records to existing master dataset and extracts their images.
"""

import os, sys, json, hashlib, zipfile, re, shutil
from pathlib import Path
from collections import Counter, defaultdict

import openpyxl
import pandas as pd
from PIL import Image
import io

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
DIRS = {
    "proc_images": OUTPUT_DIR / "processed" / "images",
    "raw_images": OUTPUT_DIR / "raw" / "extracted_images",
    "metadata": OUTPUT_DIR / "metadata",
}

# Load existing data
df_master = pd.read_csv(str(OUTPUT_DIR / "tuniai_master_dataset.csv"))
df_manifest = pd.read_csv(str(DIRS["metadata"] / "image_manifest.csv"))
df_sources = pd.read_csv(str(DIRS["metadata"] / "sources_metadata.csv"))

existing_max_id = max(int(cid.replace("TC", "")) for cid in df_master["craft_id"])
existing_max_img = max(int(iid.replace("IMG", "")) for iid in df_manifest["image_id"])

print(f"Existing records: {len(df_master)}, max craft_id: TC{existing_max_id:04d}")
print(f"Existing images: {len(df_manifest)}, max image_id: IMG{existing_max_img:05d}")

# --- TAPIS FILE ---
TAPIS_FILE = "Inventaire_tapis_couleur_Office National de l\u2019Artisanat, Catalogue de tapis.xlsx"
tapis_path = DATASET_DIR / TAPIS_FILE
print(f"\nProcessing tapis file: {tapis_path.exists()}")

wb = openpyxl.load_workbook(str(tapis_path), data_only=True)
ws = wb["Inventaire tapis couleur"]

def clean_text(text):
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return None
    s = str(text).strip()
    s = re.sub(r'\s+', ' ', s)
    if s.lower() in ('none', 'nan', '', '#value!', 'n/a', 'non précisé', 'non précisée'):
        return None
    return s

def classify_tapis_subcategory(designation, description=""):
    text = f"{designation} {description}".lower()
    if "mergoum" in text:
        return "mergoum"
    if "klim" in text or "kilim" in text:
        return "klim"
    if "noué" in text or "point noué" in text:
        return "knotted_carpet"
    if "broderie" in text or "brodé" in text:
        return "embroidery"
    if "couverture" in text or "bakhnoug" in text:
        return "blanket"
    return "woven_textile"

new_records = []
new_sources = []
craft_id_counter = existing_max_id
image_id_counter = existing_max_img

for row_idx in range(2, ws.max_row + 1):
    num = clean_text(ws.cell(row=row_idx, column=1).value)
    designation = clean_text(ws.cell(row=row_idx, column=3).value)
    description = clean_text(ws.cell(row=row_idx, column=4).value)
    region = clean_text(ws.cell(row=row_idx, column=5).value)
    source_ref = clean_text(ws.cell(row=row_idx, column=6).value)

    if designation is None and description is None:
        continue

    craft_id_counter += 1
    craft_id = f"TC{craft_id_counter:04d}"
    subcategory = classify_tapis_subcategory(designation or "", description or "")

    new_records.append({
        "craft_id": craft_id,
        "image_id": None,
        "image_path": None,
        "category": "carpets_textiles",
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
    })

    new_sources.append({
        "craft_id": craft_id,
        "source_title": "Catalogue de tapis",
        "source_author": "Office National de l'Artisanat",
        "source_page": num,
        "source_url": None,
        "source_type": "institutional_catalog",
        "image_source_url": None,
        "image_license": "institutional",
        "extraction_method": "original_excel",
        "verification_status": "not_verified",
    })

wb.close()
print(f"Extracted {len(new_records)} tapis records")

# Extract tapis images
new_manifest = []
with zipfile.ZipFile(str(tapis_path), 'r') as zf:
    media_files = sorted([n for n in zf.namelist() if n.startswith('xl/media/')])
    print(f"Found {len(media_files)} embedded images")

    for idx, (mf, rec) in enumerate(zip(media_files, new_records)):
        img_data = zf.read(mf)
        ext = Path(mf).suffix.lower()
        if ext not in ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff'):
            ext = '.png'

        md5 = hashlib.md5(img_data).hexdigest()[:10]

        # Save raw
        raw_name = f"tapis_img{idx+1:03d}{ext}"
        raw_path = DIRS["raw_images"] / raw_name
        raw_path.write_bytes(img_data)

        # Process
        image_id_counter += 1
        image_id = f"IMG{image_id_counter:05d}"

        safe_desig = re.sub(r'[^\w\s-]', '', rec["designation_fr"] or "unknown")[:40].strip().replace(' ', '_')
        proc_name = f"{rec['craft_id']}_{safe_desig}.jpg"
        proc_path = DIRS["proc_images"] / "carpets_textiles" / proc_name

        try:
            img = Image.open(io.BytesIO(img_data))
            width, height = img.size
            img.convert('RGB').save(str(proc_path), 'JPEG', quality=95)
            img_status = "valid"
            if width < 100 or height < 100:
                img_status = "low_resolution"
        except Exception as e:
            img_status = f"error: {e}"
            width, height = 0, 0

        rel_path = str(proc_path.relative_to(OUTPUT_DIR)).replace('\\', '/')
        rec["image_id"] = image_id
        rec["image_path"] = rel_path

        new_manifest.append({
            "image_id": image_id,
            "craft_id": rec["craft_id"],
            "image_path": rel_path,
            "image_width": width,
            "image_height": height,
            "image_format": ext.strip('.'),
            "image_status": img_status,
            "source_workbook": TAPIS_FILE,
            "source_internal_path": mf,
            "extraction_method": "embedded_excel",
            "md5_hash": md5,
            "image_license": "institutional",
            "rights_status": "needs_review",
        })

print(f"Matched {len(new_manifest)} images to tapis records")

# Merge into existing
df_new = pd.DataFrame(new_records)
df_combined = pd.concat([df_master, df_new], ignore_index=True)

df_new_manifest = pd.DataFrame(new_manifest)
df_manifest_combined = pd.concat([df_manifest, df_new_manifest], ignore_index=True)

df_new_sources = pd.DataFrame(new_sources)
df_sources_combined = pd.concat([df_sources, df_new_sources], ignore_index=True)

# Save
df_combined.to_csv(str(OUTPUT_DIR / "tuniai_master_dataset.csv"), index=False, encoding='utf-8-sig')
df_combined.to_excel(str(OUTPUT_DIR / "tuniai_master_dataset.xlsx"), index=False, engine='openpyxl')
df_combined.to_csv(str(OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv"), index=False, encoding='utf-8-sig')
df_combined.to_excel(str(OUTPUT_DIR / "processed" / "tuniai_master_dataset.xlsx"), index=False, engine='openpyxl')
df_manifest_combined.to_csv(str(DIRS["metadata"] / "image_manifest.csv"), index=False, encoding='utf-8-sig')
df_sources_combined.to_csv(str(DIRS["metadata"] / "sources_metadata.csv"), index=False, encoding='utf-8-sig')

print(f"\nFinal dataset: {len(df_combined)} records, {len(df_manifest_combined)} images")
print(f"\nRecords by category:")
for cat, cnt in df_combined['category'].value_counts().items():
    print(f"  {cat}: {cnt}")
print(f"\nSubcategory distribution for carpets_textiles:")
ct = df_combined[df_combined['category']=='carpets_textiles']
for sub, cnt in ct['subcategory'].value_counts().items():
    print(f"  {sub}: {cnt}")
