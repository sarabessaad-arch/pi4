"""
Apply the visual review of the 100 Commons candidates and rebuild splits.

Review decisions in this file come from looking at the contact sheets.
review_actor is model_visual_inspection. Nothing here is marked human-verified.
Uncertain frames stay in the confirmation queue and out of the approved splits.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import imagehash
import pandas as pd
from PIL import Image, ImageDraw, ImageFont

DATASET_DIR = Path(r"c:\Users\user\Desktop\dataset")
OUTPUT_DIR = DATASET_DIR / "TuniAI_Handicrafts_Dataset"
ACTOR = "model_visual_inspection"
SEED = 42

# index, decision, category, subcategory, duplicate_group, note
# decision: accept_object | accept_real_world | duplicate_hold | needs_confirmation | reject
REVIEWS = [
    (0, "accept_object", "jewelry", "pendant", "", "Fish pendant. Clear jewelry object."),
    (1, "accept_object", "jewelry", "pendant", "", "Pendant on textile. Clear jewelry object."),
    (2, "needs_confirmation", "jewelry", "other_jewelry", "", "Jeweler at work. Jewelry is small in a street portrait."),
    (3, "accept_object", "jewelry", "other_jewelry", "", "Pile of silver jewelry. Several objects in one frame."),
    (4, "needs_confirmation", "costumes", "headwear", "", "Portrait. Headdress is not isolated."),
    (5, "accept_real_world", "jewelry", "other_jewelry", "", "Medina shop display. Several objects."),
    (6, "accept_object", "jewelry", "other_jewelry", "", "Jewelry trays. Several objects."),
    (7, "needs_confirmation", "jewelry", "earring", "", "Earrings on a board. Title says Bedouin, not a Tunisian place."),
    (8, "needs_confirmation", "jewelry", "earring", "", "Same uncertainty as the other Bedouin earring board."),
    (9, "needs_confirmation", "jewelry", "ring", "", "Rings and cuffs. Bedouin label, Tunisia not stated in the title."),
    (10, "needs_confirmation", "jewelry", "necklace", "", "Necklaces on busts. Tunisia not stated in the title."),
    (11, "accept_object", "jewelry", "headpiece", "", "Headpiece. Title names Béja."),
    (12, "accept_object", "jewelry", "other_jewelry", "", "Shop window of jewelry."),
    (13, "accept_object", "jewelry", "other_jewelry", "", "Heap of coin and filigree jewelry."),
    (14, "needs_confirmation", "costumes", "female_costume", "", "Person in embroidered dress and coin jewelry. Two classes in one frame."),
    (15, "needs_confirmation", "jewelry", "necklace", "hammamet_coins", "Close crop of coins on cloth. May be the same outfit as the previous frame."),
    (16, "accept_object", "jewelry", "other_jewelry", "", "Contemporary gold jewelry with a rose. Title says Tunisian."),
    (17, "accept_object", "jewelry", "necklace", "", "Gold coin collar, detail."),
    (18, "accept_object", "jewelry", "necklace", "", "Coin necklace."),
    (19, "accept_object", "jewelry", "necklace", "", "Coin necklace worn. Object is still readable."),
    (20, "accept_object", "jewelry", "necklace", "", "Coin necklace on a plain background."),
    (21, "accept_object", "jewelry", "pendant", "", "Pendant with coins and a red bead."),
    (22, "needs_confirmation", "jewelry", "headpiece", "", "Portrait with a headpiece. Face dominates the frame."),
    (23, "accept_object", "jewelry", "necklace", "", "Coin necklace, vertical view."),
    (24, "accept_object", "jewelry", "necklace", "", "Gold necklace on a dark ground."),
    (25, "accept_object", "jewelry", "necklace", "", "Coin necklace. Title names Sayada."),
    (26, "accept_object", "jewelry", "pendant", "", "Fish-shaped pendant held in a hand. Title says Tunisian jewelry."),
    (27, "accept_object", "jewelry", "other_jewelry", "", "Museum case. Title names the Raqqada museum."),
    (28, "accept_real_world", "jewelry", "necklace", "", "Wall of necklaces in a shop."),
    (29, "needs_confirmation", "jewelry", "ankle_bracelet", "", "Gold cuff on a leg. Filename does not confirm the craft or the place."),
    (30, "needs_confirmation", "jewelry", "necklace", "", "Tropenmuseum necklace. Title does not say Tunisia."),
    (31, "needs_confirmation", "jewelry", "necklace", "", "Tropenmuseum claw necklace. Title does not say Tunisia."),
    (32, "accept_object", "jewelry", "necklace", "", "Ornate collar. Title says traditional necklace."),
    (33, "accept_object", "jewelry", "other_jewelry", "", "Beads and gold bangles."),
    (34, "accept_object", "jewelry", "fibula", "", "Silver fibulae and pendants on red cloth."),
    (35, "accept_real_world", "jewelry", "bracelet", "", "Handful of silver bracelets. Title names Djerba."),
    (36, "needs_confirmation", "jewelry", "other_jewelry", "", "Douz museum case mixes textiles and small metal pieces."),
    (37, "reject", "", "", "", "Graphic logo, not a craft object."),
    (38, "accept_object", "costumes", "accessory", "", "Embroidered bands. Title names Mahdia."),
    (39, "reject", "", "", "", "Market street. No craft object is the subject."),
    (40, "reject", "", "", "", "Market street. No craft object is the subject."),
    (41, "accept_object", "leatherwork", "other_leather", "", "Belt and small bag. Title says traditional belt."),
    (42, "reject", "", "", "", "Stall of ordinary modern clothes."),
    (43, "accept_real_world", "costumes", "female_costume", "", "Two women in white wraps and embroidered vests."),
    (44, "reject", "", "", "", "Tailor at a sewing machine, not a traditional craft object."),
    (45, "reject", "", "", "", "Street and shopfront. Crafts are not the subject."),
    (46, "reject", "", "", "", "Nineteenth-century print of men, not a photograph of a craft object."),
    (47, "reject", "", "", "", "Shelves of folded modern shirts."),
    (48, "accept_real_world", "carpets_textiles", "klim", "stall_a", "Weavings hung outside a workshop."),
    (49, "duplicate_hold", "carpets_textiles", "klim", "stall_a", "Same stall as sheet index 48."),
    (50, "duplicate_hold", "carpets_textiles", "klim", "stall_a", "Same stall as sheet index 48."),
    (51, "duplicate_hold", "carpets_textiles", "klim", "stall_a", "Same stall as sheet index 48."),
    (52, "accept_object", "carpets_textiles", "klim", "", "Close view of flat-weave rolls."),
    (53, "reject", "", "", "", "Prayer hall with tile floor, not a carpet photograph."),
    (54, "accept_real_world", "carpets_textiles", "knotted_carpet", "", "Carpet shop interior. Many carpets."),
    (55, "accept_object", "carpets_textiles", "klim", "", "Flat-weaves hanging on a door."),
    (56, "accept_object", "carpets_textiles", "woven_textile", "", "Woven textile. Filename says shoemaker, which does not match the picture."),
    (57, "reject", "", "", "", "Museum courtyard. Architecture, not a carpet."),
    (58, "reject", "", "", "", "Museum courtyard from above."),
    (59, "accept_object", "carpets_textiles", "klim", "", "Stack of flat-weaves."),
    (60, "accept_real_world", "carpets_textiles", "woven_textile", "djerba_weave", "Hands weaving. Title names Djerba."),
    (61, "duplicate_hold", "carpets_textiles", "woven_textile", "djerba_weave", "Same Djerba weaving scene as sheet index 60."),
    (62, "accept_real_world", "carpets_textiles", "woven_textile", "weaver_b", "Weaver at a loom."),
    (63, "duplicate_hold", "carpets_textiles", "woven_textile", "weaver_b", "Same weaver as sheet index 62."),
    (64, "reject", "", "", "", "Doorway in a covered street. Not a carpet."),
    (65, "accept_object", "carpets_textiles", "mergoum", "", "Flat-weave with a stepped diamond. Title says margoum."),
    (66, "reject", "", "", "", "Building facade."),
    (67, "accept_real_world", "carpets_textiles", "knotted_carpet", "", "Man holding a small carpet in a workshop."),
    (68, "accept_object", "carpets_textiles", "mergoum", "", "Red and green flat-weave. Title says margoum."),
    (69, "reject", "", "", "", "City gate. Carpets at the edge are incidental."),
    (70, "accept_object", "carpets_textiles", "woven_textile", "", "Hanging textiles. Title names the Tamezret museum."),
    (71, "needs_confirmation", "basketry", "basket", "", "Museum corner mixes baskets, pots, and textiles."),
    (72, "accept_object", "costumes", "female_costume", "", "Mannequin in a museum costume. Title names Tamezret."),
    (73, "needs_confirmation", "carpets_textiles", "woven_textile", "", "Empty loom in a museum, not a finished textile."),
    (74, "accept_real_world", "carpets_textiles", "knotted_carpet", "", "Shop alley with rugs and folded textiles."),
    (75, "accept_object", "carpets_textiles", "knotted_carpet", "", "Stack of folded carpets."),
    (76, "needs_confirmation", "carpets_textiles", "knotted_carpet", "", "Courtyard. The carpet is a small part of an architecture view."),
    (77, "accept_object", "carpets_textiles", "knotted_carpet", "", "Single floral carpet. Title says Tunisian carpet."),
    (78, "reject", "", "", "", "Terrace and cushions. Not a craft photograph."),
    (79, "accept_real_world", "carpets_textiles", "woven_textile", "", "Person weaving on a vertical loom."),
    (80, "accept_object", "leatherwork", "shoe", "", "Slippers on a rack. Title says balgha."),
    (81, "accept_object", "pottery_ceramics", "traditional_pottery", "", "Painted plate. Title says Guellala pottery."),
    (82, "reject", "", "", "", "Kiln, not a pottery object."),
    (83, "accept_object", "pottery_ceramics", "traditional_pottery", "", "Trays of Guellala ceramics. Title names Djerba."),
    (84, "accept_real_world", "pottery_ceramics", "traditional_pottery", "", "Potter at a wheel. Title says Guellala."),
    (85, "accept_object", "pottery_ceramics", "traditional_pottery", "", "Stack of Guellala plates."),
    (86, "accept_object", "pottery_ceramics", "traditional_pottery", "", "Plates displayed on a wall. Title says Guellala."),
    (87, "accept_real_world", "pottery_ceramics", "traditional_pottery", "", "Potter with vessels. Title says pottery workshop."),
    (88, "reject", "", "", "", "Stone building. No pottery visible."),
    (89, "reject", "", "", "", "Archaeological mask from Neapolis, not a living craft object."),
    (90, "reject", "", "", "", "Sewing machine, not a basketry object."),
    (91, "needs_confirmation", "carpets_textiles", "woven_textile", "", "Hanging yarn and a robe. Category was basketry, which the picture does not support."),
    (92, "needs_confirmation", "metalwork", "copperware", "", "Shop mixes metalware and pottery."),
    (93, "needs_confirmation", "basketry", "other_basketry", "", "Cluttered stall. No single craft class."),
    (94, "accept_real_world", "leatherwork", "bag", "", "Leather bags hanging in a courtyard."),
    (95, "accept_object", "metalwork", "copperware", "", "Engraved round metal tray. Photograph is black and white. Title says copper."),
    (96, "needs_confirmation", "basketry", "other_basketry", "mahmod_shop", "Shop interior. People block the goods. Basketry is not clear."),
    (97, "duplicate_hold", "basketry", "other_basketry", "mahmod_shop", "Same shop as sheet index 96."),
    (98, "accept_object", "costumes", "male_costume", "", "Embroidery detail. Title says Tunisian jebba."),
    (99, "accept_object", "leatherwork", "shoe", "", "Leather sandals on a wall."),
]


class UnionFind:
    def __init__(self):
        self.parent: dict[str, str] = {}

    def add(self, item: str) -> None:
        self.parent.setdefault(item, item)

    def find(self, item: str) -> str:
        self.add(item)
        while self.parent[item] != item:
            self.parent[item] = self.parent[self.parent[item]]
            item = self.parent[item]
        return item

    def union(self, left: str, right: str) -> None:
        a, b = self.find(left), self.find(right)
        if a != b:
            self.parent[b] = a


def phash_of(path: Path) -> str | None:
    try:
        with Image.open(path) as image:
            return str(imagehash.phash(image.convert("RGB")))
    except Exception:
        return None


def hamming(left: str, right: str) -> int:
    return (int(left, 16) ^ int(right, 16)).bit_count()


def review_frame() -> pd.DataFrame:
    index = pd.read_csv(OUTPUT_DIR / "reports" / "contact_sheets" / "contact_sheet_index.csv")
    decisions = pd.DataFrame(REVIEWS, columns=["sheet_index", "decision", "category", "subcategory", "duplicate_group", "review_note"])
    if set(decisions.sheet_index) != set(range(len(index))):
        missing = set(range(len(index))) - set(decisions.sheet_index)
        raise SystemExit(f"Review does not cover sheet indexes {sorted(missing)[:10]}")
    frame = index.merge(decisions, on="sheet_index", how="left", suffixes=("_proposed", ""))
    frame["review_actor"] = ACTOR
    frame["human_verified"] = False
    candidates = pd.read_csv(OUTPUT_DIR / "processed" / "commons_new_candidates.csv")
    frame = frame.merge(
        candidates[["sha256", "source_page", "creator", "license_short_name", "license_class", "original_url", "saved_width", "saved_height"]],
        on="sha256",
        how="left",
    )
    return frame


def confirmation_sheet(frame: pd.DataFrame) -> None:
    pending = frame[frame.decision.eq("needs_confirmation")].reset_index(drop=True)
    if pending.empty:
        return
    cols, rows = 4, 3
    cell_w, cell_h, thumb = 360, 300, 250
    font = ImageFont.load_default()
    pages = (len(pending) + cols * rows - 1) // (cols * rows)
    out = OUTPUT_DIR / "reports" / "contact_sheets"
    for page in range(pages):
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (255, 248, 230))
        draw = ImageDraw.Draw(sheet)
        chunk = pending.iloc[page * cols * rows:(page + 1) * cols * rows]
        for i, row in enumerate(chunk.itertuples(index=False)):
            r, c = divmod(i, cols)
            x, y = c * cell_w, r * cell_h
            try:
                image = Image.open(OUTPUT_DIR / row.local_path).convert("RGB")
                image.thumbnail((thumb, thumb))
                sheet.paste(image, (x + 8, y + 8))
            except Exception:
                pass
            draw.rectangle((x, y + cell_h - 42, x + cell_w, y + cell_h), fill=(255, 255, 255))
            draw.text((x + 6, y + cell_h - 38), f"{int(row.sheet_index):03d} {row.category}", fill=(0, 0, 0), font=font)
            title = str(row.commons_title).replace("File:", "")[:42]
            draw.text((x + 6, y + cell_h - 22), title, fill=(40, 40, 40), font=font)
        sheet.save(out / f"needs_confirmation_{page + 1:02d}.jpg", quality=85)


def earlier_commons() -> pd.DataFrame:
    decisions = pd.read_csv(OUTPUT_DIR / "metadata" / "visual_review_decisions.csv")
    accepted = decisions[decisions.decision.eq("accept")].copy()
    log = pd.read_csv(OUTPUT_DIR / "metadata" / "image_acquisition_log.csv")
    downloaded = log[log.outcome.eq("downloaded")][["sha256", "commons_title", "source_page", "creator", "license_short_name", "license_class", "original_url", "local_path", "saved_width", "saved_height"]]
    downloaded = downloaded.drop_duplicates("sha256")
    frame = accepted.merge(downloaded, on="sha256", how="left")
    real_world_groups = {"jebba_embroiderer_scene", "kairouan_showroom"}
    real_world_words = ("stall", "outdoor", "workshop", "shop", "wearing", "portrait", "embroiderer", "showroom", "held")
    environments = []
    for row in frame.itertuples(index=False):
        note = str(row.note).lower()
        group = "" if pd.isna(row.duplicate_group) else str(row.duplicate_group)
        if group in real_world_groups or any(word in note for word in real_world_words):
            environments.append("accept_real_world")
        else:
            environments.append("accept_object")
    frame["decision"] = environments
    frame["review_note"] = frame["note"]
    frame["review_actor"] = ACTOR
    frame["human_verified"] = False
    frame["sheet_index"] = -1
    return frame


def pool_rows(new_reviews: pd.DataFrame, earlier: pd.DataFrame) -> pd.DataFrame:
    keep = [
        "sha256", "local_path", "commons_title", "category", "subcategory", "duplicate_group",
        "decision", "review_note", "review_actor", "human_verified", "source_page", "creator",
        "license_short_name", "license_class", "original_url", "saved_width", "saved_height",
    ]
    left = new_reviews.loc[new_reviews.decision.isin(["accept_object", "accept_real_world"]), keep]
    right = earlier.loc[earlier.decision.isin(["accept_object", "accept_real_world"]), [column for column in keep if column in earlier.columns]]
    return pd.concat([left, right], ignore_index=True)


def assign_inventory_splits(inventory: pd.DataFrame) -> pd.DataFrame:
    pairs = pd.read_csv(OUTPUT_DIR / "metadata" / "duplicate_candidates.csv")
    close = pairs[pairs.phash_distance.fillna(99) <= 4]
    finder = UnionFind()
    for image_id in inventory.image_id.astype(str):
        finder.add(image_id)
    for row in close.itertuples(index=False):
        finder.union(str(row.image_id_a), str(row.image_id_b))
    out = inventory.copy()
    out["duplicate_group"] = out.image_id.astype(str).map(finder.find)
    out["pool"] = "inventory_restricted"
    groups = out.groupby("duplicate_group").agg(category=("category", "first")).reset_index()
    order = pd.Series(range(len(groups))).sample(frac=1, random_state=SEED)
    groups = groups.iloc[order.to_numpy()].reset_index(drop=True)
    assignment = {}
    eligible = set()
    for category, part in groups.groupby("category"):
        rows = list(part.itertuples(index=False))
        # One or two held-out images is not an evaluation set.
        if len(rows) < 20:
            for row in rows:
                assignment[row.duplicate_group] = "train"
            continue
        eligible.add(category)
        n_val = max(1, round(len(rows) * 0.15))
        n_test = max(1, round(len(rows) * 0.15))
        if n_val + n_test >= len(rows):
            n_val, n_test = 1, 1
        for index, row in enumerate(rows):
            if index < n_val:
                assignment[row.duplicate_group] = "val"
            elif index < n_val + n_test:
                assignment[row.duplicate_group] = "test"
            else:
                assignment[row.duplicate_group] = "train"
    out["split"] = out.duplicate_group.map(assignment)
    out["eval_eligible"] = out.category.isin(eligible)
    out["license_status"] = "restricted_unresolved"
    out["annotation_status"] = "provisional_inventory"
    out["review_actor"] = "not_reinspected_this_pass"
    out["human_verified"] = False
    return out


def leakage(train_paths: list[tuple[str, str]], test_paths: list[tuple[str, str]]) -> pd.DataFrame:
    rows = []
    hashed_train = []
    for image_id, path in train_paths:
        value = phash_of(OUTPUT_DIR / path)
        if value:
            hashed_train.append((image_id, path, value, hashlib.sha256((OUTPUT_DIR / path).read_bytes()).hexdigest()))
    for image_id, path in test_paths:
        file_path = OUTPUT_DIR / path
        value = phash_of(file_path)
        digest = hashlib.sha256(file_path.read_bytes()).hexdigest()
        for other_id, other_path, other_hash, other_digest in hashed_train:
            distance = 0 if digest == other_digest else hamming(value, other_hash)
            if digest == other_digest or distance <= 8:
                rows.append({
                    "test_id": image_id,
                    "train_id": other_id,
                    "test_path": path,
                    "train_path": other_path,
                    "sha256_equal": digest == other_digest,
                    "phash_distance": distance,
                })
    return pd.DataFrame(rows)


def main() -> None:
    reviews = review_frame()
    reviews.to_csv(OUTPUT_DIR / "metadata" / "commons_candidate_review.csv", index=False, encoding="utf-8-sig")
    pending = reviews[reviews.decision.eq("needs_confirmation")]
    pending.to_csv(OUTPUT_DIR / "metadata" / "needs_confirmation.csv", index=False, encoding="utf-8-sig")
    confirmation_sheet(reviews)

    earlier = earlier_commons()
    approved = pool_rows(reviews, earlier)
    approved.insert(0, "image_id", [f"IMG_OK_{index:04d}" for index in range(1, len(approved) + 1)])
    approved.to_csv(OUTPUT_DIR / "metadata" / "approved_commons.csv", index=False, encoding="utf-8-sig")

    real_world = approved[approved.decision.eq("accept_real_world")].copy()
    real_world["split"] = "real_world_test"
    real_world["physical_object_id"] = real_world.apply(
        lambda row: row.duplicate_group if isinstance(row.duplicate_group, str) and row.duplicate_group else row.sha256[:12],
        axis=1,
    )
    real_world.to_csv(OUTPUT_DIR / "processed" / "real_world_test.csv", index=False, encoding="utf-8-sig")

    inventory = pd.read_csv(OUTPUT_DIR / "processed" / "restricted_local_index.csv")
    inventory = assign_inventory_splits(inventory)
    object_photos = approved[approved.decision.eq("accept_object")].copy()
    object_photos["image_id"] = object_photos["image_id"]
    object_photos["craft_id"] = object_photos["sha256"].str.slice(0, 12)
    object_photos["image_path"] = object_photos["local_path"]
    object_photos["category_id"] = ""
    object_photos["object_type"] = object_photos["commons_title"].str.replace("File:", "", regex=False)
    object_photos["annotation_status"] = "model_visual_review"
    object_photos["image_quality_status"] = "valid"
    object_photos["license_status"] = object_photos["license_class"]
    object_photos["record_origin"] = "wikimedia_commons"
    object_photos["pool"] = "commons_object"
    object_photos["duplicate_group"] = object_photos["sha256"]
    object_photos["split"] = "train"
    object_photos["eval_eligible"] = False
    object_photos["review_actor"] = ACTOR
    object_photos["human_verified"] = False

    columns = [
        "image_id", "craft_id", "image_path", "category_id", "category", "subcategory_id", "subcategory",
        "object_type", "annotation_status", "image_quality_status", "license_status", "record_origin",
        "pool", "duplicate_group", "split", "eval_eligible", "review_actor", "human_verified",
    ]
    inventory_out = inventory.copy()
    inventory_out["craft_id"] = inventory_out["craft_id"]
    for column in columns:
        if column not in inventory_out.columns:
            inventory_out[column] = pd.NA
        if column not in object_photos.columns:
            object_photos[column] = pd.NA
    final = pd.concat([inventory_out[columns], object_photos[columns]], ignore_index=True)
    # Object photographs stay in train so the held-out inventory test is not mixed with a handful of new classes.
    for name in ("train", "val", "test"):
        part = final[final.split.eq(name)]
        part.to_csv(OUTPUT_DIR / "processed" / f"final_{name}.csv", index=False, encoding="utf-8-sig")

    leaks = leakage(
        [(row.image_id, row.image_path) for row in final.itertuples(index=False)],
        [(row.image_id, row.local_path) for row in real_world.itertuples(index=False)],
    )
    leaks.to_csv(OUTPUT_DIR / "reports" / "duplicate_leakage_report.csv", index=False, encoding="utf-8-sig")

    counts = reviews.decision.value_counts().to_dict()
    by_cat = (
        real_world.groupby("category").physical_object_id.nunique().to_dict()
        if len(real_world) else {}
    )
    split_counts = final.groupby(["split", "category"]).size().unstack(fill_value=0)
    split_counts.to_csv(OUTPUT_DIR / "reports" / "final_split_counts.csv")
    summary = {
        "candidate_images_reviewed": int(len(reviews)),
        "review_actor": ACTOR,
        "human_verified_count": 0,
        "decisions": {key: int(value) for key, value in counts.items()},
        "approved_object_photos": int((approved.decision == "accept_object").sum()),
        "real_world_images": int(len(real_world)),
        "real_world_objects_by_category": {key: int(value) for key, value in by_cat.items()},
        "real_world_target_per_category": 20,
        "inventory_rows_in_final_splits": int(inventory_out.image_id.nunique()),
        "final_train": int((final.split == "train").sum()),
        "final_val": int((final.split == "val").sum()),
        "final_test": int((final.split == "test").sum()),
        "leakage_pairs_train_vs_real_world": int(len(leaks)),
        "needs_confirmation": int(len(pending)),
    }
    (OUTPUT_DIR / "reports" / "final_quality_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
