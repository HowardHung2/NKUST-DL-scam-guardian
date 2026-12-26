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
from app.metrics import metrics  # noqa: E402
from app.retriever import search  # noqa: E402
from app.rules import analyze_text  # noqa: E402

DATA = ROOT / "eval" / "dataset.jsonl"
SHOTS = ROOT / "samples" / "screens"  # synthetic SMS screenshots (committed)
IMAGE_IDS = ["s07", "s08", "s13", "s17", "s21", "l01", "l02", "l10", "l14", "l15"]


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


CATEGORY_EN = {  # English names for the test set's categories (scam types follow the 165 Dashboard)
    "假冒機構(公務員)詐騙": "Impersonating officials", "猜猜我是誰": '"Guess who I am" (fake relative)',
    "假投資詐騙": "Fake investment", "釣魚連結詐騙": "Phishing link",
    "假交友(投資詐財)詐騙": "Romance scam (investment)", "假交友(徵婚詐財)詐騙": "Romance scam (marriage)",
    "假買家騙賣家": "Fake buyer cheats a seller", "解除分期付款(假客服)詐騙": "Cancel instalments (fake support)",
    "假中獎通知詐騙": "Fake prize notice", "假求職詐騙": "Fake job offer", "假借銀行貸款詐騙": "Fake bank loan",
    "網路購物詐騙": "Online shopping scam", "虛擬遊戲詐騙": "Online game trading",
    "盜（冒）用LINE帳號詐騙": "Hijacked LINE account", "假檢警詐騙（Email）": "Fake police / prosecutor (e-mail)",
    "商業電子郵件詐騙": "Business e-mail scam", "假慈善捐款詐騙": "Fake charity", "假廣告詐騙": "Fake advertisement",
    "銀行通知": "Bank notice", "物流通知": "Delivery notice", "家人": "Family", "政府宣導": "Government advice",
    "醫療提醒": "Medical reminder", "朋友": "Friend", "帳單": "Bill", "家人借錢（當面）": "Family asks to borrow money (in person)",
    "電信通知": "Telecom notice", "鄰居": "Neighbour", "購物通知": "Shopping notice", "里長": "Village chief",
    "銀行通知（含驗證碼）": "Bank notice (with a verification code)", "政府通知": "Government notice",
    "朋友聊股票": "Friend talking about stocks", "保險業務（正常）": "Insurance agent (normal)", "社區通知": "Community notice",
}
LIGHT_ZH = {"green": "綠", "yellow": "黃", "red": "紅"}


def table(rows: list[dict], configs: list[tuple[str, str]], zh: bool = False) -> str:
    head = ("| 設定 | 準確率 | 精確率 | 召回率 | F1 | 誤報率 |" if zh else
            "| Setting | Accuracy | Precision | Recall | F1 | False-alarm rate |")
    out = [head, "|---|---|---|---|---|---|"]
    for name, key in configs:
        m = metrics(rows, key, warn=True)
        out.append(f"| {name} | {m['acc']:.0%} | {m['precision']:.0%} | {m['recall']:.0%} | {m['f1']:.2f} | {m['fpr']:.0%} ({m['fp']}/{m['fp'] + m['tn']}) |")
    return "\n".join(out)


CONFIGS = [("L1 rules only", "rules"), ("L3 LLM only", "llm_only"),
           ("L3 LLM + L1/L2 hints", "llm_hints"), ("**Full: L1 + L2 + L3 (fused)**", "full")]
CONFIGS_ZH = [("只用 L1 規則", "rules"), ("只用 L3 LLM（不給提示）", "llm_only"),
              ("L3 LLM＋L1/L2 提示", "llm_hints"), ("**完整系統：L1＋L2＋L3（融合）**", "full")]


def write_report(rows: list[dict], img_rows: list[dict]) -> None:
    """eval/RESULTS.md: English first, then a Chinese version (中文對照)."""
    n_s = sum(r["label"] == "scam" for r in rows)
    red = metrics(rows, "full", warn=False)
    wrong = [r for r in rows if (r["full"] != "green") != (r["label"] == "scam")]
    vis = sum(r["vision_ms"] for r in img_rows) / len(img_rows) / 1000 if img_rows else 0
    md = [
        "# Evaluation results", "", "[English](#evaluation-results) | [中文](#評估結果)", "",
        f"Generated by `eval/run_eval.py`. Test set: `eval/dataset.jsonl`, {len(rows)} made-up messages "
        f"({n_s} scam, {len(rows) - n_s} legit; calls, voice messages and texts). "
        "A message counts as *flagged* when the light is yellow or red.", "",
        "## Text ablation", "", table(rows, CONFIGS), "",
        f"Red only (the strongest alert): recall {red['recall']:.0%}, false alarms {red['fp']}/{red['fp'] + red['tn']}.", "",
    ]
    if img_rows:
        md += ["## Screenshots (vision path)", "", table(img_rows, [("Full pipeline from image", "full")]), "",
               f"Average vision latency: {vis:.1f} s (cached answers count as 0).", ""]
    md += ["## Mistakes of the full system", ""]
    md += [f"- `{r['id']}` ({r['label']}, {CATEGORY_EN.get(r['category'], r['category'])}): shown **{r['full']}** ({r['full_score']})"
           for r in wrong] or ["- none"]
    md += ["", "## Per-message results", "",
           "Light and score (0–100) of each setting. 每則訊息在各設定下的燈號與分數。", "",
           "| id | label | category (類別) | rules | LLM only | LLM + hints | full |", "|---|---|---|---|---|---|---|"]
    md += [f"| {r['id']} | {r['label']} | {CATEGORY_EN.get(r['category'], r['category'])} ({r['category']}) | "
           f"{r['rules']} {r['rules_score']} | {r['llm_only']} {r['llm_only_score']} | "
           f"{r['llm_hints']} {r['llm_hints_score']} | {r['full']} {r['full_score']} |" for r in rows]
    md += ["", "---", "", "## 評估結果", "",
           f"由 `eval/run_eval.py` 產生。測試集：`eval/dataset.jsonl`，共 {len(rows)} 則虛構訊息"
           f"（詐騙 {n_s} 則、正常 {len(rows) - n_s} 則，含通話、語音訊息與文字）。燈號為黃燈或紅燈時，算作「判為詐騙」。", "",
           "### 文字消融實驗", "", table(rows, CONFIGS_ZH, zh=True), "",
           f"只看紅燈（最強警告）：召回率 {red['recall']:.0%}，誤報 {red['fp']}/{red['fp'] + red['tn']}。", ""]
    if img_rows:
        md += ["### 截圖（視覺路徑）", "", table(img_rows, [("從圖片走完整流程", "full")], zh=True), "",
               f"平均讀圖時間：{vis:.1f} 秒（命中快取的答案以 0 計）。", ""]
    md += ["### 完整系統的錯誤", ""]
    md += [f"- `{r['id']}`（{'詐騙' if r['label'] == 'scam' else '正常'}，{r['category']}）：顯示**{LIGHT_ZH[r['full']]}燈**（{r['full_score']}）"
           for r in wrong] or ["- 無"]
    md += ["", "### 逐則結果", "", "見上方英文版的「Per-message results」表（類別欄已附中文）。"]
    (ROOT / "eval" / "RESULTS.md").write_text("\n".join(md) + "\n", encoding="utf-8")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-images", action="store_true")
    ap.add_argument("--report-only", action="store_true",
                    help="rewrite eval/RESULTS.md from eval/results.json, with no model calls")
    args = ap.parse_args()

    if args.report_only:
        saved = json.loads((ROOT / "eval" / "results.json").read_text(encoding="utf-8"))
        write_report(saved["text"], saved["images"])
        return
    items = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines() if line.strip()]
    rows = run_text(items)
    img_rows = [] if args.no_images else run_images({i["id"]: i for i in items})
    write_report(rows, img_rows)
    (ROOT / "eval" / "results.json").write_text(json.dumps({"text": rows, "images": img_rows}, ensure_ascii=False, indent=1), encoding="utf-8")
    print("\n" + table(rows, CONFIGS))
    print("usage:", cache.usage_summary())


if __name__ == "__main__":
    main()
