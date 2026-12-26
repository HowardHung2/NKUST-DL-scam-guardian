# Test samples (made-up data)

[English](#test-samples-made-up-data) | [中文](#測試樣本模擬資料)

Turn on **Test mode** (top right of the website): the *Live call*, *Voice message* and *Screenshot* pages then show one-click buttons for these files.

- **All content is made up.** Voices are synthetic (Microsoft Edge TTS); screenshots are drawn by code (`eval/make_samples.py`, `eval/make_screenshots.py`).
- **Answer sheet**: [`manifest.csv`](manifest.csv) holds the true answers, like a labeled test set in machine learning. The `label` column is `scam` or `legit` (not a scam).
- **Automatic scoring**: `uv run python eval/run_samples.py` runs every sample through the full system and writes [`results.json`](results.json); the website's *Results* page shows it.

| Folder | Content | Scam / legit |
|---|---|---|
| `calls/` | Two-person calls (MP3, with a `.txt` script), played into *Live call* | 2 / 2 |
| `voice/` | One-person voice messages (MP3) | 3 / 3 |
| `images/` | SMS screenshots (1 picture each) and e-mail screenshots (2 pictures each, scrolled down) | 3 / 3 |
| `screens/` | 10 drawn SMS screenshots used by the main test set (`eval/run_eval.py`) | — |
| `user/` | **Your own screenshots** (never uploaded to GitHub); see [`user/README.md`](user/README.md) | — |

---

## 測試樣本（模擬資料）

網站右上角打開「測試模式」後，通話旁聽、語音訊息、訊息截圖三個頁面都會出現這裡的樣本按鈕。

- **全部是虛構的**：聲音是 Microsoft Edge TTS 合成語音，截圖是程式畫的（`eval/make_samples.py`、`eval/make_screenshots.py`）。
- **對照總表**：[`manifest.csv`](manifest.csv) 是標準答案（像機器學習的標註測試集）：`label` 欄位 `scam`＝詐騙、`legit`＝正常。
- **自動計分**：`uv run python eval/run_samples.py` 會把每個樣本跑過完整系統，結果寫到 [`results.json`](results.json)，網站「實驗成果」頁會顯示。

| 資料夾 | 內容 | 詐騙／正常 |
|---|---|---|
| `calls/` | 兩人通話（MP3，含逐字稿 .txt），用於「通話旁聽」模擬 | 2 ／ 2 |
| `voice/` | 單人語音訊息（MP3） | 3 ／ 3 |
| `images/` | 簡訊截圖（1 張）與電子郵件截圖（每封 2 張，往下捲動） | 3 ／ 3 |
| `screens/` | 主要測試集（`eval/run_eval.py`）使用的 10 張程式繪製簡訊截圖 | — |
| `user/` | **你自己的截圖**（不會上傳 GitHub），放法見 [`user/README.md`](user/README.md) | — |
