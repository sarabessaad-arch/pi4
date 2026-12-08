"""Dump Excel drawing anchors versus the current sequential image mapping."""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

import pandas as pd

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
NS = {
    "m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main",
    "r": "http://schemas.openxmlformats.org/officeDocument/2006/relationships",
    "pr": "http://schemas.openxmlformats.org/package/2006/relationships",
    "xdr": "http://schemas.openxmlformats.org/drawingml/2006/spreadsheetDrawing",
    "a": "http://schemas.openxmlformats.org/drawingml/2006/main",
}

FILES = [
    "Inventaire_bijoux_tunisiens_livre_Clémence Sugier, Bijoux tunisiens formes et symboles (1).xlsx",
    "Inventaire_costumes_tunisiens_livre1 (1).xlsx",
    "Inventaire_costumes_tunisiens_livre1.xlsx",
    "Inventaire_tapis_couleur_Office National de l’Artisanat, Catalogue de tapis.xlsx",
    "tradtionnel (1).xlsx",
]


def num_key(name: str) -> int:
    match = re.search(r"(\d+)", Path(name).stem)
    return int(match.group(1)) if match else 0


def sheet_names(zf: zipfile.ZipFile):
    workbook = ET.fromstring(zf.read("xl/workbook.xml"))
    rels = ET.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    relmap = {rel.attrib["Id"]: rel.attrib["Target"] for rel in rels}
    sheets = []
    for sheet in workbook.findall("m:sheets/m:sheet", NS):
        rid = sheet.attrib["{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"]
        target = relmap[rid]
        if not target.startswith("xl/"):
            target = "xl/" + target.lstrip("/")
        sheets.append((sheet.attrib["name"], target))
    return sheets


def anchors_for(path: Path):
    rows = []
    with zipfile.ZipFile(path) as zf:
        media = [n for n in zf.namelist() if n.startswith("xl/media/")]
        lex = sorted(media)
        numeric = sorted(media, key=num_key)
        lex_ne_numeric = [a for a, b in zip(lex, numeric) if a != b]
        print(f"\nFILE {path.name}")
        print(f"  media={len(media)} lex_vs_numeric_mismatches={len(lex_ne_numeric)}")
        if lex_ne_numeric[:5]:
            print(f"  first lex/numeric diverge example lex={lex[9] if len(lex)>9 else lex[-1]}")
        for sheet_name, sheet_target in sheet_names(zf):
            rel_path = "xl/worksheets/_rels/" + Path(sheet_target).name + ".rels"
            if rel_path not in zf.namelist():
                print(f"  sheet {sheet_name!r}: no rels")
                continue
            rels = ET.fromstring(zf.read(rel_path))
            drawings = [
                rel.attrib["Target"]
                for rel in rels
                if "drawing" in rel.attrib.get("Type", "")
            ]
            if not drawings:
                print(f"  sheet {sheet_name!r}: no drawing")
                continue
            for drawing in drawings:
                drawing_path = str(Path("xl/worksheets") / drawing).replace("\\", "/")
                # Target is often ../drawings/drawing1.xml
                drawing_path = "xl/" + drawing.replace("../", "")
                drels_path = str(Path(drawing_path).parent / "_rels" / (Path(drawing_path).name + ".rels")).replace("\\", "/")
                drels = ET.fromstring(zf.read(drels_path))
                rid_to_media = {}
                for rel in drels:
                    target = rel.attrib["Target"]
                    media_path = "xl/" + target.replace("../", "")
                    rid_to_media[rel.attrib["Id"]] = media_path
                root = ET.fromstring(zf.read(drawing_path))
                count = 0
                for anchor in list(root):
                    tag = anchor.tag.split("}")[-1]
                    if tag not in ("twoCellAnchor", "oneCellAnchor", "absoluteAnchor"):
                        continue
                    frm = anchor.find("xdr:from", NS)
                    row = int(frm.find("xdr:row", NS).text) + 1 if frm is not None and frm.find("xdr:row", NS) is not None else None
                    col = int(frm.find("xdr:col", NS).text) + 1 if frm is not None and frm.find("xdr:col", NS) is not None else None
                    blip = anchor.find(".//a:blip", NS)
                    rid = None
                    if blip is not None:
                        rid = blip.attrib.get("{http://schemas.openxmlformats.org/officeDocument/2006/relationships}embed")
                    media_path = rid_to_media.get(rid)
                    rows.append({
                        "workbook": path.name,
                        "sheet": sheet_name,
                        "anchor_row": row,
                        "anchor_col": col,
                        "anchor_type": tag,
                        "media": media_path,
                    })
                    count += 1
                print(f"  sheet {sheet_name!r}: anchors={count} drawing={drawing_path}")
    return rows


def main():
    all_rows = []
    for name in FILES:
        path = ROOT / name
        if not path.exists():
            print("MISSING", name)
            continue
        all_rows.extend(anchors_for(path))
    frame = pd.DataFrame(all_rows)
    out = DATASET / "reports" / "excel_anchor_dump.csv"
    frame.to_csv(out, index=False, encoding="utf-8-sig")
    print("\nTOTAL ANCHORS", len(frame))
    print(frame.groupby(["workbook", "sheet"]).size().to_string())
    print("wrote", out)


if __name__ == "__main__":
    main()
