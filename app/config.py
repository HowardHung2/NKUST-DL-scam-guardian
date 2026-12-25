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
ASR_ENGINE = os.getenv("ASR_ENGINE", "local")
LOCAL_WHISPER_MODEL = os.getenv("LOCAL_WHISPER_MODEL", "mlx-community/whisper-large-v3-turbo")
TTS_VOICE = os.getenv("TTS_VOICE", "zh-TW-HsiaoChenNeural")
CACHE_PATH = ROOT / os.getenv("CACHE_PATH", "data/cache.sqlite")
