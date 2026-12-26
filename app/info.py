"""Data for the website's information pages: how it judges, results, references, samples.

Everything is read from the code and from files the eval scripts write, so the
pages cannot drift from what the system really does.
"""

from __future__ import annotations

import csv
import json
import re
from functools import lru_cache
from pathlib import Path

from app import cache, config, live, rules, url_check
from app.metrics import metrics
from app.retriever import corpus_info
from app.sources import SOURCES, papers_with_local_files

ROOT = Path(__file__).resolve().parent.parent
SAMPLES = ROOT / "samples"
USER = SAMPLES / "user"
USER_RESULTS = ROOT / "data" / "user_eval" / "results.json"  # full, with the text read (local only)
REAL_RESULTS = ROOT / "eval" / "real_results.json"  # verdicts only, safe to publish
SAMPLE_RESULTS = SAMPLES / "results.json"

# The checks in url_check.check_url, with their points (kept in step by test_info).
URL_RULES = [
    ("ip_host", "網址是一串數字（IP）", "The host is a raw IP address", 60, "S4"),
    ("brand_impersonation", "網址含銀行／政府／購物品牌字樣，但不是官方網域", "Names a bank, agency or shop but is not its official domain", 55, "S4, S11, P6"),
    ("gov_lookalike", "含 gov 卻不是 .gov.tw 結尾", "Contains \"gov\" but does not end in .gov.tw", 55, "S10, S11"),
    ("punycode", "使用特殊編碼（xn--）的相似網址", "Punycode (xn--) look-alike host", 50, "P6"),
    ("at_sign", "網址中有 @，真正目的地被藏起來", "An @ in the address hides the real destination", 40, "P6"),
    ("shortener", f"短網址（{len(url_check.SHORTENERS)} 種常見服務）", f"URL shortener ({len(url_check.SHORTENERS)} known services)", 35, "S4, S11"),
    ("suspicious_tld", f"常被濫用的結尾（{', '.join('.' + t for t in sorted(url_check.SUSPICIOUS_TLDS))}）",
     "Top-level domain often used by scam sites", 30, "S4"),
    ("many_hyphens", "網址有兩個以上連字號", "Two or more hyphens in the host", 15, "S4"),
]


def _readable(pattern: str) -> str:
    """Turn a regex into words a reader can follow: 帳(戶|號).{0,6}停用 -> 帳戶／號…停用."""
    p = re.sub(r"\.\{0,\d+\}", "…", pattern)
    p = re.sub(r"\\s[*+?]?|\\d\+?|[\^$?*+]|\\", "", p)
    p = re.sub(r"\(([^()]*)\)", lambda m: m.group(1).replace("|", "／"), p)
    return p.replace("|", "／").replace("[", "").replace("]", "")


@lru_cache(maxsize=1)
def _coverage() -> dict:
    """How many of the 288 official phrases the layer-1 rules catch."""
    data = json.loads((ROOT / "app" / "knowledge" / "165_fraud_methods.json").read_text(encoding="utf-8"))
    total = own = anyhit = 0
    for m in data["methods"]:
        for p in m["phrases"]:
            r = rules.analyze_text(p)
            total += 1
            own += m["name"] in r.tactic_names
            anyhit += bool(r.tactics or r.signals)
    return {"total": total, "own_category": own, "any_flag": anyhit}


def method() -> dict:
    tactics = [{"id": t.id, "name": t.name, "name_en": rules.TACTIC_EN.get(t.id, t.id), "weight": t.weight,
                "keywords": [_readable(p) for p in t.patterns[:10]], "n_patterns": len(t.patterns),
                "sources": list(t.sources)} for t in rules.TACTICS]
    signals = [{"id": sid, "name": name, "name_en": rules.SIGNAL_EN.get(sid, sid), "weight": w,
                "keywords": [_readable(p) for p in pats[:8]], "sources": list(src)}
               for sid, (name, pats, w, src) in rules.SIGNALS.items()]
    urls = [{"id": i, "name": zh, "name_en": en, "points": pts, "sources": src} for i, zh, en, pts, src in URL_RULES]
    return {
        "tactics": tactics, "signals": signals, "url_rules": urls, "sources": SOURCES,
        "official_domains": sorted(url_check.OFFICIAL_DOMAINS),
        "corpus": corpus_info(), "coverage": _coverage(),
        "params": {"yellow": 30, "red": 60, "w_rule": 0.4, "w_llm": 0.6, "bm25_k1": 1.5, "bm25_b": 0.75,
                   "top_k": 3, "min_bm25": 8.0, "min_utt_s": live.MIN_UTT_S, "max_utt_s": live.MAX_UTT_S,
                   "pause_s": live.PAUSE_S},
        "models": {"judge": config.JUDGE_MODEL, "vision": config.VISION_MODEL,
                   "asr": config.LIVE_ASR_MODELS, "local_asr": config.LOCAL_WHISPER_MODEL,
                   "tts": config.TTS_VOICE},
    }


def _summary(rows: list[dict], key: str) -> dict:
    return {"warn": metrics(rows, key, True), "red_only": metrics(rows, key, False)} if rows else {}


def results() -> dict:
    res = json.loads((ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
    items = {}
    for line in (ROOT / "eval" / "dataset.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            it = json.loads(line)
            items[it["id"]] = it
    text_rows = [{**r, "text": items.get(r["id"], {}).get("text", "")} for r in res["text"]]
    out = {
        "text": text_rows,
        "images": [{**r, "text": items.get(r["id"], {}).get("text", ""),
                    "file": f"screens/{r['id']}.png" if (ROOT / "samples" / "screens" / f"{r['id']}.png").exists() else None}
                   for r in res.get("images", [])],
        "ablation": {k: _summary(res["text"], k) for k in ("rules", "llm_only", "llm_hints", "full")},
        "image_summary": _summary(res.get("images", []), "full"),
        "live": json.loads((ROOT / "eval" / "live_results.json").read_text(encoding="utf-8")),
        "usage": [{"model": m, "kind": k, "calls": n, "in": i, "out": o, "avg_ms": round(a or 0)}
                  for m, k, n, i, o, a in cache.usage_summary()],
    }
    for name, path in (("samples", SAMPLE_RESULTS), ("user", REAL_RESULTS)):
        if path.exists():
            data = json.loads(path.read_text(encoding="utf-8"))
            rows = data["rows"]
            if name == "user":  # real screenshots: verdicts only, never the text read from them
                rows = [{k: v for k, v in r.items() if k not in ("text", "reasons")} for r in rows]
            out[name] = {"rows": rows, "summary": _summary(rows, "got"),
                         **{k: data[k] for k in ("generated", "source_note") if k in data}}
    return out


def papers() -> dict:
    return {"papers": papers_with_local_files()}


LABEL_WORDS = {"scam": "scam", "詐騙": "scam", "fraud": "scam", "legit": "legit", "normal": "legit",
               "正常": "legit", "非詐騙": "legit"}
IMAGE_EXT = {".png", ".jpg", ".jpeg", ".webp", ".heic", ".gif"}


def _user_descriptions() -> dict:
    path = USER / "descriptions.csv"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as f:
        return {r["id"]: r for r in csv.DictReader(f)}


def user_groups() -> list[dict]:
    """Your own screenshots: one folder per message, named <anything>_scam or <anything>_legit."""
    groups = []
    if not USER.exists():
        return groups
    desc = _user_descriptions()
    for d in sorted(p for p in USER.iterdir() if p.is_dir()):
        label = next((v for k, v in LABEL_WORDS.items() if d.name.lower().endswith("_" + k)), None)
        files = sorted(f for f in d.iterdir() if f.suffix.lower() in IMAGE_EXT)
        if not files:
            continue
        groups.append({"id": d.name, "type": "image", "label": label, "files": [f"user/{d.name}/{f.name}" for f in files],
                       "category": desc.get(d.name, {}).get("description") or "你的資料",
                       "category_en": desc.get(d.name, {}).get("description_en") or "Your data",
                       "description": f"{len(files)} 張截圖", "description_en": f"{len(files)} screenshot(s)",
                       "channel": "email" if "mail" in d.name.lower() else "message"})
    return groups


def samples() -> dict:
    rows = []
    path = SAMPLES / "manifest.csv"
    if path.exists():
        with path.open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                r["files"] = [x for x in r["files"].split(";") if x]
                rows.append(r)
    return {"samples": rows, "user": user_groups()}
