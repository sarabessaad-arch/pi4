"""Local web app:  python -m uvicorn tuniai.app:app --port 8000

Keep it on this computer. It shows reference photos whose redistribution rights are not cleared.
"""
import io
from functools import lru_cache
from pathlib import Path
from typing import Literal

from fastapi import FastAPI, File, Form, HTTPException, UploadFile
from fastapi.responses import FileResponse
from PIL import UnidentifiedImageError

from .config import DATASET
from .encoder import open_image
from .engine import Engine

app = FastAPI(title="TuniAI Handicrafts")
MAX_BYTES = 15_000_000


@lru_cache(maxsize=1)
def engine() -> Engine:
    return Engine()


def read(upload: UploadFile) -> io.BytesIO:
    data = upload.file.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES:
        raise HTTPException(413, "File is larger than 15 MB.")
    return io.BytesIO(data)


@app.post("/api/ask")
def ask(photo: UploadFile | None = File(None), audio: UploadFile | None = File(None), text: str = Form(""),
        lang: Literal["en", "fr", "ar"] = Form("en")):
    image, heard = None, None
    if photo is not None and photo.filename:
        try:
            image = open_image(read(photo))
        except (UnidentifiedImageError, OSError):
            raise HTTPException(400, "This file is not a readable image.")
    if audio is not None and audio.filename:
        from .voice import transcribe
        try:
            words, language = transcribe(read(audio), lang)
        except Exception as exc:  # the audio decoder raises many different types
            raise HTTPException(400, "This recording could not be read.") from exc
        heard = dict(text=words, language=language)
        text = f"{text} {words}".strip()
    if image is None and not text.strip():
        raise HTTPException(400, "No speech was heard." if heard else "Add a photo, some text or a recording.")
    return dict(engine().answer(image, text.strip()[:500]), heard=heard)


@app.get("/api/reference/{image_id}")
def reference(image_id: str):
    record = next((r for r in engine().records if r["id"] == image_id), None)
    if record is None:
        raise HTTPException(404)
    return FileResponse(DATASET / record["image"])


@app.get("/")
def home():
    return FileResponse(Path(__file__).parent / "static" / "index.html")
