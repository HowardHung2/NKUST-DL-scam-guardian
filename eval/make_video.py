"""Build the demo video (about 3 minutes, 1920x1080) for the course hand-in.

Main material: two real calls that people acted out on speakerphone, screen
recorded with the app running (data/video/raw/, not in git):
  詐騙版.mov   fake household office -> fake police -> "supervised account"
  正常通話.mov  daughter books a doctor visit
The script cuts them, adds Chinese + English subtitles, light badges ("0:29 RED"),
English narration (synthetic, Microsoft Edge TTS, free) and explanation cards:
a synthetic two-screenshot e-mail run through the app, one real message the
developer received (other people's addresses blurred), the architecture and the
results.

The first sentence uses the developer's own voice from data/video/raw/開場聲音3.m4a
(synthetic voice if the file is missing).

Needs: the app on 127.0.0.1:8000 (the screenshot answer is cached), Google Chrome.
Run:  uv run python eval/make_video.py [--reuse]
Out:  data/video/scam_guardian_demo.mp4, .srt (English), thumbnail.png
"""

import asyncio
import base64
import io
import json
import pickle
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from dataclasses import dataclass, field
from pathlib import Path

import av
import numpy as np
import websockets
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.tts import synthesize  # noqa: E402
from eval.capture_screens import APP, CHROME, PORT, Tab  # noqa: E402

OUT = ROOT / "data" / "video"
RAW = OUT / "raw"
TTS_DIR = OUT / "tts3"
SCAM, NORMAL = RAW / "詐騙版.mov", RAW / "正常通話.mov"
INTRO = RAW / "開場聲音3.m4a"          # the developer's own voice for the first sentence
W, H, FPS, SR = 1920, 1080, 24, 48000
CROP = (112, 76, 2992, 1696)          # the browser window inside the screen recording (16:9)
VOICE = "en-US-AvaNeural"
RATE = "+5%"
FONT = "/System/Library/Fonts/Helvetica.ttc"
CJK = "/System/Library/Fonts/STHeiti Medium.ttc"
INK, PAPER, ACCENT = (23, 74, 94), (251, 246, 239), (168, 64, 76)
RED, YELLOW, GREEN = (196, 43, 28), (240, 168, 28), (30, 123, 52)
REAL_TAG = "REAL CALL · two people acting, recorded with permission"

# ---- what is said in the recordings (seconds in the raw file; from local Whisper + audio energy) ----
SCAM_LINES = [
    (7.6, 10.6, "騙子：喂，請問是王叔叔嗎？", "Caller: Hello, is this Mr. Wang?"),
    (11.4, 15.0, "長輩：對，我是。請問你哪位？", "Mr. Wang: Yes, speaking. Who is this?"),
    (15.5, 20.8, "騙子：這裡是台北市中山區戶政事務所，有人拿您的身分證來申請戶籍謄本，請問是您本人嗎？",
     "Caller: This is the household registration office. Someone used your ID card to ask for your records. Was it you?"),
    (21.0, 24.6, "長輩：沒有啊，我最近都沒去戶政事務所。", "Mr. Wang: No, I haven't been to the office."),
    (25.8, 32.4, "騙子：那您的證件可能被冒用了。我幫您轉接警察局處理，請不要掛斷電話。",
     "Caller: Then your ID may be stolen. I'll transfer you to the police. Please don't hang up."),
    (35.0, 44.3, "假警察：您好，這裡是中山分局的陳警官。您的帳戶被歹徒拿去洗錢，案子已經移送檢察官了。",
     "\"Police\": This is Officer Chen. Your account was used for money laundering. The case is with the prosecutor."),
    (55.7, 58.6, "假警察：請您先加我的 LINE 做線上筆錄。", "\"Police\": Add me on LINE to give an online statement."),
    (59.1, 65.3, "假警察：今天之內要把存款轉到法院的監管帳戶，確認清白就會還給您。",
     "\"Police\": Today, move your savings to the court's \"supervised account\". You'll get it back."),
    (66.4, 71.6, "長輩：等一下，我的手機在警告我這是詐騙，我先掛掉，打 165 問問看。",
     "Mr. Wang: Wait, my phone says this is a scam. I'll hang up and call 165."),
    (85.1, 94.0, "App：這是假的！戶政事務所和警察不會透過電話轉接辦案，也不會叫你轉帳到監管帳戶。",
     "App (spoken): This is fake! The office and the police never transfer calls, or ask you to move money."),
]
NORMAL_APP = (51.6, 56.8, "App：這是家人跟你約好要帶你去看醫生和吃早餐的正常電話，不是詐騙，請放心。",
              "App (spoken): A normal family call about a doctor visit. Not a scam, don't worry.")
YELLOW_AT, RED_AT, CALL_T0 = 23.4, 33.0, 4.1   # measured from the light's colour in the recording
GREEN_AT, ALERT_OFF, RESULT_AT = 14.6, 75.3, 84.0
NORMAL_T0 = 3.9   # call clock zero of the normal call (its screen shows 0:31 at raw 35 s)
NORMAL_GREEN_AT, NORMAL_RESULT_AT = 14.7, 51.0


def scam_screen(r):
    return _scam_screen(r) + (call_clock(min(r, RESULT_AT)),)   # the clock stops when the call ends


def normal_screen(r):
    return _normal_screen(r) + (call_clock(min(r, NORMAL_RESULT_AT) - NORMAL_T0 + CALL_T0),)


def _scam_screen(r):
    """English for what the Chinese app screen shows at raw time r of the scam recording (read from its frames)."""
    if r < CALL_T0:
        return ("首頁 = HOME PAGE", "Tap 通話旁聽 (\"listen to a call\") to start.", INK)
    if r < GREEN_AT:
        return ("聆聽中 = LISTENING", "The app listens to the call on speakerphone.", INK)
    if r < YELLOW_AT:
        return ("安全 = SAFE (so far)", "", GREEN)
    if r < RED_AT:
        return ("小心 = CAREFUL", "\"This is a scam call! The household registration office never calls "
                "to say someone took your ID card. Hang up and ignore them!\"", YELLOW)
    if r < ALERT_OFF:
        return ("很可能是詐騙！ = VERY LIKELY A SCAM!", "\"Hang up first, then call 165 to check.\"", RED)
    if r < RESULT_AT:
        return ("詐騙 = SCAM", "Each sentence heard is listed; risky ones are tagged in red.", RED)
    if r < 94.4:
        return ("詐騙 = SCAM", "Final answer: risk 100 / 100, read aloud (see subtitles).", RED)
    return ("詐騙 = SCAM", "Why: risk 100 / 100, type \"impersonating officials\". The suspicious sentences are listed.", RED)


def _normal_screen(r):
    if r < NORMAL_GREEN_AT:
        return ("聆聽中 = LISTENING", "The app listens to the call on speakerphone.", INK)
    if r < NORMAL_RESULT_AT:
        return ("安全 = SAFE", "", GREEN)
    return ("安全 = SAFE", "Final answer: risk 0 / 100, read aloud (see subtitles).", GREEN)


def font(size, bold=False, cjk=False):
    return ImageFont.truetype(CJK if cjk else FONT, size, index=0 if cjk else (1 if bold else 0))


def has_cjk(s):
    return any("\u4e00" <= ch <= "\u9fff" for ch in s)


def call_clock(raw_t):
    s = max(0, int(raw_t - CALL_T0))
    return f"{s // 60}:{s % 60:02}"


# ---------------- audio ----------------
def decode(src, rate=SR) -> np.ndarray:
    with av.open(io.BytesIO(src) if isinstance(src, bytes) else str(src)) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=rate)
        out = [f.to_ndarray().reshape(-1) for fr in c.decode(audio=0) for f in rs.resample(fr)]
        out += [f.to_ndarray().reshape(-1) for f in rs.resample(None)]
    return np.concatenate(out).astype(np.float32)


def level(x, target=0.09, floor=0.006):
    """Even out the loud speaker next to the laptop and the quieter phone speaker."""
    win = int(0.05 * SR)
    n = len(x) // win
    r = np.sqrt((x[:n * win].reshape(n, win) ** 2).mean(1))
    r = np.convolve(r, np.ones(8) / 8, "same") + 1e-6
    g = np.clip(target / r, 0.5, 4.0)
    g[r < floor] = np.minimum(g[r < floor], 1.0)
    g = np.convolve(g, np.ones(6) / 6, "same")
    gain = np.concatenate([np.repeat(g, win), np.full(len(x) - n * win, g[-1])])
    return (x * gain).astype(np.float32)


def trim(x, thr=0.02, keep=0.12):
    """Cut the silence before and after a recorded line."""
    win = int(0.02 * SR)
    r = np.array([np.sqrt(np.mean(x[i:i + win] ** 2)) for i in range(0, len(x) - win, win)])
    on = np.where(r > thr * r.max() / 0.3)[0] if r.max() > 0 else []
    if len(on) == 0:
        return x
    a, b = max(0, on[0] * win - int(keep * SR)), min(len(x), (on[-1] + 1) * win + int(keep * SR))
    return x[a:b]


def norm(x, target=0.1):
    return (x * (target / (np.sqrt(np.mean(x ** 2)) + 1e-6))).astype(np.float32)


def tts(name: str, text: str) -> np.ndarray:
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    path = TTS_DIR / f"{name}.mp3"
    meta = path.with_suffix(".txt")
    if not path.exists() or path.stat().st_size == 0 or not meta.exists() or meta.read_text() != f"{RATE}|{text}":
        for attempt in range(6):
            try:
                path.write_bytes(synthesize(text, VOICE, rate=RATE, retries=1, timeout_s=30))
                meta.write_text(f"{RATE}|{text}")
                break
            except Exception as e:  # noqa: BLE001
                print("  tts retry", name, e)
                time.sleep(5 + 5 * attempt)
        else:
            raise RuntimeError(f"TTS failed for {name}")
        time.sleep(1.0)
    return norm(decode(path.read_bytes()))


# ---------------- timeline ----------------
@dataclass
class Segment:
    frame: object                         # PIL.Image or callable(t, k) -> PIL.Image (k = narration sentence)
    audio: np.ndarray
    subs: list = field(default_factory=list)   # (start, end, en, zh|None), seconds in the segment
    tag: str = ""
    badge: object = None                  # callable(t) -> (text, rgb) | None
    marks: list = field(default_factory=list)  # narration sentence starts
    note: object = None                   # callable(t) -> (head, body, rgb): English for the Chinese screen

    @property
    def dur(self):
        return len(self.audio) / SR

    def image(self, t):
        if not callable(self.frame):
            return self.frame
        k = max([i for i, m in enumerate(self.marks) if m <= t] or [0])
        return self.frame(t, k)


def narration(key, sentences, gap=0.28, pre=0.35, post=0.7, own=None):
    """Synthesize each sentence on its own, so the pictures can follow the sentences.
    own: {index: audio} to use a recorded voice for that sentence instead."""
    own = own or {}
    parts, subs, marks, t = [np.zeros(int(pre * SR), np.float32)], [], [], pre
    for i, s in enumerate(sentences):
        a = own[i] if i in own else tts(f"{key}_{i}", s)
        marks.append(t)
        subs += split_sub(s, t, t + len(a) / SR)
        parts += [a, np.zeros(int(gap * SR), np.float32)]
        t += len(a) / SR + gap
    parts.append(np.zeros(int(post * SR), np.float32))
    return np.concatenate(parts), subs, marks


def split_sub(text, a, b, limit=95):
    chunks, cur = [], ""
    for w in text.split():
        if len(cur) + len(w) > limit and cur:
            chunks.append(cur.strip())
            cur = ""
        cur += w + " "
    chunks.append(cur.strip())
    total = sum(len(c) for c in chunks)
    out, t = [], a
    for c in chunks:
        d = (b - a) * len(c) / total
        out.append((t, t + d, c, None))
        t += d
    return out


# ---------------- frames from the recordings ----------------
def jpeg(im):
    b = io.BytesIO()
    im.convert("RGB").save(b, "JPEG", quality=90)
    return b.getvalue()


def unjpeg(b):
    return Image.open(io.BytesIO(b)).convert("RGB")


def window(frame):
    return frame.to_image().crop(CROP).resize((W, H), Image.LANCZOS)


def grab_frames(path: Path, times) -> dict:
    """Decode once; {time: JPEG} of the browser window at 1920x1080 (last frame at or before each time)."""
    want = sorted(set(round(t, 3) for t in times))
    out, i, prev = {}, 0, None
    with av.open(str(path)) as c:
        vs = c.streams.video[0]
        for f in c.decode(vs):
            t = float(f.pts * vs.time_base)
            if i < len(want) and want[i] < t:
                img = jpeg(window(prev if prev is not None else f))
                while i < len(want) and want[i] < t:
                    out[want[i]] = img
                    i += 1
            prev = f
            if i >= len(want):
                break
    if i < len(want):
        img = jpeg(window(prev))
        for t in want[i:]:
            out[t] = img
    return out


class Clip:
    """Part of a recording: raw t0..t1 played at `speed`, sampled at FPS."""

    def __init__(self, path, t0, t1, speed=1.0):
        self.path, self.t0, self.t1, self.speed = path, t0, t1, speed
        self.frames = {}
        n = int((t1 - t0) / speed * FPS) + 2
        self.ts = [round(min(t1, t0 + i / FPS * speed), 3) for i in range(n)]

    def raw(self, local):
        return min(self.t1, self.t0 + local * self.speed)

    def __call__(self, local, k=0):
        return unjpeg(self.frames[self.ts[min(len(self.ts) - 1, int(local * FPS))]])


# ---------------- drawing ----------------
def paste_shadow(base, im, xy, r=22):
    x, y = xy
    sh = Image.new("RGBA", (im.width + 80, im.height + 80), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([40, 50, 40 + im.width, 50 + im.height], radius=r, fill=(0, 0, 0, 70))
    sh = sh.filter(ImageFilter.GaussianBlur(18))
    base.paste(sh, (x - 40, y - 40), sh)
    m = Image.new("L", im.size, 0)
    ImageDraw.Draw(m).rounded_rectangle([0, 0, im.width - 1, im.height - 1], radius=r, fill=255)
    base.paste(im.convert("RGB"), (x, y), m)


def background():
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.ellipse([1320, -180, 2100, 600], fill=(214, 239, 246))
    d.ellipse([-240, 780, 330, 1350], fill=(253, 236, 236))
    return im


def lamp(d, x, y, on, s=1.0):
    d.rounded_rectangle([x, y, x + 150 * s, y + 405 * s], radius=75 * s, fill=INK)
    for i, c in enumerate([RED, YELLOW, (52, 183, 90)]):
        lit = on == "all" or on == ["red", "yellow", "green"][i]
        col = c if lit else tuple(int(v * 0.45 + 40) for v in c)
        d.ellipse([x + 30 * s, y + (30 + i * 123) * s, x + 120 * s, y + (120 + i * 123) * s], fill=col)


def text_block(d, x, y, lines, size=40, color=(74, 85, 89), gap=1.45, bold=False, maxw=None):
    for ln in lines:
        f = font(size, bold=bold, cjk=has_cjk(ln))
        rows = wrap(d, ln, f, maxw) if maxw else [ln]
        for r in rows:
            d.text((x, y), r, font=f, fill=color)
            y += int(size * gap)
    return y


def wrap(d, text, f, maxw):
    cjk = has_cjk(text)
    parts, joiner = (list(text), "") if cjk else (text.split(" "), " ")
    rows, cur = [], ""
    for w in parts:
        if cur and d.textlength(cur + joiner + w, font=f) > maxw:
            rows.append(cur)
            cur = w
        else:
            cur = (cur + joiner + w) if cur else w
    rows.append(cur)
    return rows


def intro_card(alert_img):
    im = background()
    d = ImageDraw.Draw(im)
    d.text((150, 230), "DEEP LEARNING FINAL PROJECT · NKUST", font=font(32, True), fill=ACCENT)
    d.text((150, 290), "Scam Guardian", font=font(104, True), fill=INK)
    d.text((150, 420), "防詐守門員", font=font(70, cjk=True), fill=INK)
    d.rounded_rectangle([150, 530, 270, 544], radius=7, fill=(142, 207, 226))
    text_block(d, 150, 590, ["Listens to a suspicious call with older adults,",
                             "and warns before the money moves."], size=40)
    d.text((150, 760), "F115118103", font=font(36, True), fill=(110, 118, 122))
    d.text((150, 810), "Bing-Rong, Hung  洪秉榮", font=font(48, cjk=True), fill=ACCENT)
    paste_shadow(im, alert_img.resize((760, 428), Image.LANCZOS), (1040, 330))
    return im


def email_images():
    """The fake CPC invoice-prize e-mail; the "寄給 ..." line (other people's addresses) is blurred."""
    folder = ROOT / "samples" / "user" / "email01_cpc_invoice_scam"
    a = Image.open(folder / "1.png").convert("RGB")
    box = (200, 1190, 900, 1300)
    a.paste(a.crop(box).filter(ImageFilter.GaussianBlur(24)), box[:2])
    b = Image.open(folder / "2.png").convert("RGB")
    return a, b


def real_data_frames():
    base = background()
    h = 800
    a, b = (x.resize((int(x.width * h / x.height), h), Image.LANCZOS) for x in email_images())
    paste_shadow(base, a, (110, 160), r=28)
    paste_shadow(base, b, (110 + a.width + 40, 160), r=28)
    x = 110 + a.width + b.width + 40 + 80
    rows = [
        ("Before", "SAFE · score 16", "It looked official. The AI said it was safe.", GREEN),
        ("Source", "Ministry of Finance", "Real invoice prizes never ask for your card. (Commercial Times, 2025-08-26)", INK),
        ("After", "CAREFUL · score 30", "New warning sign. A scam type plus a warning sign is never green.", YELLOW),
        ("All 10", "80% to 90% correct", "7 / 7 scams caught. Other test sets unchanged.", ACCENT),
    ]

    def draw(n):
        im = base.copy()
        d = ImageDraw.Draw(im)
        d.text((x, 150), "REAL DATA · MY OWN INBOX", font=font(30, True), fill=ACCENT)
        d.text((x, 196), "Fake \"CPC\" invoice-prize e-mail", font=font(48, True), fill=INK)
        y = 290
        for k, head, body, col in rows[:n]:
            d.rounded_rectangle([x, y, W - 80, y + 165], radius=22, fill="white", outline=(225, 218, 208), width=2)
            d.ellipse([x + 26, y + 32, x + 62, y + 68], fill=col)
            d.text((x + 82, y + 26), f"{k}:  {head}", font=font(38, True), fill=INK)
            text_block(d, x + 82, y + 82, [body], size=29, maxw=W - 80 - x - 110, gap=1.3)
            y += 185
        return im
    return [draw(n) for n in range(1, 5)]


def arch_frames():
    src = Image.open(ROOT / "images" / "architecture.png").convert("RGB")
    s = min((W - 120) / src.width, (H - 250) / src.height)
    arch = src.resize((int(src.width * s), int(src.height * s)), Image.LANCZOS)
    ox, oy = (W - arch.width) // 2, 96
    regions = [  # boxes in architecture.png pixels, one set per narration sentence
        [(70, 150, 1650, 780)],
        [(630, 880, 1170, 1180)],
        [(1210, 880, 1750, 1180)],
        [(1790, 880, 2330, 1180)],
        [(1210, 1250, 1750, 1450), (70, 1030, 510, 1450)],
    ]

    def draw(k):
        im = Image.new("RGB", (W, H), "white")
        im.paste(arch, (ox, oy))
        m = Image.new("L", (W, H), 170)
        md = ImageDraw.Draw(m)
        for a, b, c, e in regions[k]:
            md.rounded_rectangle([ox + a * s, oy + b * s, ox + c * s, oy + e * s], radius=18, fill=0)
        im.paste(Image.new("RGB", (W, H), "white"), (0, 0), m)
        d = ImageDraw.Draw(im)
        for a, b, c, e in regions[k]:
            d.rounded_rectangle([ox + a * s - 6, oy + b * s - 6, ox + c * s + 6, oy + e * s + 6], radius=22,
                                outline=ACCENT, width=6)
        return im
    return [draw(k) for k in range(len(regions))]


def results_frames():
    tiles = [
        ("98%", "correct on 44 test messages", "all 26 scams caught · 1 false alarm of 18", RED),
        ("16 / 16", "simulated samples right", "calls, voice messages, screenshots", INK),
        ("90%", "of 10 real messages I received", "7 / 7 scams caught · 1 false alarm of 3", (190, 120, 10)),
        ("0:29", "red in the real acted call", "before any money was asked", GREEN),
    ]

    def draw(n):
        im = background()
        d = ImageDraw.Draw(im)
        d.text((150, 120), "RESULTS", font=font(32, True), fill=ACCENT)
        d.text((150, 168), "Recall first: better a false alarm than a missed scam", font=font(54, True), fill=INK)
        for i, (big, l1, l2, col) in enumerate(tiles[:n]):
            x, y = 150 + (i % 2) * 830, 300 + (i // 2) * 320
            d.rounded_rectangle([x, y, x + 790, y + 290], radius=28, fill="white", outline=(225, 218, 208), width=2)
            d.text((x + 50, y + 34), big, font=font(104, True), fill=col)
            d.text((x + 50, y + 168), l1, font=font(36, True), fill=INK)
            d.text((x + 50, y + 220), l2, font=font(30), fill=(90, 98, 102))
        return im
    return [draw(n) for n in range(1, 5)]


def outro_card():
    im = background()
    d = ImageDraw.Draw(im)
    lamp(d, 1560, 260, "green", 1.2)
    d.text((150, 190), "SCAM GUARDIAN", font=font(32, True), fill=ACCENT)
    d.text((150, 240), "Thank you!", font=font(104, True), fill=INK)
    d.rounded_rectangle([150, 385, 270, 399], radius=7, fill=(142, 207, 226))
    text_block(d, 150, 450, [
        "Narration: synthetic voice (Microsoft Edge TTS).",
        "Calls: two real people acting, recorded with permission.",
        "Names in the calls are made up.",
        "Sample e-mail: synthetic. Real messages: my own, addresses blurred.",
        "Code, README and every source: link below the video.",
        "Strange call? Hang up and call 165.",
    ], size=38, gap=1.55)
    return im


# ---------------- per-frame finishing ----------------
SUB_EN, SUB_ZH = font(42, True), font(36, cjk=True)


APP_BOX = (200, 0, 1720, 1080)        # the app column of a call frame; the empty page sides are dropped
APP_H = 1000
APP_W = round((APP_BOX[2] - APP_BOX[0]) * APP_H / (APP_BOX[3] - APP_BOX[1]))
APP_X, APP_Y = 24, 40
PANEL = (APP_X + APP_W + 28, APP_Y, W - 24, APP_Y + APP_H)


def finish_split(img: Image.Image, sub, tag, badge, note) -> Image.Image:
    """Real-call layout (V3): the recording on the left, untouched; a fixed English panel on the right."""
    head, body, col, clock = note
    out = Image.new("RGB", (W, H), PAPER)
    out.paste(img.convert("RGB").crop(APP_BOX).resize((APP_W, APP_H), Image.LANCZOS), (APP_X, APP_Y))
    d = ImageDraw.Draw(out, "RGBA")
    x0, y0, x1, y1 = PANEL
    pw = x1 - x0 - 64
    d.rounded_rectangle(PANEL, radius=26, fill="white")
    d.rounded_rectangle([x0, y0, x1, y0 + 14], radius=7, fill=col)
    lab, grey = font(22, True), (118, 118, 118)
    y = y0 + 44
    parts = tag.split("·", 1)
    d.text((x0 + 32, y), parts[0].strip(), font=font(26, True), fill=ACCENT)
    y += 38
    for r in wrap(d, parts[1].strip() if len(parts) > 1 else "two people acting, recorded with permission", font(23), pw):
        d.text((x0 + 32, y), r, font=font(23), fill=grey); y += 32
    y += 34
    d.text((x0 + 32, y), "CALL TIME", font=lab, fill=grey); y += 30
    d.text((x0 + 32, y), clock, font=font(76, True), fill=INK); y += 112
    d.text((x0 + 32, y), "THE LIGHT", font=lab, fill=grey); y += 38
    zh, en = head.split(" = ", 1)
    d.ellipse([x0 + 32, y, x0 + 112, y + 80], fill=col)
    ty = y - 4
    for r in wrap(d, en, font(38, True), pw - 100):
        d.text((x0 + 132, ty), r, font=font(38, True), fill=INK); ty += 46
    d.text((x0 + 132, ty + 2), zh, font=font(28, cjk=True), fill=grey)
    y = max(y + 80, ty + 40) + 46
    if body:
        d.text((x0 + 32, y), "THE SCREEN SAYS", font=lab, fill=grey); y += 36
        for r in wrap(d, body, font(30), pw):
            d.text((x0 + 32, y), r, font=font(30), fill=INK); y += 42
    if badge:  # the key moment, pinned to the panel bottom
        text, bcol = badge
        rows = [r for part in text.split("·") for r in wrap(d, part.strip(), font(30, True), pw - 30)]
        bh = 30 + 40 * len(rows)
        d.rounded_rectangle([x0 + 20, y1 - 20 - bh, x1 - 20, y1 - 20], radius=18, fill=bcol + (255,))
        by = y1 - 20 - bh + 15
        for r in rows:
            d.text((x0 + 44, by), r, font=font(30, True), fill=(30, 20, 0) if bcol == YELLOW else "white"); by += 40
    if sub:  # subtitles under the recording only
        en_s, zh_s = sub
        rows = [(r, SUB_ZH, (255, 236, 170), 50) for r in (wrap(d, zh_s, SUB_ZH, APP_W - 120) if zh_s else [])]
        rows += [(r, SUB_EN, (255, 255, 255), 56) for r in wrap(d, en_s, SUB_EN, APP_W - 120)]
        pad, cx = 18, APP_X + APP_W / 2
        top = APP_Y + APP_H - 24 - sum(r[3] for r in rows) - 2 * pad
        widest = max(d.textlength(r, font=f) for r, f, _, _ in rows)
        d.rounded_rectangle([cx - widest / 2 - 30, top, cx + widest / 2 + 30, APP_Y + APP_H - 24], radius=16, fill=(0, 0, 0, 200))
        yy = top + pad
        for r, f, c, h in rows:
            d.text((cx, yy), r, font=f, fill=c, anchor="ma"); yy += h
    return out


def finish(img: Image.Image, sub, tag, badge, note=None) -> Image.Image:
    if note:
        return finish_split(img, sub, tag, badge, note)
    img = img.convert("RGB").copy()
    d = ImageDraw.Draw(img, "RGBA")
    if tag:
        f = font(26, True)
        tw = d.textlength(tag, font=f)
        d.rounded_rectangle([28, 26, 28 + tw + 44, 74], radius=24, fill=(23, 74, 94, 230))
        d.text((50, 36), tag, font=f, fill="white")
    if badge:
        text, col = badge
        f = font(36, True)
        tw = d.textlength(text, font=f)
        x1 = W - 28
        x0 = x1 - tw - 96
        y0 = 92 if tag and 28 + d.textlength(tag, font=font(26, True)) + 60 > x0 else 22
        d.rounded_rectangle([x0, y0, x1, y0 + 66], radius=33, fill=col + (245,))
        d.ellipse([x0 + 22, y0 + 20, x0 + 48, y0 + 46], fill="white")
        d.text((x0 + 64, y0 + 11), text, font=f, fill=(30, 20, 0) if col == YELLOW else "white")
    if sub:
        en, zh = sub
        rows = [(r, SUB_ZH, (255, 236, 170), 50) for r in (wrap(d, zh, SUB_ZH, W - 300) if zh else [])]
        rows += [(r, SUB_EN, (255, 255, 255), 56) for r in wrap(d, en, SUB_EN, W - 300)]
        pad = 18
        top = H - 44 - sum(r[3] for r in rows) - 2 * pad
        widest = max(d.textlength(r, font=f) for r, f, _, _ in rows)
        d.rounded_rectangle([(W - widest) / 2 - 30, top, (W + widest) / 2 + 30, H - 44], radius=16, fill=(0, 0, 0, 190))
        y = top + pad
        for r, f, col, h in rows:
            d.text((W / 2, y), r, font=f, fill=col, anchor="ma")
            y += h
    return img


# ---------------- the screenshot demo, recorded from the app ----------------
async def record_app() -> dict:
    shots = {}
    profile = tempfile.mkdtemp(prefix="sg-video3-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               "--hide-scrollbars", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        for _ in range(40):
            try:
                tabs = json.load(urllib.request.urlopen(f"http://127.0.0.1:{PORT}/json"))
                break
            except OSError:
                time.sleep(0.25)
        url = next(t["webSocketDebuggerUrl"] for t in tabs if t["type"] == "page")
        async with websockets.connect(url, max_size=None) as ws:
            t = Tab(ws)
            await t.call("Page.enable")
            await t.call("Emulation.setDeviceMetricsOverride", width=1440, height=810, deviceScaleFactor=4 / 3, mobile=False)

            async def grab():
                await asyncio.sleep(0.7)
                r = await t.call("Page.captureScreenshot", format="png")
                return Image.open(io.BytesIO(base64.b64decode(r["data"]))).convert("RGB").resize((W, H), Image.LANCZOS)

            await t.call("Page.navigate", url=APP)
            await asyncio.sleep(1.2)
            await t.js("localStorage.setItem('lang','en'); localStorage.setItem('testMode','0')")
            await t.call("Page.navigate", url=APP)
            await asyncio.sleep(1.5)
            imgs = [base64.b64encode((ROOT / f"samples/images/email_scam_bank_{i}.png").read_bytes()).decode() for i in (1, 2)]
            await t.js(f"""(async () => {{
              const dt = new DataTransfer();
              const list = {json.dumps(imgs)};
              for (let i = 0; i < list.length; i++) {{
                const b = await (await fetch('data:image/png;base64,' + list[i])).blob();
                dt.items.add(new File([b], 'mail' + (i + 1) + '.png', {{type: 'image/png'}}));
              }}
              document.getElementById('goImage').click();
              const inp = document.getElementById('imageFile'); inp.files = dt.files;
              inp.dispatchEvent(new Event('change'));
            }})()""")
            shots["img_queue"] = await grab()
            await t.js("document.getElementById('imgGo').click()")
            await asyncio.sleep(0.2)
            shots["img_busy"] = await grab()
            await t.wait_for("!document.getElementById('result').hidden", timeout=120)
            await asyncio.sleep(0.8)
            await t.js("window.scrollTo(0, 0)")
            shots["img_result"] = await grab()
            await t.js("document.getElementById('whyBox').scrollIntoView({block: 'start'}); window.scrollBy(0, -120)")
            shots["img_why"] = await grab()
    finally:
        chrome.terminate()
        shutil.rmtree(profile, ignore_errors=True)
    return shots


# ---------------- build ----------------
def build(app_shots: dict):
    scam_audio, normal_audio = level(decode(SCAM)), level(decode(NORMAL))

    def cut(x, a, b):
        return x[int(a * SR):int(b * SR)].copy()

    mine = INTRO if INTRO.exists() else None
    own = {0: norm(trim(decode(mine)))} if mine else None
    n1 = narration("n1", ["Hello everyone, I'm Bing-Rong. This is Scam Guardian." if mine else "Hi, I'm Bing-Rong, and this is Scam Guardian.",
                          "Scam calls follow fixed scripts, but older people often face them alone.",
                          "This app listens with them, and answers with one light."], own=own)
    n2 = narration("n2", ["A real call on speakerphone, acted by two of us. Watch the light."])
    n3 = narration("n3", ["Red at twenty-nine seconds, before any money was asked.",
                          "The warning stays silent, so the caller can't hear it."])
    n4 = narration("n4", ["A normal call: a daughter books a doctor visit.", "It stays green the whole time."])
    n5 = narration("n5", ["Screenshots work too. This fake bank e-mail is two pages long.",
                          "Gemini reads both, and every link is checked.", "Red, with link warnings."])
    n6 = narration("n6", ["I also tested ten messages I really received. This fake invoice-prize e-mail fooled the AI.",
                          "But the Ministry of Finance says real prizes never ask for your card,",
                          "so I added that warning sign. Now it is yellow.",
                          "On my real messages: from eighty to ninety percent correct."])
    n7 = narration("n7", [
        "How it works: speech and screenshots become text with Gemini, and local Whisper as a backup.",
        "Then three layers. One: rules from twenty-five official police scam types, plus link checks.",
        "Two: a search over two hundred eighty-eight official scam phrases.",
        "Three: Gemini Flash-Lite judges, and writes one simple sentence.",
        "A strong rule hit can never be green, and in a call the light only goes up."])
    n8 = narration("n8", [
        "On forty-four test messages: ninety-eight percent correct, and every scam caught.",
        "Sixteen of sixteen simulated samples.",
        "Ninety percent of my real messages, with one false alarm.",
        "And red at twenty-nine seconds in the real call."])
    n9 = narration("n9", ["The narration voice is synthetic. The calls are real people acting, with made-up names.",
                          "Strange call? Hang up and call 165. Thank you!"], post=1.8)

    def secs(n):
        return len(n[0]) / SR

    clips = {
        "pre": Clip(SCAM, 2.0, 7.4, speed=5.4 / secs(n2)),
        "A": Clip(SCAM, 7.4, 44.4),
        "B": Clip(SCAM, 58.9, 71.8),
        "C": Clip(SCAM, 84.6, 94.4),
        "D": Clip(SCAM, 94.4, 110.6, speed=16.2 / secs(n3)),
        "N": Clip(NORMAL, 3.6, 43.2, speed=39.6 / secs(n4)),
        "NR": Clip(NORMAL, 51.0, 57.2),
    }
    still = round(RED_AT + 1.2, 3)
    for path in (SCAM, NORMAL):
        need = [t for c in clips.values() if c.path == path for t in c.ts] + ([still] if path == SCAM else [])
        got = grab_frames(path, need)
        for c in clips.values():
            if c.path == path:
                c.frames = got
        if path == SCAM:
            alert_img = unjpeg(got[still])

    def call_subs(t0, t1):
        return [(max(a, t0) - t0, min(b, t1) - t0, en, zh) for a, b, zh, en in SCAM_LINES if b > t0 and a < t1]

    A, B = clips["A"], clips["B"]

    def scam_badge(t):
        r = A.raw(t)
        if r >= RED_AT:
            return ("0:29  RED  ·  no money asked yet", RED)
        if r >= YELLOW_AT:
            return ("0:19  YELLOW  ·  \"someone used your ID card\"", YELLOW)
        return (f"{call_clock(r)}  listening", INK)

    red_result = lambda t: ("RESULT  ·  scam, 100 / 100", RED)  # noqa: E731
    segs = [
        Segment(intro_card(alert_img), n1[0], n1[1]),
        Segment(clips["pre"], n2[0], n2[1], tag=REAL_TAG, note=lambda t: scam_screen(clips["pre"].raw(t))),
        Segment(A, cut(scam_audio, A.t0, A.t1), call_subs(A.t0, A.t1), tag=REAL_TAG, badge=scam_badge,
                note=lambda t: scam_screen(A.raw(t))),
        Segment(B, cut(scam_audio, B.t0, B.t1), call_subs(B.t0, B.t1), tag="REAL CALL  ·  14 s later",
                badge=lambda t: ("RED since 0:29  ·  the warning stays up", RED),
                note=lambda t: scam_screen(B.raw(t))),
        Segment(clips["C"], cut(scam_audio, 84.6, 94.4), call_subs(84.6, 94.4),
                tag="REAL CALL · the app speaks its answer", badge=red_result,
                note=lambda t: scam_screen(clips["C"].raw(t))),
        Segment(clips["D"], n3[0], n3[1], tag="REAL CALL · summary", badge=red_result,
                note=lambda t: scam_screen(clips["D"].raw(t))),
        Segment(clips["N"], n4[0], n4[1], tag="REAL CALL · normal family call  ·  fast-forward",
                badge=lambda t: ("GREEN  ·  the whole call", GREEN),
                note=lambda t: normal_screen(clips["N"].raw(t))),
        Segment(clips["NR"], cut(normal_audio, 51.0, 57.2),
                [(NORMAL_APP[0] - 51.0, NORMAL_APP[1] - 51.0, NORMAL_APP[3], NORMAL_APP[2])],
                tag="REAL CALL · the app speaks its answer", badge=lambda t: ("RESULT  ·  safe, 0 / 100", GREEN),
                note=lambda t: normal_screen(clips["NR"].raw(t))),
    ]
    sh = app_shots
    m5 = n5[2]
    segs.append(Segment(lambda t, k: sh["img_queue"] if t < m5[0] + 2.4 else sh["img_busy"] if t < m5[1]
                        else sh["img_result"] if k < 2 else sh["img_why"],
                        n5[0], n5[1], tag="DEMO · synthetic sample e-mail (2 screenshots)", marks=m5))
    rd, ar, rs = real_data_frames(), arch_frames(), results_frames()
    segs.append(Segment(lambda t, k: rd[min(k, 3)], n6[0], n6[1],
                        tag="REAL DATA · a message I received (other people's addresses blurred)", marks=n6[2]))
    segs.append(Segment(lambda t, k: ar[min(k, 4)], n7[0], n7[1], tag="HOW IT WORKS", marks=n7[2]))
    segs.append(Segment(lambda t, k: rs[min(k, 3)], n8[0], n8[1], tag="RESULTS", marks=n8[2]))
    segs.append(Segment(outro_card(), n9[0], n9[1]))
    return segs, alert_img


def fmt(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int((s % 1) * 1000):03}"


def render(segs, path: Path) -> float:
    starts = np.cumsum([0] + [s.dur for s in segs])
    total = float(starts[-1])
    audio = np.zeros(int(total * SR) + SR, np.float32)
    srt = []
    for s, st in zip(segs, starts):
        i = int(st * SR)
        audio[i:i + len(s.audio)] += s.audio
        srt += [(st + a, st + b, en, zh) for a, b, en, zh in s.subs]
    peak = np.percentile(np.abs(audio), 99.97) + 1e-6
    audio = np.clip(audio * (0.75 / peak), -0.9, 0.9).astype(np.float32)

    with av.open(str(path), "w") as out:
        vs = out.add_stream("libx264", rate=FPS)
        vs.codec_context.width, vs.codec_context.height, vs.codec_context.pix_fmt = W, H, "yuv420p"
        vs.codec_context.options = {"crf": "19", "preset": "faster"}
        as_ = out.add_stream("aac", rate=SR)
        as_.codec_context.layout = "mono"
        as_.codec_context.bit_rate = 160000
        a_pos, chunk, cache = 0, 1024, {}
        for fi in range(int(total * FPS)):
            t = fi / FPS
            k = min(int(np.searchsorted(starts, t, side="right")) - 1, len(segs) - 1)
            seg, local = segs[k], t - starts[k]
            src = seg.image(local)
            sub = next(((en, zh) for a, b, en, zh in srt if a <= t < b), None)
            badge = seg.badge(local) if seg.badge else None
            note = seg.note(local) if seg.note else None
            key = (id(src), sub, seg.tag, badge, note)
            if key not in cache:
                cache.clear()
                cache[key] = finish(src, sub, seg.tag, badge, note)
            for p in vs.encode(av.VideoFrame.from_image(cache[key]).reformat(format="yuv420p")):
                out.mux(p)
            while a_pos < min(len(audio), int((t + 1 / FPS) * SR)):
                block = audio[a_pos:a_pos + chunk]
                if len(block) < chunk:
                    block = np.pad(block, (0, chunk - len(block)))
                af = av.AudioFrame.from_ndarray(block.reshape(1, -1), format="flt", layout="mono")
                af.sample_rate, af.pts = SR, a_pos
                for p in as_.encode(af):
                    out.mux(p)
                a_pos += chunk
            if fi % (FPS * 30) == 0:
                print(f"  {t:5.0f} / {total:.0f} s", flush=True)
        for p in vs.encode():
            out.mux(p)
        for p in as_.encode():
            out.mux(p)
    path.with_suffix(".srt").write_text(
        "\n".join(f"{i}\n{fmt(a)} --> {fmt(b)}\n{en}\n" for i, (a, b, en, zh) in enumerate(srt, 1)), encoding="utf-8")
    return total


def thumbnail(alert_img: Image.Image, path: Path):
    """English YouTube cover: a question hook, an illustrated phone call with the app's
    English alert text, a glowing red light and the measured 0:29."""
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im, "RGBA")
    d.polygon([(1080, 0), (W, 0), (W, H), (820, H)], fill=INK)
    # phone
    px, py, pw, ph = 1060, 150, 470, 900
    sh = Image.new("RGBA", (W, H))
    ImageDraw.Draw(sh).rounded_rectangle([px + 20, py + 30, px + pw + 20, py + ph + 30], radius=70, fill=(0, 0, 0, 120))
    sh = sh.filter(ImageFilter.GaussianBlur(28))
    im.paste(sh, (0, 0), sh)
    d = ImageDraw.Draw(im, "RGBA")
    d.rounded_rectangle([px, py, px + pw, py + ph], radius=70, fill=(20, 24, 28))
    sx, sy, sw, shh = px + 22, py + 22, pw - 44, ph - 44
    d.rounded_rectangle([sx, sy, sx + sw, sy + shh], radius=52, fill=(250, 246, 240))
    d.rounded_rectangle([px + pw / 2 - 70, sy + 16, px + pw / 2 + 70, sy + 50], radius=17, fill=(20, 24, 28))
    cx = sx + sw / 2
    d.text((cx, sy + 100), "Unknown caller", font=font(30, True), fill=(110, 118, 122), anchor="mm")
    d.ellipse([cx - 62, sy + 135, cx + 62, sy + 259], fill=(214, 225, 230))
    d.ellipse([cx - 24, sy + 160, cx + 24, sy + 208], fill=(150, 165, 172))
    d.pieslice([cx - 46, sy + 205, cx + 46, sy + 297], 180, 360, fill=(150, 165, 172))
    d.text((cx, sy + 300), "\"Officer Chen\"", font=font(40, True), fill=INK, anchor="mm")
    d.text((cx, sy + 348), "on speaker  ·  0:29", font=font(30), fill=(110, 118, 122), anchor="mm")
    # the app's alert (English wording from static/i18n.js)
    ay = sy + 400
    d.rounded_rectangle([sx + 24, ay, sx + sw - 24, ay + 300], radius=30, fill=RED)
    tx = cx
    d.polygon([(tx, ay + 34), (tx - 34, ay + 94), (tx + 34, ay + 94)], fill="white")
    d.rectangle([tx - 4, ay + 52, tx + 4, ay + 78], fill=RED)
    d.rectangle([tx - 4, ay + 83, tx + 4, ay + 89], fill=RED)
    d.text((tx, ay + 140), "Very likely a scam!", font=font(37, True), fill="white", anchor="mm")
    d.text((tx, ay + 200), "Hang up first,", font=font(32), fill=(255, 230, 225), anchor="mm")
    d.text((tx, ay + 242), "then call 165 to check", font=font(32), fill=(255, 230, 225), anchor="mm")
    # call buttons
    d.ellipse([cx - 160, sy + shh - 150, cx - 50, sy + shh - 40], fill=RED)
    d.rounded_rectangle([cx - 135, sy + shh - 103, cx - 75, sy + shh - 87], radius=8, fill="white")
    d.ellipse([cx + 50, sy + shh - 150, cx + 160, sy + shh - 40], fill=(200, 205, 208))
    # the scammer's line
    bx, by = 880, 70
    d.rounded_rectangle([bx, by, bx + 560, by + 120], radius=40, fill="white")
    d.polygon([(bx + 380, by + 118), (bx + 460, by + 118), (bx + 470, by + 180)], fill="white")
    d.text((bx + 40, by + 30), "\"Don't hang up!\"", font=font(56, True), fill=RED)
    # glowing traffic light, red on
    lx, ly = 1680, 330
    glow = Image.new("RGBA", (W, H))
    ImageDraw.Draw(glow).ellipse([lx - 50, ly - 30, lx + 220, ly + 240], fill=RED + (210,))
    glow = glow.filter(ImageFilter.GaussianBlur(50))
    im.paste(glow, (0, 0), glow)
    d = ImageDraw.Draw(im, "RGBA")
    lamp(d, lx, ly - 30, "red", 0.9)
    # "0:29 RED" sticker
    st = Image.new("RGBA", (300, 300))
    sd = ImageDraw.Draw(st)
    sd.ellipse([10, 10, 290, 290], fill="white")
    sd.ellipse([24, 24, 276, 276], fill=YELLOW)
    sd.text((150, 112), "0:29", font=font(84, True), fill=(40, 25, 0), anchor="mm")
    sd.text((150, 190), "RED", font=font(46, True), fill=RED, anchor="mm")
    st = st.rotate(12, resample=Image.BICUBIC)
    im.paste(st, (1580, 730), st)
    d = ImageDraw.Draw(im, "RGBA")
    # left: the hook
    d.rounded_rectangle([90, 90, 520, 150], radius=30, fill=RED)
    d.ellipse([112, 108, 136, 132], fill="white")
    d.text((152, 101), "REAL CALL · LIVE", font=font(34, True), fill="white")
    d.text((90, 200), "Can AI catch", font=font(112, True), fill=INK)
    d.text((90, 330), "a scam call", font=font(112, True), fill=INK)
    d.text((90, 460), "in", font=font(112, True), fill=INK)
    d.rounded_rectangle([225, 462, 640, 600], radius=26, fill=YELLOW)
    d.text((250, 466), "29 s ?", font=font(118, True), fill=(40, 25, 0))
    d.text((92, 650), "Red light before any money was asked.", font=font(40, True), fill=(90, 98, 102))
    d.rounded_rectangle([90, 760, 870, 900], radius=30, fill="white", outline=(225, 218, 208), width=3)
    d.text((130, 778), "Scam Guardian", font=font(56, True), fill=INK)
    d.text((132, 848), "AI helper for older adults · Deep Learning project", font=font(30, True), fill=ACCENT)
    d.ellipse([90, 940, 160, 1010], fill=INK)
    d.polygon([(116, 955), (116, 995), (148, 975)], fill="white")
    d.text((180, 952), "Watch the light change", font=font(40, True), fill=INK)
    im.resize((1280, 720), Image.LANCZOS).save(path)


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    cache_file = OUT / "app_shots3.pkl"
    if "--thumb" in sys.argv:  # only redraw the cover
        thumbnail(unjpeg(grab_frames(SCAM, [round(RED_AT + 1.2, 3)])[round(RED_AT + 1.2, 3)]), OUT / "thumbnail.png")
        return
    if "--reuse" in sys.argv and cache_file.exists():
        app_shots = pickle.loads(cache_file.read_bytes())
    else:
        print("recording the screenshot demo from the app ...")
        app_shots = asyncio.run(record_app())
        cache_file.write_bytes(pickle.dumps(app_shots))
    if "--shots" in sys.argv:  # only check the app pictures and cards
        work = OUT / "work"
        work.mkdir(exist_ok=True)
        for k, v in app_shots.items():
            v.save(work / f"{k}.jpg", quality=80)
        for i, im in enumerate(real_data_frames() + arch_frames() + results_frames() + [outro_card()]):
            im.save(work / f"card_{i:02}.jpg", quality=80)
        return
    print("building ...")
    segs, alert_img = build(app_shots)
    path = OUT / "scam_guardian_demo.mp4"
    total = render(segs, path)
    thumbnail(alert_img, OUT / "thumbnail.png")
    print(f"wrote {path}  {total:.0f} s ({int(total // 60)}:{total % 60:04.1f})  {path.stat().st_size / 1e6:.1f} MB")


if __name__ == "__main__":
    main()
