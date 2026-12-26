# 測試樣本（模擬資料）／Test samples

網站右上角打開「測試模式」後，通話旁聽、語音訊息、訊息截圖三個頁面都會出現這裡的樣本按鈕。
Turn on **Test mode** (top right of the website) to get one-click buttons for these files.

- **全部是虛構的**：聲音是 Microsoft Edge TTS 合成語音，截圖是程式畫的（`eval/make_samples.py`、`eval/make_screenshots.py`）。
  All content is made up; voices are synthetic (Edge TTS), screenshots are drawn by code.
- **對照總表**：[`manifest.csv`](manifest.csv) 是標準答案（像機器學習的標註測試集）：`label` 欄位 `scam`＝詐騙、`legit`＝正常。
  `manifest.csv` is the answer sheet: `label` is `scam` or `legit`.
- **自動計分**：`uv run python eval/run_samples.py` 會把每個樣本跑過完整系統，結果寫到 [`results.json`](results.json)，網站「實驗成果」頁會顯示。

| 資料夾 | 內容 | 詐騙／正常 |
|---|---|---|
| `calls/` | 兩人通話（MP3，含逐字稿 .txt），用於「通話旁聽」模擬 | 2 ／ 2 |
| `voice/` | 單人語音訊息（MP3） | 3 ／ 3 |
| `images/` | 簡訊截圖（1 張）與電子郵件截圖（每封 2 張，往下捲動） | 3 ／ 3 |
| `user/` | **你自己的截圖**（不會上傳 GitHub），放法見 [`user/README.md`](user/README.md) | — |
