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
    sources: tuple[str, ...]  # ids in docs/SOURCES.md


# Tactics follow the 25 official categories of the NPA 165 Dashboard (source D1,
# https://165dashboard.tw/fraud-method; full phrase list in
# app/knowledge/165_fraud_methods.json). The regexes pick the key words of those
# official phrases; layer 2 (app/retriever.py) matches the full phrases.
# Every pattern traces back to a source in docs/SOURCES.md.
def _t(id_, name, patterns, weight, *sources):
    return Tactic(id_, name, tuple(patterns), weight, ("D1",) + sources)


TACTICS: tuple[Tactic, ...] = (
    _t("fake_official", "假冒機構(公務員)詐騙",
       [r"檢察官", r"地檢署", r"法院", r"警察局", r"刑事局", r"偵查", r"通緝", r"洗錢", r"監管帳戶",
        r"筆錄", r"傳票", r"拘票", r"涉嫌", r"證件.{0,4}(遭|被)冒用", r"(身分|身分證|委託書).{0,6}(遭|被)(人)?冒用",
        r"核對身分", r"公證金", r"擔保金", r"(財產|資產).{0,4}(代管|扣押|集中保管)", r"健保卡.{0,4}盜刷",
        r"移送.{0,4}檢察", r"電話監聽", r"洩密罪", r"回報行蹤", r"假公文", r"凍結管制命令",
        r"收公文傳真", r"轉接.{0,6}(警察|檢察|地檢署|法院|165|專員)"], 30, "S1", "S2", "S3", "S5"),
    _t("guess_who", "猜猜我是誰詐騙",
       [r"猜猜我是誰", r"你猜我是誰", r"我換(了)?(新)?(電話|號碼|手機|LINE|line)", r"新的(LINE|line|號碼)",
        r"手機壞了", r"(感冒|沙啞).{0,6}聲音|聲音.{0,6}(感冒|沙啞)", r"訊號不好", r"支票.{0,4}跳票",
        r"手頭.{0,2}緊", r"借(我)?(一點)?錢", r"急用", r"週轉", r"周轉"], 30, "S3", "S6", "S7"),
    _t("line_hijack", "盜(冒)用 LINE 帳號詐騙",
       [r"舊帳號.{0,4}刪", r"刪(除|掉).{0,4}舊帳號", r"借.{0,6}(繳|還).{0,6}(信用卡|帳單|貸款)"], 25),
    _t("installment", "假消費異常(騙買家)詐騙",
       [r"解除分期", r"重複(扣款|訂單|成立)", r"(設定|系統)錯誤", r"誤設", r"自動續(約|訂)", r"定期訂購",
        r"(被|誤)設定.{0,6}分期", r"多筆分期", r"異常金流", r"關閉個資", r"財力證明",
        r"升級(成)?(高級|VIP)?會員", r"取消訂單"], 30, "S3", "S4", "S8"),
    _t("investment", "假投資詐騙",
       [r"保證獲利", r"穩賺", r"飆股", r"帶單", r"投資(群組|秘笈)", r"高(額)?(報酬|收益)", r"零風險", r"入金",
        r"出金", r"老師.{0,6}(推薦|帶)", r"股票健檢", r"持股診斷", r"當沖", r"抽籤.{0,6}(漏洞|必中)",
        r"AI投資機器人", r"優先.{0,4}(申購|買賣權)", r"自證金", r"風險認證金", r"不可備註",
        r"(工程款|裝潢款|修繕).{0,8}(告知|說)"], 30, "S3", "S7", "S9"),
    _t("phishing", "釣魚連結詐騙",
       [r"帳(戶|號).{0,6}(停用|凍結|異常|鎖定|即將失效)", r"異常登入", r"(配送|派送)失敗", r"重新(確認|填寫)?地址",
        r"地址(不完整|錯誤|有誤)", r"補(繳|足)?運費", r"關稅", r"退稅", r"付款異常", r"系統.{0,4}升級",
        r"貸款.{0,6}(已)?(批准|核准)", r"話費.{0,4}欠", r"檢測報告", r"驗證.{0,4}身分", r"重新(登入|驗證)",
        r"點數.{0,4}(到期|即將失效)", r"禮品卡", r"點(擊|選)?.{0,6}連結"], 25, "S4", "S10", "S11"),
    _t("romance_invest", "假交友(投資詐財)詐騙",
       [r"財富自由", r"算力機", r"虛擬礦機", r"泰達幣", r"共同(投資|經營)", r"NFT", r"入股",
        r"(海外|國外).{0,6}(高薪|工作)"], 25),
    _t("romance_marriage", "假交友(徵婚詐財)詐騙",
       [r"軍醫", r"機長", r"聯合國.{0,6}(寄|包裹)", r"(海外|國外).{0,6}(寄|禮品|包裹)", r"外幣收款",
        r"借用.{0,4}帳戶", r"SIM\s*卡", r"賣貨便", r"移民.{0,10}財力"], 25),
    _t("sex_scam", "色情應召詐財詐騙",
       [r"援交", r"裸聊", r"出場費", r"解鎖.{0,6}(資料|照片)", r"儲值金幣", r"證明.{0,4}不是警察", r"側錄",
        r"八大行業"], 25),
    _t("fake_buyer", "假買家騙賣家詐騙",
       [r"賣場.{0,10}(簽署|簽約|認證|禁售|凍結|開通)", r"實名認證", r"誠信認證", r"金流(協定|服務)",
        r"三方認證", r"交易保障(協議|合約)", r"託運條款", r"洗錢法制法聲明", r"保障合約", r"虛擬認證",
        r"款項.{0,6}(次日|隔日).{0,4}回沖"], 30),
    _t("prize", "假中獎通知詐騙",
       [r"中獎", r"抽中", r"盲盒", r"砸金蛋", r"領獎", r"獎金.{0,6}(提領|領取|稅|兌現)", r"帳戶核實金",
        r"代付沖正", r"第三方金流"], 25),
    _t("fake_job", "假求職詐騙",
       [r"家庭代工", r"節稅", r"博弈徵才", r"衝流量", r"購買材料", r"打字員", r"高薪.{0,6}預支",
        r"虛擬貨幣小幫手", r"(寄|放).{0,8}(卡片|提款卡|金融卡|存簿|存摺)", r"置物櫃", r"空軍一號"], 30),
    _t("fake_loan", "假借銀行貸款詐騙",
       [r"超低利率", r"絕對過件", r"免(擔保|聯徵)", r"(不需|不用).{0,4}(擔保|聯徵|財力證明)", r"當日撥款",
        r"(律師|審核|保險)費", r"債務整合", r"電話轉接器"], 25),
    _t("fake_shopping", "假網拍詐騙",
       [r"(珠寶|賭石).{0,4}直播", r"便宜.{0,4}(珠寶|二手車)", r"特賣會", r"代購.{0,6}門票", r"私下交易",
        r"先匯款.{0,6}(保留|留)", r"一頁式", r"多個.{0,4}帳戶.{0,4}匯款", r"金流.{0,6}問題.{0,10}匯款"], 20),
    _t("fake_ad", "假廣告詐騙",
       [r"看房.{0,8}(訂金|匯款|優先)", r"代辦看護證", r"預付.{0,6}租金", r"代辦費"], 20),
    _t("account_card", "騙取金融帳戶(卡片)詐騙",
       [r"(寄回|寄送|交付|提供).{0,6}(金融卡|提款卡|卡片)", r"驗證卡片", r"健保公益基金",
        r"(證件|存摺).{0,8}置物櫃"], 30),
    _t("game", "虛擬遊戲詐騙",
       [r"遊戲(帳號|裝備|點數).{0,8}(交易|買賣)", r"(國際)?擔保平台", r"儲值.{0,6}(解凍|退款)",
        r"點數卡.{0,6}拍照"], 20),
    _t("fake_charity", "假慈善機關(急難救助)詐騙",
       [r"(基金會|公益團體).{0,8}(補助|禮品)", r"健保基金", r"認證費", r"信用積分", r"電信預付卡",
        r"海外照會", r"跨國審核", r"公益帳戶", r"補助"], 25),
    _t("prepay", "假預付型消費詐騙",
       [r"先(匯|付|轉).{0,4}(訂金|一半)", r"留貨", r"名額有限", r"早鳥.{0,8}只到今天",
        r"平台規定.{0,8}(全額|付款)", r"保留.{0,4}(房子|商品|票)"], 20),
    _t("fake_courier", "假快遞詐騙", [r"貨到付款.{0,10}(沒訂|不認識|沒買)"], 15),
    _t("sim_purchase", "收購郵銀簿(電信門號)詐騙",
       [r"申辦.{0,8}門號.{0,8}(報酬|酬勞|賺)", r"收購.{0,4}(存簿|門號|帳戶|郵局簿)"], 25),
    _t("bec", "竄改電子商務郵件詐騙",
       [r"(新|加入).{0,4}公務群組", r"倉儲服務費", r"進口預付貨款"], 25),
    _t("card_fraud", "信用卡遭盜刷詐騙",
       [r"(有效期限|認證碼|安全碼).{0,10}(認證|驗證)", r"只是認證.{0,6}不會扣款"], 20),
    _t("fake_sales", "假推銷詐騙", [r"靈骨塔", r"塔位", r"代管.{0,4}過戶"], 25),
    _t("lottery", "六合彩詐騙",
       [r"六合彩", r"控制開獎", r"彩券.{0,4}內部人員", r"稽查人員", r"開獎.{0,6}退還"], 25),
)

# Signals are not a scam type but raise the risk of any type:
# id -> (Chinese label, patterns, weight, source ids)
SIGNALS: dict[str, tuple[str, tuple[str, ...], int, tuple[str, ...]]] = {
    "pressure": ("催促時間", (r"馬上", r"立刻", r"現在就", r"今天(內|之前)", r"限時", r"否則", r"逾期",
                             r"來不及", r"緊急", r"\d+\s*(分鐘|小時)內"), 15, ("S1", "S2", "S4")),
    "secrecy": ("要求保密", (r"不要(告訴|跟).{0,6}(家人|別人|任何人|銀行)", r"保密", r"不能(說|講)",
                            r"偵查不公開"), 25, ("S1", "S2")),
    "stay_on_line": ("不准掛電話、要你直接撥 165", (r"不要掛(電話|斷)", r"不(用|要)掛斷.{0,8}(撥|打).{0,4}165",
                                                r"直接(撥|打).{0,4}165"), 25, ("S5",)),
    "payment": ("要求付款或轉帳", (r"匯款", r"轉帳", r"ATM", r"atm", r"網銀.{0,4}操作", r"遊戲點數",
                                r"(超商|便利商店).{0,6}(代碼|繳費|點數)", r"購買點數", r"虛擬貨幣", r"USDT",
                                r"比特幣", r"提領", r"提款", r"安全帳戶", r"監管帳戶",
                                r"(轉|匯|存)(到|入|進).{0,8}(帳戶|戶頭)", r"存款.{0,6}(轉|領|提)"),
                30, ("S1", "S2", "S3", "S8", "S9")),
    "hand_over": ("要你交出金融卡或現金", (r"(交(給|出)|寄).{0,8}(金融卡|提款卡|存摺|現金)", r"面交",
                                         r"花盆", r"便當盒", r"指定地點", r"交給.{0,4}(專員|人員)"),
                  30, ("S1", "S2")),
    "credential": ("索取個資或密碼", (r"驗證碼", r"OTP", r"密碼", r"身分證(字號)?", r"卡號", r"安全碼",
                                   r"網銀.{0,4}帳(號|密)", r"存摺", r"提款卡"), 30, ("S1", "S2", "S4")),
    "move_channel": ("要你改加 LINE 聯絡", (r"加(我的)?(LINE|line|賴)", r"LINE\s*ID", r"line\s*id",
                                          r"(LINE|line).{0,6}(定時)?回報", r"私訊"), 15, ("S1", "S4")),
    # Fake prize / order / account notices that ask you to check a card or log in (S12: the MOF e-invoice
    # platform never asks for card details; S4: phishing SMS that make you log in on a fake page).
    "card_check": ("要你確認信用卡或登入帳戶", (
        r"(確認|核對|驗證|更新|檢視|檢查).{0,12}(信用卡|付款方式|扣款方式|帳戶資料|帳戶資訊|會員資料|綁定)",
        r"(信用卡|付款方式).{0,12}(有效|正確)", r"登入.{0,16}(確認|驗證|查詢|核對)",
        r"(?i)confirm.{0,40}(credit card|payment method)", r"(?i)log ?in.{0,40}(confirm|verify)"), 25, ("S12", "S4")),
    "foreign_number": ("境外門號", (r"\+(84|852|855|66|233)[\s-]?\d",), 20, ("S4",)),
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
    labels_en: list[str] = field(default_factory=list)  # the same labels in English


@dataclass
class RuleResult:
    score: int
    level: str  # "green" | "yellow" | "red"
    tactics: list[str] = field(default_factory=list)  # tactic ids
    tactic_names: list[str] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)  # ids in docs/SOURCES.md behind the hits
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
    # Screenshots wrap long lines inside a chat bubble ("驗證\n碼"): join a line
    # break unless it follows the end of a sentence, so a sentence is judged whole.
    text = re.sub(r"(?<![。！？!?：:\n])\n(?!\n)", "", text)
    # Some models put spaces between Chinese characters ("這 是 台 北").
    text = re.sub(r"(?<=[\u4e00-\u9fff，。？！、])[ \t]+(?=[\u4e00-\u9fff，。？！、])", "", text)
    # Speech-to-text spellings -> the wording of official notices.
    for a, b in (("身份", "身分"), ("賬", "帳"), ("偵察不公開", "偵查不公開")):
        text = text.replace(a, b)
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
        labels_en: list[str] = []
        for t in TACTICS:
            if any(re.search(p, sentence) for p in t.patterns):
                tactic_hits[t.id] = t
                labels.append(t.name)
                labels_en.append(TACTIC_EN.get(t.id, t.id))
        for sid, (name, patterns, _w, _src) in SIGNALS.items():
            if any(re.search(p, sentence) for p in patterns):
                # Advice such as "請勿提供密碼" mentions a red-flag word without asking for it.
                if guarded and sid in {"credential", "payment", "secrecy", "hand_over", "card_check"}:
                    continue
                signal_hits.add(sid)
                labels.append(name)
                labels_en.append(SIGNAL_EN.get(sid, sid))
        if labels:
            evidence.append(Evidence(sentence=sentence, labels=labels, labels_en=labels_en))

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
    if tactic_hits and signal_hits & {"payment", "credential", "hand_over"}:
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
        sources=sorted({sid for t in tactic_hits.values() for sid in t.sources}
                       | {src for sig in signal_hits for src in SIGNALS[sig][3]}),
        signals=sorted(signal_hits),
        evidence=evidence,
        urls=urls,
        phones=phones,
        accounts=accounts,
        text=text,
    )


# English names for the website's English mode (the Chinese names above are the
# official 165 Dashboard wording and stay the primary names).
TACTIC_EN: dict[str, str] = {
    "fake_official": "Impersonating officials (police, prosecutors)", "guess_who": "\"Guess who I am\" (fake relative)",
    "line_hijack": "Hijacked LINE account", "installment": "Fake billing error / cancel instalments",
    "investment": "Fake investment", "phishing": "Phishing link", "romance_invest": "Romance scam (investment)",
    "romance_marriage": "Romance scam (marriage / parcels)", "sex_scam": "Sex-service extortion",
    "fake_buyer": "Fake buyer cheating a seller", "prize": "Fake prize notice", "fake_job": "Fake job offer",
    "fake_loan": "Fake bank loan", "fake_shopping": "Fake online shopping", "fake_ad": "Fake advertisement",
    "account_card": "Collecting bank accounts / cards", "game": "Online game trading", "fake_charity": "Fake charity / relief",
    "prepay": "Fake prepaid purchase", "fake_courier": "Fake cash-on-delivery parcel",
    "sim_purchase": "Buying passbooks / SIM cards", "bec": "Business e-mail compromise",
    "card_fraud": "Credit card fraud", "fake_sales": "Fake sales (columbarium plots)", "lottery": "Fake lottery insider",
}
SIGNAL_EN: dict[str, str] = {
    "pressure": "Time pressure", "secrecy": "Asks you to keep it secret",
    "stay_on_line": "Don't hang up / call 165 on this line", "payment": "Asks for payment or transfer",
    "hand_over": "Asks you to hand over cards or cash", "credential": "Asks for personal data or codes",
    "move_channel": "Moves you to LINE", "foreign_number": "Foreign phone number",
    "card_check": "Asks you to confirm a card or log in",
}
