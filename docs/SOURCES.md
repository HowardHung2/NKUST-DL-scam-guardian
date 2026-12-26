# Rule sources (layer-1 rule engine)

[English](#rule-sources-layer-1-rule-engine) | [中文](#規則來源對照表第一層規則引擎)

Every rule must trace back to an authoritative source: a government notice, a paper, or a major news outlet reporting an official statement.
"Checked" column: **full text** = the original page was read; **summary** = only a search summary or a news report was seen, and the original is still to be read.
The `sources` field of each scam type in the code uses the codes in the table below. The same list is in `app/sources.py` and on the website's *How it works* page.

Most sources are in Chinese; the titles below are English summaries.

## Source list

| Code | Source | Organisation / type | Date | Checked |
|---|---|---|---|---|
| **D1** | [165 Anti-Fraud Dashboard: "Scam methods"](https://165dashboard.tw/fraud-method) (data API: `/CIB_DWS_API/api/FraudMethod/GetTodayFraudMethodList`) | **National Police Agency, Ministry of the Interior (main source)** | Page updated 2026-12-26 (ROC 115-12-26), retrieved 2026-12-26 | Full text: 25 types and 288 official scam phrases, stored as-is in `app/knowledge/165_fraud_methods.json` |
| S1 | [CIB analysis of fake police / prosecutor scams, first half of 2025: a caller who "checks your identity" is a scammer](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876) | National Police Agency | 2025-08-16 | Full text |
| S2 | [The old "fake household office, then fake police" chain scam is back: NT$19.12 million lost](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591) | National Police Agency | 2026-07-12 | Full text |
| S3 | [165 anti-fraud site: common scam methods and how to prevent them](https://165.npa.gov.tw/article/news/465/) | National Police Agency, 165 | 2022-01-19 version | Summary (the site refused automatic reading; to be checked by hand) |
| S4 | [SMS scams more than tripled in November; CIB: iMessage is 20%, turn it off if unused](https://www.cna.com.tw/news/asoc/202612230170.aspx) | Central News Agency reporting the CIB | 2026-12-23 | Summary |
| S5 | [Calling 165 during the call? Beware of scammers posing as police](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333) | Ministry of the Interior | — | Summary |
| S6 | ["Guess who I am" plus "fake 165": two tricks that took NT$20 million](https://news.immigration.gov.tw/NewsSection/Detail/175E3D5C-2692-4371-A9BE-26D37ECB1D67?lang=tw&topic=onetouch) | National Immigration Agency news, reporting the CIB | — | Summary |
| S7 | [Fake investment, fake police, "guess who I am": the top three scam scripts](https://news.ltn.com.tw/news/society/breakingnews/3338516) | Liberty Times reporting the CIB | — | Summary |
| S8 | [CIB 165 anti-fraud teaching slides (PDF copy on a school site)](https://www.yckg.kh.edu.tw/upload/248/104_19979/%E5%85%A7%E6%94%BF%E9%83%A8%E8%AD%A6%E6%94%BF%E7%BD%B2%E5%88%91%E4%BA%8B%E8%AD%A6%E5%AF%9F%E5%B1%80165%E5%8F%8D%E8%A9%90%E9%A8%99%E5%AE%A3%E5%B0%8E%E6%95%99%E6%9D%90%E7%B0%A1%E5%A0%B1.pdf) | Criminal Investigation Bureau (cancel instalments, ATM steps) | — | Summary |
| S9 | [CIB warning about fake investment (Executive Yuan press file)](https://www.ey.gov.tw/File/1B701374986C0B44) | Criminal Investigation Bureau | 2026-12 | Summary |
| S10 | [One wrong link and your data is gone: a "fake tax office" payment demand in tax season](https://udn.com/news/story/7243/9481387) | United Daily News reporting the tax office | — | Summary |
| S11 | [An SMS saying "parcel customs duty unpaid"?](https://health.tvbs.com.tw/nutrition/367842) | TVBS reporting the CIB, Customs and Chunghwa Post | — | Summary |
| S12 | [Happy about an invoice-prize e-mail, then all the money is gone: the Ministry of Finance's two tips](https://www.ctee.com.tw/news/20250826700859-430104) | Commercial Times (China Times) reporting the Ministry of Finance | 2025-08-26 | Full text |
| P1 | [Combating Phone Scams with LLM-based Detection: Where Do We Stand?](https://arxiv.org/abs/2409.11643) | Paper, arXiv:2409.11643 | 2024 | Summary |
| P2 | ["It Warned Me Just at the Right Moment": Exploring LLM-based Real-time Detection of Phone Scams](https://arxiv.org/abs/2502.03964) | Paper, arXiv:2502.03964 | 2025 | Summary |

## Rules and their sources

**The scam types follow the 25 official types of D1**: every type in `app/rules.py` has exactly the D1 name and carries the source `D1`.
Layer 2 (`app/retriever.py`) compares the text directly with the 288 original D1 phrases. The table below lists the extra sources beyond D1.

| Rule | Typical wording (patterns in the code) | Sources |
|---|---|---|
| Fake police / prosecutor `fake_official` | supervised account, secret investigation, money laundering, ID card misused, check your identity, notary fee, statement, arrest warrant | S1, S2, S3 |
| Fake household office / health insurance transferring the call | transfer to police, to 165, to the prosecutor's office | S1, S2, S5 |
| "Guess who I am" `guess_who` | guess who I am, new phone / new LINE, urgent loan | S3, S6, S7 |
| Cancel instalments `installment` | cancel instalments, double charge, wrong setting, ATM / online banking steps | S3, S4, S8 |
| Fake investment `investment` | guaranteed profit, trading "teacher", investment group, deposit money, high returns | S3, S7, S9 |
| Fake parcel / customs duty `parcel` | parcel, customs duty unpaid, pay shipping again, redelivery | S4, S11 |
| Fake tax refund / subsidy `subsidy` | tax refund notice, subsidy, click the link to apply | S10 |
| Fake account problem `account_alert` | account locked or unusual, points expiring, gift card payment pending, verify again | S4 |
| Signal: keep it secret | secret investigation, don't tell your family | S1, S2 |
| Signal: move to LINE | add LINE and report regularly, add a fake support LINE | S1, S4 |
| Signal: hand over cards or cash | bank card, passbook, password, meet in person, under a flower pot, a set place | S1, S2 |
| Signal: confirm a card or log in `card_check` | confirm / check / update your credit card, payment method or account data; log in to confirm | S12, S4 |
| Signal: foreign phone number | +84, +852, +855, +66, +233 | S4 |
| Signal: don't hang up, call 165 on this line | call 165 during the call to check | S5 |
| URL: government sites always end in .gov.tw | "gov" in the name but not .gov.tw | S10, S11 |
| URL: short links / look-alike domains | short links, a brand name on a non-official domain | S4, S11; academic background arXiv:2408.05941 |

"Fake prize" was added back following D1's "Fake prize notice" type.

## How much of the official wording the rules catch (2026-12-26)

Each of the 288 D1 phrases was run through the layer-1 rules: 57% (163/288) hit their own type, and 75% (216/288) raise some warning.
The rules match keywords; long sentences and rare wording are left to the layer-2 search and the layer-3 LLM.

## To do

- [ ] Open S3 (165 site) by hand to confirm the list of methods and the date.
- [ ] Read the original text of each "summary" source to confirm the wording.

---

## 規則來源對照表（第一層規則引擎）

每一條規則都要能追到權威來源：政府機關公告、論文或主流媒體轉述官方說明。
「查證方式」欄：**全文** = 已讀過原文頁面；**摘要** = 只看到搜尋摘要／媒體轉述，原文待補讀。
程式中每個手法的 `sources` 欄位對應下表的代號；同一份清單也在 `app/sources.py` 與網站「判斷方式」頁。

### 來源清單

| 代號 | 來源 | 機構／類型 | 日期 | 查證方式 |
|---|---|---|---|---|
| **D1** | [165 打詐儀錶板「詐騙手法」](https://165dashboard.tw/fraud-method)（資料 API：`/CIB_DWS_API/api/FraudMethod/GetTodayFraudMethodList`） | **內政部警政署（主要來源）** | 頁面更新 115-12-26，2026-12-26 擷取 | 全文：25 類、288 條官方話術，原樣存於 `app/knowledge/165_fraud_methods.json` |
| S1 | [刑事局公布114年上半年「假檢警詐騙」案件分析 接到來電要核對身分 就是詐騙](https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876) | 內政部警政署 | 2025-08-16 | 全文 |
| S2 | [假冒戶政、檢警一條龍詐騙老梗又現！民眾損失1,912萬元](https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591) | 內政部警政署 | 2026-07-12 | 全文 |
| S3 | [165 全民防騙網：常見詐騙手法及防範方法](https://165.npa.gov.tw/article/news/465/) | 警政署 165 | 2022-01-19 版 | 摘要（自動讀取被網站拒絕，需手動開啟確認） |
| S4 | [11月簡訊詐騙月增逾3倍 刑事局：iMessage占2成 未用可關閉](https://www.cna.com.tw/news/asoc/202612230170.aspx) | 中央社轉述刑事局 | 2026-12-23 | 摘要 |
| S5 | [通話中直接撥打165？小心詐騙集團假冒警察](https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333) | 內政部 | — | 摘要 |
| S6 | [「猜猜我是誰」+「假165」雙詐術騙走2千萬](https://news.immigration.gov.tw/NewsSection/Detail/175E3D5C-2692-4371-A9BE-26D37ECB1D67?lang=tw&topic=onetouch) | 移民署新住民全球新聞網轉述刑事局 | — | 摘要 |
| S7 | [假投資、假檢警、猜猜我是誰…詐騙話術前三名](https://news.ltn.com.tw/news/society/breakingnews/3338516) | 自由時報轉述刑事局 | — | 摘要 |
| S8 | [刑事局 165 反詐騙宣導教材（學校轉載 PDF）](https://www.yckg.kh.edu.tw/upload/248/104_19979/%E5%85%A7%E6%94%BF%E9%83%A8%E8%AD%A6%E6%94%BF%E7%BD%B2%E5%88%91%E4%BA%8B%E8%AD%A6%E5%AF%9F%E5%B1%80165%E5%8F%8D%E8%A9%90%E9%A8%99%E5%AE%A3%E5%B0%8E%E6%95%99%E6%9D%90%E7%B0%A1%E5%A0%B1.pdf) | 刑事警察局（解除分期、ATM 操作） | — | 摘要 |
| S9 | [刑事局假投資詐騙提醒（行政院新聞稿檔案）](https://www.ey.gov.tw/File/1B701374986C0B44) | 刑事警察局 | 2026-12 | 摘要 |
| S10 | [點錯網址個資秒被盜！報稅季驚見「假國稅局」催繳](https://udn.com/news/story/7243/9481387) | 聯合報轉述國稅局 | — | 摘要 |
| S11 | [手機收到「包裹關稅未繳」簡訊？](https://health.tvbs.com.tw/nutrition/367842) | TVBS 轉述刑事局、關務署、中華郵政 | — | 摘要 |
| S12 | [收到發票中獎Email好開心 一點錢被騙光好傷心 財政部教2招別受騙](https://www.ctee.com.tw/news/20250826700859-430104) | 工商時報（中時新聞網）轉述財政部 | 2025-08-26 | 全文 |
| P1 | [Combating Phone Scams with LLM-based Detection: Where Do We Stand?](https://arxiv.org/abs/2409.11643) | 論文 arXiv:2409.11643 | 2024 | 摘要 |
| P2 | ["It Warned Me Just at the Right Moment": Exploring LLM-based Real-time Detection of Phone Scams](https://arxiv.org/abs/2502.03964) | 論文 arXiv:2502.03964 | 2025 | 摘要 |

### 規則 ↔ 來源

**分類以 D1 的 25 類官方手法為準**：`app/rules.py` 每個手法的名稱與 D1 完全一致，且都帶有來源 `D1`；
第二層 `app/retriever.py` 直接比對 D1 的 288 條原文話術。下表為 D1 之外的補充來源。

| 規則 | 代表話術（程式中的樣式） | 來源 |
|---|---|---|
| 假冒檢警 `fake_official` | 監管帳戶、偵查不公開、涉嫌洗錢、證件遭冒用、核對身分、公證金、筆錄、拘票 | S1, S2, S3 |
| 假冒戶政／健保轉接 | 轉接檢警、轉接 165、轉接地檢署 | S1, S2, S5 |
| 猜猜我是誰 `guess_who` | 猜猜我是誰、換電話／換 LINE、急用借錢 | S3, S6, S7 |
| 解除分期 `installment` | 解除分期、重複扣款、設定錯誤、ATM／網銀操作 | S3, S4, S8 |
| 假投資 `investment` | 保證獲利、帶單老師、投資群組、入金、高額收益 | S3, S7, S9 |
| 假包裹／關稅 `parcel` | 包裹、關稅未繳、補繳運費、重新配送 | S4, S11 |
| 假退稅／補助 `subsidy` | 退稅通知、補助、點擊連結申請 | S10 |
| 假帳戶異常 `account_alert` | 帳戶異常／鎖定、點數到期、禮品卡待付款、重新驗證 | S4 |
| 訊號：要求保密 | 偵查不公開、不要告訴家人 | S1, S2 |
| 訊號：改用 LINE | 加 LINE 定時回報、加假客服 LINE | S1, S4 |
| 訊號：交付金融卡／面交 | 金融卡、存摺、密碼、面交、花盆下、指定地點 | S1, S2 |
| 訊號：確認信用卡或登入帳戶 `card_check` | 確認／核對／更新信用卡、付款方式或帳戶資料；登入確認 | S12, S4 |
| 訊號：境外門號 | +84、+852、+855、+66、+233 | S4 |
| 訊號：不要掛斷直接撥 165 | 通話中直接撥 165 查證 | S5 |
| 網址：政府網站必為 .gov.tw | gov 字樣但非 .gov.tw | S10, S11 |
| 網址：短網址／仿冒網域 | 短網址、品牌字樣非官方網域 | S4, S11；學術背景 arXiv:2408.05941 |

「假中獎」已依 D1 的「假中獎通知詐騙」重新加入。

### 規則對官方話術的涵蓋率（2026-12-26）

把 D1 的 288 條話術逐條丟進第一層規則：命中自己類別 57%（163/288），任何警訊 75%（216/288）。
規則抓的是關鍵字，長句與少見說法交給第二層比對與第三層 LLM。

### 待辦

- [ ] 手動開啟 S3（165 網站）確認手法清單與日期。
- [ ] 把「摘要」等級的來源逐一補讀原文，確認話術用字。
