"""Read a screenshot of an SMS, LINE chat or e-mail with Gemini (vision LLM).

The model only *reads*: it returns the visible text, the sender and every link,
phone number and account number. Judging stays with the shared core (rules +
165 matches + LLM judge), so screenshots, calls and voice messages are judged
the same way.
"""

from __future__ import annotations

import json
import time
from dataclasses import dataclass, field

from app import cache
from app.config import GEMINI_API_KEY, VISION_MODEL

PROMPT = """這是一張手機訊息、LINE 對話或電子郵件的截圖。請只「讀出」內容，不要判斷是不是詐騙。
- channel：sms、line、email、social 或 other
- sender：畫面上的寄件者名稱、號碼或 Email（看不到就留空）
- text：畫面上所有訊息文字，依閱讀順序逐字抄寫；氣泡寬度造成的自動換行要接回同一行（網址被拆開也要接回），只在真正的段落或不同訊息之間換行
- urls：畫面上出現的所有網址（逐字）
- phones：畫面上出現的電話號碼"""

SCHEMA = {
    "type": "object",
    "properties": {
        "channel": {"type": "string", "enum": ["sms", "line", "email", "social", "other"]},
        "sender": {"type": "string"},
        "text": {"type": "string"},
        "urls": {"type": "array", "items": {"type": "string"}},
        "phones": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["channel", "sender", "text", "urls", "phones"],
}


@dataclass
class ScreenRead:
    channel: str
    sender: str
    text: str
    urls: list[str] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    latency_ms: int = 0
    cached: bool = False

    def as_text(self) -> str:
        """What the judging core reads: sender line + body (+ links it may have missed)."""
        parts = [f"寄件者：{self.sender}" if self.sender else "", self.text]
        missing = [u for u in self.urls if u not in self.text]
        if missing:
            parts.append("連結：" + " ".join(missing))
        return "\n".join(p for p in parts if p)


MULTI_NOTE = """
這 {n} 張截圖是「同一則」訊息或電子郵件往下捲動的連續畫面，已依順序排好。
請把它們當成一則內容合併抄寫：上下兩張重疊的部分只寫一次，不要重複。"""


def read_screenshot(image: bytes, mime_type: str = "image/png") -> ScreenRead:
    return read_screenshots([(image, mime_type)])


def read_screenshots(images: list[tuple[bytes, str]]) -> ScreenRead:
    """Read one message from 1-6 screenshots in a single model call."""
    if not images:
        raise ValueError("no image")
    if len(images) == 1:  # same key as before, so earlier cached reads still count
        key = cache.make_key("vision-v2", VISION_MODEL, cache.make_key(images[0][0].hex()))
    else:
        key = cache.make_key("vision-multi-v1", VISION_MODEL, *(cache.make_key(b.hex()) for b, _ in images))
    hit = cache.get(key)
    if hit:
        return ScreenRead(**{**hit, "cached": True})
    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")
    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    t0 = time.perf_counter()
    resp = client.models.generate_content(
        model=VISION_MODEL,
        contents=[*(types.Part.from_bytes(data=b, mime_type=m) for b, m in images),
                  PROMPT + (MULTI_NOTE.format(n=len(images)) if len(images) > 1 else "")],
        config=types.GenerateContentConfig(
            temperature=0, response_mime_type="application/json",
            response_json_schema=SCHEMA, max_output_tokens=1500 * min(len(images), 3),
            # Reading text needs no reasoning: minimal thinking is faster and cheaper.
            thinking_config=types.ThinkingConfig(thinking_level="minimal"),
        ),
    )
    latency = int((time.perf_counter() - t0) * 1000)
    um = resp.usage_metadata
    cache.log_usage(VISION_MODEL, "vision", um.prompt_token_count or 0,
                    (um.candidates_token_count or 0) + (getattr(um, "thoughts_token_count", 0) or 0), latency)
    d = json.loads(resp.text)
    r = ScreenRead(d["channel"], d.get("sender", ""), d.get("text", ""), d.get("urls", []),
                   d.get("phones", []), latency)
    cache.put(key, {k: v for k, v in r.__dict__.items() if k != "cached"})
    return r
