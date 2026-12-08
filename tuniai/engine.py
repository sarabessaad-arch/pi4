"""TuniAI handicrafts pipeline: photo and/or words in, sourced answer out.

Answer levels, from most to least specific:
  exact     this is a catalogue photo itself: that record's facts are given. A new photo of the same
            object does not qualify, because sibling objects look at least as similar
  type      similar references agree on the kind of object: shared facts are given with their support
  category  only the craft family is reliable
  unknown   not recognisable as one of the eight crafts: no cultural claim is made
"""
import json
import re
from collections import Counter

import joblib
import numpy as np

from .config import ARTIFACTS, CATEGORIES, CATEGORY_NAMES, DATA, DATASET
from .details import definitions
from .text_search import TextIndex, lexicon_hits

K = 8              # similar references consulted
MIN_SUPPORT = 0.8  # share of them that must state a fact before it is shown (chosen on val)
CONTEXT_SUPPORT = 0.5
WORDS_WEIGHT = 0.5  # pull of descriptive words on the order of similar objects (chosen on val)
CEREMONY = re.compile(r"mari[ée]|noces|nuptial|jelwa|cérémoni|apparat|f[êe]te|bridal|wedding", re.I)


class Engine:
    def __init__(self, reference_splits=("train", "val", "test")):
        with open(ARTIFACTS / "knowledge_base.jsonl", encoding="utf-8") as f:
            records = [json.loads(line) for line in f]
        store = np.load(ARTIFACTS / "embeddings.npz")
        keep = [i for i, r in enumerate(records) if r["split"] in reference_splits]
        self.records = [records[i] for i in keep]
        self.images = store["images"][keep]
        self.garments = store["garments"][keep]
        self.everyday = store["other"][:300]  # ordinary photos: the yardstick for "do these words describe this photo?"
        self.cat = np.array([CATEGORIES.index(r["category"]) for r in self.records])
        self.text = TextIndex(self.records, store["texts"][keep])
        bundle = joblib.load(ARTIFACTS / "classifier.joblib")
        self.clf, self.limits, self.detectors = bundle["model"], bundle["limits"], bundle["details"]
        self.notes = {n["id"]: n for n in json.loads((DATA / "context_notes.json").read_text(encoding="utf-8"))}
        self.details = {d["id"]: d for d in definitions()}
        taxonomy = json.loads((DATASET / "metadata" / "taxonomy.json").read_text(encoding="utf-8"))
        self.types = {(c, s): v for c, t in taxonomy.items() for s, v in t["subcategories"].items()}

    # ---- steps 1-3: understand the input and match candidates ----
    def analyse(self, image_vec=None, text=None) -> dict:
        text = (text or "").strip()
        if image_vec is None and not text:
            raise ValueError("Give a photo, some text, or both.")
        logp, score, warnings = np.zeros(len(CATEGORIES)), np.zeros(len(self.records)), []
        similarity = None
        if image_vec is not None:
            p_img = self.clf.predict_proba(image_vec[None])[0]
            logp += np.log(p_img + 1e-9)
            similarity = self.images @ image_vec
            score += similarity
        about_crafts = bool(text) and self.text.is_about_crafts(text)
        if text and not about_crafts:
            warnings.append("text_not_about_crafts")
        if about_crafts:
            p_txt = self.text.category_probs(text)
            # Alongside a photo, words are a hint: they settle doubts but do not overrule a clear picture.
            logp += (self.limits["text_weight"] if image_vec is not None else 1.0) * np.log(p_txt)
            score += (0.05 if image_vec is not None else 1.0) * self.text.scores(text)
            if image_vec is not None and p_img.argmax() != p_txt.argmax() and p_img.max() > .6 and p_txt.max() > .6:
                warnings.append("photo_text_conflict")
        p = np.exp(logp - logp.max())
        p /= p.sum()
        best = int(p.argmax())
        top = np.argsort(-np.where(self.cat == best, score, -np.inf))[:K]
        return dict(probs=p, best=best, top=top, similarity=similarity, score=score, warnings=warnings)

    def refine(self, a: dict, image_vec, garment_vec=None, words_vec=None):
        """Re-order the similar objects: by garment for worn costumes, and by the visitor's description."""
        if garment_vec is None and words_vec is None:
            return
        score = a["score"] if garment_vec is None else self.garments @ garment_vec
        if words_vec is not None:
            score = score + WORDS_WEIGHT * (self.images @ words_vec)
        a["top"] = np.argsort(-np.where(self.cat == a["best"], score, -np.inf))[:K]

    def describes(self, words_vec, image_vec) -> bool:
        """True when the words fit this photo better than they fit 90% of ordinary photos."""
        return float((self.everyday @ words_vec < image_vec @ words_vec).mean()) >= .9

    def visible_details(self, cat, vec):
        return [self.details[k] for k, det in self.detectors.items()
                if cat in self.details[k]["categories"] and det(vec[None])[0]]

    def styles(self, refs):
        """Closest differently named objects, offered as possibilities rather than an identification."""
        out = {}
        for r in refs:
            out.setdefault(r["name"].lower(), {k: r[k] for k in ("name", "name_en", "local_name", "region")})
        return list(out.values())[:4]

    # ---- step 5: how much does the evidence support? ----
    def level(self, a: dict) -> str:
        sim, lim = a["similarity"], self.limits
        if sim is None:
            if "text_not_about_crafts" in a["warnings"]:
                return "unknown"
        else:
            if np.sort(sim)[-5:].mean() < lim["known"]:
                return "unknown"
            if sim[a["top"][0]] >= lim["exact"] and a["top"][0] == sim.argmax():
                return "exact"
        if a["probs"][a["best"]] < lim["category"]:
            return "unknown"
        subtype, share = self.subtype(a)
        return "type" if subtype and share >= lim["type"] else "category"

    def subtype(self, a):
        names = [self.records[i]["subcategory"] for i in a["top"]]
        name, n = Counter(names).most_common(1)[0]
        return ("", 0.0) if not name or name.startswith("other_") else (name, n / len(names))

    def shared_facts(self, idx):
        """Facts stated by at least MIN_SUPPORT of the references that document the field (minimum 3)."""
        out = {}
        for field in ("materials", "region", "date"):
            values = [set(v) if isinstance(v, list) else {v} for v in (self.records[i][field] for i in idx) if v]
            counts = Counter(x for v in values for x in v)
            out[field] = [dict(value=x, support=n, of=len(values)) for x, n in counts.most_common(4)
                          if len(values) >= 3 and n / len(values) >= MIN_SUPPORT]
        return out

    # ---- steps 4 and 6: look up the knowledge base and answer ----
    def answer(self, image=None, text=None) -> dict:
        vec = None
        if image is not None:
            from .encoder import embed_images, open_image
            vec = embed_images([image])[0]
        a = self.analyse(vec, text)
        level = self.level(a)  # decided on the whole photo, before any re-ordering
        kind = self.subtype(a)[0] if level == "type" else ""
        cat, garment, described = CATEGORIES[a["best"]], None, False
        if vec is not None and level in ("type", "category"):
            from .encoder import embed_texts
            from .garment import isolate
            picture = image if hasattr(image, "size") else open_image(image)
            if cat == "costumes" and (cut := isolate(picture)) is not None:
                garment = embed_images([cut])[0]
            words = embed_texts([text])[0] if text and text.strip() else None
            described = words is not None and self.describes(words, vec)
            self.refine(a, vec, garment, words if described else None)
            if described and "text_not_about_crafts" in a["warnings"]:
                a["warnings"].remove("text_not_about_crafts")
        order = np.argsort(-a["probs"])[:3]
        result = dict(level=level, warnings=a["warnings"],
                      inputs=[k for k, v in (("photo", image), ("text", text)) if v is not None and v != ""],
                      guesses=[dict(id=CATEGORIES[i], p=round(float(a["probs"][i]), 3), **CATEGORY_NAMES[CATEGORIES[i]])
                               for i in order],
                      category=None, type=None, record=None, facts=None, context=[], similar=[],
                      details=[], styles=[], ceremony=None, garment_only=garment is not None, words_used=described)
        if level == "unknown":
            return result
        result["category"] = dict(id=cat, **CATEGORY_NAMES[cat])
        refs = [self.records[i] for i in a["top"]]
        result["similar"] = [dict(r, similarity=None if a["similarity"] is None else round(float(a["similarity"][i]), 3))
                             for r, i in zip(refs[:6], a["top"])]
        if level == "exact":
            result["record"] = refs[0]
            context = refs[0]["context"]
            kind = refs[0]["subcategory"]
        else:
            result["facts"] = self.shared_facts(a["top"]) if level == "type" else None
            counts = Counter(c for r in refs for c in r["context"])
            context = [c for c, n in counts.items() if level == "type" and n / len(refs) >= CONTEXT_SUPPORT]
        if vec is not None and level != "exact":
            result["details"] = self.visible_details(cat, vec)
            result["styles"] = self.styles(refs)
            if cat == "costumes":
                n = sum(bool(CEREMONY.search(" ".join((r["name"], r["description"], r["use"])))) for r in refs)
                result["ceremony"] = dict(support=n, of=len(refs)) if n / len(refs) >= .6 else None
        if text and "text_not_about_crafts" not in a["warnings"]:
            # The visitor named the subject ("Sejnane", "فخار سجنان"): notes about it are relevant.
            words = " ".join([text] + [h["fr"] for h in lexicon_hits(text)])
            context = list(dict.fromkeys(context + [n["id"] for n in self.notes.values() if cat in n["match"]["category"]
                                                    and re.search(n["match"]["text"], words, re.I)]))
        result["context"] = [self.notes[c] for c in context]
        if (cat, kind) in self.types:
            t = self.types[cat, kind]
            result["type"] = dict(id=kind, en=t["name_en"], fr=t["name_fr"])
        return result
