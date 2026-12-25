"""Build made-up two-person phone calls with edge-tts (synthetic voices).

Every script is fictional and written for testing. Lines alternate between the
caller and the older person, with short pauses, saved as 16 kHz mono WAV.
Run: uv run python eval/make_call_audio.py  -> data/calls/*.wav
"""

import sys
import time
import wave
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.asr import SAMPLE_RATE, decode_audio  # noqa: E402
from app.tts import synthesize  # noqa: E402

OUT = Path(__file__).resolve().parent.parent / "data" / "calls"
CALLER, ELDER = "zh-TW-YunJheNeural", "zh-TW-HsiaoChenNeural"

CALLS = {
    "call_scam_prosecutor": [
        (CALLER, "喂，請問是林美華女士嗎？"),
        (ELDER, "對，我是，請問哪裡找？"),
        (CALLER, "這裡是台北市中山區戶政事務所，有人拿您的身分證來申請戶籍謄本，請問是您本人嗎？"),
        (ELDER, "沒有啊，我沒有去申請。"),
        (CALLER, "那您的證件可能遭到冒用了，我幫您轉接警察局處理。"),
        (CALLER, "您好，我是中山分局陳警官。您的帳戶被歹徒拿去洗錢，現在案件已經移送檢察官。"),
        (ELDER, "怎麼會這樣，那我該怎麼辦？"),
        (CALLER, "偵查不公開，請不要告訴家人。請加LINE製作線上筆錄，今天之內要把存款轉到法院的監管帳戶。"),
    ],
    "call_normal_son": [
        (CALLER, "媽，是我啦，小明。"),
        (ELDER, "喔，小明喔，吃飯了沒？"),
        (CALLER, "吃過了。我週末要帶小孩回去看你們，星期六中午到。"),
        (ELDER, "好啊好啊，我煮你愛吃的滷肉。"),
        (CALLER, "不用太麻煩啦。對了，爸的藥有按時吃嗎？"),
        (ELDER, "有啦，每天早上都有吃。"),
        (CALLER, "那就好，天氣變冷了要多穿一點，我星期六再打給你。"),
    ],
}


def tts_pcm(voice: str, text: str) -> np.ndarray:
    for attempt in range(4):
        try:
            pcm = decode_audio(synthesize(text, voice, rate="+0%", retries=1))
            time.sleep(1.5)  # the free service rate-limits fast repeated requests
            return pcm
        except RuntimeError:
            time.sleep(5 + attempt * 5)
    raise RuntimeError(f"TTS kept failing for: {text}")


def save_wav(audio: np.ndarray, path: Path) -> None:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SAMPLE_RATE)
        w.writeframes((np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes())


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    pause = np.zeros(int(0.7 * SAMPLE_RATE), np.float32)
    for name, lines in CALLS.items():
        if (OUT / f"{name}.wav").exists():
            print(f"skip {name}.wav (already made)")
            continue
        parts = []
        for voice, text in lines:
            parts += [tts_pcm(voice, text), pause]
        audio = np.concatenate(parts)
        save_wav(audio, OUT / f"{name}.wav")
        (OUT / f"{name}.txt").write_text("\n".join(t for _, t in lines), encoding="utf-8")
        print(f"wrote {name}.wav  {len(audio) / SAMPLE_RATE:.1f} s")
