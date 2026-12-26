"""Take the README screenshots with headless Chrome (DevTools protocol).

Needs the app running on 127.0.0.1:8000 and Google Chrome installed. It uses a
throw-away Chrome profile. Live mode is fed a synthetic call instead of the
microphone. Run: uv run python eval/capture_screens.py  -> images/*.png
     uv run python eval/capture_screens.py --lang=en  -> images/en/*.png (English UI)
"""

import asyncio
import sys
import base64
import json
import shutil
import subprocess
import tempfile
import time
import urllib.request
from pathlib import Path

import websockets

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "images"
LANG = "en" if "--lang=en" in sys.argv else "zh"   # --lang=en: the same screens in English, into images/en/
if LANG == "en":
    OUT = OUT / "en"
CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
APP = "http://127.0.0.1:8000/"
PORT = 9333
CALL = ROOT / "data" / "calls" / "call_scam_prosecutor.wav"

FAKE_MIC = """
navigator.mediaDevices.getUserMedia = async () => {
  const ctx = new AudioContext();
  const ab = await ctx.decodeAudioData(await (await fetch('/static/_capture_call.wav')).arrayBuffer());
  const src = ctx.createBufferSource(); src.buffer = ab;
  const dst = ctx.createMediaStreamDestination(); src.connect(dst); src.start();
  return dst.stream;
};
HTMLMediaElement.prototype.play = async () => {};  // keep the capture silent
"""


class Tab:
    def __init__(self, ws):
        self.ws, self.n = ws, 0

    async def call(self, method, **params):
        self.n += 1
        my = self.n
        await self.ws.send(json.dumps({"id": my, "method": method, "params": params}))
        while True:
            msg = json.loads(await self.ws.recv())
            if msg.get("id") == my:
                if "error" in msg:
                    raise RuntimeError(msg["error"])
                return msg.get("result", {})

    async def js(self, code):
        r = await self.call("Runtime.evaluate", expression=code, awaitPromise=True, returnByValue=True)
        return r.get("result", {}).get("value")

    async def size(self, w, h, mobile=False):
        await self.call("Emulation.setDeviceMetricsOverride", width=w, height=h,
                        deviceScaleFactor=2 if mobile else 1, mobile=mobile)

    async def open(self):
        await self.call("Page.navigate", url=APP)
        await asyncio.sleep(1.5)
        if LANG == "en" and await self.js("localStorage.getItem('lang') !== 'en'"):
            await self.js("localStorage.setItem('lang', 'en')")  # must be set on the app's own origin
            await self.call("Page.navigate", url=APP)
            await asyncio.sleep(1.5)
        await self.js(FAKE_MIC)

    async def shot(self, name, full=False):
        await asyncio.sleep(0.6)
        r = await self.call("Page.captureScreenshot", format="png", captureBeyondViewport=full)
        (OUT / name).write_bytes(base64.b64decode(r["data"]))
        print("wrote", OUT / name)

    async def wait_for(self, code, timeout=90):
        t0 = time.time()
        while time.time() - t0 < timeout:
            if await self.js(code):
                return
            await asyncio.sleep(0.5)
        raise TimeoutError(code)


async def main():
    OUT.mkdir(exist_ok=True)
    tmp_call = ROOT / "static" / "_capture_call.wav"
    shutil.copy(CALL, tmp_call)
    profile = tempfile.mkdtemp(prefix="sg-chrome-")
    chrome = subprocess.Popen([CHROME, "--headless=new", f"--remote-debugging-port={PORT}",
                               f"--user-data-dir={profile}", "--autoplay-policy=no-user-gesture-required",
                               "--use-fake-ui-for-media-stream", "about:blank"],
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

            await t.js(f"localStorage.setItem('lang','{LANG}'); localStorage.setItem('testMode','0')")
            if not ({"--english", "--pages"} & set(sys.argv)):  # --pages: info pages + test mode + English only
                # 1. home, desktop and phone
                await t.size(1280, 860)
                await t.open()
                await t.shot("01-home-desktop.png")
                await t.size(390, 844, mobile=True)
                await t.open()
                await t.js("window.scrollTo(0, 330)")
                await t.shot("02-home-mobile.png")

                # 2. screenshot input -> red result (answers are cached)
                await t.size(1280, 1000)
                await t.open()
                img = base64.b64encode((ROOT / "data/samples/sms_scam_parcel.png").read_bytes()).decode()
                await t.js(f"""(async () => {{
                  const b = await (await fetch('data:image/png;base64,{img}')).blob();
                  const f = new File([b], 'sms.png', {{type: 'image/png'}});
                  const dt = new DataTransfer(); dt.items.add(f);
                  document.getElementById('goImage').click();
                  const inp = document.getElementById('imageFile'); inp.files = dt.files;
                  inp.dispatchEvent(new Event('change'));
                  document.getElementById('imgGo').click();
                }})()""")
                await t.wait_for("!document.getElementById('result').hidden")
                await t.shot("03-result-screenshot-red.png")

                # 3. pasted family text -> green
                await t.open()
                await t.js("""document.querySelector('details.paste').open = true;
                  document.getElementById('pasteText').value = '媽，我明天早上去載你看醫生，八點半到你家樓下，健保卡記得帶，我們看完再去吃早餐。';
                  document.getElementById('pasteGo').click();""")
                await t.wait_for("!document.getElementById('result').hidden")
                await t.shot("04-result-text-green.png")

                # 4. live call listening with the synthetic scam call
                await t.size(1280, 1000)
                await t.open()
                await t.js("document.getElementById('goLive').click()")
                await t.wait_for("!document.getElementById('alertFlash').hidden", timeout=120)
                await t.shot("05-live-alert.png")
                await t.js("document.getElementById('alertFlash').click()")
                await asyncio.sleep(9)
                await t.js("window.scrollTo(0, 0)")
                await t.shot("06-live-red.png")
                await t.js("document.getElementById('liveStop').click()")
                await t.wait_for("!document.getElementById('result').hidden")
                await t.js("document.getElementById('whyBox').open = true")
                await t.shot("07-live-summary.png", full=True)

            if "--english" not in sys.argv:
                # 5. information pages
                await t.size(1280, 1000)
                await t.open()
                await t.js("location.hash = '#/method'")
                await t.wait_for("document.querySelectorAll('#methodBody table').length > 2")
                await t.js("document.querySelector('#m-l1 table')?.scrollIntoView(); window.scrollBy(0, -260)")
                await t.shot("08-method-rules.png")
                await t.js("location.hash = '#/results'")
                await t.wait_for("document.querySelectorAll('#resultsBody table').length > 2")
                await t.js("window.scrollTo(0, 0)")
                await t.shot("09-results.png")
                await t.js("document.getElementById('r-abl')?.scrollIntoView()")
                await t.shot("10-results-ablation.png")
                await t.js("document.getElementById('r-live').scrollIntoView(); document.querySelector('[data-preview=\"live-call_scam_prosecutor\"]').click()")
                await t.shot("11-sample-preview.png")

                # 6. test mode: one-click samples, answer check (voice page has no personal data)
                await t.js(f"localStorage.setItem('lang','{LANG}'); localStorage.setItem('testMode','1')")
                await t.open()
                await t.js("document.getElementById('goVoice').click()")
                await t.wait_for("document.querySelectorAll('#voiceTest .sample').length > 0")
                await t.shot("12-test-mode.png")

            # 7. English version: two-page e-mail sample, answer check
            if LANG == "en":
                return
            await t.size(1280, 1000)
            await t.open()
            await t.js("localStorage.setItem('lang','en'); localStorage.setItem('testMode','1')")
            await t.open()
            await t.js("document.getElementById('goImage').click()")
            await t.wait_for("!!document.querySelector('#imageTest .sample[data-id=email_scam_bank]')")
            await t.js("document.querySelector('#imageTest .sample[data-id=email_scam_bank]').click()")
            await t.wait_for("!document.getElementById('result').hidden")
            await t.shot("13-english-email-red.png")
            await t.js("localStorage.setItem('lang','zh'); localStorage.setItem('testMode','0')")
    finally:
        chrome.terminate()
        tmp_call.unlink(missing_ok=True)
        shutil.rmtree(profile, ignore_errors=True)


if __name__ == "__main__":
    asyncio.run(main())
