import io

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from tuniai.app import app, engine
from tuniai.config import CATEGORIES, DATASET
from tuniai.data_loading import load_real_world, load_records
from tuniai.text_search import lexicon_hits

client = TestClient(app)


def photo(path):
    return {"photo": ("x.jpg", open(path, "rb"), "image/jpeg")}


def test_corrected_labels_are_valid_and_splits_stay_separate():
    df = load_records()
    assert set(df.category) == set(CATEGORIES)
    assert df.groupby("duplicate_group").split.nunique().max() == 1
    assert df.set_index("image_id").category["IMG_MQB_00100"] == "pottery_ceramics"
    assert not set(load_real_world().path) & set(df.path)


@pytest.mark.parametrize("text,category", [("بلغة", "leatherwork"), ("Khamsa", "jewelry"), ("CHÉCHIA", "costumes")])
def test_lexicon_handles_scripts_accents_and_case(text, category):
    assert category in {h["category"] for h in lexicon_hits(text)}


def test_catalogue_photo_returns_its_own_sourced_record():
    record = next(r for r in engine().records if r["origin"] == "musee_du_quai_branly")
    d = client.post("/api/ask", files=photo(DATASET / record["image"])).json()
    assert d["level"] == "exact" and d["record"]["source"]["ref"] == record["source"]["ref"]


def test_plain_image_makes_no_claim():
    buf = io.BytesIO()
    Image.new("RGB", (300, 300), "steelblue").save(buf, "PNG")
    d = client.post("/api/ask", files={"photo": ("x.png", buf.getvalue(), "image/png")}).json()
    assert d["level"] == "unknown" and not d["similar"] and not d["facts"]


def test_text_only_and_off_topic_text():
    assert client.post("/api/ask", data={"text": "poterie de Sejnane"}).json()["category"]["id"] == "pottery_ceramics"
    assert client.post("/api/ask", data={"text": "فخار سجنان"}).json()["context"][0]["id"] == "sejnane"
    for text in ("hotel with a pool", "Djerba", "Tel me Abu Patari from Tunisia"):
        assert client.post("/api/ask", data={"text": text}).json()["level"] == "unknown", text


def test_photo_and_text_disagreement_is_reported():
    record = next(r for r in engine().records if r["category"] == "pottery_ceramics" and r["subcategory"] == "tile")
    d = client.post("/api/ask", files=photo(DATASET / record["image"]), data={"text": "leather babouche"}).json()
    assert "photo_text_conflict" in d["warnings"] and d["category"]["id"] == "pottery_ceramics"


def test_bad_requests():
    assert client.post("/api/ask", data={"text": " "}).status_code == 400
    assert client.post("/api/ask", files={"photo": ("x.jpg", b"not an image", "image/jpeg")}).status_code == 400
    assert client.get("/api/reference/nope").status_code == 404


def test_possible_styles_and_garment_matching():
    path = next(p for p, c in zip(load_real_world().path, load_real_world().category) if c == "pottery_ceramics")
    d = client.post("/api/ask", files=photo(path)).json()
    assert d["styles"] and not d["garment_only"]
    engine_ = engine()
    i = next(i for i, r in enumerate(engine_.records) if r["category"] == "costumes"
             and (engine_.garments[i] != engine_.images[i]).any() and r["origin"] == "inventory_excel")
    with Image.open(DATASET / engine_.records[i]["image"]) as im:  # changed enough not to be the catalogue photo
        worn = im.convert("RGB").resize((im.width, int(im.height * .8)))
    d = engine_.answer(worn.convert("L").convert("RGB"))
    assert d["level"] != "exact"
    if d["category"] and d["category"]["id"] == "costumes":
        assert d["garment_only"] and d["styles"]


def test_only_words_that_fit_the_photo_are_used():
    path = next(DATASET / r["image"] for r in engine().records if r["subcategory"] == "tile")
    with Image.open(path) as im:
        tile = im.convert("RGB").rotate(4).resize((300, 260))
    assert engine().answer(tile, "colourful flowers")["words_used"]
    assert "text_not_about_crafts" in engine().answer(tile, "my car is broken")["warnings"]
