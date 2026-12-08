"""Audit Quai Branly candidates and rebuild group-aware train/val/test splits.

Automated decisions are provisional. human_verified stays false.
Uncertain and rejected museum rows are not written into the training tables.
"""

from __future__ import annotations

import csv
import hashlib
import random
import re
import shutil
import unicodedata
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

import imagehash
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DS = ROOT / "TuniAI_Handicrafts_Dataset"
QB_CSV = DS / "processed" / "quaibranly_candidates.csv"
TRAIN_DIR = DS / "for_training"
ARCHIVE = DS / "archive" / f"before_qb_finalize_{date.today().isoformat()}"
REPORTS = DS / "reports"
META = DS / "metadata"
SHEETS = REPORTS / "quaibranly_contact_sheets"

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
CATEGORIES = list(TAXONOMY)
SPLIT_COLUMNS = [
    "image_id", "craft_id", "image_path", "category_id", "category", "subcategory_id",
    "subcategory", "object_type", "annotation_status", "image_quality_status",
    "license_status", "record_origin", "pool", "duplicate_group", "split",
    "eval_eligible", "review_actor", "human_verified",
]
REJECT_CLASSES = {
    "Monnaies", "Médailles", "Instrument de musique", "Denrée alimentaire ou périssable",
    "Moulage", "Maquette ou modèle", "Sculpture",
}
REJECT_TITLE = re.compile(
    r"echantillon|monnaie|medaille|faucille|poincon|fuseau|fusaiol|metier a tisser|"
    r"peigne a carder|briquet|pistolet|sabre|lezard|coquillage|otolithe|machoire|"
    r"daurade|gateau|pain de |^pain$|dessin|stele|bas-relief|tribulum|roseau|creuset|"
    r"nasse|cravache|poire a poudre|baton a kohl|batonnet|flacon a kohl|\bkohl\b|"
    r"tete feminine|hautbois|clarinette|tambour|flute|gasba|\bcorde\b|filet|"
    r"etrier|navette|\bpeson\b|herminette|enclume|soufflet|fourreau|fossile|raclette|"
    r"\bmomie\b|lithographie|moulin a cafe|\bbalai\b|materiel|instrument de musique|"
    r"poire a|cartouche|plomb de|dent de|crane",
    re.I,
)


def fold(value: str) -> str:
    text = unicodedata.normalize("NFKD", value or "")
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return text.lower()


def has_any(text: str, words: tuple[str, ...]) -> bool:
    for word in words:
        plural = "" if word.endswith("s") else "s?"
        if re.search(rf"\b{re.escape(word)}{plural}\b", text):
            return True
    return False


def tunisia_only(country: str) -> bool:
    parts = [part.strip() for part in (country or "").split("|") if part.strip()]
    return bool(parts) and all(part == "Tunisie" for part in parts)


def material_flags(materials: str) -> tuple[bool, bool, bool]:
    text = fold(materials)
    clay = has_any(text, ("terre", "poterie", "ceramique", "faience", "email", "emaux", "vernis"))
    metal = has_any(text, ("cuivre", "laiton", "bronze", "argent", "fer", "metal", "etain"))
    wood = "bois" in text
    return clay, metal, wood


def classify(row: dict) -> tuple[str, str, str, str]:
    """Return decision, category, subcategory, reason. decision is accept, review, or reject."""
    title = fold(row.get("title") or "")
    title_main = fold((row.get("title") or "").split("|")[0])
    materials = row.get("materials") or ""
    clay, metal, wood = material_flags(materials)
    museum_class = row.get("museum_category") or ""
    if museum_class in REJECT_CLASSES or REJECT_TITLE.search(title):
        return "reject", "", "", "outside_taxonomy"
    if not tunisia_only(row.get("country") or ""):
        return "review", "", "", "country_not_tunisia_only"
    if "fragment" in title or title_main.startswith("element") or "element de" in title or "manche de" in title:
        return "review", "", "", "partial_or_fragment"
    if museum_class == "Objet archéologique":
        return "review", "", "", "archaeological_attribution"

    def costume_kind() -> str:
        if has_any(title, ("mariee", "mariage")):
            return "bridal"
        if has_any(title, ("femme", "femin", "fille")):
            return "female_costume"
        if has_any(title, ("homme", "mascul")):
            return "male_costume"
        return "other_costume"

    if has_any(title_main, ("babouche", "balgha")):
        return "accept", "leatherwork", "shoe", "title"
    if "tapis" not in title_main and has_any(title_main, ("selle", "harnachement", "licol", "museliere", "poitrail")) and ("cuir" in fold(materials) or "selle" in title_main):
        return "accept", "leatherwork", "saddle", "title"
    if has_any(title_main, ("sacoche", "sac")) and "cuir" in fold(materials):
        return "accept", "leatherwork", "bag", "title_and_material"

    if has_any(title_main, ("collier", "skhab")):
        return "accept", "jewelry", "necklace", "title"
    if has_any(title_main, ("khamsa", "khomsa", "khoumsa")):
        return "accept", "jewelry", "pendant", "title"
    if "pendentif" in title_main or "pendant " in title_main or title_main.startswith("pendant"):
        return "accept", "jewelry", "pendant", "title"
    if "fibule" in title_main:
        return "accept", "jewelry", "fibula", "title"
    if has_any(title_main, ("kholkhal", "khalkhal", "khelkhal", "khlakhel", "cheville")):
        return "accept", "jewelry", "ankle_bracelet", "title"
    if "bracelet" in title_main:
        return "accept", "jewelry", "bracelet", "title"
    if "bague" in title_main:
        return "accept", "jewelry", "ring", "title"
    if has_any(title_main, ("boucle d'oreille", "boucles d'oreilles", "pendants d'oreilles", "pendant d'oreille", "anneau d'oreille", "anneaux d'oreilles", "khorsa", "mangouch")):
        return "accept", "jewelry", "earring", "title"
    if "pectoral" in title_main:
        return "accept", "jewelry", "pectoral", "title"
    if has_any(title_main, ("diademe", "farq")):
        return "accept", "jewelry", "diadem", "title"
    if has_any(title_main, ("parure de tete", "couronne", "nesiyat", "ornement de tempe")):
        return "accept", "jewelry", "headpiece", "title"
    if has_any(title_main, ("amulette", "phylactere", "chguiga", "groun")):
        return "accept", "jewelry", "amulet", "title"
    if "anneau de ceinture" in title_main or "anneaux de ceinture" in title_main or has_any(title_main, ("chaine",)):
        return "accept", "jewelry", "chain", "title"
    if has_any(title_main, ("bijou", "parure")):
        return "accept", "jewelry", "other_jewelry", "title"

    if has_any(title_main, ("panier", "couffin", "qoffa", "cabas", "scourt")):
        return "accept", "basketry", "basket", "title"
    if "natte" in title_main:
        return "accept", "basketry", "mat", "title"
    if "eventail" in title_main:
        return "accept", "basketry", "fan", "title"

    if has_any(title_main, ("carreau", "carreaux", "zellij", "zellige", "panneau de revetement")):
        return "accept", "pottery_ceramics", "tile", "title"

    vessel = has_any(title_main, (
        "gargoulette", "jarre", "cruche", "cruchon", "theiere", "amphore", "marmite",
        "borma", "jatte", "tasse", "couscoussier", "brik",         "bassin", "ecuelle", "plat", "coupe",
        "assiette", "bol", "vase", "pot", "brasero", "kanoun", "canoun", "lampe",
        "qolla", "gulla", "golla", "zir", "poterie",
    )) or title_main.strip() in {"pot", "pots", "bol"}
    if has_any(title_main, ("poupee", "figurine")):
        if clay and not has_any(fold(materials), ("soie", "coton", "velours", "tissu")):
            return "accept", "pottery_ceramics", "figurine", "title_and_material"
        return "review", "", "", "doll_not_clearly_ceramic"
    if has_any(title_main, ("couvercle", "flacon")):
        if clay and not (wood and not metal):
            return "accept", "pottery_ceramics", "traditional_pottery", "title_and_material"
        if metal and not clay and not wood:
            return "accept", "metalwork", "copperware", "title_and_material"
        if wood and not clay:
            return "accept", "woodwork", "domestic_utensil", "title_and_material"
        return "review", "", "", "lid_or_flask_material_missing"
    if vessel:
        if metal and not clay and not wood:
            kind = "ironwork" if "fer forge" in fold(materials) else "copperware"
            return "accept", "metalwork", kind, "title_and_material"
        if wood and not clay and not metal:
            return "accept", "woodwork", "domestic_utensil", "title_and_material"
        if clay or not (metal or wood):
            glazed = has_any(fold(materials), ("email", "emaux", "vernis", "faience", "glacure"))
            sub = "glazed_ceramic" if glazed else "traditional_pottery"
            return "accept", "pottery_ceramics", sub, "title"
        return "review", "", "", "vessel_material_conflict"

    if "tapis" in title_main:
        return "accept", "carpets_textiles", "knotted_carpet", "title"
    if "mergoum" in title_main or "mergum" in title_main:
        return "accept", "carpets_textiles", "mergoum", "title"
    if has_any(title_main, ("klim", "kilim")):
        return "accept", "carpets_textiles", "klim", "title"
    if has_any(title_main, ("couverture", "hanbel")):
        return "accept", "carpets_textiles", "blanket", "title"
    if has_any(title_main, ("broderie", "brocart", "tenture", "tissu", "etoffe", "rideau", "serviette", "mandila", "oriflamme", "napperon")):
        sub = "embroidery" if has_any(title_main, ("broderie", "brocart")) else "other_textile"
        return "accept", "carpets_textiles", sub, "title"

    if has_any(title_main, ("coffret", "coffre", "sanduq", "sandouq", "meuble", "bahut", "table", "etagere", "boite", "tabatiere")):
        uncertain_box = has_any(title_main, ("etagere", "boite", "tabatiere"))
        if "cuir" in fold(materials) and not wood:
            return "accept", "leatherwork", "other_leather", "title_and_material"
        if metal and not wood:
            return "accept", "metalwork", "copperware", "title_and_material"
        if wood:
            return "accept", "woodwork", "furniture", "title_and_material"
        if uncertain_box:
            return "review", "", "", "box_material_missing"
        return "accept", "woodwork", "furniture", "title"
    if has_any(title_main, ("cuiller", "cuillere", "mortier")):
        if wood and not metal:
            return "accept", "woodwork", "domestic_utensil", "title_and_material"
        if metal and not wood:
            return "accept", "metalwork", "copperware", "title_and_material"
        return "review", "", "", "utensil_material_missing"

    if has_any(title_main, ("plateau", "encensoir", "aiguiere", "cafetiere", "brule-parfum", "brule parfum", "mbekhra")):
        if wood and not metal:
            return "accept", "woodwork", "domestic_utensil", "title_and_material"
        if metal or not wood:
            return "accept", "metalwork", "copperware", "title"
        return "review", "", "", "tray_material_conflict"
    if has_any(title_main, ("imposte", "grille", "grillage", "fer forge", "heurtoir")):
        return "accept", "metalwork", "ironwork", "title"

    if has_any(title_main, ("voile", "coiffe", "chechia", "chachia", "calotte", "bonnet", "bandeau", "fichu", "turban", "chapeau", "capuche", "bernous es")):
        return "accept", "costumes", "headwear", "title"
    if has_any(title_main, ("chale", "echarpe", "taajira", "plastron")):
        return "accept", "costumes", "accessory", "title"
    if "ceinture" in title_main:
        return "accept", "costumes", "accessory", "title"
    if has_any(title_main, ("socque", "qabqab", "qobqab", "chaussure")):
        return "accept", "costumes", "footwear", "title"
    if has_any(title_main, (
        "burnous", "bernous", "jebba", "djebba", "gandoura", "kaftan", "caftan", "robe",
        "costume", "haik", "hram", "sefseri", "fouta", "melia", "blousa", "gilet",
        "chemise", "tunique", "manteau", "cape", "jupe", "pantalon", "seroual",
        "corsage", "bolero", "corselet", "khalella", "kantouch", "farmla", "drape",
    )):
        return "accept", "costumes", costume_kind(), "title"
    return "review", "", "", "unmatched_title"


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def image_info(path: Path) -> tuple[int, int, str] | None:
    try:
        with Image.open(path) as image:
            image.verify()
        with Image.open(path) as image:
            image.load()
            phash = str(imagehash.phash(image.convert("RGB")))
            return image.size[0], image.size[1], phash
    except Exception:
        return None


class UnionFind:
    def __init__(self) -> None:
        self.parent: dict[str, str] = {}

    def add(self, key: str) -> None:
        self.parent.setdefault(key, key)

    def find(self, key: str) -> str:
        self.add(key)
        while self.parent[key] != key:
            self.parent[key] = self.parent[self.parent[key]]
            key = self.parent[key]
        return key

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[b] = a


def hamming(left: str, right: str) -> int:
    return bin(int(left, 16) ^ int(right, 16)).count("1")


def read_csv(path: Path) -> list[dict]:
    with path.open(encoding="utf-8-sig", newline="") as handle:
        return list(csv.DictReader(handle))


def write_csv(path: Path, rows: list[dict], fieldnames: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def contact_sheet(rows: list[dict], title: str, dest: Path) -> None:
    if not rows:
        return
    thumb = 180
    cols = 6
    caption = 36
    rows_n = (len(rows) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * thumb, rows_n * (thumb + caption) + 28), "white")
    draw = ImageDraw.Draw(sheet)
    font = ImageFont.load_default()
    draw.text((8, 6), title, fill="black", font=font)
    for index, row in enumerate(rows):
        x = (index % cols) * thumb
        y = 28 + (index // cols) * (thumb + caption)
        path = DS / row["image_path"]
        try:
            with Image.open(path) as image:
                image = image.convert("RGB")
                image.thumbnail((thumb - 8, thumb - 8))
                sheet.paste(image, (x + 4, y + 4))
        except Exception:
            draw.rectangle((x + 4, y + 4, x + thumb - 4, y + thumb - 4), outline="red")
        label = f"{row.get('object_type', '')[:28]}"
        draw.text((x + 4, y + thumb - 2), label, fill="black", font=font)
    dest.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(dest, quality=85)


def holdout_counts(n_groups: int) -> tuple[int, int]:
    if n_groups >= 30:
        hold = min(20, max(10, round(0.15 * n_groups)))
        return hold, hold
    if n_groups >= 8:
        hold = max(1, round(0.15 * n_groups))
        return hold, hold
    return 0, 0


def main() -> None:
    random.seed(42)
    qb_rows = read_csv(QB_CSV)
    audits = []
    for row in qb_rows:
        decision, category, subcategory, reason = classify(row)
        path = DS / row["local_path"]
        width = height = 0
        quality = "missing"
        phash = ""
        digest = row.get("image_sha256") or ""
        if path.is_file():
            if not digest:
                digest = sha256_file(path)
            info = image_info(path)
            if info is None:
                decision, reason, quality = "reject", "unreadable_file", "unreadable"
            else:
                width, height, phash = info
                short = min(width, height)
                quality = "low_resolution" if short < 200 else "valid"
                if short < 80:
                    decision, reason = "reject", "too_small"
        else:
            decision, reason = "reject", "missing_file"
        audits.append({
            **row,
            "decision": decision,
            "proposed_category": category,
            "proposed_subcategory": subcategory,
            "decision_reason": reason,
            "width": width,
            "height": height,
            "phash": phash,
            "image_sha256": digest,
            "image_quality_status": quality,
            "review_actor": "catalogue_metadata_review",
            "human_verified": "False",
        })

    existing = []
    for name in ("final_train.csv", "final_val.csv", "final_test.csv"):
        existing.extend(read_csv(TRAIN_DIR / name))
    kept = [row for row in existing if "quaibranly_candidates" not in row["image_path"] and "images/" not in row["image_path"].replace("images_anchor_v2", "")]
    # The replace above is clumsy. Explicitly drop scrambled folder and prior museum rows.
    kept = []
    for row in existing:
        path = row["image_path"].replace("\\", "/")
        if path.startswith("processed/images/") and not path.startswith("processed/images_anchor_v2/"):
            continue
        if "quaibranly_candidates" in path:
            continue
        kept.append(row)

    prior_by_path = {}
    for row in existing:
        if "quaibranly_candidates" in row["image_path"]:
            prior_by_path[row["image_path"]] = row

    real_world = read_csv(TRAIN_DIR / "real_world_test.csv")
    real_hashes = []
    real_shas = set()
    for row in real_world:
        path = DS / row["local_path"]
        if path.is_file():
            real_shas.add(sha256_file(path))
            info = image_info(path)
            if info:
                real_hashes.append((row["image_id"], info[2], row["local_path"]))

    pool = []
    for row in kept:
        path = DS / row["image_path"]
        info = image_info(path) if path.is_file() else None
        digest = sha256_file(path) if path.is_file() else ""
        pool.append({
            "row": row,
            "category": row["category"],
            "sha": digest,
            "phash": info[2] if info else "",
            "width": info[0] if info else 0,
            "height": info[1] if info else 0,
            "accession": row["craft_id"],
            "origin": row["record_origin"],
            "readable": info is not None,
        })

    accepted = [item for item in audits if item["decision"] == "accept"]
    used_ids = {row["image_id"] for row in kept}
    next_id = 1

    def new_image_id() -> str:
        nonlocal next_id
        while True:
            candidate = f"IMG_MQB_{next_id:05d}"
            next_id += 1
            if candidate not in used_ids:
                used_ids.add(candidate)
                return candidate

    for item in accepted:
        prior = prior_by_path.get(item["local_path"])
        category_id, subs = TAXONOMY[item["proposed_category"]]
        if prior and prior["image_id"] not in used_ids:
            image_id = prior["image_id"]
            used_ids.add(image_id)
        else:
            image_id = new_image_id()
        craft_id = prior["craft_id"] if prior else "".join(
            ch if ch.isalnum() or ch in "-_" else "_" for ch in item["object_number"]
        )[:80]
        built = {column: "" for column in SPLIT_COLUMNS}
        built.update({
            "image_id": image_id,
            "craft_id": craft_id,
            "image_path": item["local_path"],
            "category_id": category_id,
            "category": item["proposed_category"],
            "subcategory_id": subs[item["proposed_subcategory"]],
            "subcategory": item["proposed_subcategory"],
            "object_type": item["title"],
            "annotation_status": "provisional_museum",
            "image_quality_status": item["image_quality_status"],
            "license_status": "rights_unresolved",
            "record_origin": "musee_du_quai_branly",
            "pool": "quaibranly_provisional",
            "duplicate_group": item["object_number"],
            "split": "train",
            "eval_eligible": "False",
            "review_actor": "catalogue_metadata_review",
            "human_verified": "False",
        })
        pool.append({
            "row": built,
            "category": built["category"],
            "sha": item["image_sha256"],
            "phash": item["phash"],
            "width": item["width"],
            "height": item["height"],
            "accession": item["object_number"],
            "origin": "musee_du_quai_branly",
            "readable": True,
            "description": item.get("description", ""),
            "materials": item.get("materials", ""),
            "region": item.get("region", ""),
            "date": item.get("date", ""),
            "credit": item.get("credit", ""),
            "source_page": item.get("source_page", ""),
        })

    uf = UnionFind()
    for index, item in enumerate(pool):
        item["key"] = f"row{index}"
        uf.add(item["key"])
    by_sha = defaultdict(list)
    by_accession = defaultdict(list)
    for item in pool:
        if item["sha"]:
            by_sha[item["sha"]].append(item["key"])
        if item["accession"]:
            by_accession[(item["category"], item["accession"])].append(item["key"])
    for keys in list(by_sha.values()) + list(by_accession.values()):
        for key in keys[1:]:
            uf.union(keys[0], key)

    by_category_hash = defaultdict(list)
    for item in pool:
        if item["phash"]:
            by_category_hash[item["category"]].append(item)
    near_pairs = []
    for category, items in by_category_hash.items():
        for i, left in enumerate(items):
            for right in items[i + 1:]:
                distance = hamming(left["phash"], right["phash"])
                if distance <= 8 and left["sha"] != right["sha"]:
                    near_pairs.append((distance, left, right))
                    if distance <= 4:
                        uf.union(left["key"], right["key"])

    real_conflicts = []
    for item in pool:
        if item["sha"] and item["sha"] in real_shas:
            item["blocked"] = "exact_sha_real_world"
            real_conflicts.append(item)
            continue
        for image_id, phash, path in real_hashes:
            if item["phash"] and hamming(item["phash"], phash) <= 4:
                item["blocked"] = f"phash_real_world:{image_id}"
                real_conflicts.append(item)
                break
        else:
            item["blocked"] = ""

    groups = defaultdict(list)
    for item in pool:
        if item["blocked"] or not item["readable"] or not item["category"]:
            continue
        groups[uf.find(item["key"])].append(item)

    cross = []
    usable = {}
    for key, items in groups.items():
        cats = {item["category"] for item in items}
        if len(cats) > 1:
            cross.append((key, items))
            for item in items:
                item["blocked"] = "cross_category_near_duplicate"
            continue
        usable[key] = items

    by_cat_groups = defaultdict(list)
    for key, items in usable.items():
        by_cat_groups[items[0]["category"]].append(key)

    rng = random.Random(42)
    assignment = {}
    split_limits = {}
    for category, keys in by_cat_groups.items():
        keys = sorted(keys)
        rng.shuffle(keys)
        n_val, n_test = holdout_counts(len(keys))
        split_limits[category] = (len(keys), n_val, n_test)
        test_keys = set(keys[:n_test])
        val_keys = set(keys[n_test:n_test + n_val])
        for key in keys:
            if key in test_keys:
                assignment[key] = "test"
            elif key in val_keys:
                assignment[key] = "val"
            else:
                assignment[key] = "train"

    final_rows = []
    for key, items in usable.items():
        split = assignment[key]
        group_id = items[0]["accession"] or key
        for item in items:
            row = item["row"]
            row["duplicate_group"] = group_id
            row["split"] = split
            row["eval_eligible"] = "True" if split in {"val", "test"} else "False"
            if row.get("human_verified") in ("", None):
                row["human_verified"] = "False"
            final_rows.append(row)

    ARCHIVE.mkdir(parents=True, exist_ok=True)
    for name in ("final_train.csv", "final_val.csv", "final_test.csv", "final_split_counts.csv"):
        source = TRAIN_DIR / name
        if source.exists() and not (ARCHIVE / name).exists():
            shutil.copy2(source, ARCHIVE / name)

    for split in ("train", "val", "test"):
        rows = [row for row in final_rows if row["split"] == split]
        rows.sort(key=lambda row: row["image_id"])
        write_csv(TRAIN_DIR / f"final_{split}.csv", rows, SPLIT_COLUMNS)

    counts = []
    for split in ("train", "val", "test"):
        counter = Counter(row["category"] for row in final_rows if row["split"] == split)
        counts.append({"split": split, **{category: counter.get(category, 0) for category in CATEGORIES}})
    write_csv(TRAIN_DIR / "final_split_counts.csv", counts, ["split", *CATEGORIES])

    review_rows = [item for item in audits if item["decision"] == "review"]
    reject_rows = [item for item in audits if item["decision"] == "reject"]
    audit_fields = [
        "object_number", "title", "museum_category", "materials", "country", "region",
        "decision", "decision_reason", "proposed_category", "proposed_subcategory",
        "local_path", "image_sha256", "width", "height", "license_status", "human_verified", "review_actor",
    ]
    write_csv(META / "pending_human_review.csv", review_rows, audit_fields)
    write_csv(REPORTS / "quaibranly_rejected.csv", reject_rows, audit_fields)
    write_csv(REPORTS / "quaibranly_audit.csv", audits, audit_fields)

    leakage = []
    for distance, left, right in near_pairs:
        leakage.append({
            "left_image": left["row"]["image_id"],
            "right_image": right["row"]["image_id"],
            "left_path": left["row"]["image_path"],
            "right_path": right["row"]["image_path"],
            "category": left["category"],
            "distance": distance,
            "same_group": uf.find(left["key"]) == uf.find(right["key"]),
            "relation": "phash",
        })
    for item in real_conflicts:
        leakage.append({
            "left_image": item["row"]["image_id"],
            "right_image": "real_world",
            "left_path": item["row"]["image_path"],
            "right_path": item["blocked"],
            "category": item["category"],
            "distance": 0 if item["blocked"].startswith("exact") else 4,
            "same_group": False,
            "relation": "real_world_overlap_excluded",
        })
    write_csv(REPORTS / "final_duplicate_leakage_report.csv", leakage, [
        "left_image", "right_image", "left_path", "right_path", "category", "distance", "same_group", "relation",
    ])

    distribution = []
    for split in ("train", "val", "test"):
        for category in CATEGORIES:
            rows = [row for row in final_rows if row["split"] == split and row["category"] == category]
            groups = {row["duplicate_group"] for row in rows}
            distribution.append({
                "split": split,
                "category": category,
                "images": len(rows),
                "object_groups": len(groups),
            })
    write_csv(REPORTS / "final_category_distribution.csv", distribution, ["split", "category", "images", "object_groups"])

    manifest = []
    extra = {item["row"]["image_id"]: item for item in pool}
    for row in final_rows:
        item = extra[row["image_id"]]
        manifest.append({
            "image_id": row["image_id"],
            "craft_id": row["craft_id"],
            "museum_object_number": item.get("accession", ""),
            "image_path": row["image_path"],
            "category": row["category"],
            "subcategory": row["subcategory"],
            "object_type": row["object_type"],
            "split": row["split"],
            "duplicate_group": row["duplicate_group"],
            "annotation_status": row["annotation_status"],
            "human_verified": row["human_verified"],
            "license_status": row["license_status"],
            "record_origin": row["record_origin"],
            "width": item.get("width", ""),
            "height": item.get("height", ""),
            "sha256": item.get("sha", ""),
            "materials": item.get("materials", ""),
            "region": item.get("region", ""),
            "date": item.get("date", ""),
            "credit": item.get("credit", ""),
            "description": (item.get("description") or "")[:500],
            "source_page": item.get("source_page", ""),
        })
    write_csv(META / "final_image_manifest.csv", manifest, list(manifest[0].keys()) if manifest else ["image_id"])

    SHEETS.mkdir(parents=True, exist_ok=True)
    for category in CATEGORIES:
        chosen = [item["row"] for item in pool if item["origin"] == "musee_du_quai_branly" and item["category"] == category and not item["blocked"]]
        chosen = [row for row in chosen if any(final["image_id"] == row["image_id"] for final in final_rows)]
        for page, start in enumerate(range(0, len(chosen), 24), start=1):
            contact_sheet(chosen[start:start + 24], f"{category} provisional museum {page}", SHEETS / f"{category}_{page:02d}.jpg")
    review_preview = [{
        "image_path": item["local_path"],
        "object_type": item["title"],
    } for item in review_rows[:48]]
    contact_sheet(review_preview, "needs human review sample", SHEETS / "review_sample.jpg")

    accepted_n = sum(1 for item in audits if item["decision"] == "accept")
    integrated = sum(1 for row in final_rows if row["record_origin"] == "musee_du_quai_branly")
    objects = {item["accession"] for item in pool if item["origin"] == "musee_du_quai_branly" and not item["blocked"]}
    unresolved_near = sum(1 for row in leakage if row["relation"] == "phash" and int(row["distance"]) >= 5)
    rights = sum(1 for row in final_rows if row["license_status"] == "rights_unresolved")
    human = sum(1 for row in final_rows if str(row["human_verified"]).lower() == "true")
    cat_counts = Counter(row["category"] for row in final_rows if row["record_origin"] == "musee_du_quai_branly")

    lines = [
        "# Final dataset quality",
        "",
        "Automated catalogue review. Nothing in this report was marked human-verified.",
        "",
        f"Quai Branly candidates inspected: {len(audits)}",
        f"Accepted into the provisional pool: {accepted_n}",
        f"Needs human review (not in splits): {len(review_rows)}",
        f"Rejected (not in splits): {len(reject_rows)}",
        f"Museum images in the rebuilt splits: {integrated}",
        f"Distinct museum accession numbers in the splits: {len(objects)}",
        f"Images removed because they match the real-world test: {len(real_conflicts)}",
        f"Cross-category near-duplicate groups held out of the splits: {len(cross)}",
        f"Near-duplicate pairs at perceptual distance 5-8, left as separate objects: {unresolved_near}",
        f"Split images with unresolved rights: {rights}",
        f"Human-verified labels: {human}",
        "",
        "## Category group counts used for the split",
        "",
    ]
    for category, (n_groups, n_val, n_test) in split_limits.items():
        lines.append(f"- {category}: {n_groups} object groups, val groups {n_val}, test groups {n_test}")
    lines.extend(["", "## Museum images by category", ""])
    for category in CATEGORIES:
        lines.append(f"- {category}: {cat_counts.get(category, 0)}")
    lines.extend(["", "## Split image counts", ""])
    for row in counts:
        lines.append("- " + ", ".join(f"{key} {row[key]}" for key in row))
    (REPORTS / "final_dataset_quality_report.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    print(f"inspected {len(audits)} accepted {accepted_n} review {len(review_rows)} rejected {len(reject_rows)}")
    print(f"integrated {integrated} objects {len(objects)} split_rows {len(final_rows)}")
    for row in counts:
        print(row)
    print("reasons", Counter(item["decision_reason"] for item in audits if item["decision"] != "accept"))


if __name__ == "__main__":
    main()
