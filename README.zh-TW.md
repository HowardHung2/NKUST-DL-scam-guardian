# 防詐守門員：陪長輩一起聽可疑電話的 AI 小幫手

[English](README.md) | **中文**

> 給臺灣長輩用的網頁工具：開擴音旁聽通話，或讀語音訊息、訊息截圖，用紅黃綠燈加一句白話告訴你安不安全，並唸出來。判斷依據是內政部警政署公布的官方詐騙手法。

## 示範影片

[![觀看示範影片（3 分 13 秒）：真人演出的詐騙電話在 0:29 亮紅燈，對方還沒要錢](images/video-cover.png)](https://www.youtube.com/watch?v=SbdBDsjwabE)

*3 分 13 秒，簡單英文旁白與字幕。先看一通由兩位真人在擴音下演出、經本人同意錄製的電話（通話中的姓名為虛構），再看截圖、我本人收到的真實訊息、系統架構與成果。*

## 截圖

| 首頁：三個大選項 | 通話旁聽：全螢幕警告 | 通話旁聽：紅燈與標出的句子 |
|---|---|---|
| ![首頁三個大選項：通話、語音、截圖，右上有語言選單與測試模式開關](images/01-home-desktop.png) | ![假檢警通話亮紅燈並跳出全螢幕警告](images/05-live-alert.png) | ![通話逐句出現，可疑句子標上官方詐騙手法](images/06-live-red.png) |

| 假包裹簡訊截圖 → 紅燈 | 正常家人訊息 → 綠燈 | 英文版：兩張截圖的 Email、對答案 |
|---|---|---|
| ![結果頁：紅燈、可疑句子、網址警訊與相似的 165 官方話術](images/03-result-screenshot-red.png) | ![結果頁：綠燈，正常家人訊息](images/04-result-text-green.png) | ![英文版判斷兩張截圖的假銀行 Email，測試模式顯示答案詐騙、系統詐騙 100、正確](images/13-english-email-red.png) |

| 判斷方式：每條規則與來源 | 實驗成果：準確率怎麼算 | 測試模式：一鍵模擬樣本 |
|---|---|---|
| ![判斷方式頁：25 類官方詐騙手法的權重、關鍵詞與來源連結](images/08-method-rules.png) | ![實驗成果頁：準確率、召回率、F1、誤報、模擬與即時旁聽數字](images/09-results.png) | ![語音頁的測試模式：模擬樣本與標準答案](images/12-test-mode.png) |

<details>
<summary>更多截圖（手機版、通話摘要、消融實驗、樣本預覽）</summary>

| 手機版 | 通話結束摘要 | 消融實驗 | ⓘ 樣本預覽：跳到亮紅燈那一秒 |
|---|---|---|---|
| ![手機版](images/02-home-mobile.png) | ![通話結束後的摘要](images/07-live-summary.png) | ![消融實驗表與 F1 長條圖](images/10-results-ablation.png) | ![合成詐騙通話的預覽，每個時間點都有按鈕](images/11-sample-preview.png) |

</details>

## 1. 問題與使用者

| | |
|---|---|
| 情境 | 長輩接到「檢察官」來電、「孫子」換了新號碼的 LINE、或要補繳包裹運費的簡訊，常常要獨自又匆忙地做決定。 |
| 使用者 | 長輩（以及幫忙的家人），用手機或筆電的瀏覽器。 |
| 現在的問題 | 詐騙電話有固定劇本，但被害人都是第一次聽到。2026 年警方指出，老套的「假戶政轉假檢警」一條龍話術仍讓民眾損失 1,912 萬元（[警政署，S2](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)），2026 年底簡訊詐騙一個月內增加超過 3 倍（[中央社，S4](https://www.cna.com.tw/news/asoc/202612230170.aspx)）。宣導海報和網站很長，通話當下根本用不上。 |
| 目標 | 在**通話進行中**、錢還沒轉出去之前提醒：第一句高風險的話講完後幾秒內亮紅燈。漏判的代價遠大於多一次提醒，所以系統**召回率優先**，同時讓正常家人電話的誤報維持很低。 |
| 優點 | 一個按鈕、一盞燈、唸出來。每條規則都連到官方來源；用白話說明「為什麼」，並產生可以傳給家人的摘要。警告不從喇叭播放，詐騙者聽不到。 |

## 2. 功能

- **通話旁聽**：手機開擴音、按一個按鈕，通話進行中每幾秒更新一次燈號。紅燈時全螢幕警告並震動；戴耳機時也會唸出來。
- **語音訊息**：上傳 LINE 語音或通話錄音，或現場錄給它聽。
- **訊息截圖**：簡訊、LINE、Email 都可以。較長的訊息可以一次加入 **2–6 張截圖**，合併判斷並去除重疊；每個網址都會檢查（仿冒網域、`.top`、短網址…）。
- **三種輸入用同一套判斷**：官方規則（L1）＋ 288 句官方詐騙話術比對（L2）＋ LLM（L3），一定用一句話唸出結果，並有「傳給家人」按鈕。
- **中文／英文**：下拉選單切換整個網站；英文模式下說明與語音播報也是英文（引用的可疑句子保留中文原文）。
- **資訊分頁**：「判斷方式」（每條規則、權重與來源，由程式碼直接產生）、「實驗成果」（每個數字的算法、消融實驗、混淆矩陣、即時旁聽秒數、錯誤分析、限制）、「參考文獻」（論文與官方來源）。每個測試樣本旁都有 ⓘ 可以看圖或聽音檔。
- **測試模式**：打開開關後，各輸入頁出現一鍵模擬樣本（合成通話、語音訊息、簡訊與 Email 截圖），結果自動和標準答案 [`samples/manifest.csv`](samples/manifest.csv) 比對。

## 3. 運作方式

### 系統架構

![系統架構圖](images/architecture.png)

瀏覽器把即時音訊（16 kHz PCM，經 WebSocket）、音檔或圖片送到 FastAPI 伺服器。語音由 Gemini 3.5 轉成文字（本機 Whisper 為備援）；截圖由 Gemini 3.5 Flash 一次讀完。文字接著經過三層：

1. **L1 規則**：依 [165 打詐儀錶板](https://165dashboard.tw/fraud-method) 25 類官方手法寫成的規則、9 種警訊（催促、保密、付款、驗證碼、「要你確認信用卡或登入」…）與 8 條網址規則。
2. **L2 官方話術**：用 BM25 比對 288 句官方詐騙話術。
3. **L3 LLM**：Gemini 3.5 Flash-Lite 同時看原文、L1 發現與 L2 比對結果，回傳 JSON。

融合時分數為 0.4 × 規則 + 0.6 × LLM。有強烈規則證據（壞網址、規則 ≥ 75，或「已知手法＋任一警訊」）時，一定不會顯示綠燈，且改用規則的提醒來播報。即時旁聽時，燈號在通話中只升不降。

### 使用技術

| | 我用了什麼 |
|---|---|
| 程式語言 | Python 3.12（uv）、HTML／CSS／JavaScript ES modules（不需建置） |
| 語音模型與 API | Gemini 3.5 Flash-Lite、Gemini 3.5 Transcribe（語音轉文字，依序嘗試）、mlx-whisper `whisper-large-v3-turbo`（本機備援）、edge-tts（語音播報、合成測試聲音） |
| LLM、Agent 或 RAG | Gemini 3.5 Flash-Lite 當判斷模型（JSON schema、temperature 0），Gemini 3.5 Flash 讀截圖；L2 是自己寫的 BM25 檢索，比對 165 官方話術 |
| 使用者介面 | FastAPI 提供的網頁，含分頁、中英切換與測試模式；AudioWorklet 收音；WebSocket 即時旁聽 |
| 其他套件與工具 | FastAPI、uvicorn、google-genai、OpenCC（轉繁體）、PyAV、NumPy、Pillow、SQLite（付費結果快取）、pytest |
| 執行環境 | 我的筆電（Apple M1、8 GB RAM）；Gemini 在雲端 |

### 最困難的地方

即時旁聽要在幾秒內回應，但在 8 GB 筆電上，本機 Whisper 每 4 秒語音要 7–10 秒才轉完，警告來得太晚。我把即時轉文字改用 Gemini（每段約 1.5 秒）。接著長通話會撞到 transcribe 模型每分鐘 10 次的上限，所以伺服器改成依序嘗試多個模型、最後才用本機 Whisper，任何一段失敗都不會中斷通話。音訊在自然停頓處切段（2–6 秒），每 2 句新句子或規則分數上升時才問 LLM，燈號只升不降，詐騙者講一句平靜的話也不會變回綠燈。

第二個難題來自**真實**訊息：一封假「中油電子發票中獎」信寫得像官方公文，沒要密碼也沒有明顯連結，LLM 判為安全。我新增「要你確認綁定信用卡／登入查詢」警訊（財政部表示電子發票平台不會要求輸入信用卡資訊，[S12](https://www.ctee.com.tw/news/20250826700859-430104)），並讓「已知手法＋警訊」不能被 LLM 降成綠燈。決定前比較了四種做法在所有資料集的結果，選了不會增加誤報的那一種（見成果）。

## 4. 成果

以下每個數字都由程式產生，網站「實驗成果」頁有算式。逐則結果見 [eval/RESULTS.md](eval/RESULTS.md)。「判為詐騙」指黃燈或紅燈，因為兩者都會叫使用者先別付錢、打 165 確認。

**主要測試集：我自己寫的 44 則訊息**（詐騙 26、正常 18，含故意難判的正常訊息，例如真的銀行驗證碼簡訊、165 宣導、家人當面借錢）。沒有任何一則抄自官方話術。

| 設定（44 則） | 準確率 | 召回率 | 誤報 | F1 |
|---|---|---|---|---|
| 只用 L1 規則 | 80% | 77% | 3／18 | 0.82 |
| 只用 L3 LLM | 95% | 100% | 2／18 | 0.96 |
| **L1 + L2 + L3（本系統）** | **98%** | **100%** | **1／18** | **0.98** |

**其他資料集**

| 資料集 | 內容 | 結果 |
|---|---|---|
| 截圖 | 從測試集挑 10 則畫成簡訊截圖，走讀圖流程 | 10 則對 9 則 |
| 模擬樣本（[`samples/`](samples/)） | 4 通話、6 語音、4 簡訊、2 封兩頁 Email（合成語音／程式繪圖） | 16／16 |
| **開發者真實資料** | 我本人實際收到的 10 則訊息（簡訊、iMessage、LINE、Email；22 張截圖，詐騙 7、正常 3）。其中朋友的姓名與電話已塗黑，圖片只留在我的電腦，只公開判斷結果 [`eval/real_results.json`](eval/real_results.json) | 準確率 90%、詐騙 7／7 全抓到、誤報 1／3 |
| **真人演出通話**（影片中） | 兩位真人在一般房間以擴音演出「假戶政 → 假警察」話術，app 執行時同步錄螢幕 | **0:19** 黃燈（「有人拿您的身分證」）、**0:29** 紅燈，對方還沒提到錢；真人正常通話（女兒約看醫生）全程綠燈 |
| 即時旁聽（合成） | 49 秒合成「假戶政 → 假警察 → 假檢察官」通話，瀏覽器實測 3 次 | 在 **24.1、24.2、27.5 秒**亮紅燈；兒子的正常來電全程綠燈 |

- **做得好的地方**：每個資料集的詐騙都抓到了。三層合併讓主要測試集的誤報從 3 則降到 1 則。即時旁聽的觸發句都是「我幫您轉接警察局處理」（18.2–23.7 秒），警告在該句講完後 0.4–3.8 秒出現，遠早於要求轉帳（44 秒）。兩頁的 Email 能正確合併成一則判斷。
- **還做不好的地方與原因**：
  - 真實資料在「召回優先」調整**前是 80%**；調整是看過那題錯誤之後才做的，所以 90% 已不是「沒看過的資料」上的成績。另外兩組沒參與調整的資料（44 則、16 樣本）成績完全不變。更激進的「只要有已知手法就至少黃燈」會多 3 則誤報，所以沒採用。
  - 誤報：一則看起來很真的財政部退稅通知（主要測試集），以及一串真實的政府 111 簡訊（文化部、運動部動滋券通知，其中一則附驗證碼；真實資料）。系統不把寄件者短碼當作可信依據，因為短碼可能被冒用。
  - 語音轉文字仍會聽錯少數字（例如偵查 → 偵察）。即時旁聽的測試只有一通真人擴音演出加上合成通話，還沒有真實詐騙錄音或電話線路雜訊。資料量小：44 則的準確率 95% 信賴區間約 85–99.6%。
- **速度**：每段語音轉文字約 1.5 秒＋LLM 約 1.2 秒，句子講完後 3–4 秒更新燈號。截圖約 2–3 秒，文字約 1.5 秒。
- **費用**：到目前為止所有評估與測試只用了幾塊台幣的 Gemini 額度。付費結果都有快取，重跑不再花錢。
- **之後想加的**：收集更多（經同意的）真實訊息與通話做公平測試、檢查 Email 寄件者的真實網域、真的能傳 LINE 給家人的按鈕、台語語音模型。

## 5. 執行方式

1. 安裝套件：`uv sync`（Apple Silicon Mac 用 `uv sync --extra local-asr` 可一併安裝離線 Whisper 備援），或 `pip install -r requirements.txt`。
2. 複製 `.env.example` 為 `.env`，填入自己的 `GEMINI_API_KEY`。**不要上傳 `.env`。**
3. 執行：`uv run uvicorn app.main:app --port 8000`，開啟 <http://127.0.0.1:8000>。

麥克風需要 `localhost`／`127.0.0.1` 或 HTTPS；已在 Chrome 測試。打開右上角的**測試模式**，不用真的接電話也能試。

沒有金鑰時，「判斷方式」「實驗成果」「參考文獻」頁與單元測試仍可使用，但三種輸入需要 Gemini（語音在 Apple Silicon Mac 上也可改用本機 Whisper）。判斷時若連不上 LLM（沒有金鑰、沒有網路或額度用完），會改用 L1 規則與 L2 官方話術回答，不會出錯中斷。

其他指令：

- `uv run pytest`：28 個單元測試（規則、檢索、融合、沒有 LLM 時的備援與網站規則表），不需金鑰。
- `uv run python eval/run_eval.py`：主要評估（44 則文字＋10 張截圖）。
- `uv run python eval/make_samples.py`，再 `uv run python eval/run_samples.py`：產生並計分測試模式樣本。
- `uv run python eval/run_samples.py --user`：計分你自己的截圖。每則訊息在 `samples/user/` 底下開一個資料夾，名稱結尾 `…_scam` 或 `…_legit`，圖片命名 `1.png`、`2.png`…（[說明](samples/user/README.md)）。這個資料夾不會進版控。
- `uv run python eval/make_call_audio.py`，再 `uv run python eval/live_replay.py data/calls/*.wav`：產生合成通話並模擬即時旁聽。
- `uv run python eval/capture_screens.py`：重拍截圖（需要 Chrome 與執行中的 app）；加 `--lang=en` 重拍 `images/en/` 的英文版。

## 6. 使用的 AI 工具

Claude Code（Claude Opus）和我一起共同協作並規劃專案、撰寫與測試程式、撰寫評估資料與合成樣本，並由我提供真實訊息的標註與資料來源並由我本人檢查。

## 7. 參考資料與來源

- **主要資料來源**：內政部警政署 [165 打詐儀錶板「詐騙手法」](https://165dashboard.tw/fraud-method)：25 類詐騙手法與 288 句官方詐騙話術，2026-12-26 擷取至 `app/knowledge/165_fraud_methods.json`。所有來源與它們在規則中的用途：[docs/SOURCES.md](docs/SOURCES.md) 與網站「判斷方式」頁。
- **官方新聞稿**：[警政署：114 年上半年假檢警詐騙分析（S1）](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876)；[警政署：假戶政、檢警一條龍詐騙（S2）](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)；[中央社：11 月簡訊詐騙月增逾 3 倍（S4）](https://www.cna.com.tw/news/asoc/202612230170.aspx)；[內政部：假 165 來電（S5）](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333)；[工商時報轉述財政部：假發票中獎信，平台不會要求輸入信用卡資訊（S12）](https://www.ctee.com.tw/news/20250826700859-430104)。
- **論文**：[Combating Phone Scams with LLM-based Detection（arXiv:2409.11643）](https://arxiv.org/abs/2409.11643)、[LLM-based Real-time Detection of Phone Scams（arXiv:2502.03964）](https://arxiv.org/abs/2502.03964)、[Whisper（arXiv:2212.04356）](https://arxiv.org/abs/2212.04356)、[RAG（NeurIPS 2020，arXiv:2005.11401）](https://arxiv.org/abs/2005.11401)、Robertson & Zaragoza [BM25 and Beyond（2009）](https://doi.org/10.1561/1500000019)、[多模態 LLM 偵測釣魚網頁（eCrime 2024，arXiv:2408.05941）](https://arxiv.org/abs/2408.05941)。網站「參考文獻」頁說明每篇怎麼用。
- **技術文件**：[Gemini API](https://ai.google.dev/gemini-api/docs)、[FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)、[AudioWorklet（MDN）](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet)。
- **模型與服務**：Google Gemini 3.5 Flash／Flash-Lite／Transcribe、OpenAI Whisper large-v3-turbo（mlx-community 的 MLX 版本）、Microsoft Edge TTS（透過 [edge-tts](https://github.com/rany2/edge-tts)）。
- **資料**：44 則測試訊息、測試通話與 `samples/` 裡的所有樣本都是我為本專案虛構的。真實資料是我本人收到的訊息，不放進 repo；送 Gemini 判斷前已塗黑第三人的姓名與電話，只公開判斷結果。影片中的兩通電話由經本人同意錄製的真人演出，通話中的姓名為虛構，錄音不放進 repo。
- **聲音**：影片中的兩通電話是經本人同意錄製的真人聲音，開場第一句是我本人的聲音，其餘旁白為合成語音。其他聲音都是合成語音（Microsoft Edge TTS：`zh-TW-HsiaoChenNeural`、`zh-TW-HsiaoYuNeural`、`zh-TW-YunJheNeural`、`en-US-AvaNeural`）：app 的語音播報、測試通話與語音訊息樣本。
- **圖片與圖示**：自己 app 的截圖；圖示為自己繪製的 inline SVG；影片封面由我自己的程式（`eval/make_video.py`）繪製。
- **他人程式碼**：沒有複製；使用的套件列在 `requirements.txt`。
