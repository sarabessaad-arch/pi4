"""Load the project's splits with documented label corrections applied."""
import pandas as pd

from .config import DATA, DATASET, EXTERNAL


def load_records() -> pd.DataFrame:
    """Every labelled image (train/val/test), corrected, with its museum metadata."""
    df = pd.read_csv(DATASET / "metadata" / "final_image_manifest.csv", encoding="utf-8-sig", dtype=str).fillna("")
    fixes = pd.read_csv(DATA / "label_corrections.csv", dtype=str).fillna("").set_index("image_id")
    unknown = set(fixes.index) - set(df.image_id)
    if unknown:
        raise ValueError(f"Corrections for unknown images: {sorted(unknown)}")
    df["original_category"] = df.category
    df["category"] = df.image_id.map(fixes.category).fillna(df.category)
    df["subcategory"] = df.image_id.map(fixes.subcategory).fillna(df.subcategory)
    df = df[df.category != "DROP"].reset_index(drop=True)
    df["path"] = df.image_path.map(lambda p: str(DATASET / p.replace("\\", "/")))
    return df


def load_real_world() -> pd.DataFrame:
    """The 25 contemporary photos. Scored once; never used to fit or tune anything."""
    df = pd.read_csv(DATASET / "for_training" / "real_world_test.csv", encoding="utf-8-sig")
    df["path"] = df.local_path.map(lambda p: str(DATASET / p.replace("\\", "/")))
    return df


def load_external() -> pd.DataFrame:
    """Reviewed open-licence Maghreb photos. Extra training images only."""
    review = EXTERNAL / "commons" / "review.csv"
    if not review.exists():
        return pd.DataFrame(columns=["file", "category", "path"])
    df = pd.read_csv(review)
    df = df[df.accepted.astype(str).str.lower() == "true"].reset_index(drop=True)
    df["path"] = df.file.map(lambda f: str(EXTERNAL / "commons" / f))
    return df
