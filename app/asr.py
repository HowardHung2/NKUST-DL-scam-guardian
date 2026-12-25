"""Speech to text.

- "local": mlx-whisper large-v3-turbo on Apple Silicon. Free, nothing leaves the
  computer (good for private family calls).
- "gemini": Gemini transcription in the cloud, for comparison in the results.

Audio files are decoded with PyAV (bundled FFmpeg libraries), so no system
ffmpeg is needed. LINE voice messages (.m4a), browser recordings (.webm) and
.mp3/.wav all work.
"""

from __future__ import annotations

import io
import time
from dataclasses import dataclass

import numpy as np

from app import cache
from app.config import ASR_ENGINE, GEMINI_API_KEY, LIVE_ASR_MODELS, LOCAL_WHISPER_MODEL, TRANSCRIBE_MODEL

SAMPLE_RATE = 16_000

# Whisper's "initial prompt" nudges it toward Traditional Chinese and toward the
# words scam calls use, so 「監管帳戶」 is not heard as a homophone.
WHISPER_PROMPT = "以下是台灣的電話對話，使用繁體中文。檢察官、監管帳戶、偵查不公開、匯款、驗證碼、LINE。"


@dataclass
class Transcript:
    text: str
    engine: str
    duration_s: float
    latency_ms: int
    segments: list[dict]


def decode_audio(data: bytes) -> np.ndarray:
    """Any audio container -> mono float32 at 16 kHz."""
    import av

    out = []
    with av.open(io.BytesIO(data)) as container:
        resampler = av.AudioResampler(format="flt", layout="mono", rate=SAMPLE_RATE)
        for frame in container.decode(audio=0):
            for f in resampler.resample(frame):
                out.append(f.to_ndarray().reshape(-1))
        for f in resampler.resample(None):
            out.append(f.to_ndarray().reshape(-1))
    return np.concatenate(out).astype(np.float32) if out else np.zeros(0, np.float32)


def transcribe_array(audio: np.ndarray, engine: str | None = None) -> Transcript:
    engine = engine or ASR_ENGINE
    duration = len(audio) / SAMPLE_RATE
    if engine == "gemini":
        return _gemini(_to_wav(audio), duration)
    if engine == "gemini-live":
        # Each model has its own per-minute quota (gemini-3.5-transcribe: 10/min on
        # Tier 1), so a long call falls through the list, and finally to local Whisper.
        wav = _to_wav(audio)
        for model in LIVE_ASR_MODELS:
            try:
                return _gemini(wav, duration, model)
            except Exception as e:  # noqa: BLE001 - quota (429) or model errors
                last = e
        print(f"cloud ASR failed ({last}); falling back to local Whisper")
        engine = "local"
    import mlx_whisper

    t0 = time.perf_counter()
    r = mlx_whisper.transcribe(
        audio,
        path_or_hf_repo=LOCAL_WHISPER_MODEL,
        language="zh",
        initial_prompt=WHISPER_PROMPT,
        condition_on_previous_text=False,  # stops Whisper repeating itself on silence
        temperature=0.0,
    )
    latency = int((time.perf_counter() - t0) * 1000)
    segs = [{"start": round(s["start"], 2), "end": round(s["end"], 2), "text": s["text"].strip()}
            for s in r.get("segments", []) if s["text"].strip()]
    text = "".join(s["text"] if s["text"][-1:] in "，。！？,.!?" else s["text"] + "。" for s in segs)
    return Transcript(text, "local-whisper", round(duration, 2), latency, segs)


def transcribe_bytes(data: bytes, engine: str | None = None) -> Transcript:
    return transcribe_array(decode_audio(data), engine)


def _to_wav(audio: np.ndarray) -> bytes:
    import wave

    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    buf = io.BytesIO()
    with wave.open(buf, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes(pcm)
    return buf.getvalue()


def _gemini(wav: bytes, duration: float, model: str | None = None) -> Transcript:
    model = model or TRANSCRIBE_MODEL
    key = cache.make_key("asr-v1", model, cache.make_key(wav.hex()))
    hit = cache.get(key)
    if hit:
        return Transcript(**hit)
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")
    from google import genai
    from google.genai import types

    # the transcribe models are only served on v1beta
    client = genai.Client(api_key=GEMINI_API_KEY, http_options=types.HttpOptions(api_version="v1beta"))
    t0 = time.perf_counter()
    resp = client.models.generate_content(
        model=model,
        contents=[types.Part.from_bytes(data=wav, mime_type="audio/wav"),
                  "逐字轉錄這段音訊，使用繁體中文與台灣用語，只輸出逐字稿。沒有人說話就輸出空白。"],
    )
    latency = int((time.perf_counter() - t0) * 1000)
    um = resp.usage_metadata
    cache.log_usage(model, "asr", um.prompt_token_count or 0, um.candidates_token_count or 0, latency)
    t = Transcript((resp.text or "").strip(), model, round(duration, 2), latency, [])
    cache.put(key, t.__dict__)
    return t
