"""
Flag possible duplicate groups for a person to review.

Distances are reported at several levels. A pair is not deleted and is not
treated as the same object only because it falls under one threshold.
"""

from __future__ import annotations

from pathlib import Path

import imagehash
import pandas as pd
from PIL import Image

OUTPUT = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset")


def phash(path: Path) -> str | None:
    try:
        with Image.open(path) as image:
            return str(imagehash.phash(image.convert("RGB")))
    except Exception:
        return None


def main() -> None:
    frames = []
    for name in ("final_train", "final_val", "final_test"):
        frame = pd.read_csv(OUTPUT / "processed" / f"{name}.csv")
        frame["split"] = name.removeprefix("final_")
        frames.append(frame[["image_id", "image_path", "category", "split", "duplicate_group"]])
    real = pd.read_csv(OUTPUT / "processed" / "real_world_test.csv")
    real = real.rename(columns={"local_path": "image_path"})
    real["split"] = "real_world_test"
    real["duplicate_group"] = real.get("physical_object_id")
    frames.append(real[["image_id", "image_path", "category", "split", "duplicate_group"]])
    images = pd.concat(frames, ignore_index=True).drop_duplicates("image_path")
    hashes = []
    for row in images.itertuples(index=False):
        value = phash(OUTPUT / str(row.image_path))
        if value:
            hashes.append((row.image_id, row.image_path, row.category, row.split, str(row.duplicate_group), value))
    pairs = []
    for i, left in enumerate(hashes):
        for right in hashes[i + 1:]:
            distance = (int(left[5], 16) ^ int(right[5], 16)).bit_count()
            if distance > 10:
                continue
            if distance <= 4:
                band = "likely_same_or_crop"
            elif distance <= 8:
                band = "suspicious_review"
            else:
                band = "loose_similarity"
            same_group = left[4] and left[4] == right[4] and left[4] not in {"nan", "None"}
            pairs.append({
                "image_id_a": left[0],
                "image_id_b": right[0],
                "path_a": left[1],
                "path_b": right[1],
                "category_a": left[2],
                "category_b": right[2],
                "split_a": left[3],
                "split_b": right[3],
                "phash_distance": distance,
                "band": band,
                "already_same_group": same_group,
                "crosses_split": left[3] != right[3],
            })
    out = pd.DataFrame(pairs)
    out.to_csv(OUTPUT / "reports" / "suspicious_duplicate_groups.csv", index=False, encoding="utf-8-sig")
    crosses = out[out.crosses_split & out.phash_distance.le(8)] if len(out) else out
    print(f"pairs_within_10={len(out)} cross_split_within_8={len(crosses)}")


if __name__ == "__main__":
    main()
