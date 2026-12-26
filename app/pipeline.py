"""The shared path: every input becomes text, then the same three layers judge it."""

from __future__ import annotations

import logging
import time
from dataclasses import asdict

from app.judge import fuse, llm_judge
from app.retriever import search
from app.rules import TACTIC_EN, analyze_text

log = logging.getLogger(__name__)


def analyze(text: str, source: str = "text", use_llm: bool = True, lang: str = "zh") -> dict:
    t0 = time.perf_counter()
    rule = analyze_text(text)
    matches = search(rule.text)
    llm = None
    if use_llm and rule.text:
        try:
            llm = llm_judge(rule.text, rule, source, matches, lang=lang)
        except Exception as e:  # noqa: BLE001 - no key, no network or no quota: rules and 165 matching still answer
            log.warning("LLM judge unavailable, answering with L1 + L2 only: %s", e)
    final = fuse(rule, llm, matches, lang=lang)
    return {
        "source": source,
        "text": rule.text,
        "verdict": final.to_dict(),
        "layers": {
            "rules": {"score": rule.score, "level": rule.level, "tactics": rule.tactic_names,
                      "tactics_en": [TACTIC_EN.get(t, t) for t in rule.tactics],
                      "signals": rule.signals,
                      "evidence": [asdict(e) for e in rule.evidence],
                      "urls": [asdict(u) for u in rule.urls],
                      "phones": rule.phones, "accounts": rule.accounts},
            "official_matches": final.official_matches,
            "llm": None if llm is None else {"score": llm.score, "level": llm.level,
                                             "cached": llm.cached, "latency_ms": llm.latency_ms},
        },
        "timing_ms": {"total": int((time.perf_counter() - t0) * 1000)},
    }


def analyze_audio(data: bytes, source: str = "voice", engine: str | None = None, lang: str = "zh") -> dict:
    from app.asr import transcribe_bytes

    tr = transcribe_bytes(data, engine)
    out = analyze(tr.text, source, lang=lang)
    out["transcript"] = {"engine": tr.engine, "duration_s": tr.duration_s,
                         "latency_ms": tr.latency_ms, "segments": tr.segments}
    out["timing_ms"]["asr"] = tr.latency_ms
    return out


def analyze_images(images: list[tuple[bytes, str]], lang: str = "zh") -> dict:
    """One message shown in one or more screenshots (a long e-mail scrolled
    across 2-3 pictures): read them together in order, then judge once."""
    from app.vision import read_screenshots

    sr = read_screenshots(images)
    out = analyze(sr.as_text(), "image", lang=lang)
    out["screen"] = {"channel": sr.channel, "sender": sr.sender, "urls": sr.urls, "pages": len(images),
                     "phones": sr.phones, "latency_ms": sr.latency_ms, "cached": sr.cached}
    out["timing_ms"]["vision"] = sr.latency_ms
    return out


def analyze_image(data: bytes, mime_type: str, lang: str = "zh") -> dict:
    return analyze_images([(data, mime_type)], lang)
