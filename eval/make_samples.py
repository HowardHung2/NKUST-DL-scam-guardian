"""Build the test-mode samples in samples/ and the answer sheet samples/manifest.csv.

Everything here is made up for this project: the voices are synthetic
(Microsoft Edge TTS, free, no Gemini cost) and the screenshots are drawn.
Like a labelled ML test set, manifest.csv gives each file its true label
(scam / legit), so the website's test mode and eval/run_samples.py can check
the system's answer against it.

Run: uv run python eval/make_samples.py   (files that already exist are kept)
"""

import csv
import shutil
import sys
import time
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

from app.asr import SAMPLE_RATE, decode_audio  # noqa: E402
from app.tts import synthesize  # noqa: E402
from eval.make_call_audio import CALLER, CALLS, ELDER  # noqa: E402
from eval.make_screenshots import FONT, wrap  # noqa: E402

OUT = ROOT / "samples"
VOICE = "zh-TW-HsiaoChenNeural"
VOICE_M = "zh-TW-HsiaoYuNeural"  # the male voice kept dropping long lines (2026-12-26)
CALLER2 = VOICE_M

# ---- extra calls (two speakers) -----------------------------------------
NEW_CALLS = {
    "call_scam_guesswho": [
        (CALLER2, "喂，阿姨，猜猜我是誰？"),
        (ELDER, "你是……小婷嗎？"),
        (CALLER2, "對啦，我小婷，我換新號碼了，舊的那支壞掉，你先把這支存起來。"),
        (ELDER, "好啊，怎麼突然打來？"),
        (CALLER2, "我跟朋友合夥做生意，支票明天就要跳票了，手頭很緊，可以先借我十五萬週轉嗎？"),
        (CALLER2, "今天下午三點前一定要匯，帳號我等一下用簡訊傳給你，千萬不要跟我媽講，她會擔心。"),
    ],
    "call_legit_clinic": [
        (CALLER2, "您好，這裡是仁愛診所，請問是王先生嗎？"),
        (ELDER, "是，我是。"),
        (CALLER2, "提醒您，明天上午十點有預約回診，記得帶健保卡跟上次的藥袋。"),
        (ELDER, "好，我知道了，謝謝。"),
        (CALLER2, "如果要改時間，可以打診所電話，或是直接到櫃檯說就可以了，祝您健康。"),
    ],
}

# ---- voice messages (one speaker, like a LINE voice message) --------------
VOICE_MSGS = {
    "voice_scam_prosecutor": (VOICE_M, "scam", "假冒機構(公務員)詐騙", "Impersonating officials",
                              "陳小姐您好，我是台北地檢署書記官。您的帳戶涉及一起洗錢案件，法院已經發出凍結令。"
                              "因為偵查不公開，請不要告訴家人，今天之內到銀行把存款轉到我們的監管帳戶，否則會被拘提。"),
    "voice_scam_grandson": (VOICE_M, "scam", "猜猜我是誰詐騙", "\"Guess who\" fake relative",
                            "阿嬤，是我啦，我手機摔壞了，這是我新的LINE。我在外面出了一點事，急用三萬塊，"
                            "你可以先去超商幫我買遊戲點數，把卡片背面的序號拍照傳給我嗎？不要跟爸爸說喔。"),
    "voice_scam_invest": (VOICE_M, "scam", "假投資詐騙", "Fake investment",
                          "大哥你好，我是投資群組的助理。老師這週帶的飆股保證獲利三成，名額只剩兩個，"
                          "今天下午收盤前先入金十萬元到平台，就可以跟著老師操作，穩賺不賠。"),
    "voice_legit_daughter": (VOICE, "legit", "家人", "Family",
                             "媽，我是小慧。提醒你明天下午兩點要回診拿血壓的藥，我十二點半開車去載你，"
                             "健保卡記得帶，中午不用煮，我們看完醫生一起去吃飯。"),
    "voice_legit_post": (VOICE, "legit", "郵局通知", "Post office",
                         "王先生您好，這裡是中正路郵局。您有一個掛號包裹，因為家裡沒有人，"
                         "已經放在郵局，請在七天內帶身分證和招領單到櫃檯領取就可以了。"),
    "voice_legit_friend": (VOICE_M, "legit", "朋友", "Friend",
                           "老林啊，禮拜六早上七點，我們一樣在公園門口集合去爬山，天氣預報說會變冷，"
                           "記得多帶一件外套，我會帶熱茶，到時候見。"),
}

# ---- screenshots ---------------------------------------------------------
SMS_FROM_EVAL = {  # drawn by eval/run_eval.py (reusing them keeps their cached reads free)
    "sms_scam_phishing": ("s07", "scam", "釣魚連結詐騙", "Phishing link"),
    "sms_scam_prize": ("s13", "scam", "假中獎通知詐騙", "Fake prize notice"),
    "sms_legit_bank": ("l01", "legit", "銀行通知", "Bank notice"),
    "sms_legit_otp": ("l14", "legit", "銀行通知（含驗證碼）", "Bank one-time code"),
}

EMAILS = {
    "email_scam_bank": ("legit-looking scam", "scam", "釣魚連結詐騙", "Phishing link",
                        "中國信託 客戶服務中心 <service@ctbc-secure-verify.top>",
                        "【重要】您的網路銀行帳戶已暫停使用",
                        ["親愛的客戶您好：",
                         "本行系統偵測到您的網路銀行帳戶於 12 月 25 日 23:48 有異常登入紀錄，登入地點為海外。"
                         "為保障您的資金安全，本行已暫時凍結您的帳戶部分功能，包含轉帳與信用卡線上交易。",
                         "依據金融監督管理委員會規定，您必須於 24 小時內完成身分驗證，逾期帳戶將永久停用，"
                         "且未完成驗證造成之損失由客戶自行負擔。",
                         "請點擊以下連結，登入後輸入您的身分證字號、網銀密碼及手機收到的簡訊驗證碼完成驗證：",
                         "https://ctbc-secure-verify.top/login?case=88213",
                         "完成驗證後，系統將於 30 分鐘內自動解除凍結。如已完成請忽略本信。",
                         "此為系統自動發送郵件，請勿直接回覆。",
                         "中國信託商業銀行 客戶服務中心 敬上"]),
    "email_legit_telecom": ("real-looking bill", "legit", "帳單通知", "Bill notice",
                            "中華電信 電子帳單 <ebill@cht.com.tw>",
                            "中華電信 115 年 12 月份電子帳單通知",
                            ["親愛的用戶您好：",
                             "您 115 年 12 月份的電信費用帳單已經產生，本期應繳金額為新台幣 699 元，"
                             "繳費期限為 116 年 1 月 10 日。",
                             "您已申請帳戶自動扣繳，本期費用將於繳費期限當日自動從您約定的帳戶扣款，無須另行繳費。",
                             "帳單明細請登入中華電信官方 App 或官網會員專區查詢；本公司不會以電子郵件要求您提供密碼、"
                             "信用卡卡號或簡訊驗證碼。",
                             "如對帳單內容有疑問，請撥打本公司客服專線 0800-080-123，或親洽各地服務中心。",
                             "為響應節能減碳，感謝您使用電子帳單。",
                             "中華電信 敬上",
                             "本郵件由系統自動發送，請勿直接回覆。"]),
}


def tts_pcm(voice: str, text: str) -> np.ndarray:
    for attempt in range(8):
        try:
            pcm = decode_audio(synthesize(text, voice, rate="+0%", retries=1))
            time.sleep(1.5)  # the free service rate-limits fast repeated requests
            return pcm
        except RuntimeError:
            time.sleep(5 + attempt * 5)
    raise RuntimeError(f"TTS kept failing for: {text}")


def save_mp3(audio: np.ndarray, path: Path) -> None:
    """Mono 16 kHz MP3: small enough to keep in the repository."""
    import av

    with av.open(str(path), "w", format="mp3") as out:
        st = out.add_stream("libmp3lame", rate=SAMPLE_RATE, layout="mono")
        st.codec_context.bit_rate = 48000
        pcm = (np.clip(audio, -1, 1) * 32767).astype(np.int16)
        step = 1152 * 8
        for i in range(0, len(pcm), step):
            fr = av.AudioFrame.from_ndarray(pcm[i:i + step].reshape(1, -1), format="s16", layout="mono")
            fr.sample_rate = SAMPLE_RATE
            for p in st.encode(fr):
                out.mux(p)
        for p in st.encode(None):
            out.mux(p)


def make_call(name: str, lines: list[tuple[str, str]], path: Path) -> None:
    pause = np.zeros(int(0.7 * SAMPLE_RATE), np.float32)
    wav = ROOT / "data" / "calls" / f"{name}.wav"
    if wav.exists():
        audio = decode_audio(wav.read_bytes())
    else:
        parts = []
        for voice, text in lines:
            parts += [tts_pcm(voice, text), pause]
        audio = np.concatenate(parts)
    save_mp3(audio, path)
    path.with_suffix(".txt").write_text("\n".join(t for _, t in lines), encoding="utf-8")


def draw_email(sender: str, subject: str, paras: list[str], pages: int, stem: Path) -> list[Path]:
    """A phone mail app showing one long e-mail, cut into scrolled screens with a little overlap."""
    w = 720
    body_f, small, subj = (ImageFont.truetype(FONT, s) for s in (30, 24, 34))
    tmp = ImageDraw.Draw(Image.new("RGB", (w, 10)))
    y = 40
    ops = []
    for line in wrap(subject, subj, w - 80, tmp):
        ops.append((y, line, subj, "black"))
        y += 48
    y += 16
    ops.append((y, wrap(sender, small, w - 80, tmp)[0], small, (60, 90, 140)))
    ops.append((y + 36, "收件者：我　今天 上午 8:12", small, (130, 130, 130)))
    y += 100
    for para in paras:
        for line in wrap(para, body_f, w - 80, tmp):
            ops.append((y, line, body_f, (30, 30, 30)))
            y += 44
        y += 22
    full_h = y + 60
    img = Image.new("RGB", (w, full_h), "white")
    d = ImageDraw.Draw(img)
    for yy, text, font, color in ops:
        d.text((40, yy), text, font=font, fill=color)
    d.line([(40, 200), (w - 40, 200)], fill=(225, 225, 225), width=2)
    page_h = (full_h + 120 * (pages - 1)) // pages
    out = []
    for i in range(pages):
        top = max(0, min(i * (page_h - 120), full_h - page_h))
        p = stem.parent / f"{stem.name}_{i + 1}.png"
        bar = Image.new("RGB", (w, 70), (247, 247, 249))
        ImageDraw.Draw(bar).text((w // 2, 35), f"郵件　{i + 1}/{pages}", font=small, fill=(90, 90, 90), anchor="mm")
        page = Image.new("RGB", (w, page_h + 70), "white")
        page.paste(bar, (0, 0))
        page.paste(img.crop((0, top, w, top + page_h)), (0, 70))
        page.save(p)
        out.append(p)
    return out


def main() -> None:
    for sub in ("calls", "voice", "images"):
        (OUT / sub).mkdir(parents=True, exist_ok=True)
    rows = []

    descr = {"call_scam_prosecutor": ("假冒戶政轉接檢警、要求轉到監管帳戶", "Fake registry office -> fake police -> 'supervised account'", "假冒機構(公務員)詐騙", "Impersonating officials"),
             "call_normal_son": ("兒子打來說週末回家", "Son calls about coming home this weekend", "家人", "Family"),
             "call_scam_guesswho": ("猜猜我是誰、換新號碼、急借錢", "'Guess who', new number, urgent loan", "猜猜我是誰詐騙", "\"Guess who\" fake relative"),
             "call_legit_clinic": ("診所提醒明天回診", "Clinic reminds about tomorrow's visit", "醫療提醒", "Medical reminder")}
    for name, lines in {**CALLS, **NEW_CALLS}.items():
        path = OUT / "calls" / f"{name}.mp3"
        if not path.exists():
            make_call(name, lines, path)
            print("wrote", path)
        d_zh, d_en, cat, cat_en = descr[name]
        rows.append({"id": name, "type": "call", "files": f"calls/{name}.mp3",
                     "label": "legit" if ("normal" in name or "legit" in name) else "scam",
                     "category": cat, "category_en": cat_en, "description": d_zh, "description_en": d_en,
                     "transcript": " / ".join(t for _, t in lines)})

    for name, (voice, label, cat, cat_en, text) in VOICE_MSGS.items():
        path = OUT / "voice" / f"{name}.mp3"
        if not path.exists():
            save_mp3(tts_pcm(voice, text), path)
            print("wrote", path)
        rows.append({"id": name, "type": "voice", "files": f"voice/{name}.mp3", "label": label,
                     "category": cat, "category_en": cat_en, "description": text[:28] + "…",
                     "description_en": f"Synthetic voice message ({cat_en})", "transcript": text})

    import json
    items = {json.loads(x)["id"]: json.loads(x) for x in (ROOT / "eval" / "dataset.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()}
    for name, (eid, label, cat, cat_en) in SMS_FROM_EVAL.items():
        src = ROOT / "data" / "eval_screens" / f"{eid}.png"
        dst = OUT / "images" / f"{name}.png"
        if not dst.exists():
            if src.exists():
                shutil.copy(src, dst)
            else:
                from eval.make_screenshots import draw_sms
                draw_sms("+886 9xx xxx xxx" if label == "scam" else cat, items[eid]["text"], dst)
        rows.append({"id": name, "type": "image", "files": f"images/{name}.png", "label": label,
                     "category": cat, "category_en": cat_en, "description": "簡訊截圖（1 張）",
                     "description_en": "SMS screenshot (1 image)", "transcript": items[eid]["text"]})

    for name, (_, label, cat, cat_en, sender, subject, paras) in EMAILS.items():
        files = sorted((OUT / "images").glob(f"{name}_*.png"))
        if not files:
            files = draw_email(sender, subject, paras, 2, OUT / "images" / name)
            print("wrote", [f.name for f in files])
        rows.append({"id": name, "type": "image", "files": ";".join(f"images/{f.name}" for f in files),
                     "label": label, "category": cat, "category_en": cat_en,
                     "description": f"電子郵件截圖（{len(files)} 張，往下捲動）",
                     "description_en": f"E-mail screenshots ({len(files)} images, scrolled)",
                     "transcript": subject + " / " + " ".join(paras)})

    with (OUT / "manifest.csv").open("w", encoding="utf-8", newline="") as f:
        wr = csv.DictWriter(f, fieldnames=["id", "type", "files", "label", "category", "category_en",
                                           "description", "description_en", "transcript"])
        wr.writeheader()
        wr.writerows(rows)
    print(f"manifest: {len(rows)} samples ({sum(r['label'] == 'scam' for r in rows)} scam)")


if __name__ == "__main__":
    main()
