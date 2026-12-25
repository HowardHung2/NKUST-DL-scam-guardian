"""The shared path: every input becomes text, then the same three layers judge it."""

from __future__ import annotations

import time
from dataclasses import asdict

from app.judge import fuse, llm_judge
from app.retriever import search
from app.rules import analyze_text


def analyze(text: str, source: str = "text", use_llm: bool = True) -> dict:
    t0 = time.perf_counter()
    rule = analyze_text(text)
    matches = search(rule.text)
    llm = llm_judge(rule.text, rule, source, matches) if use_llm and rule.text else None
    final = fuse(rule, llm, matches)
    return {
        "source": source,
        "text": rule.text,
        "verdict": final.to_dict(),
        "layers": {
            "rules": {"score": rule.score, "level": rule.level, "tactics": rule.tactic_names,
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


def analyze_audio(data: bytes, source: str = "voice", engine: str | None = None) -> dict:
    from app.asr import transcribe_bytes

    tr = transcribe_bytes(data, engine)
    out = analyze(tr.text, source)
    out["transcript"] = {"engine": tr.engine, "duration_s": tr.duration_s,
                         "latency_ms": tr.latency_ms, "segments": tr.segments}
    out["timing_ms"]["asr"] = tr.latency_ms
    return out


def analyze_image(data: bytes, mime_type: str) -> dict:
    from app.vision import read_screenshot

    sr = read_screenshot(data, mime_type)
    out = analyze(sr.as_text(), "image")
    out["screen"] = {"channel": sr.channel, "sender": sr.sender, "urls": sr.urls,
                     "phones": sr.phones, "latency_ms": sr.latency_ms, "cached": sr.cached}
    out["timing_ms"]["vision"] = sr.latency_ms
    return out
