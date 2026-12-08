"""Embed everything, fit the category classifier and calibrate the evidence limits.

    python -m tuniai.train

Fitting uses train photos (plus reviewed external ones). Limits are set on val and on
half of the non-craft photos. Test and real-world photos are never read for a decision here.
"""
import json

import joblib
import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score
from sklearn.model_selection import StratifiedGroupKFold, cross_val_predict

from . import details
from .config import ARTIFACTS, CATEGORIES, EXTERNAL
from .data_loading import load_external, load_real_world, load_records
from .encoder import embed_images, open_image
from .garment import isolate
from .text_search import embed_passages, record_text

SEED = 42


def non_craft_paths():
    """Imagenette validation photos, interleaved so each half sees all classes."""
    paths = sorted(str(p) for p in (EXTERNAL / "imagenette2-160" / "val").glob("*/*.JPEG"))
    rng = np.random.default_rng(SEED)
    return [paths[i] for i in rng.permutation(len(paths))[:600]]


def embed_all():
    with open(ARTIFACTS / "knowledge_base.jsonl", encoding="utf-8") as f:
        records = [json.loads(line) for line in f]
    df = load_records()
    assert [r["id"] for r in records] == list(df.image_id), "knowledge base is stale: run tuniai.build_kb"
    external = load_external()
    store = dict(images=embed_images(list(df.path)), texts=embed_passages([record_text(r) for r in records]),
                 real=embed_images(list(load_real_world().path)), other=embed_images(non_craft_paths()))
    # Costumes worn by a person are matched on the garment alone; every other photo is matched as it is.
    garments = store["images"].copy()
    for i in np.flatnonzero(df.category == "costumes"):
        if (cut := isolate(open_image(df.path[i]))) is not None:
            garments[i] = embed_images([cut])[0]
    store["garments"] = garments
    store["external"] = embed_images(list(external.path)) if len(external) else np.zeros((0, store["images"].shape[1]))
    np.savez_compressed(ARTIFACTS / "embeddings.npz", **store)
    return df, external, store, records


def fit(X, y, C):
    return LogisticRegression(C=C, class_weight="balanced", max_iter=5000).fit(X, y)


def main():
    df, external, store, records = embed_all()
    y = df.category.map(CATEGORIES.index).to_numpy()
    tr, va = (df.split == "train").to_numpy(), (df.split == "val").to_numpy()
    X, Xe = store["images"], store["external"]
    ye = external.category.map(CATEGORIES.index).to_numpy(dtype=int) if len(external) else np.zeros(0, int)

    # Choose regularisation by cross-validation inside train, not on the small val set.
    # Museum objects acquired together look alike, so each acquisition lot stays in one fold.
    lots = df.craft_id.str.replace(r"^(\d+_\d+_\d+)_.*", r"\1", regex=True)[tr]
    folds = StratifiedGroupKFold(5, shuffle=True, random_state=SEED)
    scores = {}
    for C in (1, 3, 10, 30, 100):
        pred = cross_val_predict(LogisticRegression(C=C, class_weight="balanced", max_iter=5000), X[tr], y[tr],
                                 groups=lots, cv=folds)
        scores[C] = round(f1_score(y[tr], pred, average="macro"), 4)
    C = max(scores, key=scores.get)
    print("cross-validated macro-F1:", scores, "-> C =", C)
    model = fit(np.vstack([X[tr], Xe]), np.r_[y[tr], ye], C)
    val_pred = model.predict(X[va])
    print("val macro-F1:", round(f1_score(y[va], val_pred, average="macro"), 4),
          "accuracy:", round((val_pred == y[va]).mean(), 4), "external images:", len(Xe))

    # "known": mean similarity to the 5 closest references, below which a photo is not treated as a craft.
    closeness = lambda Q: np.sort(Q @ X[tr].T, axis=1)[:, -5:].mean(1)
    crafts, other = closeness(np.vstack([X[va], Xe])) if len(Xe) else closeness(X[va]), closeness(store["other"][:300])
    grid = np.linspace(min(other.min(), crafts.min()), 1, 400)
    known = max(grid, key=lambda t: (crafts >= t).mean() + (other < t).mean())
    print(f"known >= {known:.3f}: keeps {(crafts >= known).mean():.1%} of crafts, rejects {(other < known).mean():.1%} of others")

    # "exact" only accepts the catalogue photo itself: at 0.98, 2% of *different* train objects already match,
    # while a re-photographed copy of the same object usually scores below 0.95.
    limits = dict(known=float(known), exact=.99, category=.45, type=.6, text_weight=.3)
    found = details.fit(records, X, tr)
    joblib.dump(dict(model=model, limits=limits, C=C, details=found), ARTIFACTS / "classifier.joblib")
    print("limits:", limits)


if __name__ == "__main__":
    main()
