# Test the system with your own screenshots

[English](#test-the-system-with-your-own-screenshots) | [中文](#用你自己的截圖做驗證)

Pictures in this folder are **never added to git or uploaded to GitHub** (`.gitignore` excludes them), because real screenshots may hold your personal data.
To judge them, the screenshots are sent to Google Gemini to read the text (the same as uploading on the website), so first black out anything you do not want to share (phone numbers, accounts, names).

## 1. One message = one folder

If an e-mail or a chat needs 2–3 screenshots to be complete, put them in **the same folder**; the system joins them and judges them as one message.

End the folder name with the true answer:

- `_scam`: a scam
- `_legit`: normal (not a scam)

Pictures are joined in **file name order**, so name them `1.png`, `2.png`, `3.png` (top to bottom). PNG, JPG and WEBP work.

```
samples/user/
├── msg01_scam/        1.png  2.png
├── msg02_scam/        1.png  2.png
├── msg03_scam/        1.png  2.png
├── msg04_scam/        1.png  2.png
├── msg05_legit/       1.png  2.png
├── email01_scam/      1.png  2.png  3.png
├── email02_scam/      1.png  2.png
└── email03_legit/     1.png  2.png
```

(A folder name with `email` or `mail` is shown as an e-mail on the website; the others are shown as messages.)

## 2. How to test

**Option A: one by one on the website**

1. Start the website and turn on **Test mode** (top right).
2. Open *Screenshot*. The *Your data* list below shows each folder; click one to send its pictures together.
3. The result page shows "true answer vs. system", so you can see at once whether it is right.

**Option B: score them all at once**

```bash
uv run python eval/run_samples.py --user
```

It prints whether each message is right, plus accuracy, recall, precision and false alarms, and saves `data/user_eval/results.json` (not uploaded).
The website's *Results* page then gets a *Your data* section, which shows only the lights and whether each is right, never the screenshot content.

Screenshots that were already judged come from the cache, so a rerun costs no Gemini credit.

---

## 用你自己的截圖做驗證

這個資料夾裡的圖片**不會進 git、不會上傳 GitHub**（`.gitignore` 已排除），因為真實截圖可能有你的個資。
判斷時截圖會送到 Google Gemini 讀取文字（和網站上傳截圖一樣），請先把不想外流的資訊（電話、帳號、姓名）塗掉。

### 1. 一則訊息＝一個資料夾

一封 Email 或一段對話若要 2–3 張截圖才完整，就把那幾張放進**同一個資料夾**，系統會合併成一則來判斷。

資料夾名稱**最後**加上標準答案：`_scam`＝詐騙、`_legit`＝正常（非詐騙）。

資料夾裡的圖片依**檔名順序**合併，建議命名 `1.png`、`2.png`、`3.png`（由上往下）。支援 PNG、JPG、WEBP。資料夾結構範例見上方。

（名稱含 `email` 或 `mail` 的資料夾，網站會標成電子郵件，其餘標成訊息。）

### 2. 怎麼驗證

**方法 A：網站上一則一則看**

1. 啟動網站，右上角打開「測試模式」。
2. 進入「訊息截圖」，下方「你的資料」會列出每個資料夾；按一下就會把那幾張一起送去判斷。
3. 結果頁會顯示「標準答案 vs. 系統判斷」，對或錯一目了然。

**方法 B：一次全部計分**

執行上方的 `uv run python eval/run_samples.py --user`，會印出每則的對錯，以及準確率、召回率、精確率、誤報數，結果存到 `data/user_eval/results.json`（不會上傳）。
網站「實驗成果」頁會多出「你的資料」區塊，只顯示燈號與對錯，不顯示截圖內容。

已經判斷過的截圖會使用快取，重跑不會再花 Gemini 額度。
