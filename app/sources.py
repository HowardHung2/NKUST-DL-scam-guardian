"""Every source behind the rules (mirrors docs/SOURCES.md) and the papers the design rests on.

The website's "判斷方式" and "參考文獻" pages read these lists, so the tables
there and the ids in app/rules.py always agree.
"""

from __future__ import annotations

from pathlib import Path

PAPERS_DIR = Path(__file__).resolve().parent.parent / "papers"

# verified: "全文" = the page itself was read; "摘要" = only a search summary / news
# report of the official notice was seen (see docs/SOURCES.md).
SOURCES: list[dict] = [
    {"id": "D1", "title": "165 打詐儀錶板「詐騙手法」（25 類、288 條官方話術）", "org": "內政部警政署",
     "date": "2026-12-26 擷取", "url": "https://165dashboard.tw/fraud-method", "verified": "全文",
     "use_en": "Names of the 25 official scam types (layer 1); the 288 official phrases matched in layer 2", "use": "第一層 25 類手法的名稱與分類；第二層比對的 288 條話術原文"},
    {"id": "S1", "title": "刑事局公布114年上半年「假檢警詐騙」案件分析 接到來電要核對身分 就是詐騙",
     "org": "內政部警政署", "date": "2025-08-16", "url": "https://www.moi.gov.tw/News_Content.aspx?n=4&s=330876",
     "verified": "全文", "use_en": "Fake police/prosecutor scripts, 'supervised account', 'investigation is confidential', handing over cards", "use": "假檢警話術、監管帳戶、偵查不公開、交付金融卡"},
    {"id": "S2", "title": "假冒戶政、檢警一條龍詐騙老梗又現！民眾損失1,912萬元", "org": "內政部警政署",
     "date": "2026-07-12", "url": "https://www.moi.gov.tw/News_Content.aspx?n=4&s=339591", "verified": "全文",
     "use_en": "Fake household-registration office transferring to fake police; secrecy; cash hand-over", "use": "戶政轉接檢警的流程、要求保密、面交"},
    {"id": "S3", "title": "165 全民防騙網：常見詐騙手法及防範方法", "org": "警政署 165",
     "date": "2022-01-19 版", "url": "https://165.npa.gov.tw/article/news/465/", "verified": "摘要",
     "use_en": "Overview of common scam types (site refuses automated reading; to be checked by hand)", "use": "常見手法總覽（網站拒絕自動讀取，待手動確認）"},
    {"id": "S4", "title": "11月簡訊詐騙月增逾3倍 刑事局：iMessage占2成 未用可關閉", "org": "中央社轉述刑事局",
     "date": "2026-12-23", "url": "https://www.cna.com.tw/news/asoc/202612230170.aspx", "verified": "摘要",
     "use_en": "SMS phishing, foreign numbers, moving the chat to LINE", "use": "簡訊釣魚、境外門號、改加 LINE"},
    {"id": "S5", "title": "通話中直接撥打165？小心詐騙集團假冒警察", "org": "內政部", "date": "—",
     "url": "https://www.moi.gov.tw/News_Content.aspx?n=2&s=323333", "verified": "摘要",
     "use_en": "'Don't hang up, call 165 on this line' is itself a scam", "use": "「不要掛電話直接撥 165」是詐騙"},
    {"id": "S6", "title": "「猜猜我是誰」+「假165」雙詐術騙走2千萬", "org": "移民署新聞網轉述刑事局", "date": "—",
     "url": "https://news.immigration.gov.tw/NewsSection/Detail/175E3D5C-2692-4371-A9BE-26D37ECB1D67?lang=tw&topic=onetouch",
     "verified": "摘要", "use_en": "'Guess who I am', new phone number", "use": "猜猜我是誰、換號碼"},
    {"id": "S7", "title": "假投資、假檢警、猜猜我是誰…詐騙話術前三名", "org": "自由時報轉述刑事局", "date": "—",
     "url": "https://news.ltn.com.tw/news/society/breakingnews/3338516", "verified": "摘要",
     "use_en": "Scripts of the three most common scam types", "use": "最常見三大手法的話術"},
    {"id": "S8", "title": "刑事局 165 反詐騙宣導教材（學校轉載 PDF）", "org": "刑事警察局", "date": "—",
     "url": "https://www.yckg.kh.edu.tw/upload/248/104_19979/%E5%85%A7%E6%94%BF%E9%83%A8%E8%AD%A6%E6%94%BF%E7%BD%B2%E5%88%91%E4%BA%8B%E8%AD%A6%E5%AF%9F%E5%B1%80165%E5%8F%8D%E8%A9%90%E9%A8%99%E5%AE%A3%E5%B0%8E%E6%95%99%E6%9D%90%E7%B0%A1%E5%A0%B1.pdf",
     "verified": "摘要", "use_en": "Cancel-instalment scam, ATM instructions", "use": "解除分期付款、ATM 操作"},
    {"id": "S9", "title": "刑事局假投資詐騙提醒（行政院新聞稿檔案）", "org": "刑事警察局", "date": "2026-12",
     "url": "https://www.ey.gov.tw/File/1B701374986C0B44", "verified": "摘要", "use_en": "Fake investment, guaranteed profit, deposits", "use": "假投資、保證獲利、入金"},
    {"id": "S10", "title": "點錯網址個資秒被盜！報稅季驚見「假國稅局」催繳", "org": "聯合報轉述國稅局", "date": "—",
     "url": "https://udn.com/news/story/7243/9481387", "verified": "摘要", "use_en": "Government sites always end in .gov.tw; fake tax refunds", "use": "政府網站必為 .gov.tw、假退稅"},
    {"id": "S11", "title": "手機收到「包裹關稅未繳」簡訊？", "org": "TVBS 轉述刑事局、關務署、中華郵政", "date": "—",
     "url": "https://health.tvbs.com.tw/nutrition/367842", "verified": "摘要", "use_en": "Parcel customs fee, shipping top-up, short links", "use": "包裹關稅、補運費、短網址"},
    {"id": "S12", "title": "收到發票中獎Email好開心 一點錢被騙光好傷心 財政部教2招別受騙", "org": "工商時報（中時新聞網）轉述財政部", "date": "2025-08-26",
     "url": "https://www.ctee.com.tw/news/20250826700859-430104", "verified": "已讀全文",
     "use_en": "Fake invoice-prize e-mails; the real e-invoice platform never asks for credit card details", "use": "假發票中獎信；財政部電子發票平台不會要求輸入信用卡資訊"},
]

# Papers. "file" is where the user may save the PDF (papers/ is not pushed:
# publishers' licences differ, so the repo only links to them).
PAPERS: list[dict] = [
    {"id": "P1", "title": "Combating Phone Scams with LLM-based Detection: Where Do We Stand?",
     "authors": "Zitong Shen, Kangzhong Wang, Youqian Zhang, Grace Ngai, Eugene Y. Fu",
     "year": 2024, "venue": "arXiv:2409.11643", "url": "https://arxiv.org/abs/2409.11643",
     "pdf": "https://arxiv.org/pdf/2409.11643", "file": "P1_2409.11643.pdf",
     "summary_en": "Tests whether LLMs can flag scam phone calls from the conversation, and points out limits such as biased data, low recall and hallucination.",
     "use_en": "Layer 3 lets an LLM judge the whole conversation; the paper is also why we measure recall and ground the LLM with rules and official data.",
     "summary": "研究 LLM 能否讀通話對話判斷電話詐騙，並指出資料偏差、召回率偏低與幻覺等限制。",
     "use": "第三層用 LLM 判斷整段對話；也提醒我們要量測召回率、並用規則與官方資料降低幻覺。"},
    {"id": "P2", "title": "\"It Warned Me Just at the Right Moment\": Exploring LLM-based Real-time Detection of Phone Scams",
     "authors": "Zitong Shen, Sineng Yan, Youqian Zhang, Xiapu Luo, Grace Ngai, Eugene Yujun Fu",
     "year": 2025, "venue": "arXiv:2502.03964", "url": "https://arxiv.org/abs/2502.03964",
     "pdf": "https://arxiv.org/pdf/2502.03964", "file": "P2_2502.03964.pdf",
     "summary_en": "Proposes a model of scam calls and a real-time LLM detector that warns the user during the call, weighing accuracy against timeliness.",
     "use_en": "Live call listening: judge while listening, the light never goes down, and we measure the second at which it turns red.",
     "summary": "提出通話詐騙的建模框架與即時 LLM 偵測系統，在通話中判斷意圖並即時警告，評估準確度與及時性的取捨。",
     "use": "「通話旁聽」模式：邊聽邊判斷、燈號只升不降，並量測「第幾秒亮紅燈」。"},
    {"id": "P3", "title": "Robust Speech Recognition via Large-Scale Weak Supervision",
     "authors": "Alec Radford, Jong Wook Kim, Tao Xu, Greg Brockman, Christine McLeavey, Ilya Sutskever",
     "year": 2022, "venue": "arXiv:2212.04356（Whisper）", "url": "https://arxiv.org/abs/2212.04356",
     "pdf": "https://arxiv.org/pdf/2212.04356", "file": "P3_2212.04356.pdf",
     "summary_en": "Whisper: speech recognition trained on about 680,000 hours of weakly labelled web audio; works across languages without fine-tuning.",
     "use_en": "Offline speech-to-text fallback (mlx-whisper large-v3-turbo).",
     "summary": "用約 68 萬小時網路語音弱監督訓練 Whisper，不需微調即可多語言辨識。",
     "use": "語音轉文字的離線備援（mlx-whisper large-v3-turbo）。"},
    {"id": "P4", "title": "Retrieval-Augmented Generation for Knowledge-Intensive NLP Tasks",
     "authors": "Patrick Lewis, Ethan Perez, Aleksandra Piktus, Fabio Petroni, Vladimir Karpukhin, Naman Goyal, et al.",
     "year": 2020, "venue": "NeurIPS 2020（arXiv:2005.11401）", "url": "https://arxiv.org/abs/2005.11401",
     "pdf": "https://arxiv.org/pdf/2005.11401", "file": "P4_2005.11401.pdf",
     "summary_en": "RAG: retrieve relevant documents first, then let a generator answer with them, so answers are grounded.",
     "use_en": "Layer 2 retrieves official 165 phrases and passes them to the layer-3 LLM, so its verdict rests on official text.",
     "summary": "提出 RAG：先檢索相關文件，再交給生成模型回答，讓答案有所依據。",
     "use": "第二層先檢索 165 官方話術，再把結果交給第三層 LLM，判斷有官方依據。"},
    {"id": "P5", "title": "The Probabilistic Relevance Framework: BM25 and Beyond",
     "authors": "Stephen Robertson, Hugo Zaragoza",
     "year": 2009, "venue": "Foundations and Trends in Information Retrieval 3(4)",
     "url": "https://doi.org/10.1561/1500000019", "pdf": "", "file": "P5_BM25.pdf",
     "summary_en": "Theory and derivation of the BM25 ranking function, the standard method for keyword retrieval.",
     "use_en": "Layer 2 uses BM25 over Chinese character bigrams to match the 288 official phrases: free, about a millisecond, runs on every chunk of a call.",
     "summary": "BM25 排序函數的理論與推導，是關鍵字檢索的標準方法。",
     "use": "第二層用 BM25（中文字二元組）比對 288 條官方話術，免費、毫秒級、可每段通話都跑。"},
    {"id": "P6", "title": "Multimodal Large Language Models for Phishing Webpage Detection and Identification",
     "authors": "Jehyun Lee, Peiyuan Lim, Bryan Hooi, Dinil Mon Divakaran",
     "year": 2024, "venue": "eCrime 2024（arXiv:2408.05941）", "url": "https://arxiv.org/abs/2408.05941",
     "pdf": "https://arxiv.org/pdf/2408.05941", "file": "P6_2408.05941.pdf",
     "summary_en": "Uses multimodal LLMs to find which brand a web page imitates and checks it against the domain to detect phishing.",
     "use_en": "The URL rule 'brand name in a non-official domain', and reading screenshots with a multimodal model.",
     "summary": "用多模態 LLM 辨識網頁假冒的品牌，再與網域比對，判斷是否為釣魚網站。",
     "use": "網址檢查的「品牌字樣不在官方網域」規則，以及用多模態模型讀截圖。"},
]


def papers_with_local_files() -> list[dict]:
    """Add the local PDF / screenshot path when the user has saved one in papers/."""
    out = []
    for p in PAPERS:
        q = dict(p)
        q["local_pdf"] = f"/papers/{p['file']}" if (PAPERS_DIR / p["file"]).exists() else None
        shot = next((f for f in (f"{p['id']}.png", f"{p['id']}.jpg") if (PAPERS_DIR / f).exists()), None)
        q["local_shot"] = f"/papers/{shot}" if shot else None
        out.append(q)
    return out
