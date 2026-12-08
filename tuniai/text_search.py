"""Find knowledge-base records from words: French, English, Arabic or Derja craft names.

Three signals are combined: a small Tunisian craft lexicon (so "بلغة" finds "babouche"),
character n-grams (so "khamsa" finds "Khomsa"), and a multilingual sentence encoder.
"""
import json
import re
import unicodedata
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer

from .config import CATEGORIES, DATA

TEXT_ENCODER = "intfloat/multilingual-e5-small"


def fold(text: str) -> str:
    """Lower-case, strip accents and Arabic vowel marks, unify spelling variants."""
    text = unicodedata.normalize("NFD", text.lower())
    text = "".join(c for c in text if not unicodedata.combining(c))
    text = re.sub("[أإآ]", "ا", text).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[^\w]+", " ", text).strip()


@lru_cache(maxsize=1)
def _lexicon():
    entries = json.loads((DATA / "lexicon.json").read_text(encoding="utf-8"))
    return [(e, [re.compile(rf"\b{re.escape(fold(t))}\b") for t in e["terms"]]) for e in entries]


def lexicon_hits(text: str) -> list[dict]:
    folded = fold(text)
    return [entry for entry, patterns in _lexicon() if any(p.search(folded) for p in patterns)]


@lru_cache(maxsize=1)
def _e5():
    from transformers import AutoModel, AutoTokenizer
    # CPU on purpose: queries are short and the 4 GB GPU is needed by the image model.
    return AutoTokenizer.from_pretrained(TEXT_ENCODER), AutoModel.from_pretrained(TEXT_ENCODER).eval()


def embed_passages(texts, kind="passage", batch=32) -> np.ndarray:
    import torch
    tok, model = _e5()
    out = []
    with torch.no_grad():
        for i in range(0, len(texts), batch):
            enc = tok([f"{kind}: {t}" for t in texts[i:i + batch]], padding=True, truncation=True,
                      max_length=192, return_tensors="pt")
            hidden, mask = model(**enc).last_hidden_state, enc["attention_mask"][..., None]
            v = (hidden * mask).sum(1) / mask.sum(1)
            out.append((v / v.norm(dim=-1, keepdim=True)).numpy())
    return np.concatenate(out)


def record_text(r: dict) -> str:
    parts = [r["name"], r["local_name"], ", ".join(r["materials"]), r["region"], r["use"], r["description"]]
    return ". ".join(p for p in parts if p)


class TextIndex:
    def __init__(self, records, vectors):
        self.records, self.vectors = records, vectors
        names = [fold(" ".join([r["name"], r["local_name"], " ".join(r["materials"]), r["region"]])) for r in records]
        self.tfidf = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
        self.names = self.tfidf.fit_transform(names)
        # Object names only: a bare place name ("Djerba") or a Commons file title is not evidence of a craft question.
        self.objects = self.tfidf.transform(fold(f"{r['name']} {r['local_name']}") for r in records if r["origin"] != "wikimedia_commons")
        self.cat = np.array([CATEGORIES.index(r["category"]) for r in records])

    def is_about_crafts(self, query: str) -> bool:
        """True when the words name a craft we know, or closely match a catalogued object name."""
        return bool(lexicon_hits(query)) or (self.objects @ self.tfidf.transform([fold(query)]).T).max() >= 0.6

    def scores(self, query: str) -> np.ndarray:
        """Relevance of every record to the query; higher is better."""
        hits = lexicon_hits(query)
        expanded = " ".join([query] + [h["fr"] for h in hits])
        semantic = self.vectors @ embed_passages([expanded], kind="query")[0]
        semantic = (semantic - semantic.mean()) / (semantic.std() + 1e-6)
        lexical = (self.names @ self.tfidf.transform([fold(expanded)]).T).toarray().ravel()
        score = semantic / 6 + lexical
        if hits:
            wanted = {CATEGORIES.index(h["category"]) for h in hits}
            score = score + 0.25 * np.isin(self.cat, list(wanted))
        return score

    def category_probs(self, query: str, k=15) -> np.ndarray:
        """Vote of the best-matching records, smoothed so text alone never reaches certainty."""
        s = self.scores(query)
        top = np.argsort(-s)[:k]
        votes = np.bincount(self.cat[top], weights=np.exp(3 * (s[top] - s[top[0]])), minlength=len(CATEGORIES))
        votes = votes / votes.sum()
        return 0.9 * votes + 0.1 / len(CATEGORIES)
