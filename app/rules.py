"""Layer 1 rule engine: scam tactics and red flags found by pattern, with no API call.

It runs in milliseconds, so in live-call mode it checks every 4-second chunk at
once; the LLM (layer 3) then reads the whole context less often. Patterns follow
the scam types that Taiwan's 165 anti-fraud site lists publicly.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field

from app.url_check import UrlFinding, check_url, extract_urls

try:  # ASR (Whisper) often writes simplified characters: convert to Taiwan usage.
    from opencc import OpenCC

    _s2tw = OpenCC("s2twp")
except Exception:  # pragma: no cover - opencc is optional
    _s2tw = None


@dataclass(frozen=True)
class Tactic:
    id: str
    name: str  # Chinese name, shown and spoken
    patterns: tuple[str, ...]
    weight: int


TACTICS: tuple[Tactic, ...] = (
    Tactic("fake_official", "假冒檢警（假檢察官）",
           (r"檢察官", r"地檢署", r"法院", r"警察局", r"刑事局", r"偵查", r"通緝", r"洗錢",
            r"監管帳戶", r"筆錄", r"傳票", r"拘票", r"偵查不公開", r"涉嫌"), 30),
    Tactic("guess_who", "猜猜我是誰（假冒親友）",
           (r"猜猜我是誰", r"你猜我是誰", r"我換(了)?(電話|號碼|手機)", r"新的(LINE|line|號碼)"), 30),
    Tactic("installment", "解除分期付款",
           (r"解除分期", r"重複扣款", r"(設定|系統)錯誤", r"誤設", r"升級(成)?(高級|VIP)?會員",
            r"批發商", r"取消訂單"), 30),
    Tactic("investment", "假投資",
           (r"保證獲利", r"穩賺", r"飆股", r"帶單", r"投資群組", r"內線", r"高報酬", r"零風險",
            r"入金", r"老師.{0,6}(推薦|帶)", r"虛擬貨幣.{0,6}(投資|獲利)"), 30),
    Tactic("parcel", "假包裹／物流通知",
           (r"包裹", r"物流", r"地址(不完整|錯誤|有誤)", r"重新配送", r"補(繳)?運費", r"派送失敗"), 20),
    Tactic("subsidy", "假補助／退稅",
           (r"補助", r"退稅", r"退費", r"紓困", r"普發", r"津貼", r"領取.{0,6}(金|款)"), 20),
    Tactic("prize", "假中獎",
           (r"中獎", r"抽中", r"領獎", r"獎金", r"幸運(兒|用戶)"), 20),
    Tactic("account_alert", "假帳戶異常通知",
           (r"帳(戶|號).{0,6}(停用|凍結|異常|鎖定|即將失效)", r"驗證.{0,4}身分", r"重新(登入|驗證)",
            r"點(擊|選)?.{0,6}連結"), 25),
    Tactic("borrow", "急需借錢",
           (r"借(我)?錢", r"急用", r"週轉", r"周轉", r"醫藥費", r"保釋金", r"出車禍", r"欠債"), 20),
)

# Signals that are not a scam type but raise the risk of any type.
SIGNALS: dict[str, tuple[str, tuple[str, ...], int]] = {
    "pressure": ("催促時間", (r"馬上", r"立刻", r"現在就", r"今天(內|之前)", r"限時", r"否則", r"逾期",
                             r"來不及", r"\d+\s*(分鐘|小時)內"), 15),
    "secrecy": ("要求保密", (r"不要(告訴|跟).{0,6}(家人|別人|任何人|銀行)", r"保密", r"不能(說|講)",
                            r"偵查不公開", r"不要掛(電話|斷)"), 25),
    "payment": ("要求付款或轉帳", (r"匯款", r"轉帳", r"ATM", r"atm", r"遊戲點數", r"(超商|便利商店).{0,6}(代碼|繳費|點數)",
                                r"購買點數", r"虛擬貨幣", r"USDT", r"比特幣", r"提領", r"提款", r"面交",
                                r"交給.{0,4}(專員|人員)", r"安全帳戶", r"監管帳戶",
                                r"(轉|匯|存)(到|入|進).{0,8}(帳戶|戶頭)", r"存款.{0,6}(轉|領|提)"), 30),
    "credential": ("索取個資或密碼", (r"驗證碼", r"OTP", r"密碼", r"身分證(字號)?", r"卡號", r"安全碼",
                                   r"網銀.{0,4}帳(號|密)", r"存摺", r"提款卡"), 30),
    "move_channel": ("要你改用 LINE 或私下聯絡", (r"加(我的)?(LINE|line|賴)", r"LINE\s*ID", r"line\s*id",
                                              r"私訊", r"另一支電話"), 15),
}

# A sentence like "本行絕不會要求您提供密碼" is safety advice, not a red flag.
NEGATION_GUARD = re.compile(r"(不會|絕不|請勿|切勿|不要提供|千萬不要|謹防|小心詐騙)")

PHONE_RE = re.compile(r"(\+886[\s-]?9\d{2}[\s-]?\d{3}[\s-]?\d{3}|09\d{2}[\s-]?\d{3}[\s-]?\d{3}|0[2-8][\s-]?\d{3,4}[\s-]?\d{4}|0800[\s-]?\d{3}[\s-]?\d{3})")
ACCOUNT_RE = re.compile(r"(?<!\d)\d{10,16}(?!\d)")
SENTENCE_SPLIT = re.compile(r"(?<=[。！？!?；;\n])")


@dataclass
class Evidence:
    sentence: str
    labels: list[str]  # Chinese labels of what was found in this sentence


@dataclass
class RuleResult:
    score: int
    level: str  # "green" | "yellow" | "red"
    tactics: list[str] = field(default_factory=list)  # tactic ids
    tactic_names: list[str] = field(default_factory=list)
    signals: list[str] = field(default_factory=list)  # signal ids
    evidence: list[Evidence] = field(default_factory=list)
    urls: list[UrlFinding] = field(default_factory=list)
    phones: list[str] = field(default_factory=list)
    accounts: list[str] = field(default_factory=list)
    text: str = ""


def normalize(text: str) -> str:
    text = (text or "").strip()
    if _s2tw is not None:
        text = _s2tw.convert(text)
    return text


def level_for(score: int) -> str:
    if score >= 60:
        return "red"
    if score >= 30:
        return "yellow"
    return "green"


def analyze_text(text: str) -> RuleResult:
    text = normalize(text)
    tactic_hits: dict[str, Tactic] = {}
    signal_hits: set[str] = set()
    evidence: list[Evidence] = []

    for sentence in (s.strip() for s in SENTENCE_SPLIT.split(text)):
        if not sentence:
            continue
        guarded = bool(NEGATION_GUARD.search(sentence))
        labels: list[str] = []
        for t in TACTICS:
            if any(re.search(p, sentence) for p in t.patterns):
                tactic_hits[t.id] = t
                labels.append(t.name)
        for sid, (name, patterns, _w) in SIGNALS.items():
            if any(re.search(p, sentence) for p in patterns):
                # Advice such as "請勿提供密碼" mentions a red-flag word without asking for it.
                if guarded and sid in {"credential", "payment", "secrecy"}:
                    continue
                signal_hits.add(sid)
                labels.append(name)
        if labels:
            evidence.append(Evidence(sentence=sentence, labels=labels))

    urls = [check_url(u) for u in extract_urls(text)]
    bad_urls = [u for u in urls if u.score >= 30]

    score = 0
    if tactic_hits:
        score += max(t.weight for t in tactic_hits.values())
        score += 5 * (len(tactic_hits) - 1)
    score += sum(SIGNALS[s][2] for s in signal_hits)
    if bad_urls:
        score += max(u.score for u in bad_urls) // 2 + 10
    # The classic pattern: a story (tactic) + "send money / give your code" = scam.
    if tactic_hits and signal_hits & {"payment", "credential"}:
        score += 15
    if not tactic_hits and not bad_urls:
        score = min(score, 45)  # a lone "ATM" or "password" is not enough for red
    score = max(0, min(score, 100))

    phones = list(dict.fromkeys(m.group(0) for m in PHONE_RE.finditer(text)))
    phone_digits = {re.sub(r"\D", "", p) for p in phones}
    accounts = [a for a in dict.fromkeys(ACCOUNT_RE.findall(text)) if a not in phone_digits]

    return RuleResult(
        score=score,
        level=level_for(score),
        tactics=list(tactic_hits),
        tactic_names=[t.name for t in tactic_hits.values()],
        signals=sorted(signal_hits),
        evidence=evidence,
        urls=urls,
        phones=phones,
        accounts=accounts,
        text=text,
    )
