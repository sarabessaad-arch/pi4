"""
TuniAI Phase 8 — Integrity, statistics, and readiness report.

No classification model is trained here. Metrics are not invented.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
from matplotlib.backends.backend_pdf import PdfPages
import matplotlib.pyplot as plt

from quality_validation import check

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"


def main() -> None:
    results = check()
    pd.DataFrame(results).to_csv(OUTPUT_DIR / "reports" / "data_quality_summary.csv", index=False, encoding="utf-8-sig")
    enriched = pd.read_csv(OUTPUT_DIR / "processed" / "tuniai_enriched_dataset.csv")
    master = pd.read_csv(OUTPUT_DIR / "processed" / "tuniai_master_dataset.csv")
    manifest = pd.read_csv(OUTPUT_DIR / "metadata" / "image_manifest.csv")
    log_path = OUTPUT_DIR / "metadata" / "image_acquisition_log.csv"
    log = pd.read_csv(log_path) if log_path.exists() else pd.DataFrame()
    train = pd.read_csv(OUTPUT_DIR / "processed" / "train.csv")
    val = pd.read_csv(OUTPUT_DIR / "processed" / "val.csv")
    test = pd.read_csv(OUTPUT_DIR / "processed" / "test.csv")
    dup_path = OUTPUT_DIR / "metadata" / "duplicate_candidates.csv"
    dups = pd.read_csv(dup_path) if dup_path.exists() else pd.DataFrame()

    downloaded = int((log.outcome == "downloaded").sum()) if len(log) and "outcome" in log.columns else 0
    release_n = len(train) + len(val) + len(test)
    desc_complete = int(enriched.description_fr.fillna("").str.strip().ne("").sum())
    region_specific = int(~enriched.region.fillna("").str.contains(
        r"non |plusieurs|autres régions|non préc|non local", case=False, regex=True
    ).sum())

    counts = enriched.category.value_counts().sort_values(ascending=False)
    fig, ax = plt.subplots(figsize=(8, 4.5))
    counts.plot(kind="bar", ax=ax, color="#1f4e79")
    ax.set_title("Inventory records by category")
    ax.set_xlabel("")
    ax.set_ylabel("Records")
    fig.tight_layout()
    chart = OUTPUT_DIR / "reports" / "class_distribution.png"
    fig.savefig(chart, dpi=120)
    plt.close(fig)

    lines = [
        "# Dataset readiness report",
        "",
        "This report separates the book-and-catalog inventory from the small set of reusable photographs.",
        "No model was trained. Accuracy, F1, and confusion-matrix numbers are not reported.",
        "",
        "## Inventory",
        "",
        f"- Records: {len(enriched)}",
        f"- Unique craft ids: {enriched.craft_id.nunique()}",
        f"- Linked images: {manifest.image_id.nunique()}",
        f"- Images that open from the master paths: see data_quality_summary.csv",
        f"- Exact duplicate MD5 prefixes in the original manifest: {int(manifest.md5_hash.duplicated().sum())}",
        f"- Perceptual near-duplicate pairs among inventory images (pHash distance <= 8): {len(dups)}. None are byte-identical. Most distances are 6 or 8, so this list is a review queue, not a set of confirmed copies.",
        f"- French descriptions present: {desc_complete} / {len(enriched)} ({desc_complete / len(enriched):.1%})",
        f"- Materials stated in the source text: {int(enriched.materials.notna().sum())} / {len(enriched)}",
        f"- Techniques stated in the source text: {int(enriched.techniques.notna().sum())} / {len(enriched)}",
        f"- Region strings that are not obviously vague: {region_specific} / {len(enriched)}",
        f"- Governorate parsed from the region string: {int(enriched.governorate.notna().sum())}",
        f"- English glossary glosses: {int(enriched.description_en.notna().sum())}",
        f"- Cited historical notes (Sejnane / UNESCO only): {int(enriched.historical_context.notna().sum())}",
        "",
        "### Records by category",
        "",
    ]
    for category, count in counts.items():
        lines.append(f"- {category}: {count}")
    lines += [
        "",
        "Image status in the inventory manifest: "
        + ", ".join(f"{key}={value}" for key, value in manifest.image_status.value_counts().items()),
        "License labels on inventory images: "
        + ", ".join(f"{key}={value}" for key, value in manifest.image_license.value_counts().items()),
        "Every inventory image has rights_status needs_review. Mean resolution from the Phase 4 report was about 527 by 570 pixels. These are catalog or book reproductions, not a set of contemporary field photographs.",
        "",
        "## Newly collected files",
        "",
        f"- Acquisition-log rows: {len(log)}",
        f"- Files downloaded: {downloaded}",
        f"- Release train / val / test: {len(train)} / {len(val)} / {len(test)}",
        "",
        "The held-out images are a handful of costume photographs. Pottery and carpet groups were too few to place in validation or test, so those classes are train-only and `eval_eligible` is false. A score on one or two images would not be a meaningful benchmark.",
        "Downloaded files that failed visual review stay out of the release split.",
        "The aspirational 50–100 images per subcategory was not met.",
        "",
        "## What the dataset can support",
        "",
        "### Cultural retrieval on the inventory",
        "",
        "The 268 French descriptions can back a lookup once a craft id is known. They cannot by themselves prove a fine-grained visual prediction. Materials and techniques are filled only where the source sentence states them, so many knowledge-base fields stay null.",
        "",
        "### Zero-shot CLIP or SigLIP",
        "",
        "A zero-shot category prompt is a reasonable experiment on the inventory images for the three large classes (costumes, carpets, jewelry). It was not run in this pipeline: no CLIP or SigLIP weights were loaded, and the book images are not cleared for redistribution. Subcategory prompts would be unreliable because many classes have fewer than ten images and several labels are broad (`other_jewelry`, `woven_textile`, `other_costume`).",
        "",
        "### Supervised transfer learning",
        "",
        f"A ResNet or EfficientNet fine-tune is not justified on the release split, which contains {release_n} accepted photographs. The inventory has 268 labeled images, but they are unresolved for rights, often small, and mostly one view per object. Held-out scores on that set would also leak if near-duplicate catalog plates were split apart. Supervised training should wait for a larger set of reviewed, reusable photographs.",
        "",
        "### Image retrieval",
        "",
        "Embedding search over the 268 plates can help a curator find similar catalog images. It is not a recognition benchmark. Near-duplicate pairs, if any, are listed in `metadata/duplicate_candidates.csv` and were not deleted.",
        "",
        "## Unknown-class handling",
        "",
        "A production classifier should abstain when the top score is low or the predicted subcategory has fewer than ten reviewed photographs. The current taxonomy's catch-all classes are not specific object types.",
        "",
        "## Integrity checks",
        "",
    ]
    for row in results:
        status = "pass" if row["passed"] else "fail"
        lines.append(f"- {status}: {row['check']} — {row['detail']}")
    lines.append("")
    (OUTPUT_DIR / "reports" / "dataset_readiness_report.md").write_text("\n".join(lines), encoding="utf-8")

    pdf_path = OUTPUT_DIR / "reports" / "dataset_audit_report.pdf"
    with PdfPages(pdf_path) as pdf:
        fig = plt.figure(figsize=(8.5, 11))
        fig.clf()
        text = "\n".join(lines[:40])
        fig.text(0.06, 0.96, text, va="top", ha="left", fontsize=8, family="monospace", wrap=True)
        pdf.savefig(fig)
        plt.close(fig)
        fig, ax = plt.subplots(figsize=(8.5, 5))
        counts.plot(kind="bar", ax=ax, color="#1f4e79")
        ax.set_title("Inventory records by category")
        fig.tight_layout()
        pdf.savefig(fig)
        plt.close(fig)
    print(f"Wrote {OUTPUT_DIR / 'reports' / 'dataset_readiness_report.md'}")
    print(f"Release images: {release_n}")


if __name__ == "__main__":
    main()
