"""Move human-approved targeted photographs into a held-out table.

This does not edit final_train.csv, final_val.csv, final_test.csv, or
real_world_test.csv. It writes processed/targeted_approved.csv only after
metadata/human_review_decisions.csv contains an approve or correct decision
for that image path. Automated collection is never treated as verification.
"""

from pathlib import Path

import pandas as pd

DATASET = Path(r"c:\Users\user\Desktop\dataset\TuniAI_Handicrafts_Dataset")
CANDIDATES = DATASET / "processed" / "targeted_weak_candidates.csv"
DECISIONS = DATASET / "metadata" / "human_review_decisions.csv"
OUT = DATASET / "processed" / "targeted_approved.csv"


def main() -> None:
    if not CANDIDATES.exists():
        raise SystemExit("No targeted candidates.")
    if not DECISIONS.exists():
        raise SystemExit("No human decisions yet. Review the candidates at http://127.0.0.1:8765 first.")
    candidates = pd.read_csv(CANDIDATES)
    decisions = pd.read_csv(DECISIONS)
    accepted = decisions[decisions.decision.isin(["approve", "correct"]) & decisions.human_verified.eq(True)]
    if accepted.empty:
        raise SystemExit("No human-approved targeted images.")
    merged = candidates.merge(accepted, left_on="local_path", right_on="image_path", how="inner", suffixes=("", "_decision"))
    if merged.empty:
        raise SystemExit("Human decisions do not cover these targeted files.")
    merged.to_csv(OUT, index=False, encoding="utf-8-sig")
    print(f"Wrote {len(merged)} approved rows to {OUT.name}. Final splits were not changed.")


if __name__ == "__main__":
    main()
