# Scam Guardian: an AI Helper That Listens to Suspicious Calls with Older Adults

**English** | [中文](README.zh-TW.md)

> A web app for older adults in Taiwan: it listens to a phone call on speakerphone, or reads a voice message or a message screenshot, and answers with a red / yellow / green light plus one plain sentence read aloud. It is built on the official scam patterns of Taiwan's National Police Agency.

## Demo Video

[![Watch the demo video (3 min 13 s): a real acted scam call turns red at 0:29, before any money is asked](images/video-cover.png)](https://www.youtube.com/watch?v=SbdBDsjwabE)

*3 min 13 s, simple English narration and subtitles. First a real call on speakerphone, acted by two people who agreed to be recorded (the names in the call are made up), then screenshots, a real message I received, the architecture and the results.*

## Screenshots

| Home: three big choices | Live call: full-screen warning | Live call: red light, flagged sentences |
|---|---|---|
| ![Home page with three big choices: call, voice message, screenshot, plus language menu and test-mode switch](images/en/01-home-desktop.png) | ![A fake prosecutor call turns red and a full-screen warning appears](images/en/05-live-alert.png) | ![Each sentence of the call appears; risky ones are marked with the official scam type](images/en/06-live-red.png) |

| Fake parcel SMS screenshot → red | Normal family message → green | English version, two-page e-mail, answer check |
|---|---|---|
| ![Result page: red light, the risky sentence, URL warnings and similar official 165 phrases](images/en/03-result-screenshot-red.png) | ![Result page: green light, a normal family message](images/en/04-result-text-green.png) | ![English result for a two-screenshot fake bank e-mail, with the test-mode check: true answer scam, system scam 100, correct](images/13-english-email-red.png) |

| How it works: every rule with its source | Results: how accuracy is measured | Test mode: one-click samples |
|---|---|---|
| ![Method page: table of the 25 official scam types with weights, keywords and source links](images/en/08-method-rules.png) | ![Results page: accuracy, recall, F1, false alarms, simulated and live numbers](images/en/09-results.png) | ![Voice page in test mode with simulated samples and their true answers](images/en/12-test-mode.png) |

<details>
<summary>More screenshots (phone layout, call summary, ablation, sample preview)</summary>

| Phone layout | Call summary | Ablation | ⓘ sample preview: jump to the second the light turned red |
|---|---|---|---|
| ![Phone layout](images/en/02-home-mobile.png) | ![Summary after the call](images/en/07-live-summary.png) | ![Ablation table and F1 bars](images/en/10-results-ablation.png) | ![Preview dialog of the synthetic scam call with buttons for each moment](images/en/11-sample-preview.png) |

</details>

## 1. The Problem and Who It Is For

| | |
|---|---|
| The situation | An older person gets a phone call from a "prosecutor", a LINE message from a "grandson" with a new number, or an SMS asking them to pay a parcel fee. They must decide alone and quickly. |
| Who uses it | Older adults (and the family members who help them), on a phone or laptop browser. |
| The problem today | Scam calls follow fixed scripts, but victims hear them for the first time. In 2026 the police reported that the old "fake household office → fake police" chain script still cost victims NT$19.12 million ([NPA, S2](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)), and SMS scams grew more than 3× in one month in late 2026 ([CNA, S4](https://www.cna.com.tw/news/asoc/202612230170.aspx)). Warning posters and websites are long and hard to use in the middle of a call. |
| My goal | Warn **during** the call, before the money moves: a red light a few seconds after the first red-flag sentence ends. Missing a scam is far worse than one extra warning, so the system puts **recall first**, while keeping false alarms on normal family calls low. |
| Its strengths | One button and one light, spoken aloud. Every rule is linked to an official source. It explains *why* in plain words and writes a short summary the user can send to family. The warning is not played on the speaker, so the scammer does not hear it. |

## 2. What It Does

- **Live call listening**: put the phone on speakerphone, press one button, and the light updates every few seconds while the call goes on. A red light shows a full-screen warning and vibrates; with earphones on, it also speaks.
- **Voice message**: upload a LINE voice message or call recording, or record it on the spot.
- **Message screenshots**: SMS, LINE or e-mail. A long message can be added as **2–6 screenshots**; they are read together and overlaps are removed. Every link is checked (look-alike domains, `.top`, short links…).
- **Same judge for all three inputs**: official rules (L1) + search in 288 official scam phrases (L2) + an LLM (L3), always answered with one spoken sentence and a "send to family" button.
- **Chinese / English**: a menu switches the whole site; in English the explanation and the spoken answer are in English too (quoted sentences stay in the original Chinese).
- **Information pages**: *How it works* (every rule, weight and source, generated from the code), *Results* (how each number is computed, ablation, confusion matrices, live timing, error analysis, limits) and *References* (papers and official sources). Each test sample has an ⓘ button to see or hear it.
- **Test mode**: a switch adds one-click samples to each input page (synthetic calls, voice messages, SMS and e-mail screenshots) and checks each result against the answer sheet [`samples/manifest.csv`](samples/manifest.csv).

## 3. How It Works

### System architecture

![System architecture](images/architecture.png)

The browser sends live audio (16 kHz PCM over a WebSocket), an audio file, or images to a FastAPI server. Speech becomes text with Gemini 3.5 (local Whisper is the fallback); screenshots are read by Gemini 3.5 Flash in one call. The text then goes through three layers:

1. **L1 rules**: regex rules for the 25 official scam types of the [165 Dashboard](https://165dashboard.tw/fraud-method), 9 warning signs (pressure, secrecy, payment, codes, "confirm your card or log in"…) and 8 URL checks.
2. **L2 phrases**: BM25 search over the 288 official scam phrases.
3. **L3 LLM**: Gemini 3.5 Flash-Lite sees the text plus the L1 findings and L2 matches and returns JSON.

The fusion step mixes the scores (0.4 · rules + 0.6 · LLM). Strong rule evidence (a bad link, rules ≥ 75, or a known scam type **plus** a warning sign) can never be shown as green, and then the spoken message comes from the rules. In live mode the light never goes down during a call.

### Technologies and frameworks

| | What I used |
|---|---|
| Language | Python 3.12 (uv), HTML / CSS / JavaScript ES modules (no build step) |
| Speech models and APIs | Gemini 3.5 Flash-Lite and Gemini 3.5 Transcribe (speech-to-text, in that order), mlx-whisper `whisper-large-v3-turbo` (local fallback), edge-tts (spoken answers, synthetic test voices) |
| LLM, agent or RAG | Gemini 3.5 Flash-Lite as judge (JSON schema, temperature 0), Gemini 3.5 Flash for screenshots; L2 is a small BM25 retriever over the official 165 phrases (my own code) |
| User interface | A web app served by FastAPI with hash-routed pages, a Chinese/English switch and test mode; AudioWorklet for the microphone; WebSocket for live mode |
| Other libraries and tools | FastAPI, uvicorn, google-genai, OpenCC (zh-TW), PyAV, NumPy, Pillow, SQLite (cache of paid answers), pytest |
| Where it runs | My laptop (Apple M1, 8 GB RAM); Gemini runs in the cloud |

### The hardest part

Live listening must answer within seconds, but on my 8 GB laptop local Whisper needed 7–10 s for every 4 s of speech, so the warning came far too late. I moved live speech-to-text to Gemini (about 1.5 s per chunk). Then a long call hit the per-minute quota of the transcribe model (10 requests/min), so the server now tries a list of models in order and falls back to local Whisper, and a failed chunk never stops the call. The audio is cut at natural pauses (2–6 s), the LLM is asked only every 2 new sentences or when the rules rise, and the light can only go up, so one calm sentence from the scammer cannot turn it green again.

A second hard part came from **real** messages: a fake "CPC e-invoice prize" e-mail looked like an official notice, with no password request and no obvious link, and the LLM called it safe. I added a warning sign for "confirm your linked credit card / log in to check" (the Ministry of Finance says its e-invoice platform never asks for card details, [S12](https://www.ctee.com.tw/news/20250826700859-430104)) and made "known scam type + warning sign" un-overridable by the LLM. Before choosing this, I compared four options on all data sets and kept the one that added no false alarms (see Results).

## 4. Results

Every number below is made by a script and shown, with its formula, on the website's *Results* page. Full per-item results: [eval/RESULTS.md](eval/RESULTS.md). "Flagged" means yellow or red, because both tell the user not to pay and to call 165 first.

**Main test set: 44 messages I wrote** (26 scam, 18 normal, with hard normal ones such as a real bank one-time code, a 165 warning, a relative borrowing money in person). None is copied from the official phrase list.

| Setting (44 texts) | Accuracy | Recall | False alarms | F1 |
|---|---|---|---|---|
| L1 rules only | 80% | 77% | 3 / 18 | 0.82 |
| L3 LLM only | 95% | 100% | 2 / 18 | 0.96 |
| **L1 + L2 + L3 (the app)** | **98%** | **100%** | **1 / 18** | **0.98** |

**Other sets**

| Set | What it is | Result |
|---|---|---|
| Screenshots | 10 of the test messages drawn as SMS images, through the vision path | 9 / 10 correct |
| Simulated samples ([`samples/`](samples/)) | 4 calls, 6 voice messages, 4 SMS and 2 two-page e-mails, synthetic voices / drawn images | 16 / 16 correct |
| **Developer's real data** | 10 messages I actually received (SMS, iMessage, LINE, e-mail; 22 screenshots, 7 scam, 3 normal). A friend's name and phone number were blacked out; the images stay on my computer and only the verdicts are published in [`eval/real_results.json`](eval/real_results.json) | 90% accuracy, 7 / 7 scams flagged, 1 / 3 false alarms |
| **Real acted call** (in the video) | Two people acted the "household office → police" script on speakerphone in a normal room; the screen was recorded with the app running | yellow at **0:19** ("someone used your ID card"), red at **0:29**, before any request for money; a real normal call (a daughter booking a doctor visit) stayed green the whole time |
| Live calls, synthetic | 49 s synthetic "household office → police → prosecutor" call, 3 browser runs | red at **24.1, 24.2, 27.5 s**; a normal call from a son stayed green |

- **What works well**: every scam in every set was flagged. The three layers together cut false alarms from 3 to 1 on the main set. In live mode the trigger was always "I'll transfer you to the police" (spoken 18.2–23.7 s), so the warning came 0.4–3.8 s after that sentence ended, long before the request to move money (44 s). Two-page e-mails are merged into one message correctly.
- **What does not work yet, and why**:
  - On real data the score was **80% before the recall-first fix**; the fix was made *after* seeing that error, so 90% is no longer a score on unseen data. The two sets not used for the fix (44 texts, 16 samples) kept exactly the same scores. A harsher option ("any known scam type is at least yellow") would have added 3 false alarms, so I did not use it.
  - False alarms: a real-looking Ministry of Finance tax-refund notice (main set), and a real government "111" SMS thread (Ministry of Culture and Ministry of Sports voucher notices, one with a verification code) (real set). The system does not trust sender short codes, because they can be spoofed.
  - Speech-to-text still mishears some words (e.g. 偵查 → 偵察). The live tests are one acted call on speakerphone plus synthetic calls: there is no real scam recording or phone-line noise yet. The sets are small: with 44 items the 95% interval of the accuracy is about 85–99.6%.
- **Speed**: about 1.5 s speech-to-text per chunk + about 1.2 s for the LLM, so the light updates 3–4 s after a sentence ends. Screenshot: about 2–3 s. Text: about 1.5 s.
- **Cost**: all evaluation and testing so far used a few NT$ of Gemini credit. Every paid answer is cached, so reruns are free.
- **What I would add next**: more real (permitted) messages and phone recordings for a fair test, a check of the sender's real domain in e-mails, a family-notification button that really sends a LINE message, and a Taiwanese Hokkien speech model.

## 5. How to Run It

1. Install the packages: `uv sync` (on an Apple Silicon Mac, `uv sync --extra local-asr` also installs the offline Whisper fallback), or `pip install -r requirements.txt`.
2. Copy `.env.example` to `.env` and put your own `GEMINI_API_KEY` in it. **Never upload `.env`.**
3. Run: `uv run uvicorn app.main:app --port 8000`, then open <http://127.0.0.1:8000>.

The microphone needs `localhost` / `127.0.0.1` or HTTPS. Tested in Chrome. Turn on **Test mode** (top right) to try the samples without a phone call.

Without a key, the *How it works*, *Results* and *References* pages and the unit tests still work, but the three inputs need Gemini (speech can also use local Whisper on an Apple Silicon Mac). If the LLM cannot be reached during a check (no key, no network, no quota), the answer falls back to the L1 rules and L2 phrases instead of failing.

Other scripts:

- `uv run pytest`: 28 unit tests of the rules, the retriever, the fusion, the no-LLM fallback and the website's rule tables (no API key needed).
- `uv run python eval/run_eval.py`: the main evaluation (44 texts + 10 screenshots).
- `uv run python eval/make_samples.py`, then `uv run python eval/run_samples.py`: build and score the test-mode samples.
- `uv run python eval/run_samples.py --user`: score your own screenshots. Put each message in its own folder under `samples/user/`, named `…_scam` or `…_legit`, with the images as `1.png`, `2.png`… ([how](samples/user/README.md)). This folder is never committed.
- `uv run python eval/make_call_audio.py`, then `uv run python eval/live_replay.py data/calls/*.wav`: make synthetic calls and stream them through live mode.
- `uv run python eval/capture_screens.py`: retake the screenshots (needs Chrome and the running app); add `--lang=en` for the English set in `images/en/`.

## 6. AI Tools Used

Claude Code (Claude Opus) and I worked together to plan the project, write and test the code, and write the evaluation data and the synthetic samples. I provided the labels and the sources of the real messages, and I checked the work myself.

## 7. References and Credits

- **Main data source**: National Police Agency, [165 Dashboard: Scam Methods (165打詐儀錶板「詐騙手法」)](https://165dashboard.tw/fraud-method): 25 scam types and 288 official scam phrases, retrieved 2026-12-26 into `app/knowledge/165_fraud_methods.json`. All sources with their use in the rules: [docs/SOURCES.md](docs/SOURCES.md) (English and Chinese) and the website's *How it works* page.
- **Official news releases**: [NPA: fake police/prosecutor scam analysis, 1st half of 2025 (S1)](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876); [NPA: fake household office + police chain scam (S2)](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591); [CNA: SMS scams up 3× in November 2026 (S4)](https://www.cna.com.tw/news/asoc/202612230170.aspx); [MOI: fake 165 calls (S5)](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333); [Commercial Times quoting the Ministry of Finance: fake invoice-prize e-mails, the platform never asks for card details (S12)](https://www.ctee.com.tw/news/20250826700859-430104).
- **Papers**: [Combating Phone Scams with LLM-based Detection: Where Do We Stand? (arXiv:2409.11643)](https://arxiv.org/abs/2409.11643); ["It Warned Me Just at the Right Moment": Exploring LLM-based Real-time Detection of Phone Scams (arXiv:2502.03964)](https://arxiv.org/abs/2502.03964); [Robust Speech Recognition via Large-Scale Weak Supervision (Whisper, arXiv:2212.04356)](https://arxiv.org/abs/2212.04356); [Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks (NeurIPS 2020, arXiv:2005.11401)](https://arxiv.org/abs/2005.11401); Robertson & Zaragoza, [The Probabilistic Relevance Framework: BM25 and Beyond (2009)](https://doi.org/10.1561/1500000019); [Multimodal Large Language Models for Phishing Webpage Detection and Identification (eCrime 2024, arXiv:2408.05941)](https://arxiv.org/abs/2408.05941). The website's *References* page says how each one is used.
- **Documentation**: [Gemini API](https://ai.google.dev/gemini-api/docs), [FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/), [AudioWorklet (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet).
- **Models and services**: Google Gemini 3.5 Flash / Flash-Lite / Transcribe, OpenAI Whisper large-v3-turbo (MLX port by mlx-community), Microsoft Edge TTS through [edge-tts](https://github.com/rany2/edge-tts).
- **Data**: the 44 test messages, the calls and all samples in `samples/` are made up by me. The real-data set is messages I received myself; it is not in the repository, a third person's name and phone number were blacked out before the images were sent to Gemini, and only verdicts are published. The two calls in the video were acted by people who agreed to be recorded; the names in them are made up, and the recordings are not in the repository.
- **Voices**: in the video, the two acted calls are real people who agreed to be recorded, and the first sentence is my own voice; the rest of the narration is synthetic. All other voices are synthetic (Microsoft Edge TTS: `zh-TW-HsiaoChenNeural`, `zh-TW-HsiaoYuNeural`, `zh-TW-YunJheNeural`, `en-US-AvaNeural`): the app's spoken answers, the test calls and the voice-message samples.
- **Images and icons**: screenshots of my own app; icons drawn by me as inline SVG; the video cover is drawn by my own script (`eval/make_video.py`).
- **Code from others**: none copied; libraries are listed in `requirements.txt`.
