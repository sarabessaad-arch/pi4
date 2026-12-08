"""
Local category-classification split.

Uses the 268 inventory images plus the visually accepted Commons photographs.
Inventory images are not cleared for redistribution. This split is for training
on this machine. It does not replace processed/train.csv, which stays limited
to reviewed open-license files.

Near-duplicate groups (pHash distance <= 4, plus manual scene groups) stay
inside one split. Target mix is 70/15/15 by group, stratified by category.
"""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
SEED = 42
NEAR = 4


class UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}

    def add(self, item: str) -> None:
        self.parent.setdefault(item, item)

    def find(self, item: str) -> str:
        self.add(item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[b] = a


def load_pool() -> pd.DataFrame:
    inventory = pd.read_csv(OUTPUT_DIR / "processed" / "restricted_local_index.csv")
    inventory["pool"] = "inventory_local_only"
    release = pd.read_csv(OUTPUT_DIR / "processed" / "release_labels.csv")
    release = release[release.split.ne("excluded_review")].copy() if "split" in release.columns else release
    # release_labels.csv contains only accepted rows.
    release["pool"] = "commons_accepted"
    manifest = pd.read_csv(OUTPUT_DIR / "metadata" / "image_manifest_release.csv")
    manifest = manifest[manifest.annotation_status.eq("visually_checked_provisional")][
        ["image_id", "sha256"]
    ]
    release = release.merge(manifest, on="image_id", how="left")
    columns = [
        "image_id", "craft_id", "image_path", "category_id", "category",
        "subcategory_id", "subcategory", "object_type", "annotation_status",
        "image_quality_status", "license_status", "record_origin", "pool", "sha256",
    ]
    inventory["sha256"] = pd.NA
    frame = pd.concat([inventory.reindex(columns=columns), release.reindex(columns=columns)], ignore_index=True)
    frame = frame[frame.image_quality_status.fillna("valid").ne("unreadable")].copy()
    return frame


def assign_groups(frame: pd.DataFrame) -> pd.DataFrame:
    finder = UnionFind()
    for image_id in frame.image_id:
        finder.add(str(image_id))
    pairs = pd.read_csv(OUTPUT_DIR / "metadata" / "duplicate_candidates.csv")
    close = pairs[pairs.phash_distance.fillna(99) <= NEAR]
    for row in close.itertuples(index=False):
        finder.union(str(row.image_id_a), str(row.image_id_b))
    review = pd.read_csv(OUTPUT_DIR / "metadata" / "visual_review_decisions.csv")
    accepted = review[review.decision.eq("accept") & review.duplicate_group.notna()]
    sha_to_ids: dict[str, list[str]] = {}
    for row in frame.itertuples(index=False):
        if pd.notna(row.sha256):
            sha_to_ids.setdefault(str(row.sha256), []).append(str(row.image_id))
    grouped: dict[str, list[str]] = {}
    for row in accepted.itertuples(index=False):
        ids = sha_to_ids.get(str(row.sha256), [])
        grouped.setdefault(str(row.duplicate_group), []).extend(ids)
    for members in grouped.values():
        for other in members[1:]:
            finder.union(members[0], other)
    out = frame.copy()
    out["duplicate_group"] = out.image_id.astype(str).map(finder.find)
    return out


def split_groups(frame: pd.DataFrame) -> pd.DataFrame:
    groups = (
        frame.groupby("duplicate_group")
        .agg(category=("category", "first"), n=("image_id", "size"), low=("image_quality_status", lambda s: (s == "low_resolution").all()))
        .reset_index()
    )
    order = pd.Series(range(len(groups))).sample(frac=1, random_state=SEED)
    groups = groups.iloc[order.to_numpy()].reset_index(drop=True)
    assignment = {}
    eligible = set()
    for category, part in groups.groupby("category"):
        rows = [row for row in part.itertuples(index=False) if not row.low]
        low_rows = [row for row in part.itertuples(index=False) if row.low]
        for row in low_rows:
            assignment[row.duplicate_group] = "train"
        n = len(rows)
        if n < 5:
            for row in rows:
                assignment[row.duplicate_group] = "train"
            continue
        eligible.add(category)
        n_val = max(1, round(n * 0.15))
        n_test = max(1, round(n * 0.15))
        if n_val + n_test >= n:
            n_val, n_test = 1, 1
        for index, row in enumerate(rows):
            if index < n_val:
                assignment[row.duplicate_group] = "val"
            elif index < n_val + n_test:
                assignment[row.duplicate_group] = "test"
            else:
                assignment[row.duplicate_group] = "train"
    out = frame.copy()
    out["split"] = out.duplicate_group.map(assignment)
    out["eval_eligible"] = out.category.isin(eligible)
    out["task"] = "category"
    return out


def main() -> None:
    frame = split_groups(assign_groups(load_pool()))
    columns = [
        "image_id", "craft_id", "image_path", "category_id", "category",
        "subcategory_id", "subcategory", "object_type", "annotation_status",
        "image_quality_status", "license_status", "record_origin", "pool",
        "duplicate_group", "split", "eval_eligible", "task",
    ]
    for name in ("train", "val", "test"):
        part = frame[frame.split.eq(name)]
        part[columns].to_csv(OUTPUT_DIR / "processed" / f"local_{name}.csv", index=False, encoding="utf-8-sig")
        print(name, len(part))
    labels = sorted(frame.category.unique())
    (OUTPUT_DIR / "processed" / "category_labels.json").write_text(
        json.dumps({label: index for index, label in enumerate(labels)}, indent=2),
        encoding="utf-8",
    )
    summary = frame.groupby(["split", "category"]).size().unstack(fill_value=0)
    summary.to_csv(OUTPUT_DIR / "reports" / "local_split_counts.csv")
    print(summary.to_string())


if __name__ == "__main__":
    main()
