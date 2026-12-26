"""Speak the verdict with edge-tts (free, synthetic voice: say so in the demo video)."""

from __future__ import annotations

import asyncio

from app.config import TTS_VOICE

LEVEL_OPENING = {"red": "注意！這很可能是詐騙。", "yellow": "請小心，有可疑的地方。", "green": "目前看起來沒問題。"}
LEVEL_OPENING_EN = {"red": "Warning! This is very likely a scam. ", "yellow": "Be careful, something looks suspicious. ",
                    "green": "This looks fine. "}
EN_VOICE = "en-US-AvaNeural"


def speech_text(verdict: dict, lang: str = "zh") -> str:
    """Short and slow-friendly: the opening, then the plain-language advice."""
    msg = verdict.get("elder_message", "").strip()
    if lang == "en":
        tail = " If you are not sure, call the 165 anti-fraud hotline." if verdict.get("level") != "green" else ""
        return f"{LEVEL_OPENING_EN.get(verdict.get('level', ''), '')}{msg}{tail}"
    opening = LEVEL_OPENING.get(verdict.get("level", ""), "")
    if msg.startswith(("這是詐騙", "這很可能是詐騙", "注意")):
        opening = ""
    tail = "如果不確定，可以打一六五反詐騙專線問問看。" if verdict.get("level") != "green" else ""
    return f"{opening}{msg}{tail}"


async def _synth(text: str, voice: str, rate: str) -> bytes:
    import edge_tts

    audio = bytearray()
    async for chunk in edge_tts.Communicate(text, voice, rate=rate).stream():
        if chunk["type"] == "audio":
            audio.extend(chunk["data"])
    return bytes(audio)


def synthesize(text: str, voice: str | None = None, rate: str = "-10%", retries: int = 3,
               timeout_s: float = 15.0) -> bytes:
    """MP3 bytes. Slightly slower than normal for older listeners; retries
    because the free service sometimes drops a connection."""
    last: Exception | None = None
    for _ in range(retries):
        try:
            # the free service can hang without closing: never wait forever
            data = asyncio.run(asyncio.wait_for(_synth(text, voice or TTS_VOICE, rate), timeout_s))
            if data:
                return data
        except Exception as e:  # noqa: BLE001 - edge-tts raises several types
            last = e
    raise RuntimeError(f"TTS failed: {last}")
