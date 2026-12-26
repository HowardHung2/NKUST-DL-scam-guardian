"""Layer 3: the LLM judge, plus the fusion of rule score and LLM score.

The LLM reads the whole text and the rule engine's findings, and answers in a
fixed JSON shape. It is told the official facts from the police notices (for
example "courts never ask you to move money into a supervised account"), so its
explanation to the user rests on the same sources as the rules.
"""

from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field

from app import cache
from app.config import GEMINI_API_KEY, JUDGE_MODEL
from app.retriever import Match, search
from app.rules import TACTIC_EN, RuleResult, level_for

PROMPT_VERSION = "judge-v2"

OFFICIAL_FACTS = """官方事實（內政部警政署公告 S1、S2，刑事局 S4、S5）：
- 警方不會用電話或視訊製作筆錄；法院、檢察署不會通知「監管帳戶」。
- 檢警不會要求交出金融卡、存摺、密碼，也不會要你把錢放在花盆下或指定地點、面交。
- 戶政事務所、健保署、電信公司不會把電話轉接給警察或檢察官。
- 「偵查不公開」是約束辦案人員，不是要民眾對家人保密。
- 對方要你「不要掛電話，直接撥 165 查證」就是詐騙：應先掛斷，再自己撥 165。
- 國稅局不會用簡訊或 Email 主動通知退稅，也不附申請連結；政府網站一定是 .gov.tw 結尾。
- 投資沒有保證獲利；陌生投資群組、帶單老師、要求入金都是警訊。"""

SYSTEM = f"""你是「防詐守門員」，幫台灣的長輩判斷一段通話、語音訊息或文字訊息是不是詐騙。
只根據使用者提供的內容判斷，不要編造內容中沒有的事。
{OFFICIAL_FACTS}

判斷原則：
- 正常的家人聯絡、真的銀行或物流通知（沒有要求付款、密碼、點連結）要判為 green。
- 出現詐騙手法但還沒要求錢或個資，判為 yellow；手法加上要求付款、交卡、驗證碼、點可疑連結，判為 red。
- elder_message 用長輩聽得懂的白話，口語、短句，不超過 60 個字，直接說該怎麼做。
- evidence 必須逐字引用原文中的句子。"""

# English mode of the website: same judgement, explanation written in English.
EN_NOTE = """
- 使用者看的是英文版介面：tactic、reasons、elder_message、family_summary 請用簡單的英文撰寫
  （elder_message 不超過 35 個英文字）；evidence 仍然逐字引用原文的中文句子。"""

RESPONSE_SCHEMA = {
    "type": "object",
    "properties": {
        "level": {"type": "string", "enum": ["green", "yellow", "red"]},
        "score": {"type": "integer", "description": "0-100 詐騙風險"},
        "tactic": {"type": "string", "description": "最可能的詐騙手法名稱；正常訊息填「無」"},
        "evidence": {"type": "array", "items": {"type": "string"}},
        "reasons": {"type": "array", "items": {"type": "string"}},
        "elder_message": {"type": "string"},
        "family_summary": {"type": "string", "description": "給子女看的一兩句摘要"},
    },
    "required": ["level", "score", "tactic", "evidence", "reasons", "elder_message", "family_summary"],
}


@dataclass
class LlmVerdict:
    level: str
    score: int
    tactic: str
    evidence: list[str] = field(default_factory=list)
    reasons: list[str] = field(default_factory=list)
    elder_message: str = ""
    family_summary: str = ""
    cached: bool = False
    latency_ms: int = 0


@dataclass
class FinalVerdict:
    level: str
    score: int
    rule_score: int
    llm_score: int | None
    tactic: str
    elder_message: str
    family_summary: str
    evidence: list[str]
    reasons: list[str]
    sources: list[str]
    url_reasons: list[str]
    official_matches: list[dict] = field(default_factory=list)  # layer 2 hits from 165 Dashboard

    def to_dict(self) -> dict:
        return asdict(self)


def _rule_hints(rule: RuleResult) -> str:
    lines = [f"規則引擎分數：{rule.score}（{rule.level}）"]
    if rule.tactic_names:
        lines.append("命中手法：" + "、".join(rule.tactic_names))
    for ev in rule.evidence[:8]:
        lines.append(f"- 「{ev.sentence}」→ {'、'.join(ev.labels)}")
    for u in rule.urls:
        if u.reasons:
            lines.append(f"網址 {u.url}：{'；'.join(u.reasons)}")
    return "\n".join(lines)


def _match_hints(matches: list[Match]) -> str:
    if not matches:
        return "（沒有找到相似的官方詐騙話術）"
    return "\n".join(f"- [{m.method}] {m.phrase}（相似度 {m.score}）" for m in matches)


def llm_judge(text: str, rule: RuleResult, source: str = "text",
              matches: list[Match] | None = None, hints: bool = True, lang: str = "zh") -> LlmVerdict:
    """Ask the LLM. Cached by (prompt version, model, source, text).

    hints=False sends the text alone, without rule findings or 165 matches
    (used by the ablation study in eval/run_eval.py).
    """
    matches = search(text) if matches is None else matches
    extra = ([] if hints else ["nohints"]) + (["en"] if lang == "en" else [])
    key = cache.make_key(PROMPT_VERSION, JUDGE_MODEL, source, text, *extra)
    hit = cache.get(key)
    if hit:
        return LlmVerdict(**{**hit, "cached": True})

    if not GEMINI_API_KEY:
        raise RuntimeError("GEMINI_API_KEY is not set in .env")

    from google import genai
    from google.genai import types

    client = genai.Client(api_key=GEMINI_API_KEY)
    source_name = {"call": "通話逐字稿", "voice": "語音訊息逐字稿", "image": "訊息截圖讀出的文字"}.get(source, "文字訊息")
    user = f"【{source_name}】\n{text}"
    if hints:
        user += f"\n\n【規則引擎的初步發現，僅供參考，可能有誤】\n{_rule_hints(rule)}"
        user += f"\n\n【內政部警政署 165 打詐儀錶板中最相似的官方詐騙話術（D1）】\n{_match_hints(matches)}"

    t0 = time.perf_counter()
    resp = client.models.generate_content(
        model=JUDGE_MODEL,
        contents=user,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM + (EN_NOTE if lang == "en" else ""),
            temperature=0,
            response_mime_type="application/json",
            response_json_schema=RESPONSE_SCHEMA,
            max_output_tokens=800,
        ),
    )
    latency = int((time.perf_counter() - t0) * 1000)
    data = json.loads(resp.text)
    um = resp.usage_metadata
    cache.log_usage(JUDGE_MODEL, "judge", um.prompt_token_count or 0,
                    (um.candidates_token_count or 0) + (getattr(um, "thoughts_token_count", 0) or 0), latency)

    verdict = LlmVerdict(
        level=data["level"], score=max(0, min(int(data["score"]), 100)), tactic=data["tactic"],
        evidence=data.get("evidence", []), reasons=data.get("reasons", []),
        elder_message=data.get("elder_message", ""), family_summary=data.get("family_summary", ""),
        latency_ms=latency,
    )
    cache.put(key, {k: v for k, v in asdict(verdict).items() if k != "cached"})
    return verdict


RULE_ONLY_MSG = {
    "zh": {"red": "這很像詐騙，先不要照對方說的做，掛掉後打 165 問問看。",
           "yellow": "有一些可疑的地方，先別匯款或給資料，可以打 165 確認。", "green": "目前沒看到明顯的詐騙特徵。"},
    "en": {"red": "This looks like a scam. Don't do what they ask. Hang up and call 165.",
           "yellow": "Some things look suspicious. Don't pay or give details; call 165 to check.",
           "green": "No clear signs of a scam so far."},
}


def fuse(rule: RuleResult, llm: LlmVerdict | None, matches: list[Match] | None = None,
         lang: str = "zh") -> FinalVerdict:
    """Combine both layers.

    - Without the LLM, the rule score stands.
    - The LLM decides most cases (60 %), but strong rule evidence can never be
      talked down below yellow. Missing a scam costs an older user far more than an
      extra warning, so "strong" includes a known scam tactic together with a
      warning signal (rule score >= 45), not only a bad link or a very high score.
    """
    url_reasons = [f"{u.url}：{r}" for u in rule.urls for r in u.reasons if u.score >= 30]
    official = [asdict(m) for m in (search(rule.text) if matches is None else matches)]
    if llm is None:
        score = rule.score
        msg = RULE_ONLY_MSG.get(lang, RULE_ONLY_MSG["zh"])[rule.level]
        return FinalVerdict(rule.level, score, rule.score, None,
                            ("、".join(rule.tactic_names) or "無") if lang != "en"
                            else (", ".join(TACTIC_EN.get(t, t) for t in rule.tactics) or "None"), msg, msg,
                            [e.sentence for e in rule.evidence], [], rule.sources, url_reasons, official)

    score = round(0.4 * rule.score + 0.6 * llm.score)
    if rule.score >= 60 and llm.score >= 30:
        score = max(score, rule.score, llm.score)
    level = level_for(score)
    strong_rule = (any(u.score >= 55 for u in rule.urls) or rule.score >= 75
                   or (bool(rule.tactics) and bool(rule.signals) and rule.score >= 45))
    if strong_rule and level == "green":
        level, score = "yellow", max(score, 30)
    if level != "green" and llm.level == "green":
        # The rules overruled the LLM: don't speak the LLM's "this looks fine" over a warning light.
        msg = RULE_ONLY_MSG.get(lang, RULE_ONLY_MSG["zh"])[level]
        tactic = (("、".join(rule.tactic_names) or "可疑訊息") if lang != "en"
                  else (", ".join(TACTIC_EN.get(t, t) for t in rule.tactics) or "Suspicious message"))
        note = ("規則層發現已知詐騙手法與警訊（{}），雖然 AI 判斷風險低，仍提醒您先查證。".format("、".join(
                    e for ev in rule.evidence for e in ev.labels)) if lang != "en" else
                "The rules found a known scam tactic plus a warning sign ({}); the AI rated it low, but we warn anyway.".format(
                    ", ".join(e for ev in rule.evidence for e in ev.labels_en)))
        return FinalVerdict(level, score, rule.score, llm.score, tactic, msg, msg,
                            [e.sentence for e in rule.evidence][:3], [note, *llm.reasons], rule.sources, url_reasons, official)
    return FinalVerdict(level, score, rule.score, llm.score, llm.tactic, llm.elder_message,
                        llm.family_summary, llm.evidence, llm.reasons, rule.sources, url_reasons, official)
