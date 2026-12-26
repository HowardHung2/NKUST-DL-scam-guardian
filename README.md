# Scam Guardian: an AI Helper That Listens to Suspicious Calls with Older Adults

**English** | [中文](README.zh-TW.md)

> A web app for older adults in Taiwan: it listens to a phone call on speakerphone, or reads a voice message or a message screenshot, and answers with a red / yellow / green light plus one plain sentence read aloud. It is built on the official scam patterns of Taiwan's National Police Agency.

## Demo Video

<!-- TODO: replace VIDEO_ID after the video is uploaded, and write its real length -->
[![Watch the demo video](https://img.youtube.com/vi/VIDEO_ID/hqdefault.jpg)](https://www.youtube.com/watch?v=VIDEO_ID)

## Screenshots

| Home (desktop) | Home (phone) |
|---|---|
| ![Home page with three big choices: call, voice message, screenshot](images/01-home-desktop.png) | ![Phone layout: the three choices fit on one screen](images/02-home-mobile.png) |

| Live call: full-screen warning | Live call: red light and flagged sentences |
|---|---|
| ![A fake prosecutor call turns red and a full-screen warning appears](images/05-live-alert.png) | ![Each sentence of the call appears; risky ones are marked with the official scam type](images/06-live-red.png) |

| Screenshot of a fake parcel SMS → red | Normal family message → green |
|---|---|
| ![Result page: red light, the risky sentence, three URL warnings and similar official 165 phrases](images/03-result-screenshot-red.png) | ![Result page: green light, the message is a normal family message](images/04-result-text-green.png) |

## 1. The Problem and Who It Is For

| | |
|---|---|
| The situation | An older person gets a phone call from a "prosecutor", a LINE message from a "grandson" with a new number, or an SMS asking them to pay a parcel fee. They must decide alone and quickly. |
| Who uses it | Older adults (and the family members who help them), on a phone or laptop browser. |
| The problem today | Scam calls follow fixed scripts, but victims hear them for the first time. In 2026 the police reported that the old "fake household office → fake police" chain script still cost victims NT$19.12 million ([NPA, S2](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)), and SMS scams grew more than 3× in one month in late 2026 ([CNA, S4](https://www.cna.com.tw/news/asoc/202612230170.aspx)). Warning posters and websites are long and hard to use in the middle of a call. |
| My goal | Warn **during** the call, before the money moves: a red light a few seconds after the first red-flag sentence ends, with almost no false alarms on normal family calls. |
| Its strengths | One button and one light, spoken aloud. Every rule is linked to an official source (the 165 Dashboard of the National Police Agency). It explains *why* in plain words and writes a short summary the user can send to family. The warning is not played on the speaker, so the scammer does not hear it. |

## 2. What It Does

- **Live call listening**: put the phone on speakerphone, press one button, and the light updates every few seconds while the call goes on. A red light shows a full-screen warning and vibrates; with earphones on, it also speaks.
- **Voice message**: upload a LINE voice message or call recording, or record it on the spot.
- **Message screenshot**: SMS, LINE or Email screenshots; the app reads the text and checks every link (look-alike domains, `.top`, short links…).
- **Same judge for all three inputs**: official rules (L1) + search in 288 official scam phrases (L2) + an LLM (L3).
- **Always spoken**: the answer is one short sentence for older adults, read aloud, with a "send to family" button.
- **One message, several screenshots**: a long e-mail can be added as 2–6 screenshots; they are read together in one call and overlaps are removed.
- **Chinese / English**: a language menu switches the whole site; in English the explanation and the spoken answer are in English too (quoted sentences stay in the original Chinese).
- **Information pages**: *How it works* (every rule, weight and source, generated from the code), *Results* (how accuracy is measured, ablation, confusion matrix, live timing, limits) and *References* (papers and official sources).
- **Test mode**: a switch adds one-click simulated samples to each input page (synthetic calls, voice messages, SMS and e-mail screenshots) and checks each result against the answer sheet `samples/manifest.csv`. Your own screenshots can be scored the same way (`samples/user/`, never committed).

## 3. How It Works

### System architecture

![System architecture](images/architecture.png)

The browser sends live audio (16 kHz PCM over a WebSocket), an audio file, or an image to a FastAPI server. Speech becomes text with Gemini 3.5 (local Whisper is the fallback), and screenshots are read by Gemini 3.5 Flash. The text then goes through three layers: **L1** regex rules built from the 25 official scam types of the [165 Dashboard](https://165dashboard.tw/fraud-method) plus URL checks, **L2** BM25 search over the 288 official scam phrases, and **L3** Gemini 3.5 Flash-Lite, which sees the text, the L1 findings and the L2 matches and returns JSON. The fusion step mixes the scores (0.4 · rules + 0.6 · LLM); a strong rule hit can never be shown as green. In live mode the risk level never goes down during a call.

### Technologies and frameworks

| | What I used |
|---|---|
| Language | Python 3.12 (uv), HTML / CSS / JavaScript (no build step) |
| Speech models and APIs | Gemini 3.5 Flash-Lite and Gemini 3.5 Transcribe (speech-to-text, in that order), mlx-whisper `whisper-large-v3-turbo` (local fallback), edge-tts `zh-TW-HsiaoChenNeural` (spoken answers) |
| LLM, agent or RAG | Gemini 3.5 Flash-Lite as judge (JSON schema, temperature 0), Gemini 3.5 Flash for screenshots; L2 is a small BM25 retriever over the official 165 phrases (my own code) |
| User interface | A single web page served by FastAPI; AudioWorklet for the microphone; WebSocket for live mode |
| Other libraries and tools | FastAPI, uvicorn, google-genai, OpenCC (zh-TW), PyAV, NumPy, Pillow, SQLite (cache of paid answers), pytest |
| Where it runs | My laptop (Apple M1, 8 GB RAM); Gemini runs in the cloud |

### The hardest part

Live listening must answer within seconds, but on my 8 GB laptop local Whisper needed 7–10 s for every 4 s of speech, so the warning came far too late. I moved live speech-to-text to Gemini (about 1.5 s per chunk). Then a long call hit the per-minute quota of the transcribe model (10 requests/min), so the server now tries a list of models in order and falls back to local Whisper, and a failed chunk never stops the call. The audio is cut at natural pauses (2–6 s), the LLM is asked only every 2 new sentences or when the rules rise, and the light can only go up, never down, so one calm sentence from the scammer cannot turn it green again.

## 4. Results

Full numbers: [eval/RESULTS.md](eval/RESULTS.md) (made by `eval/run_eval.py`). The test set has 44 messages I wrote myself (26 scam, 18 normal, including hard ones such as a real bank one-time-code SMS and a 165 warning text). None was copied from the official phrase list. "Flagged" means yellow or red.

| Setting (44 texts) | Accuracy | Recall | False alarms | F1 |
|---|---|---|---|---|
| L1 rules only | 80% | 77% | 3 / 18 | 0.82 |
| L3 LLM only | 95% | 100% | 2 / 18 | 0.96 |
| **L1 + L2 + L3 (the app)** | **98%** | **100%** | **1 / 18** | **0.98** |

- **What works well**: all 26 scams were flagged. The three layers together cut false alarms from 3 to 1. Screenshots read through the vision path: 9 of 10 correct, and links broken across chat bubbles are joined again. In live mode, a 49 s fake "household office → police → prosecutor" call (synthetic voices) turned **red 24.1–27.5 s into the call** in three recorded browser runs (24.1, 24.2, 27.5 s). The trigger was always the same sentence, "I'll transfer you to the police" (spoken 18.2–23.7 s), so the warning came 0.4–3.8 s after that sentence ended, long before the request to move money (44 s). A normal call from a son stayed green the whole time.
- **What does not work yet, and why**: the one false alarm is a real-looking Ministry of Finance tax-refund notice; refunds are a common scam topic, so both the rules and the LLM marked it red. Speech-to-text still mishears some words (e.g. 偵查 → 偵察); common errors are normalized, but rare ones slip through. All test calls use synthetic voices, not real phone audio with line noise.
- **Speed**: about 1.5 s speech-to-text per chunk + about 1.2 s for the LLM, so the light updates 3–4 s after a sentence ends. Screenshot: about 2–3 s. Text: about 1.5 s.
- **Cost**: the whole evaluation and all testing so far used a few NT$ of Gemini credit. Every paid answer is cached, so reruns are free.
- **What I would add next**: test with real (permitted) phone recordings, read caller ID and blocked-number lists, a family-notification button that really sends a LINE message, and a Taiwanese Hokkien speech model.

## 5. How to Run It

1. Install the packages: `pip install -r requirements.txt` (or `uv sync`; add `--extra local-asr` on an Apple Silicon Mac for the offline Whisper fallback).
2. Copy `.env.example` to `.env` and put your own `GEMINI_API_KEY` in it. **Never upload `.env`.**
3. Run: `uvicorn app.main:app --port 8000`, then open <http://127.0.0.1:8000>.

The microphone needs `localhost` / `127.0.0.1` or HTTPS. Tested in Chrome. Other scripts:

- `pytest`: 24 unit tests of the rules, the retriever and the website's rule tables (no API key needed).
- `python eval/run_eval.py`: the evaluation above.
- `python eval/make_samples.py` then `python eval/run_samples.py`: build the test-mode samples and score them (16/16 correct); `python eval/run_samples.py --user` scores your own screenshots in `samples/user/` (see its README). **Real data**: 10 messages the developer actually received (SMS/iMessage/LINE/e-mail, 22 screenshots, names blacked out, not in the repo) scored 90% accuracy, recall 7/7, 1/3 false alarms (80% before a recall-first fix made after seeing its one missed scam; the other two sets were unchanged by it); only the verdicts are published in `eval/real_results.json`, and the two errors are explained on the Results page.
- `python eval/make_call_audio.py` then `python eval/live_replay.py data/calls/*.wav`: make synthetic test calls and stream them through live mode.

## 6. AI Tools Used

Claude Code (Claude Opus) helped plan the project, write and test the code, write the evaluation set, and draft this README. I checked the results and the sources myself.

## 7. References and Credits

- **Main data source**: National Police Agency, [165 Dashboard: Scam Methods (165打詐儀錶板「詐騙手法」)](https://165dashboard.tw/fraud-method): 25 scam types and 288 official scam phrases, retrieved 2026-12-26 into `app/knowledge/165_fraud_methods.json`. All sources with their use in the rules: [docs/SOURCES.md](docs/SOURCES.md).
- **Official news releases**: [NPA: fake police/prosecutor scam analysis, 1st half of 2025 (S1)](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876); [NPA: fake household office + police chain scam (S2)](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591); [CNA: SMS scams up 3× in November 2026 (S4)](https://www.cna.com.tw/news/asoc/202612230170.aspx); [MOI: fake 165 calls (S5)](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333).
- **Papers**: [Combating Phone Scams with LLM-based Detection: Where Do We Stand? (arXiv:2409.11643)](https://arxiv.org/abs/2409.11643); ["It Warned Me Just at the Right Moment": Exploring LLM-based Real-time Detection of Phone Scams (arXiv:2502.03964)](https://arxiv.org/abs/2502.03964); [Robust Speech Recognition via Large-Scale Weak Supervision (Whisper, arXiv:2212.04356)](https://arxiv.org/abs/2212.04356); [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (NeurIPS 2020, arXiv:2005.11401)](https://arxiv.org/abs/2005.11401); Robertson & Zaragoza, [The Probabilistic Relevance Framework: BM25 and Beyond (2009)](https://doi.org/10.1561/1500000019); [Multimodal Large Language Models for Phishing Webpage Detection and Identification (eCrime 2024, arXiv:2408.05941)](https://arxiv.org/abs/2408.05941). The website's References page says how each one is used.
- **Documentation**: [Gemini API](https://ai.google.dev/gemini-api/docs), [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/), [AudioWorklet (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet).
- **Models and services**: Google Gemini 3.5 Flash / Flash-Lite / Transcribe, OpenAI Whisper large-v3-turbo (MLX port by mlx-community), Microsoft Edge TTS through [edge-tts](https://github.com/rany2/edge-tts).
- **Data**: all test messages, calls and screenshots are made up by me for this project; no real person's data is used.
- **Voices**: synthetic voices only (Microsoft Edge TTS: `zh-TW-HsiaoChenNeural`, `zh-TW-HsiaoYuNeural`, `zh-TW-YunJheNeural`, `en-US-AvaNeural`), for the spoken answers, the test calls and the voice-message samples in `samples/`.
- **Images and icons**: screenshots of my own app; icons drawn by me as inline SVG. The visual style follows my earlier web project.
- **Code from others**: none copied; libraries are listed in `requirements.txt`.
