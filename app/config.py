"""Settings from .env (never commit .env)."""

from __future__ import annotations

import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
JUDGE_MODEL = os.getenv("GEMINI_JUDGE_MODEL", "gemini-3.5-flash-lite")
VISION_MODEL = os.getenv("GEMINI_VISION_MODEL", "gemini-3.5-flash")
EMBEDDING_MODEL = os.getenv("GEMINI_EMBEDDING_MODEL", "gemini-embedding-001")
TRANSCRIBE_MODEL = os.getenv("GEMINI_TRANSCRIBE_MODEL", "gemini-3.5-transcribe")
ASR_ENGINE = os.getenv("ASR_ENGINE", "gemini-live")
# Live calls need ~1 s per chunk; on an 8 GB laptop local Whisper takes 7-10 s, so live uses the cloud.
LIVE_ASR_ENGINE = os.getenv("LIVE_ASR_ENGINE", "gemini-live")
LIVE_ASR_MODELS = [m.strip() for m in os.getenv(
    "LIVE_ASR_MODELS", "gemini-3.5-flash-lite,gemini-3.5-transcribe").split(",") if m.strip()]
LOCAL_WHISPER_MODEL = os.getenv("LOCAL_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")
TTS_VOICE = os.getenv("TTS_VOICE", "zh-TW-HsiaoChenNeural")
CACHE_PATH = ROOT / os.getenv("CACHE_PATH", "data/cache.sqlite")
