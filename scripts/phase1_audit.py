"""
TuniAI Phase 1 — Comprehensive Excel Audit
Analyzes every uploaded Excel workbook: worksheets, columns, records,
embedded images, duplicates, missing values, categories, and data quality.
"""

import os, sys, json, hashlib, zipfile, re
from pathlib import Path
from collections import Counter, defaultdict

import openpyxl
from openpyxl.utils import get_column_letter
import pandas as pd
from PIL import Image
import io

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
REPORT_DIR = DATASET_DIR / "reports"
REPORT_DIR.mkdir(parents=True, exist_ok=True)

EXCEL_FILES = sorted(DATASET_DIR.glob("*.xlsx"))
print(f"\n{'='*80}")
print(f"TuniAI Phase 1 — Excel Audit")
print(f"Found {len(EXCEL_FILES)} Excel file(s):")
for f in EXCEL_FILES:
    print(f"  • {f.name}  ({f.stat().st_size / 1024:.1f} KB)")
print(f"{'='*80}\n")

audit_results = []

for xlsx_path in EXCEL_FILES:
    fname = xlsx_path.name
    print(f"\n{'─'*70}")
    print(f"AUDITING: {fname}")
    print(f"{'─'*70}")

    file_audit = {
        "filename": fname,
        "file_size_kb": round(xlsx_path.stat().st_size / 1024, 1),
        "worksheets": []
    }

    # ── 1. Load workbook with openpyxl ──
    try:
        wb = openpyxl.load_workbook(str(xlsx_path), data_only=True)
    except Exception as e:
        print(f"  ERROR loading workbook: {e}")
        file_audit["error"] = str(e)
        audit_results.append(file_audit)
        continue

    print(f"  Worksheets: {wb.sheetnames}")

    # ── 2. Count embedded images via XLSX zip internals ──
    embedded_image_count = 0
    embedded_image_details = []
    try:
        with zipfile.ZipFile(str(xlsx_path), 'r') as zf:
            media_files = [n for n in zf.namelist() if n.startswith('xl/media/')]
            embedded_image_count = len(media_files)
            for mf in media_files:
                data = zf.read(mf)
                h = hashlib.md5(data).hexdigest()
                try:
                    img = Image.open(io.BytesIO(data))
                    w, h_px = img.size
                    fmt = img.format
                    embedded_image_details.append({
                        "internal_path": mf,
                        "format": fmt,
                        "width": w,
                        "height": h_px,
                        "size_bytes": len(data),
                        "md5": h
                    })
                except Exception:
                    embedded_image_details.append({
                        "internal_path": mf,
                        "format": "UNKNOWN",
                        "size_bytes": len(data),
                        "md5": h
                    })
    except Exception as e:
        print(f"  WARNING: Could not inspect zip internals: {e}")

    file_audit["total_embedded_images"] = embedded_image_count
    file_audit["embedded_image_details"] = embedded_image_details
    print(f"  Total embedded media files: {embedded_image_count}")

    # ── 3. Analyze each worksheet ──
    for ws_name in wb.sheetnames:
        ws = wb[ws_name]
        print(f"\n  Sheet: '{ws_name}'  (rows={ws.max_row}, cols={ws.max_column})")

        ws_audit = {
            "sheet_name": ws_name,
            "max_row": ws.max_row,
            "max_column": ws.max_column,
            "columns": [],
            "column_names": [],
            "total_records": 0,
            "empty_rows": 0,
            "images_in_sheet": 0,
            "hyperlinks": 0,
            "data_quality_issues": [],
            "categories_found": [],
            "subcategories_found": [],
            "regions_found": [],
            "materials_found": [],
            "sample_rows": []
        }

        # Read header row
        headers = []
        for col_idx in range(1, ws.max_column + 1):
            cell = ws.cell(row=1, column=col_idx)
            val = str(cell.value).strip() if cell.value is not None else ""
            headers.append(val)

        ws_audit["column_names"] = headers
        print(f"    Columns: {headers}")

        # Count images anchored to this sheet
        sheet_images = len(ws._images) if hasattr(ws, '_images') else 0
        ws_audit["images_in_sheet"] = sheet_images
        print(f"    Images anchored to sheet: {sheet_images}")

        # Count hyperlinks
        hl_count = 0
        for row in ws.iter_rows(min_row=2, max_row=ws.max_row):
            for cell in row:
                if cell.hyperlink:
                    hl_count += 1
        ws_audit["hyperlinks"] = hl_count

        # Read all data rows into pandas for deeper analysis
        data_rows = []
        empty_count = 0
        for row_idx in range(2, ws.max_row + 1):
            row_vals = []
            all_empty = True
            for col_idx in range(1, ws.max_column + 1):
                val = ws.cell(row=row_idx, column=col_idx).value
                if val is not None:
                    all_empty = False
                row_vals.append(val)
            if all_empty:
                empty_count += 1
            else:
                data_rows.append(row_vals)

        ws_audit["total_records"] = len(data_rows)
        ws_audit["empty_rows"] = empty_count
        print(f"    Data records: {len(data_rows)}  |  Empty rows: {empty_count}")

        if not data_rows:
            file_audit["worksheets"].append(ws_audit)
            continue

        # Build DataFrame - ensure unique column names
        col_names = headers if len(headers) >= len(data_rows[0]) else [f"col_{i}" for i in range(len(data_rows[0]))]
        # Deduplicate column names
        seen = Counter()
        unique_cols = []
        for c in col_names:
            if c == '' or c is None:
                c = 'unnamed'
            seen[c] += 1
            if seen[c] > 1:
                unique_cols.append(f"{c}_{seen[c]}")
            else:
                unique_cols.append(c)
        # Fix if still duplicates
        final_cols = []
        seen2 = set()
        for c in unique_cols:
            orig = c
            idx = 1
            while c in seen2:
                c = f"{orig}_{idx}"
                idx += 1
            seen2.add(c)
            final_cols.append(c)
        df = pd.DataFrame(data_rows, columns=final_cols[:len(data_rows[0])])

        # Column-level analysis
        for col in df.columns:
            non_null = df[col].notna().sum()
            null_count = df[col].isna().sum()
            unique = df[col].nunique()
            ws_audit["columns"].append({
                "name": col,
                "non_null": int(non_null),
                "null": int(null_count),
                "unique_values": int(unique),
                "pct_missing": round(null_count / len(df) * 100, 1) if len(df) > 0 else 0
            })

        # Sample rows (first 3)
        for i in range(min(3, len(df))):
            sample = {}
            for col in df.columns:
                v = df.iloc[i][col]
                if v is not None and pd.notna(v):
                    sample[col] = str(v)[:200]
            ws_audit["sample_rows"].append(sample)

        # Look for category-like, region-like, material-like columns
        col_lower = {c: c.lower().strip() for c in df.columns}

        for col, cl in col_lower.items():
            if any(kw in cl for kw in ['categ', 'type', 'famille', 'class']):
                vals = df[col].dropna().unique().tolist()
                ws_audit["categories_found"].extend([str(v).strip() for v in vals])
            if any(kw in cl for kw in ['sous-cat', 'subcateg', 'sous_cat', 'sub_cat', 'sous cat']):
                vals = df[col].dropna().unique().tolist()
                ws_audit["subcategories_found"].extend([str(v).strip() for v in vals])
            if any(kw in cl for kw in ['region', 'région', 'gouvern', 'origin', 'lieu', 'provenance', 'ville']):
                vals = df[col].dropna().unique().tolist()
                ws_audit["regions_found"].extend([str(v).strip() for v in vals])
            if any(kw in cl for kw in ['mater', 'matière', 'matiere', 'composant']):
                vals = df[col].dropna().unique().tolist()
                ws_audit["materials_found"].extend([str(v).strip() for v in vals])

        # Data quality checks
        issues = []

        # Check for duplicate rows
        dup_count = df.duplicated().sum()
        if dup_count > 0:
            issues.append(f"{dup_count} exact duplicate row(s) detected")

        # Check for mostly-empty columns
        for col_info in ws_audit["columns"]:
            if col_info["pct_missing"] > 80:
                issues.append(f"Column '{col_info['name']}': {col_info['pct_missing']}% missing")

        # Check for inconsistent casing/whitespace in text columns
        for col in df.select_dtypes(include=['object']).columns:
            vals = df[col].dropna().astype(str)
            if len(vals) > 0:
                stripped = vals.str.strip()
                if not (vals == stripped).all():
                    issues.append(f"Column '{col}': whitespace inconsistencies")
                # Check mixed casing
                lower_vals = stripped.str.lower()
                if lower_vals.nunique() < stripped.nunique():
                    diff = stripped.nunique() - lower_vals.nunique()
                    issues.append(f"Column '{col}': ~{diff} possible case-variant duplicates")

        ws_audit["data_quality_issues"] = issues
        ws_audit["duplicate_rows"] = int(dup_count)

        if issues:
            print(f"    Data quality issues:")
            for iss in issues:
                print(f"      ⚠ {iss}")
        else:
            print(f"    No data quality issues detected")

        if ws_audit["categories_found"]:
            print(f"    Categories found: {ws_audit['categories_found'][:10]}")
        if ws_audit["regions_found"]:
            print(f"    Regions found: {ws_audit['regions_found'][:10]}")

        file_audit["worksheets"].append(ws_audit)

    wb.close()
    audit_results.append(file_audit)

# ── 4. Check for duplicate files ──
print(f"\n\n{'='*80}")
print("CROSS-FILE DUPLICATE ANALYSIS")
print(f"{'='*80}")

file_hashes = {}
for xlsx_path in EXCEL_FILES:
    h = hashlib.md5(xlsx_path.read_bytes()).hexdigest()
    file_hashes.setdefault(h, []).append(xlsx_path.name)

dup_files = {h: names for h, names in file_hashes.items() if len(names) > 1}
if dup_files:
    print("  DUPLICATE FILE PAIRS:")
    for h, names in dup_files.items():
        print(f"    MD5={h}: {names}")
else:
    print("  No exact file duplicates found.")

# ── 5. Check existing extracted images ──
print(f"\n{'='*80}")
print("EXISTING EXTRACTED IMAGES AUDIT")
print(f"{'='*80}")

extracted_dir = DATASET_DIR / "tuniai_extracted_images"
if extracted_dir.exists():
    img_files = list(extracted_dir.glob("*.*"))
    img_files = [f for f in img_files if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.gif', '.bmp', '.tiff', '.webp')]
    print(f"  Found {len(img_files)} image files in tuniai_extracted_images/")

    # Check image quality
    img_stats = {"valid": 0, "corrupt": 0, "small": 0, "formats": Counter(), "resolutions": []}
    for img_path in img_files:
        try:
            img = Image.open(str(img_path))
            img.verify()
            img = Image.open(str(img_path))  # reopen after verify
            w, h = img.size
            img_stats["valid"] += 1
            img_stats["formats"][img.format] += 1
            img_stats["resolutions"].append((w, h))
            if w < 50 or h < 50:
                img_stats["small"] += 1
        except Exception:
            img_stats["corrupt"] += 1

    print(f"  Valid: {img_stats['valid']}  |  Corrupt: {img_stats['corrupt']}  |  Very small (<50px): {img_stats['small']}")
    print(f"  Formats: {dict(img_stats['formats'])}")
    if img_stats["resolutions"]:
        widths = [r[0] for r in img_stats["resolutions"]]
        heights = [r[1] for r in img_stats["resolutions"]]
        print(f"  Resolution range: {min(widths)}x{min(heights)} to {max(widths)}x{max(heights)}")
else:
    print("  No tuniai_extracted_images/ directory found")

# ── 6. Check existing CSV ──
print(f"\n{'='*80}")
print("EXISTING CSV AUDIT")
print(f"{'='*80}")

existing_csv = DATASET_DIR / "tuniai_master_dataset.csv"
if existing_csv.exists():
    df_existing = pd.read_csv(str(existing_csv))
    print(f"  Rows: {len(df_existing)}  |  Columns: {list(df_existing.columns)}")
    print(f"  Missing values per column:")
    for col in df_existing.columns:
        m = df_existing[col].isna().sum()
        if m > 0:
            print(f"    {col}: {m} ({m/len(df_existing)*100:.1f}%)")
else:
    print("  No existing tuniai_master_dataset.csv found")

# ── 7. Save audit report ──
audit_report = {
    "audit_timestamp": pd.Timestamp.now().isoformat(),
    "files_analyzed": len(EXCEL_FILES),
    "file_names": [f.name for f in EXCEL_FILES],
    "duplicate_files": dup_files,
    "results": audit_results
}

report_path = REPORT_DIR / "phase1_audit_report.json"
with open(str(report_path), 'w', encoding='utf-8') as f:
    json.dump(audit_results, f, ensure_ascii=False, indent=2, default=str)

print(f"\n\nAudit report saved to: {report_path}")
print(f"\n{'='*80}")
print("PHASE 1 AUDIT COMPLETE")
print(f"{'='*80}")
