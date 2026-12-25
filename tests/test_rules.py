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
