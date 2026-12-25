"""Evaluate Scam Guardian on the made-up test set and write eval/RESULTS.md.

Every text in eval/dataset.jsonl was written for this project (none is copied
from the 165 Dashboard phrase list, so the L2 retriever cannot simply look the
answer up). Paid answers are cached in data/cache.sqlite, so a rerun is free.

Ablation (text set):
  L1 rules only        - regex tactics, signals and URL checks
  L3 LLM only          - the LLM sees the text alone (no rule or 165 hints)
  L3 LLM + hints       - the LLM also sees L1 findings and L2 official matches
  Full (L1+L2+L3)      - the fused verdict the app shows

Screenshots: some test texts are drawn as fake SMS images and run through
the full image path (Gemini vision -> same pipeline).

Run: uv run python eval/run_eval.py [--no-images]
"""

import argparse
import json
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import cache  # noqa: E402
from app.judge import fuse, llm_judge  # noqa: E402
from app.retriever import search  # noqa: E402
from app.rules import analyze_text  # noqa: E402

DATA = ROOT / "eval" / "dataset.jsonl"
SHOTS = ROOT / "data" / "eval_screens"
IMAGE_IDS = ["s07", "s08", "s13", "s17", "s21", "l01", "l02", "l10", "l14", "l15"]


def metrics(rows: list[dict], key: str, warn: bool) -> dict:
    """Positive = scam. warn=True counts yellow as a warning, else only red."""
    pos = {"red", "yellow"} if warn else {"red"}
    tp = sum(r["label"] == "scam" and r[key] in pos for r in rows)
    fp = sum(r["label"] == "legit" and r[key] in pos for r in rows)
    fn = sum(r["label"] == "scam" and r[key] not in pos for r in rows)
    tn = sum(r["label"] == "legit" and r[key] not in pos for r in rows)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    return {
        "acc": (tp + tn) / len(rows), "precision": prec, "recall": rec,
        "f1": 2 * prec * rec / (prec + rec) if prec + rec else 0.0,
        "fpr": fp / (fp + tn) if fp + tn else 0.0, "tp": tp, "fp": fp, "fn": fn, "tn": tn,
    }


def run_text(items: list[dict]) -> list[dict]:
    rows = []
    for it in items:
        rule = analyze_text(it["text"])
        matches = search(rule.text)
        t0 = time.perf_counter()
        llm_h = llm_judge(rule.text, rule, it["source"], matches)
        llm_n = llm_judge(rule.text, rule, it["source"], matches, hints=False)
        final = fuse(rule, llm_h, matches)
        rows.append({
            "id": it["id"], "label": it["label"], "category": it["category"], "source": it["source"],
            "rules": rule.level, "rules_score": rule.score,
            "llm_only": llm_n.level, "llm_only_score": llm_n.score,
            "llm_hints": llm_h.level, "llm_hints_score": llm_h.score,
            "full": final.level, "full_score": final.score,
            "l2_top": matches[0].method if matches else None,
            "ms": int((time.perf_counter() - t0) * 1000),
        })
        print(f"{it['id']} {it['label']:5} rules={rule.level:6} llm={llm_n.level:6} "
              f"llm+h={llm_h.level:6} full={final.level:6} ({final.score})")
    return rows


def run_images(items: dict) -> list[dict]:
    from eval.make_screenshots import draw_sms
    from app.pipeline import analyze_image

    SHOTS.mkdir(parents=True, exist_ok=True)
    rows = []
    for iid in IMAGE_IDS:
        it = items[iid]
        sender = "+886 9xx xxx xxx" if it["label"] == "scam" else it["category"]
        path = SHOTS / f"{iid}.png"
        if not path.exists():
            draw_sms(sender, it["text"], path)
        out = analyze_image(path.read_bytes(), "image/png")
        v = out["verdict"]
        rows.append({"id": iid, "label": it["label"], "full": v["level"], "full_score": v["score"],
                     "vision_ms": out["screen"]["latency_ms"], "urls": out["screen"]["urls"]})
        print(f"img {iid} {it['label']:5} -> {v['level']} ({v['score']}) urls={out['screen']['urls']}")
    return rows


def table(rows: list[dict], configs: list[tuple[str, str]]) -> str:
    out = ["| Setting | Accuracy | Precision | Recall | F1 | False-alarm rate |", "|---|---|---|---|---|---|"]
    for name, key in configs:
        m = metrics(rows, key, warn=True)
        out.append(f"| {name} | {m['acc']:.0%} | {m['precision']:.0%} | {m['recall']:.0%} | {m['f1']:.2f} | {m['fpr']:.0%} ({m['fp']}/{m['fp'] + m['tn']}) |")
    return "\n".join(out)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-images", action="store_true")
    args = ap.parse_args()

    items = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = run_text(items)
    img_rows = [] if args.no_images else run_images({i["id"]: i for i in items})

    configs = [("L1 rules only", "rules"), ("L3 LLM only", "llm_only"),
               ("L3 LLM + L1/L2 hints", "llm_hints"), ("**Full: L1 + L2 + L3 (fused)**", "full")]
    n_s = sum(r["label"] == "scam" for r in rows)
    red = metrics(rows, "full", warn=False)
    md = [
        "# Evaluation results", "",
        f"Generated by `eval/run_eval.py`. Test set: `eval/dataset.jsonl`, {len(rows)} made-up messages "
        f"({n_s} scam, {len(rows) - n_s} legit; calls, voice messages and texts). "
        "A message counts as *flagged* when the light is yellow or red.", "",
        "## Text ablation", "", table(rows, configs), "",
        f"Red only (the strongest alert): recall {red['recall']:.0%}, false alarms {red['fp']}/{red['fp'] + red['tn']}.", "",
    ]
    if img_rows:
        md += ["## Screenshots (vision path)", "", table(img_rows, [("Full pipeline from image", "full")]), "",
               f"Average vision latency: {sum(r['vision_ms'] for r in img_rows) / len(img_rows) / 1000:.1f} s "
               "(cached answers count as 0).", ""]
    wrong = [r for r in rows if (r["full"] != "green") != (r["label"] == "scam")]
    md += ["## Mistakes of the full system", ""]
    md += [f"- `{r['id']}` ({r['label']}, {r['category']}): shown **{r['full']}** ({r['full_score']})" for r in wrong] or ["- none"]
    md += ["", "## Per-message results", "",
           "| id | label | category | rules | LLM only | LLM + hints | full |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['id']} | {r['label']} | {r['category']} | {r['rules']} {r['rules_score']} | "
           f"{r['llm_only']} {r['llm_only_score']} | {r['llm_hints']} {r['llm_hints_score']} | "
           f"{r['full']} {r['full_score']} |" for r in rows]
    (ROOT / "eval" / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")
    (ROOT / "eval" / "results.json").write_text(json.dumps({"text": rows, "images": img_rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n" + table(rows, configs))
    print("usage:", cache.usage_summary())


if __name__ == "__main__":
    main()
