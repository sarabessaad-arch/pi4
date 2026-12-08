"""
TuniAI Phase 6 — Enrich cultural metadata without inventing facts.

Reads the unmodified master inventory and writes a separate enriched table.
Materials, techniques, and uses are copied only when the French source text
states them. A cited external note is added only for Sejnane pottery, with
the UNESCO list URL. The master CSV/XLSX are not modified.
"""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path

import pandas as pd

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
MASTER_CSV = OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv"
ENRICHED_CSV = OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv"
ENRICHED_XLSX = OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.xlsx"
PROVENANCE_CSV = OUTPUT_DIR / "metadata" / "enrichment_field_provenance.csv"
CITATIONS_CSV = OUTPUT_DIR / "metadata" / "enrichment_citations.csv"

# Administrative names. Applied only when the inventory region string contains them.
GOVERNORATES = [
    "Sidi Bouzid",
    "Ben Arous",
    "Tataouine",
    "Kasserine",
    "Zaghouan",
    "Kairouan",
    "Médenine",
    "Medenine",
    "Monastir",
    "Jendouba",
    "Manouba",
    "Siliana",
    "Kebili",
    "Bizerte",
    "Gabès",
    "Gabes",
    "Nabeul",
    "Sousse",
    "Mahdia",
    "Ariana",
    "Gafsa",
    "Tozeur",
    "Béja",
    "Beja",
    "Sfax",
    "Tunis",
    "Le Kef",
]

# Longer patterns first. "or" is matched only in gold phrases, not as a conjunction.
MATERIAL_PATTERNS = [
    (r"bois d['’]olivier", "bois d'olivier"),
    (r"terre cuite", "terre cuite"),
    (r"fils? d['’]or", "fil d'or"),
    (r"fils? d['’]argent", "fil d'argent"),
    (r"d['’]or\b", "or"),
    (r"\ben or\b", "or"),
    (r"\bvelours\b", "velours"),
    (r"\bmousseline\b", "mousseline"),
    (r"\bsoie\b", "soie"),
    (r"\bcoton\b", "coton"),
    (r"\blaine\b", "laine"),
    (r"\bcuir\b", "cuir"),
    (r"\bcuivre\b", "cuivre"),
    (r"\bbronze\b", "bronze"),
    (r"\blaiton\b", "laiton"),
    (r"\bargent\b", "argent"),
    (r"\bcorail\b", "corail"),
    (r"\bambre\b", "ambre"),
    (r"\bémail\b", "émail"),
    (r"\bperles?\b", "perles"),
    (r"\bargile\b", "argile"),
    (r"\bjonc\b", "jonc"),
    (r"\balfa\b", "alfa"),
    (r"\bpalmier\b", "palmier"),
    (r"\bfer\b", "fer"),
    (r"\blin\b", "lin"),
    (r"\bbidon\b", "métal"),
]

TECHNIQUE_PATTERNS = [
    (r"broder\w*", "broderie"),
    (r"tiss\w*", "tissage"),
    (r"nou[ée]\w*", "nouage"),
    (r"model\w*", "modelage"),
    (r"martel\w*", "martelage"),
    (r"grav\w*", "gravure"),
    (r"cisel\w*", "ciselure"),
    (r"tourn\w*", "tournage"),
    (r"sculpt\w*", "sculpture"),
    (r"tress\w*", "tressage"),
    (r"cousu\w*|couture|confectionn\w*", "couture"),
    (r"feutr\w*", "feutrage"),
    (r"teint\w*", "teinture"),
    (r"filigrane", "filigrane"),
    (r"émaill\w*", "émaillage"),
    (r"serti\w*", "sertissage"),
]

USE_PATTERNS = [
    (r"mariage|nuptial\w*|mariée", "usage nuptial indiqué dans la description source"),
    (r"parure", "parure, d'après la description source"),
    (r"couchage|au sol", "usage de sol ou de couchage indiqué dans la description source"),
    (r"transport\w*|courses|achats", "transport, d'après la description source"),
    (r"service", "service, d'après la description source"),
    (r"\bcafé\b", "préparation ou service du café, d'après la description source"),
    (r"épices", "broyage d'ingrédients, d'après la description source"),
]

GLOSSARY = {
    "pendentif": "pendant",
    "pendentifs": "pendants",
    "pendeloques": "dangling ornaments",
    "parure": "adornment",
    "parures": "adornments",
    "bijou": "jewel",
    "bijoux": "jewelry",
    "chaîne": "chain",
    "chaine": "chain",
    "main": "hand",
    "forme": "shape",
    "symbolique": "symbolic",
    "tête": "head",
    "coiffure": "hairstyle",
    "visage": "face",
    "perles": "beads",
    "perle": "bead",
    "caftan": "caftan",
    "mariage": "wedding",
    "mariée": "bride",
    "velours": "velvet",
    "violet": "purple",
    "broderies": "embroidery",
    "broderie": "embroidery",
    "or": "gold",
    "argent": "silver",
    "costume": "costume",
    "nuptial": "bridal",
    "dorée": "gilded",
    "doree": "gilded",
    "accessoires": "accessories",
    "cour": "court",
    "luxe": "luxury",
    "tapis": "carpet",
    "points": "knots",
    "noués": "knotted",
    "motifs": "motifs",
    "floraux": "floral",
    "géométriques": "geometric",
    "geometriques": "geometric",
    "tissage": "weave",
    "laine": "wool",
    "colorés": "colored",
    "colorés": "colored",
    "terre": "clay",
    "cuite": "fired",
    "modelée": "modeled",
    "modelee": "modeled",
    "décorée": "decorated",
    "decoree": "decorated",
    "figurine": "figurine",
    "animalière": "animal",
    "animaliere": "animal",
    "objet": "object",
    "sculpté": "carved",
    "sculpte": "carved",
    "argile": "clay",
    "animal": "animal",
    "panier": "basket",
    "tressé": "plaited",
    "tresse": "plaited",
    "transporter": "carry",
    "achats": "purchases",
    "natte": "mat",
    "jonc": "rush",
    "couchage": "sleeping",
    "sol": "floor",
    "plateau": "tray",
    "cuivre": "copper",
    "martelé": "hammered",
    "martele": "hammered",
    "gravé": "engraved",
    "grave": "engraved",
    "ciselé": "chased",
    "cisele": "chased",
    "service": "serving",
    "cafetière": "coffee pot",
    "cafetiere": "coffee pot",
    "récipient": "vessel",
    "recipient": "vessel",
    "métallique": "metal",
    "metallique": "metal",
    "traditionnel": "traditional",
    "traditionnelle": "traditional",
    "café": "coffee",
    "cafe": "coffee",
    "bol": "bowl",
    "bois": "wood",
    "olivier": "olive",
    "tourné": "turned",
    "tourne": "turned",
    "mortier": "mortar",
    "pilon": "pestle",
    "ustensile": "utensil",
    "écraser": "crush",
    "ecraser": "crush",
    "épices": "spices",
    "epices": "spices",
    "ingrédients": "ingredients",
    "ingredients": "ingredients",
    "sac": "bag",
    "cuir": "leather",
    "confectionné": "made",
    "confectionne": "made",
    "cousu": "sewn",
    "main": "hand",
    "pochette": "pouch",
    "brodée": "embroidered",
    "brodee": "embroidered",
    "petit": "small",
    "décoré": "decorated",
    "decore": "decorated",
    "ensemble": "ensemble",
    "dominé": "dominated",
    "domine": "dominated",
    "orné": "ornamented",
    "orne": "ornamented",
    "galons": "braid",
    "précieux": "precious",
    "precieux": "precious",
    "emblématique": "emblematic",
    "emblematique": "emblematic",
    "siècle": "century",
    "siecle": "century",
    "usage": "use",
    "employé": "used",
    "employe": "used",
    "destinée": "intended",
    "destinee": "intended",
    "destiné": "intended",
    "destine": "intended",
    "notamment": "notably",
    "souvent": "often",
    "représentant": "representing",
    "representant": "representing",
    "suspendu": "suspended",
    "utilisé": "used",
    "utilise": "used",
    "fixés": "fastened",
    "fixes": "fastened",
    "tombante": "hanging",
    "autour": "around",
    "riche": "rich",
    "assortis": "matching",
    "pour": "for",
    "avec": "with",
    "dans": "in",
    "sous": "under",
    "près": "near",
    "pres": "near",
}

STOPWORDS = {
    "de", "du", "des", "le", "la", "les", "un", "une", "et", "ou", "a", "au", "aux",
    "en", "pour", "dans", "par", "sur", "d", "l", "que", "qui", "se", "son", "sa",
    "ses", "ce", "cette", "ces", "plus", "comme", "est", "sont",
}

SEJNANE_CITATION = {
    "source_title": "Pottery skills of the women of Sejnane",
    "source_author": "UNESCO Intangible Cultural Heritage",
    "source_url": "https://ich.unesco.org/en/RL/pottery-skills-of-the-women-of-sejnane-01406",
    "retrieved": "2026-11-17",
    "fact_fr": (
        "Les savoir-faire liés à la poterie des femmes de Sejnane sont inscrits "
        "depuis 2018 sur la Liste représentative du patrimoine culturel immatériel "
        "de l'humanité (UNESCO). Cette phrase est une note externe citée; elle ne "
        "provient pas de l'inventaire Excel."
    ),
    "fact_en": (
        "The pottery skills of the women of Sejnane were inscribed in 2018 on the "
        "UNESCO Representative List of the Intangible Cultural Heritage of Humanity. "
        "This is an external cited note, not a statement from the Excel inventory."
    ),
}


def _fold(text: str) -> str:
    text = text.replace("’", "'").replace("œ", "oe")
    decomposed = unicodedata.normalize("NFD", text)
    stripped = "".join(ch for ch in decomposed if unicodedata.category(ch) != "Mn")
    return stripped.lower()


def clean_whitespace(value) -> str:
    if value is None or (isinstance(value, float) and pd.isna(value)):
        return ""
    text = str(value).replace("\u00a0", " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text


def extract_labeled(text: str, patterns: list[tuple[str, str]]) -> list[str]:
    folded = _fold(text)
    found: list[str] = []
    for pattern, label in patterns:
        if re.search(pattern, folded, flags=re.IGNORECASE):
            if label not in found:
                found.append(label)
    return found


def extract_governorates(region: str) -> list[str]:
    folded_region = _fold(region)
    found: list[str] = []
    for name in sorted(GOVERNORATES, key=len, reverse=True):
        token = _fold(name)
        if re.search(rf"(?<![a-z]){re.escape(token)}(?![a-z])", folded_region):
            canonical = "Médenine" if token == "medenine" else name
            canonical = "Gabès" if token == "gabes" else canonical
            canonical = "Béja" if token == "beja" else canonical
            if canonical not in found:
                found.append(canonical)
            folded_region = folded_region.replace(token, " ")
    return found


def gloss_to_english(text: str) -> tuple[str | None, float]:
    """Return a glossary gloss only when most content words are covered."""
    raw_tokens = re.findall(r"[A-Za-zÀ-ÿ''-]+", text)
    content = []
    for token in raw_tokens:
        folded = _fold(token)
        if len(folded) < 3 or folded in STOPWORDS:
            continue
        content.append((token, folded))
    if not content:
        return None, 0.0
    covered = 0
    rendered = []
    for token, folded in content:
        if folded in GLOSSARY:
            rendered.append(GLOSSARY[folded])
            covered += 1
        else:
            rendered.append(token)
    ratio = covered / len(content)
    if ratio < 0.6:
        return None, ratio
    sentence = " ".join(rendered)
    sentence = re.sub(r"\s+", " ", sentence).strip()
    return sentence[:1].upper() + sentence[1:], ratio


def is_sejnane_pottery(row: pd.Series) -> bool:
    blob = _fold(f"{row.get('designation_fr', '')} {row.get('description_fr', '')}")
    return row.get("category") == "pottery_ceramics" and "sejnane" in blob


def enrich_frame(df: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """Return enriched rows, field provenance, and citation rows.

    The input frame is not mutated. Record count and craft_id order are kept.
    """
    if "craft_id" not in df.columns:
        raise ValueError("craft_id column is required")
    if df["craft_id"].duplicated().any():
        raise ValueError("duplicate craft_id values in input")

    out = df.copy()
    for col in (
        "materials", "techniques", "traditional_use", "governorate",
        "description_en", "historical_context", "notes", "description_fr",
        "annotation_status", "metadata_confidence",
    ):
        if col in out.columns:
            out[col] = out[col].astype("object")
    out["description_fr_source"] = out["description_fr"].map(
        lambda v: None if pd.isna(v) else str(v)
    )
    out["record_origin"] = "inventory_excel"
    provenance_rows = []
    citation_rows = []

    for idx, row in out.iterrows():
        source = "" if pd.isna(row.get("description_fr_source")) else str(row["description_fr_source"])
        cleaned = clean_whitespace(source)
        out.at[idx, "description_fr"] = cleaned if cleaned else None

        materials = extract_labeled(source, MATERIAL_PATTERNS)
        techniques = extract_labeled(source, TECHNIQUE_PATTERNS)
        uses = extract_labeled(source, USE_PATTERNS)
        governorates = extract_governorates("" if pd.isna(row.get("region")) else str(row.get("region")))

        out.at[idx, "materials"] = "; ".join(materials) if materials else None
        out.at[idx, "techniques"] = "; ".join(techniques) if techniques else None
        out.at[idx, "traditional_use"] = "; ".join(uses) if uses else None
        out.at[idx, "governorate"] = "; ".join(governorates) if governorates else None

        gloss, ratio = gloss_to_english(cleaned)
        if gloss:
            out.at[idx, "description_en"] = (
                f"{gloss}. [Glossary-assisted gloss of the French source; not an independent translation. Coverage {ratio:.2f}.]"
            )
        else:
            out.at[idx, "description_en"] = None

        if is_sejnane_pottery(row):
            out.at[idx, "historical_context"] = SEJNANE_CITATION["fact_fr"]
            citation_rows.append({
                "craft_id": row["craft_id"],
                "field": "historical_context",
                "source_title": SEJNANE_CITATION["source_title"],
                "source_author": SEJNANE_CITATION["source_author"],
                "source_url": SEJNANE_CITATION["source_url"],
                "retrieved": SEJNANE_CITATION["retrieved"],
                "verification_status": "page_checked_for_sejnane_and_2018",
            })
        else:
            out.at[idx, "historical_context"] = None

        note_parts = []
        existing = "" if pd.isna(row.get("notes")) else str(row.get("notes")).strip()
        if existing:
            note_parts.append(existing)
        if materials or techniques or uses or governorates:
            note_parts.append("fields_extracted_from_inventory_text")
        if gloss:
            note_parts.append("description_en_is_glossary_gloss")
        if is_sejnane_pottery(row):
            note_parts.append("historical_context_is_external_unesco_citation")
        if not materials:
            note_parts.append("materials_not_stated_in_source")
        out.at[idx, "notes"] = "; ".join(note_parts)

        # Inventory rows stay provisional: extraction is traceable, not a new verification.
        out.at[idx, "annotation_status"] = "provisional"
        out.at[idx, "metadata_confidence"] = "medium" if (materials or techniques) else "low"
        out.at[idx, "record_origin"] = "inventory_excel"

        for field, values in (
            ("materials", materials),
            ("techniques", techniques),
            ("traditional_use", uses),
            ("governorate", governorates),
        ):
            provenance_rows.append({
                "craft_id": row["craft_id"],
                "field": field,
                "value": "; ".join(values) if values else None,
                "method": "extracted_from_inventory_text" if values else "left_null",
                "source_text_preserved": True,
            })
        provenance_rows.append({
            "craft_id": row["craft_id"],
            "field": "description_en",
            "value": "glossary_gloss" if gloss else None,
            "method": "glossary_gloss" if gloss else "left_null",
            "source_text_preserved": True,
        })
        provenance_rows.append({
            "craft_id": row["craft_id"],
            "field": "historical_context",
            "value": "unesco_sejnane" if is_sejnane_pottery(row) else None,
            "method": "cited_external" if is_sejnane_pottery(row) else "left_null",
            "source_text_preserved": True,
        })

    out["description_fr_source"] = out["description_fr_source"].map(
        lambda v: None if v is None or (isinstance(v, float) and pd.isna(v)) else str(v)
    )
    return out, pd.DataFrame(provenance_rows), pd.DataFrame(citation_rows)


def load_master(path: Path | None = None) -> pd.DataFrame:
    return pd.read_csv(path or MASTER_CSV)


def run(master_path: Path | None = None, write: bool = True) -> pd.DataFrame:
    source_path = master_path or MASTER_CSV
    before = source_path.read_bytes()
    df = load_master(source_path)
    enriched, provenance, citations = enrich_frame(df)
    if write:
        ENRICHED_CSV.parent.mkdir(parents=True, exist_ok=True)
        enriched.to_csv(ENRICHED_CSV, index=False, encoding="utf-8-sig")
        enriched.to_excel(ENRICHED_XLSX, index=False, engine="openpyxl")
        provenance.to_csv(PROVENANCE_CSV, index=False, encoding="utf-8-sig")
        citations.to_csv(CITATIONS_CSV, index=False, encoding="utf-8-sig")
        after = source_path.read_bytes()
        if before != after:
            raise RuntimeError(f"Master file was modified: {source_path}")
        write_report(df, enriched, citations)
    return enriched


def write_report(original: pd.DataFrame, enriched: pd.DataFrame, citations: pd.DataFrame) -> None:
    report = OUTPUT_DIR / "reports" / "enrichment_report.md"
    lines = [
        "# Enrichment report",
        "",
        "Phase 6 reads the master inventory and writes `processed/tuniai_enriched_dataset.csv`.",
        "The master file is not overwritten.",
        "",
        "Materials, techniques, traditional use, and governorate are filled only when those words appear in the inventory text.",
        "English text is a glossary gloss and is labeled as such inside the field. Rows below the coverage threshold stay null.",
        "The only external cultural statement is the UNESCO inscription for Sejnane pottery, stored with its URL.",
        "Generic category defaults from the earlier script (for example assigning silver to every jewel) are not applied.",
        "",
        f"- Input records: {len(original)}",
        f"- Output records: {len(enriched)}",
        f"- craft_id set unchanged: {set(original.craft_id) == set(enriched.craft_id)}",
        f"- Source descriptions preserved in description_fr_source: {int(original.description_fr.fillna('').eq(enriched.description_fr_source.fillna('')).sum())}",
        f"- Materials filled from source text: {int(enriched.materials.notna().sum())}",
        f"- Techniques filled from source text: {int(enriched.techniques.notna().sum())}",
        f"- Traditional use filled from source text: {int(enriched.traditional_use.notna().sum())}",
        f"- Governorate names found in region text: {int(enriched.governorate.notna().sum())}",
        f"- Glossary English glosses: {int(enriched.description_en.notna().sum())}",
        f"- Cited historical notes: {len(citations)}",
        "",
        "Nulls remain where the inventory does not state the fact.",
        "",
    ]
    report.write_text("\n".join(lines), encoding="utf-8")


if __name__ == "__main__":
    result = run(write=True)
    print(f"Enriched rows: {len(result)}")
    print(f"Wrote {ENRICHED_CSV}")
