"""Layer 2: find the official 165 scam phrases most like the input (RAG).

The corpus is the 288 phrases of the NPA 165 Dashboard (source D1). Matching is
BM25 over Chinese character bigrams: it runs offline in about a millisecond and
costs nothing, so it can run on every chunk of a live call. The hits are shown
to the user ("this matches an official 165 example") and passed to the LLM, so
its answer is grounded in official text.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path

KNOWLEDGE = Path(__file__).resolve().parent / "knowledge" / "165_fraud_methods.json"

# Bigrams that appear in almost every message and say nothing about scams.
_STOP = {"您的", "我們", "請您", "可以", "需要", "一個", "這個", "如果", "因為", "所以", "沒有", "已經"}


@dataclass
class Match:
    method_id: int
    method: str  # official category name
    phrase: str  # official example phrase
    score: float


def _tokens(text: str) -> list[str]:
    text = re.sub(r"\[[^\]]*\]|【[^】]*】", " ", text)  # drop placeholders like [惡意連結]
    text = text.lower()
    toks: list[str] = []
    for run in re.findall(r"[\u4e00-\u9fff]+|[a-z0-9]+", text):
        if re.match(r"[a-z0-9]", run):
            toks.append(run)
        else:
            toks.extend(run[i:i + 2] for i in range(len(run) - 1))
    return [t for t in toks if t not in _STOP]


@lru_cache(maxsize=1)
def _index():
    data = json.loads(KNOWLEDGE.read_text(encoding="utf-8"))
    docs = [(m["id"], m["name"], p) for m in data["methods"] for p in m["phrases"]]
    toks = [_tokens(p) for _, _, p in docs]
    df = Counter(t for ts in toks for t in set(ts))
    n = len(docs)
    idf = {t: math.log(1 + (n - c + 0.5) / (c + 0.5)) for t, c in df.items()}
    avgdl = sum(len(ts) for ts in toks) / n
    return docs, [Counter(ts) for ts in toks], [len(ts) for ts in toks], idf, avgdl, data


def corpus_info() -> dict:
    *_, data = _index()
    return {k: data[k] for k in ("source", "url", "retrieved", "page_updated")} | {
        "methods": len(data["methods"]),
        "phrases": sum(len(m["phrases"]) for m in data["methods"]),
    }


def search(text: str, k: int = 3, min_score: float = 8.0) -> list[Match]:
    docs, tfs, lens, idf, avgdl, _ = _index()
    q = set(_tokens(text))
    if not q:
        return []
    k1, b = 1.5, 0.75
    scored = []
    for i, tf in enumerate(tfs):
        s = 0.0
        for t in q & tf.keys():
            f = tf[t]
            s += idf[t] * f * (k1 + 1) / (f + k1 * (1 - b + b * lens[i] / avgdl))
        if s >= min_score:
            scored.append((s, i))
    scored.sort(reverse=True)
    out: list[Match] = []
    seen: set[str] = set()
    for s, i in scored:
        mid, name, phrase = docs[i]
        if phrase in seen:
            continue
        seen.add(phrase)
        out.append(Match(mid, name, phrase, round(s, 2)))
        if len(out) == k:
            break
    return out
