# 防詐守門員：陪長輩一起聽可疑電話的 AI 小幫手

[English](README.md) | **中文**

> 給臺灣長輩用的網頁工具：開擴音旁聽通話，或讀語音訊息、訊息截圖，用紅黃綠燈加一句白話告訴你安不安全，並唸出來。判斷依據是內政部警政署公布的官方詐騙手法。

## 示範影片

<!-- TODO：影片上傳後替換 VIDEO_ID，並寫上實際長度 -->
[![觀看示範影片](https://img.youtube.com/vi/VIDEO_ID/hqdefault.jpg)](https://www.youtube.com/watch?v=VIDEO_ID)

## 截圖

| 首頁（桌機） | 首頁（手機） |
|---|---|
| ![首頁三個大按鈕：通話、語音、截圖](images/01-home-desktop.png) | ![手機版：三個按鈕一屏可見](images/02-home-mobile.png) |

| 即時旁聽：全螢幕警告 | 即時旁聽：紅燈與標記的句子 |
|---|---|
| ![假檢察官通話亮紅燈並跳出全螢幕警告](images/05-live-alert.png) | ![逐句顯示，可疑句子標上官方手法](images/06-live-red.png) |

| 假包裹簡訊截圖 → 紅燈 | 家人訊息 → 綠燈 |
|---|---|
| ![結果頁：紅燈、可疑句子、三則網址警訊、相似的 165 官方話術](images/03-result-screenshot-red.png) | ![結果頁：綠燈，正常家人訊息](images/04-result-text-green.png) |

## 1. 問題與使用者

| | |
|---|---|
| 情境 | 長輩接到「檢察官」來電、「孫子」換新號碼的 LINE、要補繳運費的簡訊，必須獨自在短時間內做決定。 |
| 使用者 | 長輩（以及協助他們的家人），用手機或筆電瀏覽器。 |
| 目前的問題 | 詐騙話術有固定劇本，但被害人是第一次聽到。警政署 2026 年指出，「假冒戶政、檢警一條龍」老梗仍造成民眾損失 1,912 萬元（[S2](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)）；2026 年 11 月簡訊詐騙月增逾 3 倍（[中央社 S4](https://www.cna.com.tw/news/asoc/202612230170.aspx)）。宣導資料又長又難在通話當下使用。 |
| 目標 | 在**通話進行中**、錢還沒轉出前提醒：第一句紅旗話術講完後幾秒內亮紅燈，正常家人通話幾乎不誤報。 |
| 優勢 | 一個按鈕、一個燈號，結果用唸的。每條規則都對應官方來源（警政署 165 打詐儀錶板）。用白話說明「為什麼」，並整理一段可以傳給家人的摘要。警告不從喇叭播放，避免對方聽到。 |

## 2. 功能

- **通話即時旁聽**：電話開擴音、按一下，通話中每隔幾秒更新燈號；紅燈時全螢幕警告並震動，戴耳機時也會用聲音提醒。
- **語音訊息**：上傳 LINE 語音或通話錄音，或現場錄音。
- **訊息截圖**：簡訊、LINE、Email 截圖，讀出文字並檢查每個網址（仿冒網域、`.top`、短網址等）。
- **三種輸入共用同一套判斷**：官方規則（L1）＋ 288 句官方話術比對（L2）＋ LLM（L3）。
- **一定唸出來**：一句長輩聽得懂的話，並有「傳給家人」按鈕。
- **一則訊息可多張截圖**：較長的 Email 可一次加入 2–6 張截圖，一次送出合併讀取並去除重疊。
- **中文／英文**：下拉選單切換整個網站；英文模式下說明與語音播報也是英文（引用的可疑句子保留中文原文）。
- **資訊分頁**：「判斷方式」（每條規則、權重與來源，由程式碼直接產生）、「實驗成果」（準確率怎麼算、消融實驗、混淆矩陣、即時旁聽秒數、限制）、「參考文獻」（論文與官方來源）。
- **測試模式**：打開開關後，各輸入頁出現一鍵模擬樣本（合成通話、語音訊息、簡訊與 Email 截圖），結果自動和標準答案 `samples/manifest.csv` 比對；也能用自己的截圖計分（放在 `samples/user/`，不進版控）。

## 3. 運作方式

### 系統架構

![系統架構](images/architecture.png)

瀏覽器把即時音訊（16 kHz PCM，經 WebSocket）、音檔或圖片送到 FastAPI 伺服器。語音由 Gemini 3.5 轉文字（本機 Whisper 為備援），截圖由 Gemini 3.5 Flash 讀取。文字接著經過三層：**L1** 依 [165 打詐儀錶板](https://165dashboard.tw/fraud-method) 25 類官方手法寫成的規則與網址檢查；**L2** 以 BM25 比對 288 句官方話術；**L3** Gemini 3.5 Flash-Lite 同時看原文、L1 發現與 L2 比對結果，輸出 JSON。最後融合分數（0.4 × 規則 + 0.6 × LLM），規則強烈命中時不會顯示綠燈；即時模式中燈號只升不降。

### 使用技術

| | 內容 |
|---|---|
| 語言 | Python 3.12（uv）、HTML / CSS / JavaScript（不需建置） |
| 語音模型與 API | Gemini 3.5 Flash-Lite、Gemini 3.5 Transcribe（依序嘗試的語音轉文字）、mlx-whisper `whisper-large-v3-turbo`（本機備援）、edge-tts `zh-TW-HsiaoChenNeural`（語音播報） |
| LLM／RAG | Gemini 3.5 Flash-Lite 判斷（JSON schema、temperature 0），Gemini 3.5 Flash 讀截圖；L2 為自寫的 BM25 檢索 |
| 介面 | FastAPI 提供的單頁網頁；AudioWorklet 擷取麥克風；即時模式用 WebSocket |
| 其他 | FastAPI、uvicorn、google-genai、OpenCC、PyAV、NumPy、Pillow、SQLite（付費結果快取）、pytest |
| 執行環境 | 筆電（Apple M1，8 GB 記憶體）；Gemini 在雲端 |

### 最困難的地方

即時旁聽必須在幾秒內回應，但 8 GB 筆電上本機 Whisper 每 4 秒語音要 7–10 秒，警告來得太晚。改用 Gemini 轉文字後每段約 1.5 秒，但長通話又碰到轉錄模型每分鐘 10 次的配額，所以伺服器改為依序嘗試多個模型、最後退回本機 Whisper，單段失敗也不中斷通話。音訊在自然停頓處切段（2–6 秒），每新增兩句或規則升級才呼叫 LLM，燈號只升不降，避免詐騙者一句客氣話又把燈變回綠色。

## 4. 成果

完整數據見 [eval/RESULTS.md](eval/RESULTS.md)（由 `eval/run_eval.py` 產生）。測試集為自行撰寫的 44 則訊息（詐騙 26、正常 18，含銀行驗證碼簡訊、165 宣導等困難案例），未抄錄官方話術。黃燈或紅燈算「警示」。

| 設定（44 則文字） | 準確率 | 召回率 | 誤報 | F1 |
|---|---|---|---|---|
| 只用 L1 規則 | 80% | 77% | 3 / 18 | 0.82 |
| 只用 L3 LLM | 95% | 100% | 2 / 18 | 0.96 |
| **L1 + L2 + L3（本系統）** | **98%** | **100%** | **1 / 18** | **0.98** |

- **做得好的**：26 則詐騙全部警示，三層合併把誤報從 3 則降到 1 則。截圖路徑 10 則對 9 則，被對話泡泡切斷的網址也能接回。即時模式中，49 秒的合成語音「戶政 → 警察 → 檢察官」詐騙通話，在瀏覽器中三次錄製實測都在**通話 24.1–27.5 秒亮紅燈**（24.1、24.2、27.5 秒）；觸發句都是「我幫您轉接警察局處理」（18.2–23.7 秒），也就是該句講完後 0.4–3.8 秒就警告，遠早於第 44 秒要求轉存款。兒子打來的正常電話全程綠燈。
- **還做不好的**：唯一誤報是財政部退稅通知——退稅本來就是常見詐騙題材，規則與 LLM 都判紅燈。語音轉文字仍有錯字（如「偵查」→「偵察」），常見的已正規化，少見的仍會漏。所有測試通話都是合成語音，不是有線路雜訊的真實電話。
- **速度**：每段轉文字約 1.5 秒＋LLM 約 1.2 秒，句子結束後 3–4 秒更新燈號；截圖約 2–3 秒；文字約 1.5 秒。
- **費用**：整個評估與測試只用了數元新臺幣的 Gemini 額度；付費結果皆有快取，重跑免費。
- **下一步**：以取得同意的真實通話錄音測試、讀取來電號碼與黑名單、真的送出 LINE 通知家人、加入臺語語音模型。

## 5. 執行方式

1. 安裝套件：`pip install -r requirements.txt`（或 `uv sync`；Apple Silicon Mac 可加 `--extra local-asr` 啟用離線 Whisper 備援）。
2. 複製 `.env.example` 為 `.env`，填入自己的 `GEMINI_API_KEY`。**絕對不要上傳 `.env`。**
3. 執行：`uvicorn app.main:app --port 8000`，開啟 <http://127.0.0.1:8000>。

麥克風需要 `localhost`／`127.0.0.1` 或 HTTPS；已在 Chrome 測試。其他指令：`pytest`（24 個單元測試，不需金鑰）、`python eval/run_eval.py`（評估）、`python eval/make_samples.py` 與 `python eval/run_samples.py`（產生並計分測試模式樣本，16/16 判對；加 `--user` 計分你在 `samples/user/` 的截圖，見該資料夾 README；**真實資料**：開發者本人實際收到的 10 則訊息（簡訊、iMessage、LINE、Email 共 22 張截圖，姓名已塗黑、不進 repo）準確率 90%、召回 7/7、誤報 1/3（看過唯一漏判後做「召回優先」調整前為 80%；另兩組資料成績不變），`eval/real_results.json` 只公開判斷結果，兩題錯誤在實驗成果頁說明）、`python eval/make_call_audio.py` 與 `python eval/live_replay.py data/calls/*.wav`（產生合成通話並模擬即時旁聽）。

## 6. 使用的 AI 工具

Claude Code（Claude Opus）協助規劃、撰寫與測試程式、撰寫測試集與 README 草稿；結果與來源由我本人檢查。

## 7. 參考資料與來源

- **主要資料來源**：內政部警政署 [165 打詐儀錶板「詐騙手法」](https://165dashboard.tw/fraud-method)：25 類手法、288 句官方話術，2026-12-26 擷取存於 `app/knowledge/165_fraud_methods.json`。所有來源與規則對應見 [docs/SOURCES.md](docs/SOURCES.md)。
- **官方新聞稿**：[S1 刑事局 114 年上半年假檢警詐騙分析](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876)、[S2 假冒戶政、檢警一條龍詐騙](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591)、[S4 中央社：11 月簡訊詐騙月增逾 3 倍](https://www.cna.com.tw/news/asoc/202612230170.aspx)、[S5 內政部：小心假 165](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333)。
- **論文**：[Combating Phone Scams with LLM-based Detection (arXiv:2409.11643)](https://arxiv.org/abs/2409.11643)、[LLM-based Real-time Detection of Phone Scams (arXiv:2502.03964)](https://arxiv.org/abs/2502.03964)、[Whisper (arXiv:2212.04356)](https://arxiv.org/abs/2212.04356)、[RAG（NeurIPS 2020，arXiv:2005.11401）](https://arxiv.org/abs/2005.11401)、Robertson & Zaragoza [BM25 and Beyond（2009）](https://doi.org/10.1561/1500000019)、[多模態 LLM 偵測釣魚網頁（eCrime 2024，arXiv:2408.05941）](https://arxiv.org/abs/2408.05941)。網站「參考文獻」頁說明每篇怎麼用。
- **文件**：[Gemini API](https://ai.google.dev/gemini-api/docs)、[FastAPI WebSockets](https://fastapi.tiangolo.com/advanced/websockets/)、[AudioWorklet (MDN)](https://developer.mozilla.org/en-US/docs/Web/API/AudioWorklet)。
- **模型與服務**：Google Gemini 3.5 Flash／Flash-Lite／Transcribe、OpenAI Whisper large-v3-turbo（mlx-community 的 MLX 版）、Microsoft Edge TTS（經 [edge-tts](https://github.com/rany2/edge-tts)）。
- **資料**：所有測試訊息、通話與截圖皆為本專案虛構，未使用任何真人資料。
- **聲音**：只使用合成語音（Microsoft Edge TTS：`zh-TW-HsiaoChenNeural`、`zh-TW-HsiaoYuNeural`、`zh-TW-YunJheNeural`、`en-US-AvaNeural`），用於語音播報、測試通話與 `samples/` 的語音訊息樣本。
- **圖片與圖示**：本系統截圖；圖示為自繪 inline SVG；視覺風格沿用我先前的網站專案。
- **他人程式碼**：無直接複製；使用的函式庫列於 `requirements.txt`。
