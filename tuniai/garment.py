"""Isolate clothing in photos of people, so costume matching ignores the face, pose and background."""
from functools import lru_cache

import numpy as np
from PIL import Image
from scipy import ndimage

PARSER = "mattmdjaga/segformer_b2_clothes"
CLOTHES = [1, 4, 5, 6, 7, 8, 17]  # hat, upper clothes, skirt, trousers, dress, belt, scarf
ARMS = [14, 15]                   # kept in the crop: wide sleeves are often parsed as arms
BODY = [2, 11, 12, 13, 14, 15]    # hair, face, legs, arms


@lru_cache(maxsize=1)
def _model():
    import torch
    from transformers import AutoImageProcessor, AutoModelForSemanticSegmentation
    device = "cuda" if torch.cuda.is_available() else "cpu"
    return AutoImageProcessor.from_pretrained(PARSER), AutoModelForSemanticSegmentation.from_pretrained(PARSER).to(device).eval()


def isolate(image: Image.Image) -> Image.Image | None:
    """The worn garment on plain grey, cropped. None when no dressed person is visible."""
    import torch
    proc, model = _model()
    with torch.no_grad():
        logits = model(**proc(images=image, return_tensors="pt").to(model.device)).logits
    labels = logits.argmax(1)[0].cpu().numpy()
    clothes, body = np.isin(labels, CLOTHES), np.isin(labels, BODY)
    if clothes.mean() < .08 or body.mean() < .005:
        return None
    keep, _ = ndimage.label(clothes | np.isin(labels, ARMS))
    sizes = np.bincount(keep.ravel())[1:]
    keep = np.isin(keep, 1 + np.flatnonzero(sizes >= .05 * sizes.max()))  # drop stray specks
    mask = Image.fromarray((keep * 255).astype("uint8")).resize(image.size, Image.BILINEAR).point(lambda v: 255 * (v > 127))
    out = Image.composite(image, Image.new("RGB", image.size, (128, 128, 128)), mask)
    return out.crop(mask.getbbox())
