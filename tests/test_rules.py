from app.rules import analyze_text
from app.url_check import check_url, extract_urls


def test_fake_prosecutor_call_is_red():
    text = ("您好，這裡是台北地檢署，我是王檢察官。您的帳戶涉嫌洗錢，目前偵查不公開，"
            "請不要告訴家人。今天之內要把存款轉到監管帳戶，否則會發出拘票。")
    r = analyze_text(text)
    assert r.level == "red"
    assert "fake_official" in r.tactics
    assert {"secrecy", "payment", "pressure"} <= set(r.signals)


def test_simplified_chinese_from_asr_is_normalized():
    r = analyze_text("这里是地检署，你的账户涉嫌洗钱，请马上汇款到监管账户。")
    assert "fake_official" in r.tactics
    assert r.level == "red"


def test_guess_who_borrow_money():
    r = analyze_text("喂，猜猜我是誰？我換電話了。我出車禍急用，先匯款五萬給我。")
    assert r.level == "red"
    assert "guess_who" in r.tactics


def test_real_bank_notice_is_not_red():
    text = ("【玉山銀行】您的信用卡本期帳單已出帳，應繳金額 3,280 元。"
            "本行絕不會要求您提供密碼或驗證碼，請勿點擊不明連結。")
    r = analyze_text(text)
    assert r.level == "green"
    assert "credential" not in r.signals


def test_family_dinner_message_is_green():
    r = analyze_text("媽，我今天晚上七點回家吃飯，要不要順便買水果？")
    assert r.level == "green"
    assert r.score == 0


def test_lone_red_flag_word_is_not_red():
    r = analyze_text("我等一下去 ATM 領錢。")
    assert r.level != "red"


def test_parcel_sms_with_fake_link_is_red():
    r = analyze_text("【中華郵政】您的包裹地址不完整，派送失敗，請於24小時內補繳運費：post-tw.top/pay")
    assert r.level == "red"
    assert any(u.score >= 30 for u in r.urls)


def test_extract_bare_and_full_urls():
    urls = extract_urls("請點 https://bit.ly/3abc 或 ctbc-verify.top/login 處理")
    assert "https://bit.ly/3abc" in urls
    assert "ctbc-verify.top/login" in urls


def test_url_flags():
    assert "shortener" in check_url("https://reurl.cc/abc").flags
    assert "brand_impersonation" in check_url("https://ctbcbank-verify.top/login").flags
    assert "gov_lookalike" in check_url("http://etax-gov.com/refund").flags or \
        "brand_impersonation" in check_url("http://etax-gov.com/refund").flags
    assert "ip_host" in check_url("http://192.168.10.5/login").flags
    assert check_url("https://www.post.gov.tw/post/internet/").score == 0
    assert check_url("https://www.ctbcbank.com/").score == 0
    assert check_url("https://online-store.com/").flags == []


def test_phone_and_account_extraction():
    r = analyze_text("請打 0912-345-678，並匯到帳號 00123456789012。")
    assert "0912-345-678" in r.phones
    assert "00123456789012" in r.accounts


def test_official_phrases_from_npa_notice():
    # S1/S2: 證件遭冒用、核對身分、轉接、加LINE定時回報、交付金融卡
    text = ("這裡是戶政事務所，您的身分證遭人冒用，我幫您轉接警察局核對身分。"
            "請加LINE定時回報，並把金融卡交給專員保管。")
    r = analyze_text(text)
    assert r.level == "red"
    assert {"hand_over", "move_channel"} <= set(r.signals)
    assert "S1" in r.sources


def test_foreign_number_and_stay_on_line():
    r = analyze_text("您的帳號已被鎖定，請回撥 +855 12 345 678。不要掛斷，直接撥165查證。")
    assert {"foreign_number", "stay_on_line"} <= set(r.signals)
    assert r.level == "red"


def test_every_tactic_and_signal_has_a_source():
    from app.rules import SIGNALS, TACTICS
    assert all(t.sources for t in TACTICS)
    assert all(v[3] for v in SIGNALS.values())


def test_wrapped_screenshot_lines_keep_the_negation_guard():
    # A chat bubble wrapped "請勿提供密碼或驗證碼" across lines.
    text = "【玉山銀行】繳款截止日1/1\n5。本行絕不會以簡訊要求您提供密碼\n或驗證碼，如有疑問請撥打客服。"
    r = analyze_text(text)
    assert "credential" not in r.signals
    assert r.level == "green"


def test_asr_spelling_variants_are_normalized():
    r = analyze_text("偵察不公開，您的賬戶 涉 嫌 洗 錢，請 轉 到 監 管 帳 戶。")
    assert "secrecy" in r.signals
    assert "fake_official" in r.tactics
    assert "涉嫌洗錢" in r.text


def test_url_stops_before_chinese_text():
    from app.url_check import extract_urls

    assert extract_urls("請點 https://a-b.top/x?id=1完成驗證") == ["https://a-b.top/x?id=1"]


def test_fake_invoice_prize_asking_to_confirm_card():
    # Source S12: the MOF e-invoice platform never asks for card details.
    r = analyze_text("【中油】您的電子發票中獎了（五獎），獎金將入帳至您綁定的信用卡，請前往電子發票系統確認綁定之信用卡為有效狀態。")
    assert "prize" in r.tactics and "card_check" in r.signals


def test_card_check_negated_is_safety_advice():
    r = analyze_text("財政部電子發票平台不會要求您確認信用卡資料，請勿點擊不明連結。")
    assert "card_check" not in r.signals


def test_tactic_plus_signal_is_never_green():
    from app.judge import LlmVerdict, fuse
    r = analyze_text("您的發票中獎了，獎金新臺幣1,000元，請登入會員中心確認帳戶資料以便入帳。")
    assert r.tactics and r.signals and r.score >= 45
    v = fuse(r, LlmVerdict(level="green", score=5, tactic="無"), matches=[])
    assert v.level == "yellow"
    assert v.tactic != "無" and "165" in v.elder_message  # no "looks fine" spoken over a warning light
