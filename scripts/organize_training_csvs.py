"""Move superseded CSV tables out of the working dataset tree.

Training tables are copied to TuniAI_Handicrafts_Dataset/for_training/.
Image paths inside those files stay relative to TuniAI_Handicrafts_Dataset/.
"""

from __future__ import annotations

import shutil
from pathlib import Path

ROOT = Path(r"c:\Users\user\Desktop\dataset")
DS = ROOT / "TuniAI_Handicrafts_Dataset"
TRAIN_DIR = DS / "for_training"
ARCHIVE = DS / "archive" / "not_for_training"

KEEP_NAMES = {
    "final_val.csv",
    "final_test.csv",
    "real_world_test.csv",
    "final_split_counts.csv",
}


def move_csv(path: Path, dest_root: Path, relative_to: Path) -> None:
    dest = dest_root / path.relative_to(relative_to)
    dest.parent.mkdir(parents=True, exist_ok=True)
    if dest.exists():
        print(f"skip existing {dest}")
        return
    shutil.move(str(path), str(dest))
    print(f"moved {path.relative_to(ROOT)}")


def main() -> None:
    TRAIN_DIR.mkdir(parents=True, exist_ok=True)
    merged = DS / "processed" / "final_train_with_quaibranly.csv"
    canonical = TRAIN_DIR / "final_train.csv"
    shutil.copyfile(merged, canonical)
    print(f"wrote {canonical}")

    for name in ("final_val.csv", "final_test.csv", "real_world_test.csv"):
        src = DS / "processed" / name
        dest = TRAIN_DIR / name
        if dest.exists():
            print(f"skip existing {dest}")
        else:
            shutil.move(str(src), str(dest))
            print(f"moved {src.relative_to(ROOT)} -> for_training")

    counts = DS / "reports" / "final_split_counts.csv"
    if counts.exists() and not (TRAIN_DIR / counts.name).exists():
        shutil.move(str(counts), str(TRAIN_DIR / counts.name))
        print("moved final_split_counts.csv -> for_training")

    for path in DS.rglob("*.csv"):
        if ARCHIVE in path.parents or TRAIN_DIR in path.parents:
            continue
        if path.name in KEEP_NAMES and path.parent == TRAIN_DIR:
            continue
        try:
            move_csv(path, ARCHIVE, DS)
        except PermissionError as exc:
            print(f"LOCKED {path.relative_to(ROOT)}: {exc}")

    outside = [
        ROOT / "tuniai_extracted_images" / "image_manifest.csv",
        ROOT / "0" / "tuniai_master_dataset.csv",
    ]
    for path in outside:
        if path.is_file():
            dest = ARCHIVE / "outside_dataset" / path.relative_to(ROOT)
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists():
                shutil.move(str(path), str(dest))
                print(f"moved {path.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
