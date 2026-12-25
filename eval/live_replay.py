"""Stream a recorded call through /ws/live, as the browser would, and report
time-to-warning: the audio second when the light first turned red.

Run: uv run python eval/live_replay.py data/calls/call_scam_prosecutor.wav [--realtime]
"""

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from fastapi.testclient import TestClient  # noqa: E402

from app.asr import SAMPLE_RATE, decode_audio  # noqa: E402
from app.main import app  # noqa: E402

import numpy as np  # noqa: E402


def replay(path: Path, realtime: bool = False, verbose: bool = True) -> dict:
    audio = decode_audio(path.read_bytes())
    pcm = (np.clip(audio, -1, 1) * 32767).astype("<i2").tobytes()
    step = int(0.1 * SAMPLE_RATE) * 2  # 100 ms of Int16 per frame, like the browser
    client = TestClient(app)
    t0 = time.perf_counter()
    with client.websocket_connect("/ws/live") as ws:
        for i in range(0, len(pcm), step):
            ws.send_bytes(pcm[i:i + step])
            if realtime:
                time.sleep(0.1)
        ws.send_text(json.dumps({"type": "stop"}))
        while True:
            ev = ws.receive_json()
            if verbose and ev["type"] == "transcript":
                print(f"  [{ev['start']:5.1f}-{ev['end']:5.1f}s] {ev['text']}  (asr {ev['asr_ms']} ms)")
            elif verbose and ev["type"] == "risk":
                v = ev["verdict"]
                flag = "  <<< ALERT" if ev["alert"] else ""
                print(f"      -> {v['level']:6} {v['score']:3}  rule={ev['rule_level']:6}"
                      f" llm={'yes' if ev['llm_called'] else '-  '}{flag}")
            elif ev["type"] == "done":
                ev["wall_s"] = round(time.perf_counter() - t0, 1)
                return ev


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("files", nargs="+", type=Path)
    ap.add_argument("--realtime", action="store_true", help="send at real speed (100 ms per frame)")
    args = ap.parse_args()
    for f in args.files:
        print(f"\n== {f.name}")
        d = replay(f, args.realtime)
        v = d["verdict"] or {}
        print(f"final: {v.get('level')} {v.get('score')} | first yellow {d['first_yellow_s']} s,"
              f" first red {d['first_red_s']} s of {d['audio_s']} s | LLM calls {d['llm_calls']}"
              f" | wall {d['wall_s']} s")
        print("elder message:", v.get("elder_message"))
