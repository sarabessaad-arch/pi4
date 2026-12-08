"""Locate in-cell images in tradtionnel (1).xlsx."""
import re
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

path = Path(r"c:\Users\user\Desktop\dataset\tradtionnel (1).xlsx")
NS = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
with zipfile.ZipFile(path) as zf:
    xml = zf.read("xl/worksheets/sheet1.xml").decode("utf-8")
    print("sheet1 length", len(xml))
    print(xml[:800])
    print("vm count", xml.count("vm="))
    print("sample around first vm")
    idx = xml.find("vm=")
    print(xml[max(0, idx - 120): idx + 80] if idx >= 0 else "none")
    root = ET.fromstring(zf.read("xl/worksheets/sheet1.xml"))
    cells = []
    for cell in root.iter("{http://schemas.openxmlformats.org/spreadsheetml/2006/main}c"):
        if "vm" in cell.attrib:
            cells.append((cell.attrib.get("r"), cell.attrib.get("vm"), cell.attrib.get("t")))
    print("cells with vm", len(cells))
    print(cells[:20])
