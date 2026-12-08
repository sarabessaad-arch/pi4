"""Score the module on photos it was not built from. Writes artifacts/evaluation.json.

    python -m tuniai.evaluate
The reference collection is limited to train records here, so no test object can match itself.
"""
import json

import numpy as np
from sklearn.metrics import classification_report, f1_score

from .config import ARTIFACTS, CATEGORIES, DATA, ROOT
from .data_loading import load_real_world, load_records
from .engine import Engine
from .encoder import open_image


def old_model(paths, name):
    import torch
    from torchvision.models import ResNet18_Weights, resnet18
    files = {"head": "resnet18_baseline/best_resnet18_head.pth", "layer4": "resnet18_layer4/best_resnet18_layer4.pth"}
    ckpt = torch.load(ROOT / "experiments" / files[name], map_location="cpu", weights_only=True)
    model = resnet18()
    model.fc = torch.nn.Linear(512, 8)
    model.load_state_dict(ckpt["model_state_dict"])
    model.eval()
    prep = ResNet18_Weights.DEFAULT.transforms()
    with torch.no_grad():
        return np.array([model(prep(open_image(p))[None]).argmax().item() for p in paths])


def scores(y, pred):
    return dict(n=len(y), accuracy=round(float((y == pred).mean()), 3),
                macro_f1=round(float(f1_score(y, pred, average="macro", labels=sorted(set(y)), zero_division=0)), 3))


def main():
    engine = Engine(reference_splits=("train",))
    store, df, real = np.load(ARTIFACTS / "embeddings.npz"), load_records(), load_real_world()
    with open(ARTIFACTS / "knowledge_base.jsonl", encoding="utf-8") as f:
        kb = [json.loads(line) for line in f]
    report = {"category": {}}
    sets = {s: (store["images"][df.split == s], df[df.split == s]) for s in ("val", "test")}
    sets["real_world"] = (store["real"], real)
    for name, (X, frame) in sets.items():
        y = frame.category.map(CATEGORIES.index).to_numpy()
        pred = engine.clf.predict(X)
        report["category"][name] = {"resnet18_head": scores(y, old_model(frame.path, "head")),
                                    "resnet18_layer4": scores(y, old_model(frame.path, "layer4")),
                                    "tuniai": scores(y, pred)}
        if name == "test":
            report["test_per_category"] = {k: {m: round(v[m], 2) for m in ("precision", "recall", "f1-score", "support")}
                                           for k, v in classification_report(y, pred, labels=range(8), target_names=CATEGORIES,
                                                                             output_dict=True, zero_division=0).items() if k in CATEGORIES}
        # Full pipeline: what does it dare to say, and is that right?
        levels = {}
        facts = {"shown": 0, "right": 0}
        truth = [kb[i] for i in frame.index] if name != "real_world" else [None] * len(y)
        for x, label, sub, rec in zip(X, y, frame.subcategory, truth):
            a = engine.analyse(x)
            level = engine.level(a)
            entry = levels.setdefault(level, dict(n=0, category_right=0, type_right=0))
            entry["n"] += 1
            entry["category_right"] += int(a["best"] == label)
            if level == "type":
                entry["type_right"] += int(engine.subtype(a)[0] == sub)
                if rec and rec["materials"]:
                    shown = [m["value"] for m in engine.shared_facts(a["top"])["materials"]]
                    facts["shown"] += len(shown)
                    facts["right"] += sum(m in rec["materials"] for m in shown)
        report.setdefault("answers", {})[name] = levels
        if name == "test":
            report["test_material_claims"] = facts

    # Photo + a short hint: only the main material, as a visitor might say "it's leather".
    X, frame = sets["test"]
    recs = [kb[i] for i in frame.index]
    use = [i for i, r in enumerate(recs) if r["materials"]]
    y = frame.category.map(CATEGORIES.index).to_numpy()[use]
    report["photo_plus_hint_test"] = {
        "photo_only": scores(y, np.array([engine.analyse(X[i])["best"] for i in use])),
        "hint_only": scores(y, np.array([engine.analyse(None, recs[i]["materials"][0])["best"] for i in use])),
        "photo_and_hint": scores(y, np.array([engine.analyse(X[i], recs[i]["materials"][0])["best"] for i in use]))}

    queries = json.loads((DATA / "text_queries.json").read_text(encoding="utf-8"))
    asked = [(q, c, engine.analyse(None, q)) for q, c in queries]
    declined = [q for q, _, a in asked if engine.level(a) == "unknown"]
    wrong = [(q, c, CATEGORIES[a["best"]]) for q, c, a in asked if q not in declined and CATEGORIES[a["best"]] != c]
    report["text_queries"] = dict(n=len(queries), right=len(queries) - len(wrong) - len(declined), declined=declined, wrong=wrong)
    off_topic = ["what time does the museum open", "meilleur restaurant à Sousse", "قداش سوم التاكسي", "translate this sentence",
                 "plage de Hammamet", "book a flight to Djerba", "recette de brik", "أحوال الطقس", "El Jem amphitheatre", "merci beaucoup"]
    report["off_topic_text_rejected"] = {q: engine.level(engine.analyse(None, q)) == "unknown" for q in off_topic}
    other = store["other"][300:]
    report["non_craft_photos_rejected"] = dict(n=len(other), rejected=sum(engine.level(engine.analyse(x)) == "unknown" for x in other))
    (ARTIFACTS / "evaluation.json").write_text(json.dumps(report, indent=1, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(report, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
