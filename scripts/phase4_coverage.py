"""
TuniAI Phase 4 — Dataset Coverage Analysis and Gap Identification
Produces coverage charts, gap analysis, and acquisition plan.
"""

import os, json, csv
from pathlib import Path
from collections import Counter, defaultdict

import pandas as pd
from PIL import Image

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
REPORTS_DIR = OUTPUT_DIR / "reports"
REPORTS_DIR.mkdir(parents=True, exist_ok=True)

# Load data
df = pd.read_csv(str(OUTPUT_DIR / "tuniai_master_dataset.csv"))
df_manifest = pd.read_csv(str(OUTPUT_DIR / "metadata" / "image_manifest.csv"))
df_taxonomy = json.loads((OUTPUT_DIR / "metadata" / "taxonomy.json").read_text(encoding='utf-8'))

print("=" * 80)
print("PHASE 4 — DATASET COVERAGE ANALYSIS")
print("=" * 80)

# ═══════════════════════════════════════════════════════════════════
# 1. RECORDS PER CATEGORY
# ═══════════════════════════════════════════════════════════════════
print("\n── 1. Records per Category ──")
cat_counts = df['category'].value_counts()
for cat, cnt in cat_counts.items():
    print(f"  {cat}: {cnt}")

# ═══════════════════════════════════════════════════════════════════
# 2. IMAGES PER CATEGORY (verified usable)
# ═══════════════════════════════════════════════════════════════════
print("\n── 2. Usable Images per Category ──")
df_valid = df_manifest[df_manifest['image_status'] == 'valid']
# Join with master to get category
df_img_cats = df_valid.merge(df[['craft_id', 'category', 'subcategory']], on='craft_id', how='left')
img_per_cat = df_img_cats['category'].value_counts()
for cat, cnt in img_per_cat.items():
    print(f"  {cat}: {cnt}")

# ═══════════════════════════════════════════════════════════════════
# 3. IMAGES PER SUBCATEGORY
# ═══════════════════════════════════════════════════════════════════
print("\n── 3. Images per Subcategory ──")
img_per_sub = df_img_cats['subcategory'].value_counts()
for sub, cnt in img_per_sub.items():
    print(f"  {sub}: {cnt}")

# ═══════════════════════════════════════════════════════════════════
# 4. DISTINCT CRAFT OBJECTS
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 4. Distinct Craft Objects ──")
unique_objects = df['designation_fr'].nunique()
print(f"  Unique designations: {unique_objects}")
print(f"  Total records: {len(df)}")

# ═══════════════════════════════════════════════════════════════════
# 5. MISSING DESCRIPTIONS
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 5. Missing Data Analysis ──")
desc_missing = df['description_fr'].isna().sum()
desc_pct = desc_missing / len(df) * 100
print(f"  Missing descriptions (FR): {desc_missing} ({desc_pct:.1f}%)")

region_missing = df['region'].isna().sum()
region_pct = region_missing / len(df) * 100
print(f"  Missing region: {region_missing} ({region_pct:.1f}%)")

materials_missing = df['materials'].isna().sum()
mat_pct = materials_missing / len(df) * 100
print(f"  Missing materials: {materials_missing} ({mat_pct:.1f}%)")

techniques_missing = df['techniques'].isna().sum()
tech_pct = techniques_missing / len(df) * 100
print(f"  Missing techniques: {techniques_missing} ({tech_pct:.1f}%)")

en_missing = df['description_en'].isna().sum()
en_pct = en_missing / len(df) * 100
print(f"  Missing English description: {en_missing} ({en_pct:.1f}%)")

hist_missing = df['historical_context'].isna().sum()
hist_pct = hist_missing / len(df) * 100
print(f"  Missing historical context: {hist_missing} ({hist_pct:.1f}%)")

# ═══════════════════════════════════════════════════════════════════
# 6. IMAGE RESOLUTION DISTRIBUTION
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 6. Image Resolution Distribution ──")
valid_imgs = df_manifest[df_manifest['image_status'] == 'valid']
if len(valid_imgs) > 0:
    widths = valid_imgs['image_width'].dropna()
    heights = valid_imgs['image_height'].dropna()
    print(f"  Min resolution: {int(widths.min())}x{int(heights.min())}")
    print(f"  Max resolution: {int(widths.max())}x{int(heights.max())}")
    print(f"  Mean resolution: {int(widths.mean())}x{int(heights.mean())}")
    print(f"  Median resolution: {int(widths.median())}x{int(heights.median())}")

    # Resolution buckets
    tiny = len(valid_imgs[(valid_imgs['image_width'] < 224) | (valid_imgs['image_height'] < 224)])
    small = len(valid_imgs[(valid_imgs['image_width'] >= 224) & (valid_imgs['image_width'] < 512)])
    medium = len(valid_imgs[(valid_imgs['image_width'] >= 512) & (valid_imgs['image_width'] < 1024)])
    large = len(valid_imgs[valid_imgs['image_width'] >= 1024])
    print(f"\n  Resolution buckets:")
    print(f"    <224px (too small for ML): {tiny}")
    print(f"    224-511px: {small}")
    print(f"    512-1023px: {medium}")
    print(f"    >=1024px: {large}")

# ═══════════════════════════════════════════════════════════════════
# 7. GEOGRAPHIC COVERAGE
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 7. Geographic Coverage ──")
regions = df['region'].dropna().value_counts()
print(f"  Unique region values: {len(regions)}")
for reg, cnt in regions.head(20).items():
    print(f"    {reg}: {cnt}")

# ═══════════════════════════════════════════════════════════════════
# 8. CLASSES WITH INSUFFICIENT IMAGES
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 8. Classes with Insufficient Images ──")
MIN_IMAGES_FOR_ML = 10
print(f"  Threshold for viable ML class: >= {MIN_IMAGES_FOR_ML} images")

for sub, cnt in img_per_sub.items():
    if cnt < MIN_IMAGES_FOR_ML:
        print(f"  ⚠ {sub}: only {cnt} images")

# ═══════════════════════════════════════════════════════════════════
# 9. TAXONOMY COVERAGE GAPS
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 9. Taxonomy Coverage Gaps ──")

# Check which taxonomy subcategories have zero records
for cat_key, cat_data in df_taxonomy.items():
    for sub_key, sub_data in cat_data.get("subcategories", {}).items():
        sub_records = df[df['subcategory'] == sub_key]
        if len(sub_records) == 0:
            print(f"  EMPTY: {cat_key}/{sub_key} ({sub_data['name_fr']})")

# ═══════════════════════════════════════════════════════════════════
# 10. PRIORITIZED ACQUISITION PLAN
# ═══════════════════════════════════════════════════════════════════
print(f"\n── 10. Prioritized Acquisition Plan ──")

acquisition_plan = []

# Priority 1: Categories with very few images
for cat, cnt in cat_counts.items():
    if cnt < 20:
        target = max(50, 20 - cnt)
        priority = "HIGH"
        acquisition_plan.append({
            "priority": priority,
            "category": cat,
            "subcategory": "all",
            "current_count": int(cnt),
            "target_additional": target,
            "reason": f"Category has only {cnt} records, far below ML viability threshold",
        })

# Priority 2: Subcategories with < 5 images
for sub, cnt in img_per_sub.items():
    if cnt < 5:
        cat = df[df['subcategory'] == sub]['category'].iloc[0] if len(df[df['subcategory'] == sub]) > 0 else "unknown"
        acquisition_plan.append({
            "priority": "HIGH",
            "category": cat,
            "subcategory": sub,
            "current_count": int(cnt),
            "target_additional": 20,
            "reason": f"Subcategory has only {cnt} images",
        })

# Priority 3: Empty subcategories
for cat_key, cat_data in df_taxonomy.items():
    for sub_key, sub_data in cat_data.get("subcategories", {}).items():
        sub_records = df[df['subcategory'] == sub_key]
        if len(sub_records) == 0:
            acquisition_plan.append({
                "priority": "MEDIUM",
                "category": cat_key,
                "subcategory": sub_key,
                "current_count": 0,
                "target_additional": 30,
                "reason": f"No records exist for {sub_data['name_fr']}",
            })

# Priority 4: Missing metadata
acquisition_plan.append({
    "priority": "MEDIUM",
    "category": "all",
    "subcategory": "all",
    "current_count": 0,
    "target_additional": 0,
    "reason": f"Materials missing for {mat_pct:.0f}% of records; techniques for {tech_pct:.0f}%; historical context for {hist_pct:.0f}%",
})

for item in acquisition_plan:
    print(f"  [{item['priority']}] {item['category']}/{item['subcategory']}: "
          f"current={item['current_count']}, target_additional={item['target_additional']}")
    print(f"         Reason: {item['reason']}")

# Save acquisition plan
plan_path = REPORTS_DIR / "acquisition_plan.json"
with open(str(plan_path), 'w', encoding='utf-8') as f:
    json.dump(acquisition_plan, f, ensure_ascii=False, indent=2)
print(f"\n  Saved: {plan_path}")

# ═══════════════════════════════════════════════════════════════════
# 11. GENERATE COVERAGE REPORT
# ═══════════════════════════════════════════════════════════════════
coverage_report = {
    "total_records": len(df),
    "total_images": len(df_manifest),
    "valid_images": len(valid_imgs),
    "unique_objects": int(unique_objects),
    "categories": {},
    "missing_data_pct": {
        "description_fr": round(desc_pct, 1),
        "region": round(region_pct, 1),
        "materials": round(mat_pct, 1),
        "techniques": round(tech_pct, 1),
        "description_en": round(en_pct, 1),
        "historical_context": round(hist_pct, 1),
    },
    "image_resolution": {
        "min": f"{int(widths.min())}x{int(heights.min())}" if len(valid_imgs) > 0 else "N/A",
        "max": f"{int(widths.max())}x{int(heights.max())}" if len(valid_imgs) > 0 else "N/A",
        "mean": f"{int(widths.mean())}x{int(heights.mean())}" if len(valid_imgs) > 0 else "N/A",
    },
    "acquisition_plan_items": len(acquisition_plan),
}

for cat in cat_counts.index:
    cat_df = df[df['category'] == cat]
    cat_imgs = df_img_cats[df_img_cats['category'] == cat]
    subs = cat_df['subcategory'].value_counts().to_dict()
    coverage_report["categories"][cat] = {
        "records": int(len(cat_df)),
        "images": int(len(cat_imgs)),
        "subcategories": {str(k): int(v) for k, v in subs.items()},
        "unique_regions": int(cat_df['region'].nunique()),
    }

report_path = REPORTS_DIR / "phase4_coverage_report.json"
with open(str(report_path), 'w', encoding='utf-8') as f:
    json.dump(coverage_report, f, ensure_ascii=False, indent=2)
print(f"  Saved: {report_path}")

print(f"\n{'='*80}")
print("PHASE 4 COMPLETE")
print("="*80)
