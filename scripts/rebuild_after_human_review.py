"""
Rebuild splits only after a person has saved review decisions.

If metadata/human_review_decisions.csv is missing or empty, this script
does not change final_train.csv, final_val.csv, or final_test.csv.
"""

from pathlib import Path

import pandas as pd

DECISIONS = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset\metadata\human_review_decisions.csv")


def main() -> None:
    if not DECISIONS.exists():
        print("No human review file yet. Splits were not changed.")
        return
    frame = pd.read_csv(DECISIONS)
    if frame.empty:
        print("Human review file is empty. Splits were not changed.")
        return
    counts = frame.decision.value_counts().to_dict()
    print(f"Recorded human decisions: {len(frame)} {counts}")
    print("Splits were not rebuilt automatically. Approve or reject the pending queue first, then rerun this script once the queue for val and test is done.")
    eval_paths = set()
    root = DECISIONS.parents[1]
    for name in ("val", "test"):
        part = pd.read_csv(root / "processed" / f"final_{name}.csv")
        eval_paths.update(part.image_path.astype(str))
    reviewed = set(frame.image_path.astype(str))
    missing = eval_paths - reviewed
    print(f"Validation and test images still without a human decision: {len(missing)}")


if __name__ == "__main__":
    main()
