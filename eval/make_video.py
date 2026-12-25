"""Build the demo video (about 3 minutes) from the running app.

1. Records the real app in headless Chrome (1280x720): live call listening fed
   with the synthetic scam call, a screenshot check and a normal message.
2. Adds English narration (synthetic voice, edge-tts) and the app's own spoken
   answers, with English subtitles burned in and written to an .srt file.
3. Encodes H.264 + AAC with PyAV (no ffmpeg needed).

Needs: the app on 127.0.0.1:8000, Google Chrome, data/calls/call_scam_prosecutor.wav.
Run: uv run python eval/make_video.py  -> data/video/scam_guardian_demo.mp4 (+ .srt)
"""

import asyncio
import base64
import io
import json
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
from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from app.tts import synthesize  # noqa: E402
from eval.capture_screens import APP, CHROME, FAKE_MIC, PORT, Tab  # noqa: E402

OUT = ROOT / "data" / "video"
TTS_DIR = OUT / "tts"
CALL = ROOT / "data" / "calls" / "call_scam_prosecutor.wav"
W, H, FPS, SR = 1280, 720, 12, 24000
EN_VOICE = "en-US-AvaNeural"
FONT = "/System/Library/Fonts/Helvetica.ttc"
CJK = "/System/Library/Fonts/STHeiti Medium.ttc"
INK, PAPER, ACCENT, RED, GREEN = (23, 74, 94), (251, 246, 239), (168, 64, 76), (196, 43, 28), (30, 123, 52)

# English subtitles for the fictional call (times = where each line is spoken).
CALL_SUBS = [
    (0.0, 2.4, "Caller: Hello, is this Ms. Lin Mei-hua?"),
    (2.4, 6.4, "Ms. Lin: Yes, speaking. Who is calling?"),
    (6.5, 10.4, "Caller: This is the Zhongshan District household registration office."),
    (10.5, 14.3, "Caller: Someone used your ID card to ask for your household record. Was it you?"),
    (14.4, 18.1, "Ms. Lin: No, I didn't ask for it."),
    (18.2, 23.6, "Caller: Then your ID may be stolen. I will transfer you to the police."),
    (23.7, 28.0, "\"Police\": Hello, I am Officer Chen of the Zhongshan police station."),
    (28.1, 33.2, "\"Police\": Your bank account was used for money laundering. The case is with the prosecutor."),
    (33.3, 37.5, "Ms. Lin: Oh no, what should I do?"),
    (37.6, 41.5, "\"Police\": The investigation is secret. Do not tell your family."),
    (41.6, 44.2, "\"Police\": Add me on LINE to make an online statement,"),
    (44.3, 48.8, "\"Police\": and move your savings to the court's safe account today."),
]


TRIGGER = {  # index into CALL_SUBS
    5: "after the caller offered to transfer her to the police",
    6: "after the fake police officer introduced himself",
    7: "after the fake police officer talked about money laundering",
    9: "after the caller asked her to keep it secret from her family",
    11: "after the caller asked her to move her savings",
}


def trigger_phrase(red_audio_s: float) -> str:
    """Name the call line whose audio ended where the server first said red."""
    done = [i for i, (a, b, _) in enumerate(CALL_SUBS) if b <= red_audio_s + 0.6]
    i = done[-1] if done else 0
    return TRIGGER.get(i, "during the scam script")


def font(size, bold=False, cjk=False):
    return ImageFont.truetype(CJK if cjk else FONT, size, index=0 if cjk else (1 if bold else 0))


# ---------------- audio ----------------
def decode(data: bytes) -> np.ndarray:
    with av.open(io.BytesIO(data)) as c:
        rs = av.AudioResampler(format="flt", layout="mono", rate=SR)
        out = [f.to_ndarray().reshape(-1) for fr in c.decode(audio=0) for f in rs.resample(fr)]
        out += [f.to_ndarray().reshape(-1) for f in rs.resample(None)]
    return np.concatenate(out).astype(np.float32)


def tts(name: str, text: str, voice: str = EN_VOICE, rate: str = "-4%") -> np.ndarray:
    TTS_DIR.mkdir(parents=True, exist_ok=True)
    path = TTS_DIR / f"{name}.mp3"
    if not path.exists() or path.stat().st_size == 0:
        for attempt in range(6):
            try:
                path.write_bytes(synthesize(text, voice, rate=rate, retries=1, timeout_s=30))
                break
            except Exception as e:  # noqa: BLE001
                print("  tts retry", name, e)
                time.sleep(5 + 5 * attempt)
        else:
            raise RuntimeError(f"TTS failed for {name}")
        time.sleep(1.5)
    return decode(path.read_bytes())


# ---------------- timeline ----------------
@dataclass
class Segment:
    frame: object                    # PIL.Image, or callable(t) -> PIL.Image
    audio: np.ndarray
    subs: list = field(default_factory=list)  # (start, end, text) relative to the segment
    pad: float = 0.6                 # silence after the audio
    tag: str = ""                    # small label in the top-left corner

    @property
    def dur(self):
        return len(self.audio) / SR + self.pad


def narrated(frame, name, text, tag="", pre=0.3, pad=0.6) -> Segment:
    audio = np.concatenate([np.zeros(int(pre * SR), np.float32), tts(name, text)])
    return Segment(frame, audio, sentence_subs(text, pre, len(audio) / SR), pad, tag)


def sentence_subs(text, start, end):
    """Split narration into sentences, timed by length."""
    import re

    parts = [p.strip() for p in re.split(r"(?<=[.!?])\s+", text) if p.strip()]
    chunks = []
    for p in parts:  # keep each subtitle to about two lines, in even pieces
        words = p.split()
        n = max(1, -(-len(p) // 90))
        per = -(-len(words) // n)
        chunks += [" ".join(words[i:i + per]) for i in range(0, len(words), per)]
    total = sum(len(c) for c in chunks)
    subs, t = [], start
    for c in chunks:
        d = (end - start) * len(c) / total
        subs.append((t, t + d, c))
        t += d
    return subs


# ---------------- cards ----------------
def card(title, lines, eyebrow="", lamp=None, top=170) -> Image.Image:
    im = Image.new("RGB", (W, H), PAPER)
    d = ImageDraw.Draw(im)
    d.ellipse([880, -120, 1400, 400], fill=(214, 239, 246))
    d.ellipse([-160, 520, 220, 900], fill=(253, 236, 236))
    if lamp:
        d.rounded_rectangle([1010, 90, 1110, 360], radius=50, fill=INK)
        for i, c in enumerate([(196, 43, 28), (240, 168, 28), (52, 183, 90)]):
            on = lamp == ["red", "yellow", "green"][i] or lamp == "all"
            col = c if on else tuple(int(v * 0.45 + 40) for v in c)
            d.ellipse([1030, 110 + i * 82, 1090, 170 + i * 82], fill=col)
    y = top
    if eyebrow:
        d.text((110, y), eyebrow.upper(), font=font(24, True), fill=ACCENT)
        y += 50
    for tl in title.split("\n"):
        d.text((110, y), tl, font=font(58, True), fill=INK)
        y += 74
    d.rounded_rectangle([110, y + 16, 190, y + 26], radius=5, fill=(142, 207, 226))
    y += 64
    for ln in lines:
        cjk = any("\u4e00" <= ch <= "\u9fff" for ch in ln)
        d.text((110, y), ln, font=font(30, cjk=cjk), fill=(74, 85, 89))
        y += 48
    return im


def results_card(alert: float) -> Image.Image:
    im = card("Results on 44 test messages",
              [f"26 scam + 18 normal messages, all written by me. Live demo call: red at {round(alert)} s."],
              eyebrow="Evaluation", top=110)
    d = ImageDraw.Draw(im)
    rows = [("Setting", "Recall", "False alarms", "F1"),
            ("L1 rules only", "77%", "3 / 18", "0.82"),
            ("L3 LLM only", "100%", "2 / 18", "0.96"),
            ("L1 + L2 + L3 (the app)", "100%", "1 / 18", "0.98")]
    xs, y = [110, 620, 820, 1060], 364
    for r, row in enumerate(rows):
        if r == 3:
            d.rounded_rectangle([96, y - 10, 1170, y + 48], radius=12, fill=(227, 244, 230))
        for x, cell in zip(xs, row):
            d.text((x, y), cell, font=font(32, bold=r in (0, 3)), fill=INK if r else ACCENT)
        y += 52
    return im


# ---------------- frame finishing ----------------
SUB_FONT = font(30, True)


def finish(img: Image.Image, sub: str, tag: str) -> Image.Image:
    boxed = img.size != (W, H)
    if boxed:
        box_w, box_h = W - 80, H - 150
        scale = min(box_w / img.width, box_h / img.height)
        fitted = img.convert("RGB").resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
        img = Image.new("RGB", (W, H), "white")
        img.paste(fitted, ((W - fitted.width) // 2, 50 + (box_h - 30 - fitted.height) // 2))
    else:
        img = img.convert("RGB").copy()
    d = ImageDraw.Draw(img, "RGBA")
    if tag:
        tw = d.textlength(tag, font=font(20, True))
        x0, y0 = (16, 14) if boxed else ((W - tw) / 2 - 18, 84)
        d.rounded_rectangle([x0, y0, x0 + tw + 36, y0 + 34], radius=17, fill=(23, 74, 94, 225))
        d.text((x0 + 18, y0 + 4), tag, font=font(20, True), fill="white")
    if sub:
        lines, cur = [], ""
        for w in sub.split():
            if d.textlength(cur + w, font=SUB_FONT) > W - 200:
                lines.append(cur.strip())
                cur = ""
            cur += w + " "
        lines.append(cur.strip())
        lh, pad = 40, 14
        top = H - 34 - lh * len(lines) - 2 * pad
        widest = max(d.textlength(ln, font=SUB_FONT) for ln in lines)
        d.rounded_rectangle([(W - widest) / 2 - 24, top, (W + widest) / 2 + 24, H - 34], radius=14, fill=(0, 0, 0, 185))
        for i, ln in enumerate(lines):
            d.text((W / 2, top + pad + i * lh), ln, font=SUB_FONT, fill="white", anchor="ma")
    return img


# ---------------- recording the app ----------------
def png(b64: str) -> Image.Image:
    return Image.open(io.BytesIO(base64.b64decode(b64))).convert("RGB")


async def record() -> dict:
    shots: dict = {}
    tmp_call = ROOT / "static" / "_capture_call.wav"
    shutil.copy(CALL, tmp_call)
    profile = tempfile.mkdtemp(prefix="sg-video-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}", f"--user-data-dir={profile}",
                               "--autoplay-policy=no-user-gesture-required", "--hide-scrollbars", "about:blank"],
                              stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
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
            await t.size(W, H)

            async def grab():
                r = await t.call("Page.captureScreenshot", format="png")
                return png(r["data"])

            await t.open()
            shots["home"] = await grab()
            await t.js("window.scrollTo(0, 420)")
            await asyncio.sleep(0.5)
            shots["home_cards"] = await grab()

            # ---- live call ----
            await t.open()
            await t.js(FAKE_MIC.replace("src.start();", "src.start(); window.__t0 = performance.now();"))
            await t.js("""window.__ev = [];
              Object.defineProperty(WebSocket.prototype, 'onmessage', { set(fn) {
                this.addEventListener('message', (e) => { try { window.__ev.push(JSON.parse(e.data)); } catch (x) {} fn(e); });
              } });
              document.getElementById('goLive').click()""")
            await t.wait_for("window.__t0 !== undefined", timeout=20)
            frames, alert_at, call_len = [], None, 48.8
            while True:
                now = await t.js("(performance.now() - window.__t0) / 1000")
                r = await t.call("Page.captureScreenshot", format="jpeg", quality=85)
                frames.append((now, r["data"]))
                shown = await t.js("!document.getElementById('alertFlash').hidden")
                if shown and alert_at is None:
                    alert_at = now
                if alert_at is not None and shown and now - alert_at > 3.5:
                    await t.js("document.getElementById('alertFlash').click(); window.scrollTo(0, 0)")
                if now > call_len + 4.5:
                    break
                await asyncio.sleep(0.12)
            shots["live_frames"] = [(tt, png(b)) for tt, b in frames]
            shots["alert_at"] = alert_at
            shots["first_red_s"] = await t.js("(window.__ev.find((e) => e.first_red_s != null) || {}).first_red_s")
            await t.js("document.getElementById('liveStop').click()")
            await t.wait_for("!document.getElementById('result').hidden", timeout=60)
            await asyncio.sleep(0.8)
            shots["live_result"] = await grab()
            shots["live_msg"] = await t.js("document.getElementById('resMsg').textContent")
            await t.js("document.getElementById('whyBox').scrollIntoView({block: 'start'}); window.scrollBy(0, -90)")
            await asyncio.sleep(0.5)
            shots["live_why"] = await grab()

            # ---- screenshot ----
            await t.open()
            img = base64.b64encode((ROOT / "data/samples/sms_scam_parcel.png").read_bytes()).decode()
            await t.js("document.getElementById('goImage').click()")
            await asyncio.sleep(0.6)
            shots["image_page"] = await grab()
            await t.js(f"""(async () => {{
              const b = await (await fetch('data:image/png;base64,{img}')).blob();
              const dt = new DataTransfer(); dt.items.add(new File([b], 'sms.png', {{type: 'image/png'}}));
              const inp = document.getElementById('imageFile'); inp.files = dt.files;
              inp.dispatchEvent(new Event('change'));
            }})()""")
            await asyncio.sleep(0.3)
            shots["image_busy"] = await grab()
            await t.wait_for("!document.getElementById('result').hidden")
            await asyncio.sleep(0.8)
            shots["image_result"] = await grab()
            shots["image_msg"] = await t.js("document.getElementById('resMsg').textContent")
            await t.js("document.getElementById('whyBox').scrollIntoView({block: 'start'}); window.scrollBy(0, -90)")
            await asyncio.sleep(0.5)
            shots["image_why"] = await grab()

            # ---- normal message ----
            await t.open()
            await t.js("""document.querySelector('details.paste').open = true;
              document.getElementById('pasteText').value = '媽，我明天早上去載你看醫生，八點半到你家樓下，健保卡記得帶，我們看完再去吃早餐。';
              document.getElementById('pasteText').scrollIntoView({block: 'center'});""")
            await asyncio.sleep(0.5)
            shots["text_input"] = await grab()
            await t.js("document.getElementById('pasteGo').click()")
            await t.wait_for("!document.getElementById('result').hidden")
            await asyncio.sleep(0.8)
            shots["text_result"] = await grab()
            shots["text_msg"] = await t.js("document.getElementById('resMsg').textContent")
    finally:
        chrome.terminate()
        tmp_call.unlink(missing_ok=True)
        shutil.rmtree(profile, ignore_errors=True)
    return shots


def frames_at(frames):
    times = [f[0] for f in frames]

    def pick(tau):
        i = int(np.searchsorted(times, tau, side="right")) - 1
        return frames[max(i, 0)][1]
    return pick


def seq(*items):
    """Show images one after another: seq((img, seconds), ..., last_img)."""
    def pick(tau):
        t = 0.0
        for img, d in items[:-1]:
            t += d
            if tau < t:
                return img
        return items[-1]
    return pick


# ---------------- build ----------------
def build(shots: dict) -> list[Segment]:
    def sv(name, text):  # the app's own spoken answer; file name follows the text
        import hashlib
        return tts(f"{name}_{hashlib.md5(text.encode()).hexdigest()[:8]}", text, voice="zh-TW-HsiaoChenNeural", rate="-10%")
    call_audio = decode(CALL.read_bytes())
    alert = shots["alert_at"] or 27.0          # page clock: when the user saw red
    red_audio = shots.get("first_red_s") or 23.7  # server: end of the sentence that made it red
    say = "The app reads its answer aloud in Chinese (the same words are on the screen)."
    segs = [
        narrated(card("Scam Guardian", ["An AI helper that listens to suspicious calls", "with older adults in Taiwan.",
                                        "防詐守門員"], eyebrow="Deep Learning final project", lamp="all"),
                 "v2n01", "Hi! This is Scam Guardian. Scam calls in Taiwan follow fixed scripts, but older people "
                 "hear them for the first time, alone. This app listens with them, and warns during the call, "
                 "with a traffic light and one simple sentence."),
        narrated(seq((shots["home"], 6.5), shots["home_cards"]), "n03",
                 "The home page has only three big buttons: live call, voice message, and screenshot. "
                 "The text is large, and every answer is spoken.", tag="The app"),
        narrated(shots["live_frames"][0][1], "v2n04",
                 "First, live call listening. This is a made-up scam call with synthetic voices, "
                 "played on speakerphone. Watch the light.", tag="Live call · fictional call, synthetic voices"),
        Segment(frames_at(shots["live_frames"]), call_audio, CALL_SUBS, pad=2.5,
                tag="Live call · fictional call, synthetic voices"),
        narrated(shots["live_frames"][-1][1], f"v2n05_{round(alert)}",
                 f"The light turned red about {round(alert)} seconds into the call, a few seconds "
                 f"{trigger_phrase(red_audio)}, and a full screen warning appeared. It is not played on the speaker, so the scammer cannot hear it.",
                 tag="Live call"),
    ]
    live_say = sv("a_live", shots["live_msg"])
    segs += [
        Segment(shots["live_result"], np.concatenate([np.zeros(int(0.3 * SR), np.float32), live_say]),
                [(0.3, 0.3 + len(live_say) / SR, say)], tag="The app speaks the answer"),
        narrated(shots["live_why"], "v2n06",
                 "Then it explains why: the official scam type, the risky sentences, and similar police phrases.",
                 tag="Live call · summary"),
        narrated(seq((shots["image_page"], 2.0), (shots["image_busy"], 1.5), (shots["image_result"], 4.5),
                     shots["image_why"]), "v2n07",
                 "Second, screenshots. This fake parcel text has a look-alike link. Gemini reads the image, "
                 "and the app checks every link. It shows red, with three link warnings.", tag="Screenshot"),
        narrated(seq((shots["text_input"], 3.0), shots["text_result"]), "n09",
                 "And a normal message from a son stays green. The app should not scare people for nothing.",
                 tag="Normal message"),
        narrated(Image.open(ROOT / "images" / "architecture.png"), "v2n10",
                 "How does it work? Gemini turns speech and screenshots into text. Then one judge with three layers. "
                 "One: rules from the twenty-five official scam types of the police 165 Dashboard, plus link checks. "
                 "Two: a search in two hundred eighty-eight official scam phrases. "
                 "Three: a Gemini Flash-Lite judge that writes one simple sentence. "
                 "During a call, the light can only go up.", tag="Architecture"),
        narrated(results_card(alert), "v2n11",
                 "On forty-four test messages, rules alone reach an F1 of zero point eight two. "
                 "The full system finds all twenty-six scams, with one false alarm out of eighteen."),
        narrated(card("Thank you!", ["All voices in this video are synthetic (Microsoft Edge TTS).",
                                     "All calls and messages are made up.",
                                     "Strange call? Hang up and call 165."], eyebrow="Scam Guardian", lamp="green"),
                 "n12", "All voices in this video are synthetic, and all data is made up. "
                 "If you get a strange call, hang up and call 165. Thank you!", pad=1.5),
    ]
    return segs


def fmt(t):
    h, rem = divmod(t, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h):02}:{int(m):02}:{int(s):02},{int((s % 1) * 1000):03}"


def render(segs: list[Segment], path: Path) -> float:
    total = sum(s.dur for s in segs)
    audio = np.zeros(int(total * SR) + SR, np.float32)
    srt, start = [], 0.0
    for s in segs:
        i = int(start * SR)
        audio[i:i + len(s.audio)] += s.audio
        for a, b, text in s.subs:
            srt.append((start + a, start + b, text))
        start += s.dur
    audio = np.clip(audio / max(1e-6, np.abs(audio).max()) * 0.9, -1, 1)

    with av.open(str(path), "w") as out:
        vs = out.add_stream("libx264", rate=FPS)
        vs.codec_context.width, vs.codec_context.height, vs.codec_context.pix_fmt = W, H, "yuv420p"
        vs.codec_context.options = {"crf": "20", "preset": "medium", "tune": "stillimage"}
        as_ = out.add_stream("aac", rate=SR)
        as_.codec_context.layout = "mono"
        n_frames = int(total * FPS)
        seg_starts = np.cumsum([0] + [s.dur for s in segs])
        a_pos, chunk = 0, 1024
        cache = {}
        for fi in range(n_frames):
            t = fi / FPS
            k = int(np.searchsorted(seg_starts, t, side="right")) - 1
            seg = segs[min(k, len(segs) - 1)]
            local = t - seg_starts[k]
            src = seg.frame(local) if callable(seg.frame) else seg.frame
            sub = next((x for a, b, x in srt if a <= t < b), "")
            key = (id(src), sub, seg.tag)
            if key not in cache:
                cache.clear()
                cache[key] = finish(src, sub, seg.tag)
            for p in vs.encode(av.VideoFrame.from_image(cache[key]).reformat(format="yuv420p")):
                out.mux(p)
            # keep audio in step with video
            while a_pos < min(len(audio), int((t + 1 / FPS) * SR)):
                block = audio[a_pos:a_pos + chunk]
                if len(block) < chunk:
                    block = np.pad(block, (0, chunk - len(block)))
                af = av.AudioFrame.from_ndarray(block.reshape(1, -1), format="flt", layout="mono")
                af.sample_rate = SR
                af.pts = a_pos
                for p in as_.encode(af):
                    out.mux(p)
                a_pos += chunk
        for p in vs.encode():
            out.mux(p)
        for p in as_.encode():
            out.mux(p)

    path.with_suffix(".srt").write_text(
        "\n".join(f"{i}\n{fmt(a)} --> {fmt(b)}\n{x}\n" for i, (a, b, x) in enumerate(srt, 1)), encoding="utf-8")
    return total


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    import pickle

    cache_file = OUT / "shots.pkl"
    if "--reuse" in sys.argv and cache_file.exists():
        shots = pickle.loads(cache_file.read_bytes())
    else:
        print("recording the app ...")
        shots = asyncio.run(record())
        cache_file.write_bytes(pickle.dumps(shots))
    print(f"  {len(shots['live_frames'])} live frames, alert at {shots['alert_at']}, server first_red_s {shots['first_red_s']}")
    print("building narration ...")
    segs = build(shots)
    path = OUT / "scam_guardian_demo.mp4"
    total = render(segs, path)
    print(f"wrote {path}  {total:.0f} s  ({path.stat().st_size / 1e6:.1f} MB)")


if __name__ == "__main__":
    main()
