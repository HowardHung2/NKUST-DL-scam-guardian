"""FastAPI server: three inputs, one verdict, spoken back.

Run: uv run uvicorn app.main:app --port 8000
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import pipeline, tts
from app.retriever import corpus_info

STATIC = Path(__file__).resolve().parent.parent / "static"
MAX_UPLOAD = 20 * 1024 * 1024

app = FastAPI(title="Scam Guardian 防詐守門員")


class TextIn(BaseModel):
    text: str
    use_llm: bool = True


class SpeakIn(BaseModel):
    text: str


async def _read(file: UploadFile) -> bytes:
    data = await file.read()
    if not data:
        raise HTTPException(400, "empty file")
    if len(data) > MAX_UPLOAD:
        raise HTTPException(413, "file too large (max 20 MB)")
    return data


@app.get("/api/health")
def health() -> dict:
    return {"ok": True, "knowledge": corpus_info()}


@app.post("/api/analyze/text")
async def analyze_text(body: TextIn) -> dict:
    if not body.text.strip():
        raise HTTPException(400, "text is empty")
    out = await run_in_threadpool(pipeline.analyze, body.text, "text", body.use_llm)
    out["speech"] = tts.speech_text(out["verdict"])
    return out


@app.post("/api/analyze/audio")
async def analyze_audio(file: UploadFile = File(...)) -> dict:
    data = await _read(file)
    try:
        out = await run_in_threadpool(pipeline.analyze_audio, data, "voice")
    except Exception as e:  # undecodable audio
        raise HTTPException(400, f"could not read this audio file: {e}") from e
    out["speech"] = tts.speech_text(out["verdict"])
    return out


@app.post("/api/analyze/image")
async def analyze_image(file: UploadFile = File(...)) -> dict:
    data = await _read(file)
    mime = file.content_type or "image/png"
    if not mime.startswith("image/"):
        raise HTTPException(400, "please upload an image (PNG or JPG)")
    out = await run_in_threadpool(pipeline.analyze_image, data, mime)
    out["speech"] = tts.speech_text(out["verdict"])
    return out


@app.post("/api/speak")
async def speak(body: SpeakIn) -> Response:
    audio = await run_in_threadpool(tts.synthesize, body.text[:400])
    return Response(audio, media_type="audio/mpeg")


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")
