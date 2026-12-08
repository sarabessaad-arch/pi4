"""
Download more open-license photographs for the five weakest categories.

Wikimedia Commons only. A file is saved only when the title names the craft
and either names Tunisia or comes from a Tunisia-specific Commons category.
New files are needs_review. They are not added to train, val, test, or the
real-world test, and they are not marked human-verified.
"""

from __future__ import annotations

import importlib.util
from pathlib import Path

import pandas as pd
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(r"c:\Users\user\Desktop\dataset")
SPEC = importlib.util.spec_from_file_location("scrape", ROOT / "scripts" / "scrape_commons_enrich.py")
scrape = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(scrape)

PER_CATEGORY = 12
TARGETS = [
    ("pottery_ceramics", "traditional_pottery", [
        ("poterie Sejnane", False),
        ("poterie Guellala", False),
        ("poterie Nabeul", False),
        ("Category:Pottery of Tunisia", True),
    ]),
    ("basketry", "basket", [
        ("couffin Tunisie", False),
        ("vannerie Nabeul", False),
        ("natte alfa Tunisie", False),
        ("panier alfa Tunisie", False),
    ]),
    ("leatherwork", "shoe", [
        ("babouche Tunis", False),
        ("balgha Tunisie", False),
        ("maroquinerie Tunis", False),
        ("cuir souk Tunis", False),
    ]),
    ("metalwork", "copperware", [
        ("dinanderie Tunis", False),
        ("cuivre martelé Tunis", False),
        ("plateau cuivre Tunisie", False),
        ("théière cuivre Tunis", False),
        ("copper Tunis souk", False),
        ("brass Tunisia artisan", False),
    ]),
    ("woodwork", "carved_wood", [
        ("bois olivier Tunisie", False),
        ("sculpture bois Sfax", False),
        ("bois olivier Sfax artisan", False),
        ("moucharabieh Tunis", False),
        ("olive wood Tunisia", False),
        ("wooden bowl Tunisia", False),
    ]),
]
HINTS = {
    "pottery_ceramics": ("poterie", "pottery", "sejnane", "guellala", "ceram", "zellige", "kanoun"),
    "basketry": ("couffin", "vannerie", "panier", "basket", "natte", "alfa", "jonc", "osier"),
    "leatherwork": ("babouche", "balgha", "cuir", "maroquin", "leather", "sandale"),
    "metalwork": ("cuivre", "copper", "dinanderie", "laiton", "plateau", "théière", "theiere", "brass"),
    "woodwork": ("olivier", "olive", "bois", "wood", "sculpture", "moucharabieh", "bowl"),
}


def titles_for(http, query: str, is_category: bool) -> list[str]:
    if is_category:
        return scrape.category_titles(http, query, limit=30)
    return scrape.search_titles(http, query, limit=20)


def main() -> None:
    http = scrape.session()
    seen = scrape.load_seen()
    saved = {key: 0 for key, _, _ in TARGETS}
    batch = []
    for category, subcategory, queries in TARGETS:
        for query, is_category in queries:
            if saved[category] >= PER_CATEGORY:
                break
            found = titles_for(http, query, is_category)
            pages = {page.get("title"): page for page in scrape.imageinfo_batch(http, found)}
            for title in found:
                if saved[category] >= PER_CATEGORY:
                    break
                if title in seen:
                    continue
                seen.add(title)
                text = title.lower()
                if any(word in text for word in scrape.REJECT_HINTS):
                    continue
                if not any(word in text for word in HINTS[category]):
                    continue
                tunisia_tokens = ("tunis", "sejnane", "guellala", "sfax", "nabeul", "djerba", "kairouan", "lamta", "sousse", "mahdia")
                if not is_category and not any(token in text for token in tunisia_tokens):
                    continue
                page = pages.get(title) or {}
                info = (page.get("imageinfo") or [{}])[0]
                meta = info.get("extmetadata") or {}
                short = scrape.meta_value(meta, "LicenseShortName")
                lic = scrape.license_class(short)
                row = {
                    "retrieved": scrape.TODAY,
                    "query": f"weak:{query}",
                    "commons_title": title,
                    "source_page": info.get("descriptionurl"),
                    "creator": scrape.meta_value(meta, "Artist")[:300],
                    "license_short_name": short,
                    "license_class": lic,
                    "proposed_category": category,
                    "proposed_subcategory": subcategory,
                    "original_url": info.get("url"),
                    "annotation_status": "needs_review",
                    "human_verified": False,
                    "review_actor": "",
                }
                if not lic or not str(info.get("mime", "")).startswith("image/"):
                    row.update({"outcome": "skipped_license" if not lic else "skipped_not_still_image", "detail": short or info.get("mime")})
                else:
                    try:
                        row.update(scrape.save_thumb(http, info))
                        row["detail"] = "weak-category candidate; not human-verified; not added to a split"
                        if row.get("outcome") == "downloaded":
                            saved[category] += 1
                    except Exception as exc:  # noqa: BLE001
                        row.update({"outcome": "thumbnail_error", "detail": str(exc)[:240]})
                batch.append(row)
    if batch:
        scrape.append_log(batch)
    log = pd.read_csv(scrape.LOG_CSV)
    fresh = log[log["query"].astype(str).str.startswith("weak:") & log.outcome.eq("downloaded")].drop_duplicates("sha256")
    out = scrape.OUTPUT_DIR / "processed" / "weak_category_candidates.csv"
    fresh.to_csv(out, index=False, encoding="utf-8-sig")
    write_sheets(fresh)
    print("saved", saved, "total", len(fresh))


def write_sheets(frame: pd.DataFrame) -> None:
    folder = scrape.OUTPUT_DIR / "reports" / "contact_sheets"
    folder.mkdir(parents=True, exist_ok=True)
    if frame.empty:
        return
    cols, rows = 4, 3
    cell_w, cell_h, thumb = 360, 300, 250
    font = ImageFont.load_default()
    frame = frame.reset_index(drop=True)
    pages = (len(frame) + cols * rows - 1) // (cols * rows)
    index_rows = []
    for page in range(pages):
        sheet = Image.new("RGB", (cols * cell_w, rows * cell_h), (232, 244, 236))
        draw = ImageDraw.Draw(sheet)
        chunk = frame.iloc[page * cols * rows:(page + 1) * cols * rows]
        for i, row in enumerate(chunk.itertuples(index=False)):
            r, c = divmod(i, cols)
            x, y = c * cell_w, r * cell_h
            number = page * cols * rows + i
            try:
                image = Image.open(scrape.OUTPUT_DIR / row.local_path).convert("RGB")
                image.thumbnail((thumb, thumb))
                sheet.paste(image, (x + 8, y + 8))
            except Exception:
                pass
            draw.rectangle((x, y + cell_h - 42, x + cell_w, y + cell_h), fill=(255, 255, 255))
            draw.text((x + 6, y + cell_h - 38), f"W{number:03d} {row.proposed_category}", fill=(0, 0, 0), font=font)
            draw.text((x + 6, y + cell_h - 22), str(row.commons_title).replace("File:", "")[:42], fill=(40, 40, 40), font=font)
            index_rows.append({"sheet_index": number, "sha256": row.sha256, "local_path": row.local_path, "commons_title": row.commons_title, "proposed_category": row.proposed_category})
        sheet.save(folder / f"weak_candidates_{page + 1:02d}.jpg", quality=85)
    pd.DataFrame(index_rows).to_csv(folder / "weak_candidates_index.csv", index=False, encoding="utf-8-sig")


if __name__ == "__main__":
    main()
