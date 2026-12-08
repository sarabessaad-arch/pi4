"""Paths and constants shared by the TuniAI handicrafts module."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATASET = ROOT / "TuniAI_Handicrafts_Dataset"
DATA = Path(__file__).resolve().parent / "data"
ARTIFACTS = ROOT / "artifacts"
EXTERNAL = ROOT / "external"

ENCODER = "google/siglip2-base-patch16-256"
TRANSLATOR = "Helsinki-NLP/opus-mt-fr-en"
WHISPER = "small"

CATEGORIES = ["basketry", "carpets_textiles", "costumes", "jewelry",
              "leatherwork", "metalwork", "pottery_ceramics", "woodwork"]
CATEGORY_NAMES = {
    "basketry": {"en": "Basketry", "fr": "Vannerie", "ar": "السعف والحلفاء"},
    "carpets_textiles": {"en": "Carpets and textiles", "fr": "Tapis et textiles", "ar": "الزرابي والمنسوجات"},
    "costumes": {"en": "Traditional costume", "fr": "Costume traditionnel", "ar": "اللباس التقليدي"},
    "jewelry": {"en": "Jewelry", "fr": "Bijoux", "ar": "المصوغ والحلي"},
    "leatherwork": {"en": "Leatherwork", "fr": "Travail du cuir", "ar": "الصناعات الجلدية"},
    "metalwork": {"en": "Metalwork", "fr": "Travail du métal", "ar": "النحاس والمعادن"},
    "pottery_ceramics": {"en": "Pottery and ceramics", "fr": "Poterie et céramique", "ar": "الفخار والخزف"},
    "woodwork": {"en": "Woodwork", "fr": "Travail du bois", "ar": "الصناعات الخشبية"},
}
