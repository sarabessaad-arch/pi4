"""Visible details (embroidery, stripes, glaze...) read from the photo itself.

Each detector combines a probe trained on museum descriptions with a zero-shot text comparison.
A detail is kept only if it reaches MIN_PRECISION on train records under cross-validation. The descriptions do not
mention everything, so the true precision is probably higher than measured.
"""
import json
import re

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import cross_val_predict

from .config import DATA

MIN_PRECISION, MIN_FOUND = .80, 10


def definitions():
    return json.loads((DATA / "details.json").read_text(encoding="utf-8"))


def labelled(records, detail):
    """(record indices, whether the source text mentions the detail) for records with enough text."""
    idx, y = [], []
    for i, r in enumerate(records):
        text = " ".join([r["name"], r["local_name"], r["description"], *r["materials"], r["techniques"]]).lower()
        if r["category"] in detail["categories"] and len(text) > 90 and r["origin"] != "wikimedia_commons":
            idx.append(i)
            y.append(bool(re.search(detail["text"], text)))
    return np.array(idx), np.array(y)


class Detector:
    def __init__(self, X, y, direction):
        self.direction = direction
        z = X @ direction
        self.mean, self.std = z.mean(), z.std()
        probe = LogisticRegression(C=10, class_weight="balanced", max_iter=3000)
        held_out = cross_val_predict(probe, X, y, cv=5, method="decision_function")
        self.probe = probe.fit(X, y)
        score = held_out + self.zero_shot(X)
        order = np.argsort(-score)
        good = [k for k in range(MIN_FOUND, len(y) + 1) if y[order[:k]].mean() >= MIN_PRECISION]
        self.threshold = float(score[order[max(good) - 1]]) if good else None

    def zero_shot(self, X):
        return 2 * (X @ self.direction - self.mean) / self.std

    def __call__(self, X):
        return self.probe.decision_function(X) + self.zero_shot(X) >= self.threshold


def fit(records, X, train):
    from .encoder import embed_texts
    found = {}
    for d in definitions():
        idx, y = labelled(records, d)
        fitting, rest = train[idx], ~train[idx]
        if y[fitting].sum() < MIN_FOUND:
            continue
        yes, no = embed_texts([d["yes"], d["no"]])
        det = Detector(X[idx[fitting]], y[fitting], yes - no)
        if det.threshold is None:
            print(f"detail {d['id']:12s} dropped: below {MIN_PRECISION:.0%} precision")
            continue
        hit = det(X[idx[rest]])
        print(f"detail {d['id']:12s} kept; val+test: {int(y[rest][hit].sum())} of {int(hit.sum())} right, {int(y[rest].sum())} present")
        found[d["id"]] = det
    return found
