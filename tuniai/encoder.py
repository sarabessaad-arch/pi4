"""SigLIP 2: one model that places photos and (French/English/Arabic) text in the same space."""
from functools import lru_cache

import numpy as np
import torch
from PIL import Image, ImageOps

from .config import ENCODER


@lru_cache(maxsize=1)
def _model():
    from transformers import AutoModel, AutoProcessor
    device = "cuda" if torch.cuda.is_available() else "cpu"
    dtype = torch.float16 if device == "cuda" else torch.float32
    return AutoModel.from_pretrained(ENCODER, torch_dtype=dtype).to(device).eval(), AutoProcessor.from_pretrained(ENCODER)


def open_image(source) -> Image.Image:
    """Open an image upright (phone photos carry an EXIF rotation) as RGB."""
    return ImageOps.exif_transpose(Image.open(source)).convert("RGB")


def _unit(x: torch.Tensor) -> np.ndarray:
    x = x.float()
    return (x / x.norm(dim=-1, keepdim=True)).cpu().numpy()


@torch.no_grad()
def embed_images(images, batch=32) -> np.ndarray:
    """`images`: PIL images or paths. Returns L2-normalised vectors."""
    model, proc = _model()
    out = []
    for i in range(0, len(images), batch):
        chunk = [im if isinstance(im, Image.Image) else open_image(im) for im in images[i:i + batch]]
        px = proc(images=chunk, return_tensors="pt")["pixel_values"].to(model.device, model.dtype)
        out.append(_unit(model.get_image_features(pixel_values=px)))
    return np.concatenate(out)


@torch.no_grad()
def embed_texts(texts, batch=64) -> np.ndarray:
    model, proc = _model()
    out = []
    for i in range(0, len(texts), batch):
        # SigLIP 2 was trained on lower-cased text padded to 64 tokens.
        tok = proc(text=[t.lower() for t in texts[i:i + batch]], padding="max_length", max_length=64,
                   truncation=True, return_tensors="pt")
        out.append(_unit(model.get_text_features(input_ids=tok["input_ids"].to(model.device))))
    return np.concatenate(out)
