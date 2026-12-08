"""Rebuild inventory image links from Excel anchors.

The original merge sorted xl/media filenames alphabetically and zipped that
list onto data rows. image10 was therefore attached to row 2. tradtionnel
(1).xlsx stores pictures inside cells (rich data), which openpyxl does not
expose as drawing anchors, so those 84 rows were also paired by zip order.

This script does not change tuniai_master_dataset.csv. It writes corrected
image files under processed/images_anchor_v2/ and updates the working copies
of the enriched inventory, manifests, knowledge base, and final splits.
Rows that do not have exactly one image on their own row are left unchanged
and marked needs_manual_review.
"""

from __future__ import annotations

import hashlib
import json
import re
import shutil
import zipfile
from collections import defaultdict
from pathlib import Path
from xml.etree import ElementTree as ET

import imagehash
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
ARCHIVE = DATASET / "archive" / "before_anchor_repair_2026-11-24"
IMAGE_ROOT = DATASET / "processed" / "images_anchor_v2"
AUDIT_CSV = DATASET / "reports" / "image_anchor_audit.csv"
REPORT_MD = DATASET / "reports" / "image_anchor_audit_report.md"
SEED = 42

NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
    "xlrd": "http://schemas.microsoft.com/office/spreadsheetml/2017/richdata",
}
RID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
REMBED = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed"

BIJOUX = "Inventaire_bijoux_tunisiens_livre_Clémence Sugier, Bijoux tunisiens formes et symboles (1).xlsx"
COSTUMES = "Inventaire_costumes_tunisiens_livre1 (1).xlsx"
TRAD = "tradtionnel (1).xlsx"
TRAD_SHEETS = [
    {"sheet": "Costumes traditionnels féminins", "header_row": 2, "category": "costumes", "subcategory": "female_costume"},
    {"sheet": "Costumes traditionnelmasculins ", "header_row": 1, "category": "costumes", "subcategory": "male_costume"},
    {"sheet": "Bijoux et parrures", "header_row": 2, "category": "jewelry"},
    {"sheet": "Bois sculpté, objets domestique", "header_row": 2, "category": "woodwork"},
    {"sheet": "Cuir et maroquinerie", "header_row": 2, "category": "leatherwork"},
    {"sheet": "Tapis et tissages", "header_row": 2, "category": "carpets_textiles"},
    {"sheet": "Poterie et céramique", "header_row": 2, "category": "pottery_ceramics"},
    {"sheet": "Vannerie et fibres végétales ", "header_row": 2, "category": "basketry"},
    {"sheet": "Cuivre, métaux et ferronnerie ", "header_row": 2, "category": "metalwork"},
]


def clean_text(text):
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return None
    value = re.sub(r"\s+", " ", str(text).strip())
    if value.lower() in {"none", "nan", "", "#value!", "n/a", "non précisé", "non précisée"}:
        return None
    return value


def norm(text) -> str:
    if text is None or (isinstance(text, float) and pd.isna(text)):
        return ""
    return str(text).replace("\u2019", "'").replace("\u2018", "'").strip()


def find_tapis() -> Path:
    matches = list(ROOT.glob("Inventaire_tapis_couleur*.xlsx"))
    if len(matches) != 1:
        raise SystemExit(f"Expected one tapis workbook, found {matches}")
    return matches[0]


def sheet_targets(zf: zipfile.ZipFile):
    workbook = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    relmap = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
    sheets = []
    for sheet in workbook.findall("m:sheets/m:sheet", NS):
        target = relmap[sheet.attrib[RID]]
        if not target.startswith("xl/"):
            target = "xl/" + target.lstrip("/")
        sheets.append((sheet.attrib["name"], target))
    return sheets


def drawing_anchors(path: Path) -> list[dict]:
    rows = []
    with zipfile.ZipFile(path) as zf:
        for sheet_name, sheet_target in sheet_targets(zf):
            rel_path = "xl/worksheets/_rels/" + Path(sheet_target).name + ".rels"
            if rel_path not in zf.namelist():
                continue
            rels = ET.fromstring(zf.read(rel_path))
            drawings = [rel.attrib["Target"] for rel in rels if rel.attrib.get("Type", "").endswith("/drawing")]
            for drawing in drawings:
                drawing_path = "xl/" + drawing.replace("../", "")
                drels_path = str(Path(drawing_path).parent / "_rels" / (Path(drawing_path).name + ".rels")).replace("\\", "/")
                rid_to_media = {}
                for rel in ET.fromstring(zf.read(drels_path)):
                    rid_to_media[rel.attrib["Id"]] = "xl/" + rel.attrib["Target"].replace("../", "")
                root = ET.fromstring(zf.read(drawing_path))
                for anchor in list(root):
                    kind = anchor.tag.split("}")[-1]
                    if kind not in {"twoCellAnchor", "oneCellAnchor", "absoluteAnchor"}:
                        continue
                    start = anchor.find("xdr:from", NS)
                    end = anchor.find("xdr:to", NS)
                    if start is None:
                        continue
                    row = int(start.find("xdr:row", NS).text) + 1
                    col = int(start.find("xdr:col", NS).text) + 1
                    end_row = int(end.find("xdr:row", NS).text) + 1 if end is not None and end.find("xdr:row", NS) is not None else row
                    blip = anchor.find(".//a:blip", NS)
                    rid = blip.attrib.get(REMBED) if blip is not None else None
                    rows.append({
                        "workbook": path.name,
                        "sheet": sheet_name,
                        "anchor_row": row,
                        "anchor_end_row": end_row,
                        "anchor_col": col,
                        "media": rid_to_media.get(rid),
                        "method": "drawing_anchor",
                    })
    return rows


def cell_image_anchors(path: Path) -> list[dict]:
    rows = []
    with zipfile.ZipFile(path) as zf:
        rels = ET.fromstring(zf.read("xl/richData/_rels/richValueRel.xml.rels"))
        rid_to_media = {
            rel.attrib["Id"]: "xl/" + rel.attrib["Target"].replace("../", "")
            for rel in rels
        }
        ordered = []
        for rel in ET.fromstring(zf.read("xl/richData/richValueRel.xml")):
            ordered.append(rid_to_media[rel.attrib[RID]])
        identifiers = []
        for item in ET.fromstring(zf.read("xl/richData/rdrichvalue.xml")):
            values = [child.text for child in list(item)]
            identifiers.append(int(values[0]))
        rvb = []
        for element in ET.fromstring(zf.read("xl/metadata.xml")).iter():
            if element.tag.endswith("rvb"):
                rvb.append(int(element.attrib["i"]))
        for sheet_name, sheet_target in sheet_targets(zf):
            root = ET.fromstring(zf.read(sheet_target))
            for cell in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
                if "vm" not in cell.attrib:
                    continue
                ref = cell.attrib["r"]
                match = re.fullmatch(r"([A-Z]+)(\d+)", ref)
                col = 0
                for char in match.group(1):
                    col = col * 26 + (ord(char) - 64)
                vm = int(cell.attrib["vm"])
                media = ordered[identifiers[rvb[vm - 1]]]
                row_number = int(match.group(2))
                rows.append({
                    "workbook": path.name,
                    "sheet": sheet_name,
                    "anchor_row": row_number,
                    "anchor_end_row": row_number,
                    "anchor_col": col,
                    "media": media,
                    "method": "in_cell_image",
                    "cell": ref,
                })
    return rows


def replay_records() -> list[dict]:
    import openpyxl

    records = []

    def add(workbook, sheet, row, designation, description, category):
        records.append({
            "craft_id": f"TC{len(records) + 1:04d}",
            "workbook": workbook,
            "sheet": sheet,
            "source_row": row,
            "designation_fr": designation,
            "description_fr": description,
            "category_from_sheet": category,
        })

    bijoux = openpyxl.load_workbook(ROOT / BIJOUX, data_only=True)["Inventaire bijoux"]
    for row in range(2, bijoux.max_row + 1):
        designation = clean_text(bijoux.cell(row, 3).value)
        description = clean_text(bijoux.cell(row, 4).value)
        if designation is None and description is None:
            continue
        add(BIJOUX, "Inventaire bijoux", row, designation, description, "jewelry")

    costumes = openpyxl.load_workbook(ROOT / COSTUMES, data_only=True)["Costumes du livre"]
    for row in range(2, costumes.max_row + 1):
        designation = clean_text(costumes.cell(row, 3).value)
        description = clean_text(costumes.cell(row, 4).value)
        if designation is None and description is None:
            continue
        add(COSTUMES, "Costumes du livre", row, designation, description, "costumes")

    trad = openpyxl.load_workbook(ROOT / TRAD, data_only=True)
    for cfg in TRAD_SHEETS:
        ws = trad[cfg["sheet"]]
        headers = []
        for col in range(1, ws.max_column + 1):
            headers.append((clean_text(ws.cell(cfg["header_row"], col).value) or "").lower())
        col_map = {"designation": 2, "description": 3}
        for index, header in enumerate(headers, 1):
            if "désignation" in header or "designation" in header:
                col_map["designation"] = index
            elif "description" in header:
                col_map["description"] = index
        for row in range(cfg["header_row"] + 1, ws.max_row + 1):
            designation = clean_text(ws.cell(row, col_map["designation"]).value)
            description = clean_text(ws.cell(row, col_map["description"]).value)
            if designation is None and description is None:
                continue
            add(TRAD, cfg["sheet"], row, designation, description, cfg["category"])

    tapis_path = find_tapis()
    tapis = openpyxl.load_workbook(tapis_path, data_only=True)["Inventaire tapis couleur"]
    for row in range(2, tapis.max_row + 1):
        designation = clean_text(tapis.cell(row, 3).value)
        description = clean_text(tapis.cell(row, 4).value)
        if designation is None and description is None:
            continue
        add(tapis_path.name, "Inventaire tapis couleur", row, designation, description, "carpets_textiles")
    return records


def old_media_assignment(records: list[dict]) -> dict[str, str]:
    """Reproduce the alphabetical xl/media pairing used by the original scripts."""
    assigned = {}
    by_book = defaultdict(list)
    for record in records:
        by_book[record["workbook"]].append(record)

    def lex_media(workbook: str) -> list[str]:
        with zipfile.ZipFile(ROOT / workbook) as zf:
            return sorted(name for name in zf.namelist() if name.startswith("xl/media/"))

    for workbook in (BIJOUX, COSTUMES, find_tapis().name):
        rows = sorted(by_book[workbook], key=lambda item: item["source_row"])
        for record, media in zip(rows, lex_media(workbook)):
            assigned[record["craft_id"]] = media

    trad_rows = sorted(by_book[TRAD], key=lambda item: (item["sheet"], item["source_row"]))
    for record, media in zip(trad_rows, lex_media(TRAD)):
        assigned[record["craft_id"]] = media
    return assigned


def safe_name(designation: str) -> str:
    return re.sub(r"[^\w\s-]", "", designation or "unknown")[:40].strip().replace(" ", "_") or "unknown"


class UnionFind:
    def __init__(self):
        self.parent = {}

    def add(self, item):
        self.parent.setdefault(item, item)

    def find(self, item):
        self.add(item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left, right):
        self.parent[self.find(left)] = self.find(right)


def phash_of(path: Path):
    try:
        return imagehash.phash(Image.open(path))
    except Exception:
        return None


def hamming(left, right) -> int:
    return int(left - right)


def make_sheet(items, out_path: Path, columns: int, cell_w: int, cell_h: int, title: str):
    rows = (len(items) + columns - 1) // columns
    canvas = Image.new("RGB", (columns * cell_w, 36 + rows * cell_h), (245, 245, 245))
    draw = ImageDraw.Draw(canvas)
    font = ImageFont.truetype(r"C:\Windows\Fonts\arial.ttf", 13)
    draw.text((8, 8), title, fill=(0, 0, 0), font=font)
    for index, item in enumerate(items):
        image, caption = item
        x = (index % columns) * cell_w
        y = 36 + (index // columns) * cell_h
        thumb = image.convert("RGB")
        thumb.thumbnail((cell_w - 16, cell_h - 78))
        canvas.paste(thumb, (x + 8, y + 6))
        draw.rectangle((x, y + cell_h - 70, x + cell_w, y + cell_h), fill=(255, 255, 255))
        for line_no, line in enumerate(caption[:4]):
            draw.text((x + 6, y + cell_h - 66 + line_no * 15), line[:62], fill=(0, 0, 0), font=font)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    canvas.save(out_path, quality=85)


def load_thumb(path: Path):
    if path is None or not path.exists():
        return Image.new("RGB", (200, 200), (180, 180, 180))
    return Image.open(path)


def write_bytes_as_jpeg(data: bytes, dest: Path):
    dest.parent.mkdir(parents=True, exist_ok=True)
    image = Image.open(__import__("io").BytesIO(data))
    image.convert("RGB").save(dest, "JPEG", quality=95)


def main():
    master = pd.read_csv(DATASET / "processed" / "tuniai_master_dataset.csv")
    records = replay_records()
    if len(records) != len(master):
        raise SystemExit(f"Record replay {len(records)} != master {len(master)}")
    mismatches = []
    for record, row in zip(records, master.itertuples(index=False)):
        if record["craft_id"] != row.craft_id or norm(record["designation_fr"]) != norm(row.designation_fr):
            mismatches.append((record["craft_id"], record["designation_fr"], row.craft_id, row.designation_fr))
    if mismatches:
        raise SystemExit(f"Craft alignment failed on {len(mismatches)} rows, first {mismatches[:3]}")

    anchors = []
    anchors.extend(drawing_anchors(ROOT / BIJOUX))
    anchors.extend(drawing_anchors(ROOT / COSTUMES))
    anchors.extend(drawing_anchors(find_tapis()))
    anchors.extend(cell_image_anchors(ROOT / TRAD))
    anchor_frame = pd.DataFrame(anchors)
    anchor_frame.to_csv(DATASET / "reports" / "excel_anchor_dump.csv", index=False, encoding="utf-8-sig")

    by_key = defaultdict(list)
    for anchor in anchors:
        by_key[(anchor["workbook"], anchor["sheet"], anchor["anchor_row"])].append(anchor)
    old_media = old_media_assignment(records)
    enriched = pd.read_csv(DATASET / "processed" / "tuniai_enriched_dataset.csv")
    enriched_by_id = enriched.set_index("craft_id")

    audit_rows = []
    for record in records:
        key = (record["workbook"], record["sheet"], record["source_row"])
        hits = by_key.get(key, [])
        current = enriched_by_id.loc[record["craft_id"]]
        spanned = [
            anchor for anchor in anchors
            if anchor["workbook"] == record["workbook"]
            and anchor["sheet"] == record["sheet"]
            and anchor["anchor_row"] <= record["source_row"] <= anchor["anchor_end_row"]
            and anchor["anchor_end_row"] != anchor["anchor_row"]
        ]
        status = "confirmed_same_image"
        reason = "Anchor row has one image and it is the image already stored."
        chosen = hits[0]["media"] if len(hits) == 1 else None
        if len(hits) == 0:
            status = "needs_manual_review"
            reason = "No image anchor on this inventory row."
        elif len(hits) > 1:
            status = "needs_manual_review"
            reason = "More than one image is anchored to this row."
            chosen = None
        elif spanned:
            status = "needs_manual_review"
            reason = "An image anchor spans multiple rows including this record."
            chosen = None
        elif chosen != old_media[record["craft_id"]]:
            status = "confirmed_relink"
            reason = "Alphabetical media order attached a different file than the Excel anchor."
        audit_rows.append({
            "craft_id": record["craft_id"],
            "image_id": current.image_id,
            "category": current.category,
            "subcategory": current.subcategory,
            "designation_fr": current.designation_fr,
            "description_fr": current.description_fr_source,
            "current_image_path": current.image_path,
            "workbook": record["workbook"],
            "sheet": record["sheet"],
            "source_row": record["source_row"],
            "anchor_col": hits[0]["anchor_col"] if len(hits) == 1 else None,
            "anchor_method": hits[0]["method"] if len(hits) == 1 else None,
            "old_media": old_media[record["craft_id"]],
            "anchored_media": chosen,
            "verification_status": status,
            "reason": reason,
        })
    audit = pd.DataFrame(audit_rows)

    # Archive the files that will change. Master CSV is not in this list.
    ARCHIVE.mkdir(parents=True, exist_ok=True)
    to_archive = [
        DATASET / "processed" / "tuniai_enriched_dataset.csv",
        DATASET / "processed" / "tuniai_enriched_dataset.xlsx",
        DATASET / "metadata" / "image_manifest.csv",
        DATASET / "metadata" / "image_manifest_full.csv",
        DATASET / "metadata" / "image_manifest_release.csv",
        DATASET / "processed" / "restricted_local_index.csv",
        DATASET / "processed" / "craft_knowledge_base.jsonl",
        DATASET / "processed" / "image_text_pairs.jsonl",
        DATASET / "processed" / "final_train.csv",
        DATASET / "processed" / "final_val.csv",
        DATASET / "processed" / "final_test.csv",
        DATASET / "processed" / "real_world_test.csv",
        DATASET / "reports" / "final_split_counts.csv",
    ]
    for path in to_archive:
        if path.exists() and not (ARCHIVE / path.name).exists():
            shutil.copy2(path, ARCHIVE / path.name)

    with zipfile.ZipFile(ROOT / BIJOUX) as bijoux_zip, zipfile.ZipFile(ROOT / COSTUMES) as costumes_zip, zipfile.ZipFile(find_tapis()) as tapis_zip, zipfile.ZipFile(ROOT / TRAD) as trad_zip:
        books = {
            BIJOUX: bijoux_zip,
            COSTUMES: costumes_zip,
            find_tapis().name: tapis_zip,
            TRAD: trad_zip,
        }
        new_paths = {}
        for row in audit.itertuples(index=False):
            category = enriched_by_id.loc[row.craft_id].category
            dest = IMAGE_ROOT / category / f"{row.craft_id}_{safe_name(str(row.designation_fr))}.jpg"
            rel = str(dest.relative_to(DATASET)).replace("\\", "/")
            new_paths[row.craft_id] = rel
            if row.verification_status == "needs_manual_review":
                source = DATASET / str(row.current_image_path)
                dest.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(source, dest)
                continue
            write_bytes_as_jpeg(books[row.workbook].read(row.anchored_media), dest)

    audit["corrected_image_path"] = audit.craft_id.map(new_paths)
    audit["applied"] = audit.verification_status.ne("needs_manual_review")
    audit.to_csv(AUDIT_CSV, index=False, encoding="utf-8-sig")

    path_map = dict(zip(audit.craft_id, audit.corrected_image_path))
    status_map = dict(zip(audit.craft_id, audit.verification_status))
    enriched["image_path"] = enriched.craft_id.map(path_map)
    enriched["image_link_status"] = enriched.craft_id.map(status_map)
    enriched.to_csv(DATASET / "processed" / "tuniai_enriched_dataset.csv", index=False, encoding="utf-8-sig")
    enriched.to_excel(DATASET / "processed" / "tuniai_enriched_dataset.xlsx", index=False)

    manifest = pd.read_csv(DATASET / "metadata" / "image_manifest.csv")
    manifest["image_path"] = manifest.craft_id.map(path_map).fillna(manifest.image_path)
    media_map = dict(zip(audit.craft_id, audit.anchored_media.fillna(audit.old_media)))
    manifest["source_internal_path"] = manifest.craft_id.map(media_map).fillna(manifest.source_internal_path)
    manifest["anchor_verified"] = manifest.craft_id.map(status_map)
    manifest.to_csv(DATASET / "metadata" / "image_manifest.csv", index=False, encoding="utf-8-sig")
    for extra in ("image_manifest_full.csv", "image_manifest_release.csv"):
        extra_path = DATASET / "metadata" / extra
        if extra_path.exists():
            extra_frame = pd.read_csv(extra_path)
            if "craft_id" in extra_frame.columns and "image_path" in extra_frame.columns:
                extra_frame["image_path"] = extra_frame.craft_id.map(path_map).fillna(extra_frame.image_path)
                extra_frame.to_csv(extra_path, index=False, encoding="utf-8-sig")

    index = pd.read_csv(DATASET / "processed" / "restricted_local_index.csv")
    index["image_path"] = index.craft_id.map(path_map).fillna(index.image_path)
    index["image_link_status"] = index.craft_id.map(status_map)
    index.to_csv(DATASET / "processed" / "restricted_local_index.csv", index=False, encoding="utf-8-sig")

    def rewrite_jsonl(path: Path):
        lines = []
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            item = json.loads(line)
            craft_id = item.get("craft_id")
            if craft_id in path_map and str(craft_id).startswith("TC"):
                item["image_path"] = path_map[craft_id]
                item["image_link_status"] = status_map[craft_id]
            lines.append(json.dumps(item, ensure_ascii=False))
        path.write_text("\n".join(lines) + "\n", encoding="utf-8")

    rewrite_jsonl(DATASET / "processed" / "craft_knowledge_base.jsonl")
    rewrite_jsonl(DATASET / "processed" / "image_text_pairs.jsonl")

    # Rebuild splits from the corrected images. Unresolved rows stay out of val/test.
    trusted = index[index.image_link_status.ne("needs_manual_review")].copy()
    finder = UnionFind()
    hashes = {}
    for row in trusted.itertuples(index=False):
        finder.add(str(row.image_id))
        hashes[str(row.image_id)] = phash_of(DATASET / row.image_path)
    ids = list(hashes)
    for left_index, left_id in enumerate(ids):
        for right_id in ids[left_index + 1:]:
            if hashes[left_id] is not None and hashes[right_id] is not None and hamming(hashes[left_id], hashes[right_id]) <= 4:
                finder.union(left_id, right_id)
    trusted["duplicate_group"] = trusted.image_id.astype(str).map(finder.find)
    groups = trusted.groupby("duplicate_group").agg(category=("category", "first")).reset_index()
    order = pd.Series(range(len(groups))).sample(frac=1, random_state=SEED)
    groups = groups.iloc[order.to_numpy()].reset_index(drop=True)
    assignment = {}
    eligible = set()
    for category, part in groups.groupby("category"):
        rows = list(part.itertuples(index=False))
        if len(rows) < 20:
            for row in rows:
                assignment[row.duplicate_group] = "train"
            continue
        eligible.add(category)
        n_val = max(1, round(len(rows) * 0.15))
        n_test = max(1, round(len(rows) * 0.15))
        if n_val + n_test >= len(rows):
            n_val, n_test = 1, 1
        for index_no, row in enumerate(rows):
            if index_no < n_val:
                assignment[row.duplicate_group] = "val"
            elif index_no < n_val + n_test:
                assignment[row.duplicate_group] = "test"
            else:
                assignment[row.duplicate_group] = "train"
    trusted["split"] = trusted.duplicate_group.map(assignment)
    trusted["eval_eligible"] = trusted.category.isin(eligible)
    trusted["pool"] = "inventory_restricted"
    trusted["record_origin"] = "inventory_excel"
    trusted["annotation_status"] = "provisional_inventory"
    trusted["review_actor"] = "excel_anchor_repair"
    trusted["human_verified"] = False
    trusted["object_type"] = trusted["object_type"] if "object_type" in trusted.columns else pd.NA

    old_final = pd.concat([
        pd.read_csv(ARCHIVE / "final_train.csv"),
        pd.read_csv(ARCHIVE / "final_val.csv"),
        pd.read_csv(ARCHIVE / "final_test.csv"),
    ], ignore_index=True)
    commons = old_final[old_final.record_origin.eq("wikimedia_commons")].copy()
    columns = [
        "image_id", "craft_id", "image_path", "category_id", "category", "subcategory_id", "subcategory",
        "object_type", "annotation_status", "image_quality_status", "license_status", "record_origin",
        "pool", "duplicate_group", "split", "eval_eligible", "review_actor", "human_verified",
    ]
    for column in columns:
        if column not in trusted.columns:
            trusted[column] = pd.NA
        if column not in commons.columns:
            commons[column] = pd.NA
    final = pd.concat([trusted[columns], commons[columns]], ignore_index=True)
    for name in ("train", "val", "test"):
        final[final.split.eq(name)].to_csv(DATASET / "processed" / f"final_{name}.csv", index=False, encoding="utf-8-sig")
    counts = final.groupby(["split", "category"]).size().unstack(fill_value=0)
    counts.to_csv(DATASET / "reports" / "final_split_counts.csv")

    real_world = pd.read_csv(DATASET / "processed" / "real_world_test.csv")
    leak_rows = []
    train_hashes = []
    for row in final.itertuples(index=False):
        value = phash_of(DATASET / str(row.image_path))
        if value is not None:
            train_hashes.append((row.image_id, row.image_path, row.split, value, hashlib.sha256((DATASET / str(row.image_path)).read_bytes()).hexdigest()))
    for row in real_world.itertuples(index=False):
        path = DATASET / str(row.local_path)
        value = phash_of(path)
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        for other_id, other_path, other_split, other_hash, other_digest in train_hashes:
            distance = 0 if digest == other_digest else hamming(value, other_hash)
            if digest == other_digest or distance <= 8:
                leak_rows.append({
                    "real_world_id": row.image_id,
                    "other_id": other_id,
                    "other_split": other_split,
                    "phash_distance": distance,
                    "sha256_equal": digest == other_digest,
                })
    pd.DataFrame(leak_rows).to_csv(DATASET / "reports" / "duplicate_leakage_report.csv", index=False, encoding="utf-8-sig")

    cross = []
    for left_index, left in enumerate(train_hashes):
        for right in train_hashes[left_index + 1:]:
            if left[2] == right[2]:
                continue
            distance = 0 if left[4] == right[4] else hamming(left[3], right[3])
            if left[4] == right[4] or distance <= 8:
                cross.append({"left_id": left[0], "left_split": left[2], "right_id": right[0], "right_split": right[2], "phash_distance": distance})
    pd.DataFrame(cross).to_csv(DATASET / "reports" / "cross_split_near_duplicates_after_repair.csv", index=False, encoding="utf-8-sig")

    # Audit contact sheets: current file beside the anchored file.
    pair_dir = DATASET / "reports" / "anchor_audit_sheets"
    pair_items = []
    for row in audit.itertuples(index=False):
        left = load_thumb(DATASET / str(row.current_image_path))
        if row.verification_status == "needs_manual_review":
            right = left
            proposed = "no automatic change"
        else:
            right = load_thumb(DATASET / str(row.corrected_image_path))
            proposed = Path(str(row.anchored_media)).name
        caption_left = [row.craft_id + " CURRENT", f"{row.category} / {row.subcategory}", str(row.designation_fr)[:60], Path(str(row.old_media)).name]
        caption_right = [row.verification_status, f"{row.sheet[:28]} r{row.source_row}", str(row.designation_fr)[:60], proposed]
        pair_items.append((left, caption_left))
        pair_items.append((right, caption_right))
    for page, start in enumerate(range(0, len(pair_items), 8), 1):
        make_sheet(pair_items[start:start + 8], pair_dir / f"audit_{page:02d}.jpg", 4, 380, 340, f"Anchor audit {page}: left current, right anchored")

    # Fresh sheets from the corrected training table.
    fresh_dir = DATASET / "reports" / "corrected_contact_sheets"
    train = pd.read_csv(DATASET / "processed" / "final_train.csv")
    sample = train.sample(n=min(24, len(train)), random_state=SEED)
    sample_items = []
    for row in sample.itertuples(index=False):
        sample_items.append((
            load_thumb(DATASET / str(row.image_path)),
            [str(row.craft_id), str(row.category), str(row.subcategory), str(row.object_type)[:60]],
        ))
    make_sheet(sample_items, fresh_dir / "random_train_24.jpg", 4, 380, 340, "Random 24 from corrected final_train.csv")
    inventory_final = pd.concat([
        pd.read_csv(DATASET / "processed" / "final_train.csv"),
        pd.read_csv(DATASET / "processed" / "final_val.csv"),
        pd.read_csv(DATASET / "processed" / "final_test.csv"),
    ])
    inventory_final = inventory_final[inventory_final.record_origin.eq("inventory_excel")]
    for category, part in inventory_final.groupby("category"):
        chosen = part.sample(n=min(12, len(part)), random_state=SEED)
        items = []
        for row in chosen.itertuples(index=False):
            items.append((
                load_thumb(DATASET / str(row.image_path)),
                [str(row.craft_id), f"{row.split} {row.subcategory}", str(row.object_type)[:60], ""],
            ))
        make_sheet(items, fresh_dir / f"{category}.jpg", 4, 380, 340, f"Corrected inventory sample: {category}")

    counts_status = audit.verification_status.value_counts().to_dict()
    unresolved = audit[audit.verification_status.eq("needs_manual_review")]
    report = f"""# Image anchor audit

Inspected inventory records: {len(audit)}

| Status | Rows |
| --- | ---: |
| Already linked to the anchored image | {counts_status.get('confirmed_same_image', 0)} |
| Relinked to the anchored image | {counts_status.get('confirmed_relink', 0)} |
| Left unchanged for manual review | {counts_status.get('needs_manual_review', 0)} |

## Root cause

`scripts/phase2_3_merge_extract.py` and `scripts/phase2_3_fix_tapis.py` listed `xl/media` with `sorted()`, which orders `image1`, `image10`, `image11` before `image2`. They then assigned that list to data rows in row order. Drawing anchors were not read.

For the three book workbooks the anchors are `oneCellAnchor` elements in `xl/drawings/drawing1.xml`. Each image sits on the photo cell of one inventory row, and the relationship target is `xl/media/imageN` with N in numeric order.

`tradtionnel (1).xlsx` has no drawing part. Its 84 pictures are in-cell images (`xl/richData`). openpyxl reports no anchors, which is why the merge comment said the images were floating. The cell `vm` attribute points at the rich-value block, and that block points at the media file. The merge also sorted those records by sheet name, so a jewelry photograph could be written into a wood or costume folder.

Cultural text was not moved. Each craft id keeps the designation and description from its Excel row. Only the image file attached to that row changed, and only when that row had exactly one anchor.

## What was written

- Corrected files: `processed/images_anchor_v2/`
- Previous CSVs: `archive/before_anchor_repair_2026-11-24/`
- `processed/tuniai_master_dataset.csv` was not modified. It still has the old image paths.
- Working copies updated: enriched CSV, image manifests, `restricted_local_index.csv`, `craft_knowledge_base.jsonl`, `image_text_pairs.jsonl`, `final_train.csv`, `final_val.csv`, `final_test.csv`.
- Audit table: `reports/image_anchor_audit.csv`
- Side-by-side sheets: `reports/anchor_audit_sheets/`
- Samples from the corrected splits: `reports/corrected_contact_sheets/`

Final split counts after the rebuild:

```
{counts.to_string()}
```

Real-world leakage pairs at pHash distance 8 or less: {len(leak_rows)}
Cross-split near duplicates at distance 8 or less: {len(cross)}

Unresolved rows: {len(unresolved)}

{unresolved[['craft_id', 'category', 'designation_fr', 'sheet', 'source_row', 'reason']].to_string(index=False) if len(unresolved) else 'None.'}

These labels are still not human-verified. The anchor repair makes the inventory image follow its Excel row. It does not make the dataset ready for a reliable recognition model.
"""
    REPORT_MD.write_text(report, encoding="utf-8")
    print(audit.verification_status.value_counts().to_string())
    print("cross_split", len(cross), "real_world_leaks", len(leak_rows))
    print("wrote", REPORT_MD)


if __name__ == "__main__":
    main()
