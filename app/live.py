"""Live call listening: audio streams in, the risk light updates every few seconds.

The browser sends 16 kHz mono Int16 PCM over a WebSocket. This module:
1. cuts the stream into utterances with a simple energy VAD (cut at a pause
   after >= 2 s, or at 6 s at most), so words are not cut in half;
2. transcribes each utterance with local Whisper (one at a time: one model);
3. runs layer 1 rules and layer 2 matching on the whole transcript so far, at
   once (milliseconds);
4. asks the LLM (layer 3) again when two new utterances arrived or the rule
   level went up, so a 1-minute call costs only a handful of cheap calls;
5. keeps the risk level from going down (a light that flickers red/green is
   worse than no light), and reports the audio second of the first red light:
   time-to-warning.
"""

from __future__ import annotations

import asyncio
import re
import time
from dataclasses import dataclass, field

import numpy as np

from app.asr import SAMPLE_RATE, transcribe_array
from app.config import LIVE_ASR_ENGINE
from app.judge import fuse, llm_judge
from app.retriever import search
from app.rules import analyze_text, level_for, normalize

FRAME = int(0.03 * SAMPLE_RATE)  # 30 ms analysis frames
MIN_UTT_S, MAX_UTT_S, PAUSE_S = 2.0, 6.0, 0.45
SPEECH_RMS = 0.012  # frames above this count as speech

# Phrases Whisper invents on silence or noise (YouTube-style endings).
HALLUCINATIONS = re.compile(r"(字幕|訂閱|點讚|謝謝(大家)?(收看|觀看)|請不吝|明鏡與點點|Amara)")

_asr_lock = asyncio.Lock()  # one utterance at a time keeps the transcript in order
LEVEL_RANK = {"green": 0, "yellow": 1, "red": 2}


@dataclass
class LiveSession:
    buf: np.ndarray = field(default_factory=lambda: np.zeros(0, np.float32))
    consumed_s: float = 0.0  # audio seconds already cut off the front of buf
    utterances: list[dict] = field(default_factory=list)
    best: dict | None = None  # highest verdict so far
    first_red_s: float | None = None
    first_yellow_s: float | None = None
    llm_calls: int = 0
    utt_since_llm: int = 0
    last_rule_level: str = "green"
    lang: str = "zh"  # language of the explanation (website zh / en)

    # ---- audio in -------------------------------------------------------
    def add_pcm16(self, data: bytes) -> None:
        pcm = np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0
        self.buf = np.concatenate([self.buf, pcm])

    def pop_utterance(self, flush: bool = False) -> tuple[np.ndarray, float, float] | None:
        """Cut the next utterance off the buffer, or None if not ready."""
        n = len(self.buf)
        if n < MIN_UTT_S * SAMPLE_RATE and not (flush and n > 0.5 * SAMPLE_RATE):
            return None
        frames = n // FRAME
        rms = np.sqrt(np.mean(self.buf[: frames * FRAME].reshape(frames, FRAME) ** 2, axis=1))
        speech = rms > SPEECH_RMS
        cut = None
        pause_frames = int(PAUSE_S / 0.03)
        min_frames = int(MIN_UTT_S / 0.03)
        silent_run = 0
        for i in range(frames):
            silent_run = 0 if speech[i] else silent_run + 1
            if i >= min_frames and silent_run >= pause_frames and speech[: i].any():
                cut = (i - silent_run // 2) * FRAME
                break
        if cut is None and n >= MAX_UTT_S * SAMPLE_RATE:
            # no pause: cut at the quietest frame in the last second of the window
            lo, hi = int((MAX_UTT_S - 1) / 0.03), int(MAX_UTT_S / 0.03)
            cut = (lo + int(np.argmin(rms[lo:hi]))) * FRAME
        if cut is None and flush:
            cut = n
        if cut is None:
            return None
        utt, self.buf = self.buf[:cut], self.buf[cut:]
        start = self.consumed_s
        self.consumed_s += cut / SAMPLE_RATE
        return utt, start, self.consumed_s

    # ---- text -----------------------------------------------------------
    @property
    def transcript(self) -> str:
        return "".join(u["text"] for u in self.utterances)


async def process_utterance(sess: LiveSession, utt: np.ndarray, start: float, end: float,
                            use_llm: bool = True) -> list[dict]:
    """Transcribe one utterance and return the events to send to the browser."""
    events: list[dict] = []
    rms = float(np.sqrt(np.mean(utt ** 2))) if len(utt) else 0.0
    if rms < SPEECH_RMS * 0.8:
        return events  # silence: Whisper would only make things up

    try:
        async with _asr_lock:
            tr = await asyncio.to_thread(transcribe_array, utt, LIVE_ASR_ENGINE)
    except Exception as e:  # noqa: BLE001 - keep listening even if one chunk fails
        return [{"type": "error", "message": f"這一段沒有聽清楚：{e}"[:200]}]
    text = normalize(tr.text)
    if not text or HALLUCINATIONS.search(text):
        return events
    sess.utterances.append({"start": round(start, 1), "end": round(end, 1), "text": text})
    events.append({"type": "transcript", "start": round(start, 1), "end": round(end, 1),
                   "text": text, "asr_ms": tr.latency_ms})

    rule = analyze_text(sess.transcript)
    matches = search(rule.text)
    sess.utt_since_llm += 1
    rose = LEVEL_RANK[rule.level] > LEVEL_RANK[sess.last_rule_level]
    sess.last_rule_level = rule.level

    llm = None
    if use_llm and (sess.utt_since_llm >= 2 or rose or sess.llm_calls == 0):
        t0 = time.perf_counter()
        try:
            llm = await asyncio.to_thread(llm_judge, rule.text, rule, "call", matches, True, sess.lang)
            sess.llm_calls += 0 if llm.cached else 1
            sess.utt_since_llm = 0
        except Exception as e:  # noqa: BLE001 - rules and 165 matching still work
            events.append({"type": "error", "message": f"AI 判斷暫時失敗，先用規則判斷：{e}"[:200]})
        llm_ms = int((time.perf_counter() - t0) * 1000)
    else:
        llm_ms = 0

    verdict = fuse(rule, llm, matches, lang=sess.lang).to_dict()
    if llm is None and sess.best and sess.best.get("llm_score") is not None:
        # keep the last LLM explanation; let the fresh rule score push it up only
        prev = sess.best
        score = max(prev["score"], rule.score)
        verdict = {**prev, "score": score, "level": level_for(score), "rule_score": rule.score,
                   "official_matches": verdict["official_matches"], "url_reasons": verdict["url_reasons"],
                   "sources": verdict["sources"]}

    # never go down during a call
    if sess.best and LEVEL_RANK[verdict["level"]] < LEVEL_RANK[sess.best["level"]]:
        verdict = {**verdict, "level": sess.best["level"], "score": max(verdict["score"], sess.best["score"])}
    if not sess.best or verdict["score"] >= sess.best["score"] or llm is not None:
        sess.best = verdict

    if verdict["level"] in ("yellow", "red") and sess.first_yellow_s is None:
        sess.first_yellow_s = round(end, 1)
    newly_red = verdict["level"] == "red" and sess.first_red_s is None
    if newly_red:
        sess.first_red_s = round(end, 1)

    events.append({
        "type": "risk",
        "verdict": sess.best,
        "rule_level": rule.level,
        "rule_evidence": [{"sentence": e.sentence, "labels": e.labels, "labels_en": e.labels_en}
                          for e in rule.evidence][-6:],
        "audio_s": round(end, 1),
        "first_red_s": sess.first_red_s,
        "first_yellow_s": sess.first_yellow_s,
        "alert": newly_red,
        "llm_called": llm is not None,
        "llm_ms": llm_ms,
        "llm_calls": sess.llm_calls,
    })
    return events
