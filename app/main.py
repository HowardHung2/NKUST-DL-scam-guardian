"""FastAPI server: three inputs, one verdict, spoken back.

Run: uv run uvicorn app.main:app --port 8000
"""

from __future__ import annotations

from pathlib import Path

import asyncio
import json

from fastapi import FastAPI, File, HTTPException, UploadFile, WebSocket, WebSocketDisconnect
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from app import live, pipeline, tts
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


@app.websocket("/ws/live")
async def ws_live(ws: WebSocket) -> None:
    """Live call listening.

    Client -> server: binary frames of 16 kHz mono Int16 PCM; text {"type":"stop"} to end.
    Server -> client: JSON events "transcript", "risk", and "done" with a summary.
    """
    await ws.accept()
    sess = live.LiveSession()
    stopped = asyncio.Event()

    async def receive() -> None:
        try:
            while True:
                msg = await ws.receive()
                if msg.get("bytes"):
                    sess.add_pcm16(msg["bytes"])
                elif msg.get("text"):
                    if json.loads(msg["text"]).get("type") == "stop":
                        break
                elif msg.get("type") == "websocket.disconnect":
                    break
        except (WebSocketDisconnect, RuntimeError):
            pass
        stopped.set()

    receiver = asyncio.create_task(receive())
    try:
        while True:
            flush = stopped.is_set()
            cut = sess.pop_utterance(flush=flush)
            if cut is None:
                if flush:
                    break
                await asyncio.sleep(0.15)
                continue
            for event in await live.process_utterance(sess, *cut):
                await ws.send_json(event)
        await ws.send_json({"type": "done", "transcript": sess.transcript, "verdict": sess.best,
                            "first_red_s": sess.first_red_s, "first_yellow_s": sess.first_yellow_s,
                            "audio_s": round(sess.consumed_s, 1), "llm_calls": sess.llm_calls})
    except (WebSocketDisconnect, RuntimeError):
        pass
    finally:
        receiver.cancel()
        try:
            await ws.close()
        except RuntimeError:
            pass


if STATIC.exists():
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC / "index.html")
