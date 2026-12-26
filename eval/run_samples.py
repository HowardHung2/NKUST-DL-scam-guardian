"""Check the system against a labelled answer sheet, like scoring a test set.

  uv run python eval/run_samples.py          # samples/manifest.csv (synthetic) -> samples/results.json
  uv run python eval/run_samples.py --user   # your screenshots in samples/user/ -> data/user_eval/results.json

Each item runs the same path as the website (calls and voice messages: speech
to text, then the three layers; screenshots: all pictures of one message read
together, then the three layers). Paid answers are cached, so a rerun is free.
Results from your own data are written outside the repository (data/ is not
pushed) because they hold the text read from your screenshots.
"""

import argparse
import json
import mimetypes
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app import info, pipeline  # noqa: E402
from app.metrics import metrics  # noqa: E402

LEVEL_ZH = {"red": "紅燈", "yellow": "黃燈", "green": "綠燈"}


def run_item(it: dict) -> dict:
    paths = [info.SAMPLES / f for f in it["files"]]
    t0 = time.perf_counter()
    if it["type"] in ("call", "voice"):
        out = pipeline.analyze_audio(paths[0].read_bytes(), "call" if it["type"] == "call" else "voice")
    else:
        imgs = [(p.read_bytes(), mimetypes.guess_type(p.name)[0] or "image/png") for p in paths]
        out = pipeline.analyze_images(imgs)
    v = out["verdict"]
    flagged = v["level"] != "green"
    return {"id": it["id"], "type": it["type"], "label": it.get("label"), "got": v["level"],
            "score": v["score"], "rule_score": v["rule_score"], "llm_score": v["llm_score"],
            "tactic": v["tactic"], "pages": len(paths),
            "ok": None if not it.get("label") else flagged == (it["label"] == "scam"),
            "text": out["text"], "reasons": v["reasons"], "ms": int((time.perf_counter() - t0) * 1000)}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", action="store_true", help="score your own screenshots in samples/user/")
    args = ap.parse_args()
    if args.user:
        items, dest = info.user_groups(), info.USER_RESULTS
        unlabelled = [g["id"] for g in items if not g["label"]]
        if unlabelled:
            print("這些資料夾名稱沒有以 _scam 或 _legit 結尾，會判斷但不計分：", "、".join(unlabelled))
        if not items:
            sys.exit("samples/user/ 裡還沒有資料夾，請看 samples/user/README.md")
    else:
        items, dest = info.samples()["samples"], info.SAMPLE_RESULTS

    rows = []
    for it in items:
        r = run_item(it)
        rows.append(r)
        mark = "" if r["ok"] is None else ("✓" if r["ok"] else "✗")
        print(f"{mark} {r['id']:28} 答案 {r['label'] or '?':5} → {LEVEL_ZH[r['got']]} {r['score']:3}  ({r['tactic']})")

    scored = [r for r in rows if r["label"]]
    m = metrics(scored, "got") if scored else None
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(json.dumps({"generated": time.strftime("%Y-%m-%d %H:%M"), "rows": rows,
                                "summary": m}, ensure_ascii=False, indent=1), encoding="utf-8")
    if args.user:
        # Publishable copy for the results page: verdicts and a short description only,
        # never the text read from the screenshots (they may show names and numbers).
        keep = ("id", "type", "label", "got", "score", "rule_score", "llm_score", "tactic", "pages", "ok")
        desc = {g["id"]: g for g in items}
        safe = [{**{k: r[k] for k in keep}, "description": desc[r["id"]]["category"],
                 "description_en": desc[r["id"]]["category_en"]} for r in rows]
        info.REAL_RESULTS.write_text(json.dumps({
            "generated": time.strftime("%Y-%m-%d %H:%M"),
            "source_note": "開發者本人手機實際收到的簡訊／iMessage 與電子郵件截圖（真實資料）。"
                           "截圖含個人資訊，只保留在開發者電腦，不放進 repo；這裡只記錄判斷結果。",
            "rows": safe, "summary": m}, ensure_ascii=False, indent=1), encoding="utf-8")
        print("寫入", info.REAL_RESULTS.relative_to(ROOT), "（只有燈號與對錯，可公開）")
    if m:
        print(f"\n{m['n']} 則：準確率 {m['acc']:.0%}、召回率 {m['recall']:.0%}、精確率 {m['precision']:.0%}、"
              f"誤報 {m['fp']}/{m['fp'] + m['tn']}（TP {m['tp']} FP {m['fp']} FN {m['fn']} TN {m['tn']}）")
    print("寫入", dest.relative_to(ROOT))


if __name__ == "__main__":
    main()
