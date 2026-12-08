"""Checks for Phase 6 enrichment. Run: python scripts/test_phase6_enrichment.py"""

from __future__ import annotations

import importlib.util
import tempfile
import unittest
from pathlib import Path

import pandas as pd

ROOT = Path(r"c:\Users\user\Desktop\dataset")
SPEC = importlib.util.spec_from_file_location(
    "phase6_enrich", ROOT / "scripts" / "phase6_enrich.py"
)
phase6 = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(phase6)


def sample_frame() -> pd.DataFrame:
    return pd.DataFrame([
        {
            "craft_id": "TC0001",
            "image_id": "IMG00001",
            "image_path": "processed/images/jewelry/a.jpg",
            "category": "jewelry",
            "subcategory": "pendant",
            "designation_fr": "Khomsa en pendentif",
            "designation_ar": None,
            "designation_en": None,
            "description_fr": "Pendentif en forme de main suspendu à une chaîne, utilisé comme parure symbolique.",
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": "Tunisie (non localisé)",
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": "",
        },
        {
            "craft_id": "TC0162",
            "image_id": "IMG00162",
            "image_path": "processed/images/carpets_textiles/b.jpg",
            "category": "carpets_textiles",
            "subcategory": "knotted_carpet",
            "designation_fr": "Tapis de Kairouan",
            "designation_ar": "زرابي",
            "designation_en": None,
            "description_fr": "Tapis à points noués, à motifs floraux ou géométriques.",
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": "Kairouan",
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": None,
        },
        {
            "craft_id": "TC0174",
            "image_id": "IMG00174",
            "image_path": "processed/images/pottery_ceramics/c.jpg",
            "category": "pottery_ceramics",
            "subcategory": "traditional_pottery",
            "designation_fr": "Poterie de Sejnane",
            "designation_ar": None,
            "designation_en": None,
            "description_fr": "Terre cuite modelée à la main et décorée de motifs géométriques.",
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": "Sejnane, Bizerte",
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": None,
        },
        {
            "craft_id": "TC0099",
            "image_id": "IMG00099",
            "image_path": "processed/images/jewelry/d.jpg",
            "category": "jewelry",
            "subcategory": "other_jewelry",
            "designation_fr": "Pièce non décrite",
            "designation_ar": "خُمسة",
            "designation_en": None,
            "description_fr": "Objet de parure sans matière indiquée.",
            "description_en": None,
            "materials": None,
            "techniques": None,
            "region": "Plusieurs régions",
            "governorate": None,
            "historical_context": None,
            "traditional_use": None,
            "annotation_status": "provisional",
            "metadata_confidence": "medium",
            "notes": None,
        },
    ])


class Phase6Tests(unittest.TestCase):
    def test_record_count_and_ids_stable(self):
        src = sample_frame()
        out, _, _ = phase6.enrich_frame(src)
        self.assertEqual(len(out), len(src))
        self.assertListEqual(list(out.craft_id), list(src.craft_id))

    def test_source_description_preserved(self):
        src = sample_frame()
        out, _, _ = phase6.enrich_frame(src)
        self.assertEqual(out.loc[0, "description_fr_source"], src.loc[0, "description_fr"])

    def test_materials_only_when_stated(self):
        out, _, _ = phase6.enrich_frame(sample_frame())
        self.assertIsNone(out.loc[out.craft_id.eq("TC0001"), "materials"].iloc[0])
        self.assertIn("terre cuite", out.loc[out.craft_id.eq("TC0174"), "materials"].iloc[0])
        self.assertIn("modelage", out.loc[out.craft_id.eq("TC0174"), "techniques"].iloc[0])

    def test_no_generic_silver_for_undescribed_jewel(self):
        out, _, _ = phase6.enrich_frame(sample_frame())
        row = out.loc[out.craft_id.eq("TC0099")].iloc[0]
        self.assertTrue(pd.isna(row.materials))
        self.assertNotEqual(row.annotation_status, "ai_enriched")
        self.assertNotEqual(row.annotation_status, "generic_enriched")

    def test_governorate_from_named_text_only(self):
        out, _, _ = phase6.enrich_frame(sample_frame())
        self.assertEqual(out.loc[out.craft_id.eq("TC0162"), "governorate"].iloc[0], "Kairouan")
        self.assertTrue(pd.isna(out.loc[out.craft_id.eq("TC0001"), "governorate"].iloc[0]))
        self.assertTrue(pd.isna(out.loc[out.craft_id.eq("TC0099"), "governorate"].iloc[0]))
        self.assertEqual(out.loc[out.craft_id.eq("TC0174"), "governorate"].iloc[0], "Bizerte")

    def test_sejnane_citation_only(self):
        out, _, citations = phase6.enrich_frame(sample_frame())
        self.assertEqual(list(citations.craft_id), ["TC0174"])
        self.assertIn("UNESCO", out.loc[out.craft_id.eq("TC0174"), "historical_context"].iloc[0])
        self.assertTrue(pd.isna(out.loc[out.craft_id.eq("TC0162"), "historical_context"].iloc[0]))

    def test_arabic_roundtrip(self):
        src = sample_frame()
        out, _, _ = phase6.enrich_frame(src)
        self.assertEqual(out.loc[1, "designation_ar"], "زرابي")
        self.assertEqual(out.loc[3, "designation_ar"], "خُمسة")
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "out.csv"
            out.to_csv(path, index=False, encoding="utf-8-sig")
            loaded = pd.read_csv(path, encoding="utf-8-sig")
            self.assertEqual(loaded.loc[1, "designation_ar"], "زرابي")

    def test_duplicate_ids_rejected(self):
        src = sample_frame()
        src.loc[1, "craft_id"] = "TC0001"
        with self.assertRaises(ValueError):
            phase6.enrich_frame(src)

    def test_master_file_not_modified_by_run(self):
        master = ROOT / "TuniAI_Handicrafts_Dataset" / "processed" / "tuniai_master_dataset.csv"
        before = master.read_bytes()
        with tempfile.TemporaryDirectory() as tmp:
            tmp_path = Path(tmp) / "master.csv"
            tmp_path.write_bytes(before)
            # Point writers at a temp output by calling enrich only.
            df = pd.read_csv(tmp_path)
            phase6.enrich_frame(df)
            self.assertEqual(tmp_path.read_bytes(), before)
        self.assertEqual(master.read_bytes(), before)

    def test_valid_categories_on_real_master(self):
        master = pd.read_csv(
            ROOT / "TuniAI_Handicrafts_Dataset" / "processed" / "tuniai_master_dataset.csv"
        )
        allowed = {
            "jewelry", "costumes", "carpets_textiles", "pottery_ceramics",
            "basketry", "leatherwork", "woodwork", "metalwork",
        }
        out, _, _ = phase6.enrich_frame(master)
        self.assertEqual(len(out), 268)
        self.assertTrue(set(out.category).issubset(allowed))
        self.assertTrue(out.description_fr_source.notna().all())
        # A khomsa row must not gain an invented silver material.
        khomsa = out.loc[out.designation_fr.str.contains("Khomsa", na=False)].iloc[0]
        self.assertTrue(pd.isna(khomsa.materials))


if __name__ == "__main__":
    unittest.main(verbosity=2)
