// The three information pages: how it judges, results, references.
// All numbers come from /api/method, /api/results and /api/papers, which read the
// real code and the files the eval scripts write.
import { L, lang, t } from "/static/i18n.js";

const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const pct = (x) => `${Math.round(x * 100)}%`;
const cache = {};

async function get(url, fresh = false) {
  if (!cache[url] || fresh) {
    const r = await fetch(url);
    if (!r.ok) throw new Error(`${url} ${r.status}`);
    cache[url] = await r.json();
  }
  return cache[url];
}

export async function renderPage(page, el) {
  el.innerHTML = `<div class="page-loading"><div class="spinner" aria-hidden="true"></div></div>`;
  try {
    if (page === "method") el.innerHTML = methodPage(await get("/api/method"));
    else if (page === "results") el.innerHTML = resultsPage(await get("/api/results", true), await get("/api/samples", true));
    else if (page === "refs") el.innerHTML = refsPage(await get("/api/papers", true), await get("/api/method"));
  } catch (e) {
    el.innerHTML = `<p class="note">${t("loadFail")}${esc(e.message)}</p>`;
  }
}

function head(eyebrow, title, lead) {
  return `<header class="page-head"><p class="eyebrow">${eyebrow}</p><h1>${title}</h1>${lead ? `<p class="lead">${lead}</p>` : ""}</header>`;
}

function section(id, title, body, eyebrow = "") {
  return `<section class="page-sec" id="${id}"><div class="section-heading">${eyebrow ? `<p class="eyebrow">${eyebrow}</p>` : ""}<h2>${title}</h2></div>${body}</section>`;
}

function toc(items) {
  return `<nav class="toc" aria-label="${L("本頁目錄", "On this page")}">${items.map(([id, label]) =>
    `<a href="javascript:void 0" data-jump="${id}">${label}</a>`).join("")}</nav>`;
}
document.addEventListener("click", (e) => {
  const a = e.target.closest("[data-jump]");
  if (a) document.getElementById(a.dataset.jump)?.scrollIntoView({ behavior: "smooth", block: "start" });
});

function srcLinks(ids, sources) {
  const by = Object.fromEntries(sources.map((s) => [s.id, s]));
  return ids.map((id) => {
    const s = by[id];
    return s ? `<a class="src-id" href="${esc(s.url)}" target="_blank" rel="noopener" title="${esc(s.title)}">${id}</a>`
      : `<a class="src-id" href="#/refs">${esc(id)}</a>`;
  }).join(" ");
}

function table(headers, rows, cls = "") {
  return `<div class="table-wrap"><table class="data ${cls}"><thead><tr>${headers.map((h) => `<th scope="col">${h}</th>`).join("")}</tr></thead>
    <tbody>${rows.map((r) => `<tr>${r.map((c) => `<td>${c}</td>`).join("")}</tr>`).join("")}</tbody></table></div>`;
}

// ===================================================================
// 判斷方式 / How it works
// ===================================================================
function methodPage(m) {
  const p = m.params;
  const cov = m.coverage;
  const corpus = m.corpus;
  const S = m.sources;
  const name = (x) => (lang === "en" ? `${esc(x.name_en)}<br><small>${esc(x.name)}</small>` : esc(x.name));

  const flow = `<figure class="card figure"><img src="/images/architecture.png" alt="${L("系統架構圖", "System architecture diagram")}" loading="lazy">
    <figcaption>${L("三種輸入都先變成文字，再經過同樣的三層判斷，最後融合成紅黃綠燈並唸出來。", "Every input becomes text first, then goes through the same three layers; the result is fused into one light and read aloud.")}</figcaption></figure>
    <ol class="flow">
      <li class="card"><b>${L("輸入轉文字", "Input → text")}</b><span>${L("通話／語音：語音轉文字；截圖：多模態模型讀出文字、寄件者、網址。", "Calls and voice: speech-to-text. Screenshots: a multimodal model reads the text, sender and links.")}</span></li>
      <li class="card"><b>L1 ${L("規則", "Rules")}</b><span>${L(`25 類官方手法＋${m.signals.length} 種警訊＋${m.url_rules.length} 條網址規則，毫秒內完成、不花錢。`, `25 official scam types + ${m.signals.length} red-flag signals + ${m.url_rules.length} URL checks; milliseconds, free.`)}</span></li>
      <li class="card"><b>L2 ${L("官方話術檢索", "Official phrase search")}</b><span>${L(`BM25 比對 ${corpus.phrases} 條 165 官方話術，找出最像的 ${p.top_k} 條。`, `BM25 over ${corpus.phrases} official 165 phrases; the ${p.top_k} closest are kept.`)}</span></li>
      <li class="card"><b>L3 LLM</b><span>${L("讀全文＋L1／L2 的發現，用固定 JSON 格式回答燈號、理由、給長輩的一句話。", "Reads the whole text plus the L1/L2 findings; answers in a fixed JSON shape: light, reasons, one plain sentence.")}</span></li>
      <li class="card"><b>${L("融合與播報", "Fuse and speak")}</b><span>${L(`分數 = ${p.w_rule}×規則 + ${p.w_llm}×LLM；≥${p.yellow} 黃燈、≥${p.red} 紅燈，再用語音唸出。`, `score = ${p.w_rule}×rules + ${p.w_llm}×LLM; ≥${p.yellow} yellow, ≥${p.red} red; then spoken aloud.`)}</span></li>
    </ol>`;

  const l1 = `
    <p>${L("第一層把每一句話拿去比對三類規則，命中的句子會在結果頁標出來。所有手法名稱與 165 打詐儀錶板（D1）完全一致，每條規則都帶有來源代號，點代號可開啟原文。",
      "Layer 1 checks every sentence against three kinds of rules; matching sentences are highlighted on the result page. Every scam-type name is exactly the one on the 165 Dashboard (D1), and every rule carries source ids you can open.")}</p>
    <div class="formula card"><p class="eyebrow">${L("規則分數怎麼算", "How the rule score is computed")}</p>
      <ol>
        <li>${L("命中的手法取最高權重，每多一類 +5", "Highest weight among matched scam types, +5 for each extra type")}</li>
        <li>${L("加上每個命中警訊的權重", "+ the weight of each matched signal")}</li>
        <li>${L("有可疑網址：+（最高網址分 ÷ 2）+ 10", "Suspicious link: + (highest URL score ÷ 2) + 10")}</li>
        <li>${L("「故事（手法）＋要錢／要個資／交卡」同時出現：+15", "A story (scam type) together with a money, data or card request: +15")}</li>
        <li>${L("沒有手法也沒有壞網址時最多 45 分（只出現「ATM」不能直接紅燈）", "With no scam type and no bad link the score is capped at 45 (a lone \"ATM\" can't make it red)")}</li>
        <li>${L("像「本行絕不會要求您提供密碼」這種提醒句，不算索取個資（否定句保護）", "Advice such as \"we will never ask for your password\" is not counted as a request (negation guard)")}</li>
      </ol>
      <p class="note">${L(`涵蓋率：把 D1 的 ${cov.total} 條官方話術逐條丟進 L1，命中自己類別 ${pct(cov.own_category / cov.total)}（${cov.own_category}/${cov.total}），出現任何警訊 ${pct(cov.any_flag / cov.total)}（${cov.any_flag}/${cov.total}）。剩下的長句與少見說法交給 L2、L3。`,
        `Coverage: run each of the ${cov.total} official D1 phrases through L1: it finds the phrase's own type for ${pct(cov.own_category / cov.total)} (${cov.own_category}/${cov.total}) and raises some flag for ${pct(cov.any_flag / cov.total)} (${cov.any_flag}/${cov.total}). Long or unusual wording is left to L2 and L3.`)}</p>
    </div>
    <h3>${L("① 25 類官方詐騙手法", "① The 25 official scam types")}</h3>
    ${table([L("手法", "Scam type"), L("權重", "Weight"), L("關鍵詞（節錄）", "Key words (excerpt, Chinese)"), L("來源", "Sources")],
      m.tactics.map((x) => [name(x), x.weight,
        `<span class="kw">${x.keywords.map(esc).join("</span><span class=\"kw\">")}</span>${x.n_patterns > x.keywords.length ? `<small> +${x.n_patterns - x.keywords.length}</small>` : ""}`,
        srcLinks(x.sources, S)]), "data--rules")}
    <h3>${L("② 警訊（任何手法都會加分）", "② Red-flag signals (raise any type)")}</h3>
    ${table([L("警訊", "Signal"), L("權重", "Weight"), L("關鍵詞（節錄）", "Key words (excerpt)"), L("來源", "Sources")],
      m.signals.map((x) => [name(x), x.weight, `<span class="kw">${x.keywords.map(esc).join("</span><span class=\"kw\">")}</span>`, srcLinks(x.sources, S)]), "data--rules")}
    <h3>${L("③ 網址檢查", "③ Link checks")}</h3>
    ${table([L("規則", "Check"), L("分數", "Points"), L("來源", "Sources")],
      m.url_rules.map((x) => [lang === "en" ? esc(x.name_en) : esc(x.name), x.points, srcLinks(x.sources.split(/,\s*/), S)]))}
    <p class="note">${L("官方網域白名單（含所有 .gov.tw）：", "Official domain allow-list (plus every .gov.tw): ")}${m.official_domains.map((d) => `<code>${esc(d)}</code>`).join(" ")}</p>`;

  const l2 = `
    <p>${L(`第二層是一個小型檢索增強（RAG）：把輸入跟 165 打詐儀錶板公布的 ${corpus.methods} 類、${corpus.phrases} 條官方話術比對。找到的話術會顯示給使用者（「跟官方公布的話術很像」），也會交給第三層 LLM 當依據。`,
      `Layer 2 is a small retrieval step (RAG): the input is compared with the ${corpus.phrases} official phrases in ${corpus.methods} categories from the 165 Dashboard. Matches are shown to the user ("similar to an official phrase") and handed to the layer-3 LLM as evidence.`)}</p>
    <div class="grid-2">
      <div class="card pad"><h3>${L("為什麼用 BM25", "Why BM25")}</h3>
        <ul class="ticks">
          <li>${L("離線、約 1 毫秒、不花 API 費用，通話中每一段都能跑", "Offline, about 1 ms, no API cost: it can run on every chunk of a call")}</li>
          <li>${L("中文不斷詞，改用「字二元組」（如「監管」「管帳」「帳戶」）", "No Chinese word segmentation: character bigrams instead (e.g. 監管, 管帳, 帳戶)")}</li>
          <li>${L("去掉「您的」「我們」等常見詞與 [惡意連結] 等佔位符", "Drops very common bigrams (您的, 我們) and placeholders such as [惡意連結]")}</li>
        </ul></div>
      <div class="card pad"><h3>${L("公式與參數", "Formula and parameters")}</h3>
        <p class="math">score(q, d) = Σ<sub>t∈q</sub> IDF(t) · f(t,d)(k₁+1) / ( f(t,d) + k₁(1 − b + b·|d|/avgdl) )</p>
        <p class="note">k₁ = ${p.bm25_k1}, b = ${p.bm25_b}, ${L(`分數 ≥ ${p.min_bm25} 才算相似，取前 ${p.top_k} 條`, `a phrase counts only if its score is ≥ ${p.min_bm25}; top ${p.top_k} kept`)}。${L("資料：", "Data: ")}<a href="${esc(corpus.url)}" target="_blank" rel="noopener">${esc(corpus.source)}</a>（${esc(corpus.retrieved)}）</p></div>
    </div>`;

  const l3 = `
    <p>${L("第三層請大型語言模型讀完整段內容再判斷。為了讓答案穩定、可檢查，做了這些限制：", "Layer 3 asks a large language model to read the whole message. To keep its answer stable and checkable:")}</p>
    <div class="grid-2">
      <div class="card pad"><h3>${L("提示與輸出", "Prompt and output")}</h3>
        <ul class="ticks">
          <li>${L(`模型 <code>${esc(m.models.judge)}</code>，temperature 0`, `Model <code>${esc(m.models.judge)}</code>, temperature 0`)}</li>
          <li>${L("系統提示放入警政署公告的「官方事實」（例：法院不會通知監管帳戶、警方不會電話做筆錄）", "The system prompt carries official facts from police notices (e.g. courts never use a \"supervised account\"; police never take statements by phone)")}</li>
          <li>${L("附上 L1 的命中句子與 L2 的官方話術，標明「僅供參考，可能有誤」", "L1 matches and L2 official phrases are attached, marked \"for reference, may be wrong\"")}</li>
          <li>${L("強制 JSON Schema 輸出：level、score、tactic、evidence（逐字引用原文）、reasons、elder_message（≤60 字）、family_summary", "A JSON schema is enforced: level, score, tactic, evidence (verbatim quotes), reasons, elder_message (≤60 characters), family_summary")}</li>
          <li>${L("答案存入 SQLite 快取，同樣內容不重複付費", "Answers are cached in SQLite, so the same input is never paid for twice")}</li>
        </ul></div>
      <div class="card pad"><h3>${L("分數融合", "Score fusion")}</h3>
        <p class="math">final = ${p.w_rule} × rule + ${p.w_llm} × LLM</p>
        <ul class="ticks">
          <li>${L(`final ≥ ${p.red} 紅燈、≥ ${p.yellow} 黃燈，其餘綠燈`, `final ≥ ${p.red} red, ≥ ${p.yellow} yellow, otherwise green`)}</li>
          <li>${L("規則 ≥ 60 且 LLM ≥ 30 時取最高分（兩邊都覺得可疑就不打折）", "If rules ≥ 60 and LLM ≥ 30, take the highest (both suspicious: no discount)")}</li>
          <li>${L("有強烈規則證據時，LLM 不能把它降成綠燈：壞網址 ≥ 55、規則 ≥ 75，或「已知詐騙手法＋任一警訊」且規則 ≥ 45（寧可多提醒，也不要漏判）", "With strong rule evidence the LLM can't talk it down to green: a URL ≥ 55, rules ≥ 75, or a known tactic plus any warning signal with rules ≥ 45 (better an extra warning than a missed scam)")}</li>
          <li>${L("LLM 失敗時只用規則分數，系統仍可運作", "If the LLM fails, the rule score alone is used and the app keeps working")}</li>
        </ul></div>
    </div>`;

  const liveSec = `
    <div class="grid-2">
      <div class="card pad"><h3>${L("邊聽邊判斷", "Judging while listening")}</h3>
        <ul class="ticks">
          <li>${L("瀏覽器用 AudioWorklet 擷取 16 kHz 單聲道 PCM，每 100 ms 經 WebSocket 傳給伺服器", "The browser captures 16 kHz mono PCM with an AudioWorklet and sends 100 ms frames over a WebSocket")}</li>
          <li>${L(`能量式語音偵測（VAD）在停頓 ${p.pause_s} 秒處切段，每段 ${p.min_utt_s}–${p.max_utt_s} 秒`, `Energy-based voice activity detection cuts at ${p.pause_s} s pauses into ${p.min_utt_s}–${p.max_utt_s} s chunks`)}</li>
          <li>${L("每段都跑 L1＋L2（免費）；LLM 只在第一段、每兩段、或規則燈號升高時呼叫，省額度", "L1 + L2 run on every chunk (free); the LLM runs on the first chunk, every second chunk, or when the rule light rises, to save quota")}</li>
          <li>${L("燈號只升不降；第一次亮紅燈時跳出全螢幕警告，戴耳機時才用聲音提醒", "The light never goes down; the first red shows a full-screen warning, with a spoken warning only when wearing earphones")}</li>
        </ul></div>
      <div class="card pad"><h3>${L("語音轉文字", "Speech to text")}</h3>
        <ul class="ticks">
          <li>${L(`雲端：${m.models.asr.map((x) => `<code>${esc(x)}</code>`).join(" → ")}，依序備援`, `Cloud: ${m.models.asr.map((x) => `<code>${esc(x)}</code>`).join(" → ")}, tried in order`)}</li>
          <li>${L(`離線備援：<code>${esc(m.models.local_asr)}</code>（Whisper，P3）`, `Offline fallback: <code>${esc(m.models.local_asr)}</code> (Whisper, P3)`)}</li>
          <li>${L("轉出文字先做正規化：簡轉繁（OpenCC）、去掉中文字間空格、同音錯字（身份→身分、偵察→偵查）", "The text is normalised first: simplified → traditional (OpenCC), spaces between Chinese characters removed, common ASR spellings fixed")}</li>
          <li>${L("過濾 Whisper 在靜音時常幻想出的句子（如「請訂閱」）", "Sentences Whisper invents on silence (\"please subscribe\") are dropped")}</li>
        </ul></div>
    </div>`;

  const tech = [
    [L("後端", "Back end"), L("Python 3.12、FastAPI、WebSocket、uvicorn；uv 管理套件", "Python 3.12, FastAPI, WebSocket, uvicorn; packages managed with uv")],
    [L("前端", "Front end"), L("原生 HTML／CSS／JS，無建置步驟；AudioWorklet、MediaRecorder、Web Share", "Plain HTML/CSS/JS with no build step; AudioWorklet, MediaRecorder, Web Share")],
    [L("多模態讀圖", "Reading screenshots"), L(`<code>${esc(m.models.vision)}</code> 只「讀」不判斷，JSON Schema 輸出；多張截圖一次送出並去除重疊`, `<code>${esc(m.models.vision)}</code> only reads, never judges; JSON-schema output; several screenshots sent in one call with overlaps removed`)],
    [L("檢索增強", "Retrieval"), L("自己實作 BM25（字二元組），288 條官方話術", "Own BM25 implementation (character bigrams) over 288 official phrases")],
    [L("結構化 LLM", "Structured LLM"), L("JSON Schema、temperature 0、官方事實寫入系統提示、可關閉提示做消融", "JSON schema, temperature 0, official facts in the system prompt, hints can be turned off for ablation")],
    [L("成本控制", "Cost control"), L("SQLite 快取答案＋token 用量紀錄；通話中節流呼叫 LLM", "SQLite answer cache + token log; LLM calls throttled during a call")],
    [L("語音播報", "Speech output"), L(`Microsoft Edge TTS（<code>${esc(m.models.tts)}</code>／英文 en-US-AvaNeural），稍慢語速；15 秒逾時`, `Microsoft Edge TTS (<code>${esc(m.models.tts)}</code> / English en-US-AvaNeural), slightly slower; 15 s timeout`)],
    [L("長輩友善", "Older-adult friendly"), L("根字級 20px、點擊區 ≥ 56px、對比 ≥ 4.5:1、燈號同時用顏色＋文字＋形狀、支援減少動態", "20 px root font, tap targets ≥ 56 px, contrast ≥ 4.5:1, the light uses colour + word + shape, reduced-motion support")],
    [L("隱私", "Privacy"), L("不存使用者上傳的檔案；金鑰只放在 .env；個人測試截圖不進版控", "Uploads are not stored; the API key lives only in .env; personal test screenshots are never committed")],
    [L("測試", "Testing"), L("pytest 單元測試（網頁規則表必須與程式一致）、44 則消融評估、16 個樣本自動計分", "pytest unit tests (the rule tables on this page must match the code), a 44-message ablation, 16 auto-scored samples")],
  ];

  return head(L("判斷方式", "How it works"), L("三層把關：規則 → 官方話術 → AI", "Three layers: rules → official phrases → AI"),
      L("這一頁的表格直接由程式碼產生，所以跟系統實際使用的規則完全一致。", "The tables on this page are generated from the code itself, so they always match what the system really uses."))
    + toc([["m-flow", L("流程總覽", "Overview")], ["m-l1", "L1 " + L("規則", "Rules")], ["m-l2", "L2 " + L("官方話術", "Phrases")],
      ["m-l3", "L3 LLM"], ["m-live", L("即時旁聽", "Live calls")], ["m-tech", L("技術點", "Tech")], ["m-src", L("規則來源", "Sources")]])
    + section("m-flow", L("流程總覽", "Overview"), flow)
    + section("m-l1", L("第一層：官方手法規則", "Layer 1: official scam-type rules"), l1, "L1")
    + section("m-l2", L("第二層：比對 165 官方話術（BM25 檢索）", "Layer 2: matching official 165 phrases (BM25)"), l2, "L2")
    + section("m-l3", L("第三層：LLM 綜合判斷與分數融合", "Layer 3: LLM judgement and score fusion"), l3, "L3")
    + section("m-live", L("通話即時旁聽與語音轉文字", "Live call listening and speech to text"), liveSec)
    + section("m-tech", L("技術點", "Technical points"), table([L("項目", "Area"), L("做法", "How")], tech))
    + section("m-src", L("規則來源對照表", "Rule sources"), sourcesTable(S)
      + `<p class="note">${L("「全文」＝已讀過原文頁面；「摘要」＝只看到搜尋摘要或媒體轉述，原文待補讀。論文見", "\"Full\" = the page itself was read; \"Summary\" = only a search summary or a news report of the notice was seen. Papers: see")} <a href="#/refs">${L("參考文獻", "References")}</a>。</p>`);
}

function sourcesTable(S) {
  return table([L("代號", "Id"), L("來源", "Source"), L("機構", "Publisher"), L("日期", "Date"), L("查證", "Checked"), L("用在", "Used for")],
    S.map((s) => [`<b>${s.id}</b>`, `<a href="${esc(s.url)}" target="_blank" rel="noopener">${esc(s.title)}</a>`, esc(s.org), esc(s.date),
      lang === "en" ? (s.verified === "全文" ? "Full text" : "Summary") : esc(s.verified), esc(lang === "en" ? s.use_en : s.use)]), "data--src");
}

// ===================================================================
// 實驗成果 / Results
// ===================================================================
function wilson(k, n, z = 1.96) {
  if (!n) return [0, 0];
  const p = k / n, d = 1 + z * z / n;
  const c = p + z * z / (2 * n), r = z * Math.sqrt(p * (1 - p) / n + z * z / (4 * n * n));
  return [(c - r) / d, (c + r) / d];
}

const LV = (lv, score) => `<span class="tag tag--level-${lv}">${t("level")[lv]}${score != null ? " " + score : ""}</span>`;

function confusion(m) {
  return `<div class="cm" role="table" aria-label="${L("混淆矩陣", "Confusion matrix")}">
    <div class="cm__corner"></div><div class="cm__h">${L("系統：判為詐騙", "System: flagged")}</div><div class="cm__h">${L("系統：判為正常", "System: not flagged")}</div>
    <div class="cm__h cm__h--row">${L("答案：詐騙", "Truth: scam")}</div><div class="cm__c cm__c--good"><b>${m.tp}</b><small>TP</small></div><div class="cm__c cm__c--bad"><b>${m.fn}</b><small>FN ${L("漏抓", "missed")}</small></div>
    <div class="cm__h cm__h--row">${L("答案：正常", "Truth: legit")}</div><div class="cm__c cm__c--bad"><b>${m.fp}</b><small>FP ${L("誤報", "false alarm")}</small></div><div class="cm__c cm__c--good"><b>${m.tn}</b><small>TN</small></div>
  </div>`;
}

function bars(rows) {
  return `<div class="bars">${rows.map(([label, v, note]) => `<div class="bars__row"><span class="bars__label">${label}</span>
    <span class="bars__track"><i style="transform:scaleX(${v})"></i></span><span class="bars__val">${v.toFixed(2)}</span>${note ? `<small>${note}</small>` : ""}</div>`).join("")}</div>`;
}

// ---- sample preview (ⓘ next to each simulated sample) ----
let SAMPLES = {};
function previewHtml(s) {
  const files = s.files.map((f) => "/samples/" + f);
  const media = s.type === "image"
    ? `<div class="preview-dlg__imgs">${files.map((f, i) => `<figure><img src="${esc(f)}" alt="${i + 1}" loading="lazy"><figcaption>${i + 1} / ${files.length}</figcaption></figure>`).join("")}</div>`
    : `<audio controls preload="none" src="${esc(files[0])}"></audio>`;
  const marks = s.marks?.length ? `<h4>${L("時間點（按一下跳到該秒）", "Moments (tap to jump there)")}</h4>
    <div class="seek-row">${s.marks.map((m) => `<button class="seek seek--${m.kind}" data-seek="${m.t}">${esc(m.label)} · ${m.t} s</button>`).join("")}</div>` : "";
  const transcript = s.type !== "image" && s.transcript
    ? `<h4>${L("逐字稿（產生語音用的原文）", "Script (the text the synthetic voice reads)")}</h4><p class="preview-dlg__text">${esc(s.transcript).replaceAll(" / ", "<br>")}</p>` : "";
  return `<header class="preview-dlg__head"><div><p class="eyebrow">${L("模擬樣本", "Simulated sample")} · ${esc(s.id)}</p>
      <h3>${esc(lang === "en" ? s.category_en : s.category)}</h3>
      <p class="note">${esc(lang === "en" ? s.description_en : s.description)}</p>
      <span class="tag tag--${s.label}">${t("answer")}${t("colon")}${t(s.label)}</span></div>
      <button class="preview-dlg__x" data-close aria-label="${L("關閉", "Close")}"><svg class="ico"><use href="#i-x"/></svg></button></header>
    ${media}${marks}${transcript}
    <p class="note">${L("檔案：", "Files: ")}${s.files.map((f) => `<code>samples/${esc(f)}</code>`).join(" ")}｜${L("合成語音／程式繪製，內容皆為虛構。", "Synthetic voice / drawn by code; all content is made up.")}</p>`;
}
document.addEventListener("click", (e) => {
  const dlg = document.getElementById("previewDlg");
  const b = e.target.closest("[data-preview]");
  if (b && SAMPLES[b.dataset.preview]) {
    document.getElementById("previewBody").innerHTML = previewHtml(SAMPLES[b.dataset.preview]);
    dlg.showModal();
    return;
  }
  const sk = e.target.closest("[data-seek]");
  if (sk) {
    const a = dlg.querySelector("audio");
    if (a) { a.currentTime = Number(sk.dataset.seek); a.play(); }
    return;
  }
  if (e.target.closest("[data-close]") || e.target === dlg) {
    dlg.querySelectorAll("audio").forEach((a) => a.pause());
    dlg.close();
  }
});

function resultsPage(r, sm = { samples: [] }) {
  SAMPLES = Object.fromEntries(sm.samples.map((s) => [s.id, s]));
  const A = r.ablation;
  const full = A.full.warn;
  const n = full.n;
  const correct = full.tp + full.tn;
  const [lo, hi] = wilson(correct, n);
  const configs = [
    ["rules", L("只用 L1 規則", "L1 rules only")], ["llm_only", L("只用 L3 LLM（不給提示）", "L3 LLM only (no hints)")],
    ["llm_hints", L("L3 LLM＋L1/L2 提示", "L3 LLM + L1/L2 hints")], ["full", L("完整系統（融合）", "Full system (fused)")],
  ];
  const liveScam = r.live.calls.find((c) => c.label === "scam");
  const liveOk = r.live.calls.find((c) => c.label === "legit");
  const smp = r.samples?.summary?.warn;

  const stats = `<div class="stat-grid">
    <div class="stat card"><b>${pct(full.acc)}</b><span>${L("準確率", "Accuracy")}</span><small>${correct}/${n} ${L("則判對", "correct")}</small></div>
    <div class="stat card"><b>${pct(full.recall)}</b><span>${L("召回率（抓到的詐騙）", "Recall (scams caught)")}</span><small>${full.tp}/${full.tp + full.fn}</small></div>
    <div class="stat card"><b>${full.f1.toFixed(2)}</b><span>F1</span><small>${L("精確率", "Precision")} ${pct(full.precision)}</small></div>
    <div class="stat card"><b>${full.fp}/${full.fp + full.tn}</b><span>${L("誤報（正常被判詐騙）", "False alarms")}</span><small>${pct(full.fpr)}</small></div>
    ${smp ? `<div class="stat card"><b>${smp.tp + smp.tn}/${smp.n}</b><span>${L("模擬樣本判對", "Samples correct")}</span><small>${L("通話＋語音＋截圖", "calls + voice + screenshots")}</small></div>` : ""}
    <div class="stat card"><b>${liveScam.browser_red_s[0]}–${liveScam.browser_red_s.at(-1)} s</b><span>${L("通話中亮紅燈", "Live call turned red")}</span><small>${L("關鍵句講完後 0.4–3.8 秒", "0.4–3.8 s after the key sentence")}</small></div>
  </div>`;

  const how = `
    <p>${L(`測試集是我們自己寫的 ${n} 則虛構訊息（${full.tp + full.fn} 則詐騙、${full.fp + full.tn} 則正常），涵蓋通話逐字稿、語音訊息與文字訊息，故意加入「難的正常訊息」：銀行驗證碼簡訊、165 宣導、家人當面借錢、財政部退稅通知。這些句子都不是從 165 話術直接複製，所以第二層無法「查表作弊」。`,
      `The test set is ${n} messages we wrote ourselves (${full.tp + full.fn} scam, ${full.fp + full.tn} legit): call transcripts, voice messages and texts, with deliberately hard legit ones (a bank one-time code, a 165 warning, a relative borrowing money in person, a tax-refund notice). None is copied from the 165 phrase list, so layer 2 cannot simply look the answer up.`)}</p>
    <div class="grid-2">
      <div class="card pad"><h3>${L("「判為詐騙」的定義", "What \"flagged\" means")}</h3>
        <p>${L("詐騙為正類（positive）。系統亮<b>黃燈或紅燈</b>就算判為詐騙，因為兩種燈都會叫長輩「先不要匯款、打 165 確認」。只算紅燈的較嚴格結果放在下面。",
          "Scam is the positive class. A <b>yellow or red</b> light counts as flagged, because both tell the user \"don't pay, call 165 first\". The stricter red-only result is shown below.")}</p>
        ${confusion(full)}</div>
      <div class="card pad"><h3>${L("四個指標怎麼算（完整系統）", "The four metrics (full system)")}</h3>
        <dl class="metric-defs">
          <dt>${L("準確率 Accuracy", "Accuracy")}</dt><dd>(TP + TN) / ${L("全部", "all")} = (${full.tp} + ${full.tn}) / ${n} = <b>${pct(full.acc)}</b></dd>
          <dt>${L("召回率 Recall", "Recall")}</dt><dd>TP / (TP + FN) = ${full.tp} / ${full.tp + full.fn} = <b>${pct(full.recall)}</b> — ${L("詐騙有沒有漏抓；防詐最重要", "were any scams missed: the most important one here")}</dd>
          <dt>${L("精確率 Precision", "Precision")}</dt><dd>TP / (TP + FP) = ${full.tp} / ${full.tp + full.fp} = <b>${pct(full.precision)}</b> — ${L("亮燈時有多可信", "how far a warning can be trusted")}</dd>
          <dt>F1</dt><dd>2PR / (P + R) = <b>${full.f1.toFixed(2)}</b> — ${L("精確率與召回率的調和平均", "harmonic mean of precision and recall")}</dd>
          <dt>${L("誤報率", "False-alarm rate")}</dt><dd>FP / (FP + TN) = ${full.fp} / ${full.fp + full.tn} = <b>${pct(full.fpr)}</b></dd>
        </dl></div>
    </div>`;

  const ablation = `
    <p>${L("同一份測試集，把系統拆開來比較每一層的貢獻（消融實驗）：", "Same test set, with the system taken apart to see what each layer adds (ablation):")}</p>
    ${table([L("設定", "Setting"), L("準確率", "Accuracy"), L("精確率", "Precision"), L("召回率", "Recall"), "F1", L("誤報", "False alarms"), L("只算紅燈的召回率", "Recall, red only")],
      configs.map(([k, label]) => { const m = A[k].warn; return [k === "full" ? `<b>${label}</b>` : label, pct(m.acc), pct(m.precision), pct(m.recall), m.f1.toFixed(2), `${m.fp}/${m.fp + m.tn}`, pct(A[k].red_only.recall)]; }))}
    <div class="card pad"><h3>F1</h3>${bars(configs.map(([k, label]) => [label, A[k].warn.f1]))}</div>
    <ul class="ticks findings">
      <li>${L(`只用規則 F1 ${A.rules.warn.f1.toFixed(2)}：關鍵字抓得到典型話術，但漏掉 ${A.rules.warn.fn} 則換句話說的詐騙，也誤報 ${A.rules.warn.fp} 則（例如 165 宣導本身就含「匯款」「ATM」）。`,
        `Rules alone F1 ${A.rules.warn.f1.toFixed(2)}: keywords catch the typical scripts but miss ${A.rules.warn.fn} reworded scams and raise ${A.rules.warn.fp} false alarms (a 165 warning itself mentions "transfer" and "ATM").`)}</li>
      <li>${L(`只用 LLM 召回率 ${pct(A.llm_only.warn.recall)}，但誤報 ${A.llm_only.warn.fp} 則（如家人當面借錢）。`, `The LLM alone reaches ${pct(A.llm_only.warn.recall)} recall but raises ${A.llm_only.warn.fp} false alarms (e.g. a relative borrowing money in person).`)}</li>
      <li>${L(`把 L1／L2 的發現交給 LLM，誤報降到 ${A.llm_hints.warn.fp} 則，F1 升到 ${A.llm_hints.warn.f1.toFixed(2)}；融合後保持同樣成績，且多了「強規則證據不會被 LLM 降成綠燈」的保險。`,
        `Giving the LLM the L1/L2 findings cuts false alarms to ${A.llm_hints.warn.fp} and raises F1 to ${A.llm_hints.warn.f1.toFixed(2)}; fusion keeps that score and adds a safety net: strong rule evidence can't be talked down to green.`)}</li>
      <li>${L(`只算紅燈時召回率 ${pct(A.full.red_only.recall)}：有 ${A.full.red_only.fn} 則詐騙是黃燈（還沒要錢的「鋪梗」訊息），系統仍會叫使用者小心。`, `Counting red only, recall is ${pct(A.full.red_only.recall)}: ${A.full.red_only.fn} scams got yellow (set-up messages that don't ask for money yet), which still tells the user to be careful.`)}</li>
    </ul>`;

  const img = r.image_summary?.warn;
  for (const x of r.images || []) if (x.file) SAMPLES["screen-" + x.id] = {
    id: x.id, type: "image", files: [x.file], label: x.label,
    category: L("評估用簡訊截圖", "Evaluation SMS screenshot"), category_en: "Evaluation SMS screenshot",
    description: x.text, description_en: L("", "Drawn by eval/make_screenshots.py from test item ") + x.id };
  const info = (key, id) => SAMPLES[key] ? `<button class="info-btn" data-preview="${esc(key)}" aria-label="${L("預覽樣本", "Preview sample")} ${esc(id)}" title="${L("預覽樣本", "Preview sample")}"><svg class="ico"><use href="#i-info"/></svg></button>` : "";
  const imgSec = img ? `
    <p>${L(`從測試集挑 ${img.n} 則畫成簡訊截圖（圖檔在 samples/screens/，按 ⓘ 預覽），走完整的「讀圖 → 三層判斷」流程。`, `${img.n} test messages were drawn as SMS screenshots (in samples/screens/, tap ⓘ to preview) and run through the full "read image → three layers" path.`)}</p>
    ${table([L("準確率", "Accuracy"), L("精確率", "Precision"), L("召回率", "Recall"), "F1", L("誤報", "False alarms")], [[pct(img.acc), pct(img.precision), pct(img.recall), img.f1.toFixed(2), `${img.fp}/${img.fp + img.tn}`]])}
    ${table(["id", L("答案", "Truth"), L("系統", "System"), L("讀到的網址", "Links read")],
      r.images.map((x) => [`<span class="sample-id">${info("screen-" + x.id, x.id)}${esc(x.id)}</span>`, `<span class="tag tag--${x.label}">${t(x.label)}</span>`, LV(x.full, x.full_score), (x.urls || []).map((u) => `<code>${esc(u)}</code>`).join(" ") || "—"]))}` : "";

  for (const c of r.live?.calls || []) if (SAMPLES[c.id]) {
    const m = [];
    if (c.trigger_sentence_start_s) m.push({ kind: "trigger", t: c.trigger_sentence_start_s, label: L("關鍵句開始", "Key sentence starts") });
    if (c.first_yellow_s) m.push({ kind: "yellow", t: c.first_yellow_s, label: L("第一次黃燈", "First yellow") });
    if (c.first_red_s) m.push({ kind: "red", t: c.first_red_s, label: L("第一次紅燈（伺服器）", "First red (server)") });
    (c.browser_red_s || []).forEach((t2, i) => m.push({ kind: "red", t: t2, label: L(`瀏覽器警告 #${i + 1}`, `Browser alert #${i + 1}`) }));
    SAMPLES["live-" + c.id] = { ...SAMPLES[c.id], marks: m.sort((a, b) => a.t - b.t) };
  }
  const liveSec = `
    <p>${L("用合成語音做的兩通電話，透過真實瀏覽器（假麥克風輸入）完整播放並即時旁聽。按 ⓘ 可以聽通話，並直接跳到亮燈的秒數：", "Two calls made with synthetic voices, played in a real browser (fake microphone input) and listened to live. Tap ⓘ to hear the call and jump to the moment each light came on:")}</p>
    ${table([L("通話", "Call"), L("答案", "Truth"), L("長度", "Length"), L("第一次黃燈", "First yellow"), L("第一次紅燈（伺服器）", "First red (server)"), L("瀏覽器跳出警告", "Browser alert"), L("LLM 呼叫", "LLM calls"), L("結果", "Final")],
      r.live.calls.map((c) => [`<span class="sample-id">${info("live-" + c.id, c.id)}${esc(c.id)}</span>`, `<span class="tag tag--${c.label}">${t(c.label)}</span>`, `${c.audio_s} s`, c.first_yellow_s ? `${c.first_yellow_s} s` : "—",
        c.first_red_s ? `${c.first_red_s} s` : "—", c.browser_red_s ? c.browser_red_s.map((x) => `${x} s`).join(" / ") : "—", c.llm_calls, LV(c.final)]))}
    <p class="note">${L(`關鍵句「幫您轉接警察局」在 ${liveScam.trigger_sentence_start_s} 秒開始；三次瀏覽器實測在 ${liveScam.browser_red_s.join("、")} 秒跳出警告，也就是那句話講完後 0.4–3.8 秒。正常通話全程綠燈（${liveOk.llm_calls} 次 LLM 呼叫）。`,
      `The key sentence ("let me transfer you to the police") starts at ${liveScam.trigger_sentence_start_s} s; in three browser runs the alert came at ${liveScam.browser_red_s.join(", ")} s, i.e. 0.4–3.8 s after that sentence ended. The normal call stayed green throughout (${liveOk.llm_calls} LLM calls).`)}</p>`;

  const sampleRows = (rows, real = false) => table(
    [real ? L("訊息", "Message") : L("樣本", "Sample"), L("類型", "Type"), L("答案", "Truth"), L("系統", "System"), L("手法", "Type found"), ""],
    rows.map((x) => [real
      ? `<b>${esc(x.id)}</b><br><small>${esc(lang === "en" ? x.description_en : x.description)}</small>`
      : `<span class="sample-id">${SAMPLES[x.id] ? `<button class="info-btn" data-preview="${esc(x.id)}" aria-label="${L("預覽樣本", "Preview sample")} ${esc(x.id)}" title="${L("預覽樣本", "Preview sample")}"><svg class="ico"><use href="#i-info"/></svg></button>` : ""}${esc(x.id)}</span>`,
      { call: L("通話", "Call"), voice: L("語音", "Voice"), image: L("截圖", "Screenshot") }[x.type] + (x.pages > 1 ? ` ×${x.pages}` : ""),
      x.label ? `<span class="tag tag--${x.label}">${t(x.label)}</span>` : "—", LV(x.got, x.score), esc(x.tactic),
      x.ok == null ? "" : `<svg class="ico ${x.ok ? "ok" : "bad"}"><use href="#i-${x.ok ? "check" : "x"}"/></svg>`]));
  const smpSec = r.samples ? `
    <p>${L(`測試模式裡的模擬樣本（samples/manifest.csv 是標準答案），用 <code>eval/run_samples.py</code> 跑完整系統：準確率 ${pct(smp.acc)}、召回率 ${pct(smp.recall)}、誤報 ${smp.fp}/${smp.fp + smp.tn}。`,
      `The test-mode samples (samples/manifest.csv is the answer sheet), run through the full system with <code>eval/run_samples.py</code>: accuracy ${pct(smp.acc)}, recall ${pct(smp.recall)}, false alarms ${smp.fp}/${smp.fp + smp.tn}.`)}</p>
    <p class="note">${L("按 ⓘ 可以預覽樣本：截圖、音檔與逐字稿。", "Tap ⓘ to preview a sample: its screenshots, audio and script.")}</p>
    ${sampleRows(r.samples.rows)}` : "";

  const us = r.user?.summary?.warn;
  const userSec = r.user ? `
    <div class="card pad real-note"><p class="eyebrow">${L("資料來源", "Data source")}</p>
      <p>${L("這一組<b>不是</b>模擬資料，而是<b>開發者本人手機實際收到的</b>簡訊／iMessage 與電子郵件截圖（真實資料），標準答案由開發者逐則確認。一則訊息若要捲動才看得完，就用 2–4 張截圖合併判斷。",
        "This set is <b>not</b> simulated: these are SMS/iMessage and e-mail screenshots <b>the developer actually received on their own phone</b> (real data), each labelled and checked by the developer. A message that needs scrolling is judged from 2–4 screenshots together.")}</p>
      <p class="note">${L("截圖含個人資訊（姓名、部分電話），只保留在開發者電腦、不放進 repo，也不在網頁預覽；這裡只公開判斷結果。", "The screenshots show personal details (name, part of a phone number), so they stay on the developer's computer, are not in the repo and are not previewed here; only the verdicts are published.")}${r.user.generated ? ` ${L("測試時間", "Run")}：${esc(r.user.generated)}` : ""}</p></div>
    <p>${us ? L(`${us.n} 則真實訊息：準確率 ${pct(us.acc)}、召回率 ${pct(us.recall)}、精確率 ${pct(us.precision)}、誤報 ${us.fp}/${us.fp + us.tn}。`,
      `${us.n} real messages: accuracy ${pct(us.acc)}, recall ${pct(us.recall)}, precision ${pct(us.precision)}, false alarms ${us.fp}/${us.fp + us.tn}.`) : ""}</p>
    ${us ? confusion(us) : ""}${sampleRows(r.user.rows, true)}
    <h3>${L("真實資料的錯誤與發現", "What the real data showed")}</h3>
    <ul class="findings">
      <li>${L("<b>原本漏判 email01（假中油發票中獎）</b>：綠燈 16。規則抓到「中獎」（25 分），但 AI 認為「沒要密碼、沒可疑連結、獎金入帳綁定的帳戶」給 10 分。真正的破綻是信中要你「確認綁定的信用卡為有效狀態」——財政部明確表示電子發票平台不會要求輸入信用卡資訊（來源 S12）。",
        "<b>email01 (fake CPC e-invoice prize) was missed</b>: green 16. The rules caught the prize (25) but the AI gave 10: no password, no odd link, prize paid to your linked card. The real tell is the request to confirm your linked credit card is valid; the Ministry of Finance says its e-invoice platform never asks for card details (source S12).")}</li>
      <li>${L("<b>修正：召回優先</b>。對長輩來說，漏判的代價遠大於多一次提醒，所以做了兩個通用調整：① 新增警訊「要你確認信用卡或登入帳戶」（來源 S12、S4，否定句如「不會要求您確認信用卡」不算）；② 「已知詐騙手法＋任一警訊」且規則 ≥ 45 分時，AI 不能把它降成綠燈；此時語音改用規則的提醒，不會在黃燈時說「看起來正常」。",
        "<b>Fix: recall first.</b> For an older user a missed scam costs far more than an extra warning, so two general changes: (1) a new warning sign, 'asks you to confirm a card or log in' (sources S12, S4; negated advice does not count); (2) a known tactic plus any warning sign with rules ≥ 45 can't be talked down to green, and the spoken message then comes from the rules, so a yellow light never says 'looks fine'.")}</li>
      <li>${L("<b>調整前後</b>：真實資料 80% → 90%（漏判 1 → 0，誤報 1 → 1）；email01 綠燈 16 → 黃燈 30、email02 30 → 40。為了檢查有沒有付出誤報代價，同時重跑另外兩組沒參與調整的資料：44 則文字仍是 98%、誤報 1/18；16 個模擬樣本仍是 16/16——都沒有新增誤報。也比較過更激進的「只要有任何已知手法就至少黃燈」：44 則誤報會從 1 則增加到 3 則、模擬樣本增加 1 則，所以沒有採用。",
        "<b>Before → after</b>: real data 80% → 90% (missed 1 → 0, false alarms 1 → 1); email01 green 16 → yellow 30, email02 30 → 40. To check the cost in false alarms we reran the two sets not used for this change: the 44 texts stay at 98% with 1/18 false alarms, the 16 simulated samples stay at 16/16, so no new false alarms. A harsher rule ('any known tactic is at least yellow') would add 2 false alarms on the 44 texts and 1 on the samples, so we did not use it.")}</li>
      <li>${L("<b>誠實揭露</b>：這次調整是看過真實資料的錯誤後才做的，所以 90% 已不是「沒看過的資料」上的成績；要客觀評估，需要再收集新的真實樣本測試。",
        "<b>Disclosure</b>: this change was made after seeing the real-data error, so 90% is no longer a score on unseen data; a fair check needs new real samples.")}</li>
      <li>${L("<b>仍誤報 msg03（政府 111 簡訊）</b>：黃燈 45。內容有「驗證碼、3 分鐘內輸入、一支電話」，規則與 AI 都當成騙驗證碼；但寄件者是政府 111 短碼。系統刻意不把寄件者短碼當成可信依據（短碼可能被冒用），寧可提醒。",
        "<b>Still a false alarm: msg03 (government 111 SMS)</b>: yellow 45. 'Verification code, enter within 3 minutes, a phone number' looks like code theft to both the rules and the AI, but the sender was the official 111 short code. The system deliberately does not trust sender codes (they can be spoofed) and warns instead.")}</li>
      <li>${L("<b>msg06（假 74ounce 重複訂購＋LINE 假客服）</b>：Email 與 LINE 對話兩張截圖一起判，紅燈 79，抓到「解除分期、點金流連結」。",
        "<b>msg06 (fake 74ounce order + fake LINE support)</b>: the e-mail and the LINE chat judged together, red 79, caught 'cancel instalments, open payment link'.")}</li>
    </ul>`
    : `<div class="card pad empty"><p>${L("還沒有你的資料。把截圖放進 <code>samples/user/</code>（一則訊息一個資料夾，名稱結尾 <code>_scam</code> 或 <code>_legit</code>），再執行：", "No data of yours yet. Put screenshots in <code>samples/user/</code> (one folder per message, name ending in <code>_scam</code> or <code>_legit</code>), then run:")}</p>
      <pre><code>uv run python eval/run_samples.py --user</code></pre><p class="note">${L("詳細步驟見 samples/user/README.md。", "Details: samples/user/README.md.")}</p></div>`;

  const wrong = r.text.filter((x) => (x.full !== "green") !== (x.label === "scam"));
  const errors = `
    <ul class="ticks">${wrong.map((x) => `<li><b>${x.id}</b>（${esc(x.category)}，${t(x.label)}）→ ${LV(x.full, x.full_score)}<br><span class="quote-block">${esc(x.text)}</span></li>`).join("")}</ul>
    <p>${L("財政部退稅通知被判紅燈：內容有「退稅」「點連結」，正是 165 公布的假退稅話術。我們照實回報、沒有為了這一題改規則（那會讓測試集失去意義）。實務上真的退稅通知不會附申請連結，系統叫長輩先打 165 確認，代價只是多打一通電話。",
      "The tax-refund notice was shown red: it says \"refund\" and \"click the link\", which is exactly the fake-refund script the 165 site warns about. We report it as is and did not tune the rules to this one item (that would make the test meaningless). A real refund notice has no application link, and the cost of this mistake is one call to 165.")}</p>`;

  const limits = `
    <ul class="ticks">
      <li>${L(`樣本小：${n} 則的準確率 95% 信賴區間（Wilson）約 ${pct(lo)}–${pct(hi)}，換一批資料數字可能下降。`, `Small sample: the 95% Wilson interval for accuracy on ${n} items is about ${pct(lo)}–${pct(hi)}; another data set could score lower.`)}</li>
      <li>${L("測試集與規則是同一組人寫的，可能有偏差；所以另外提供「你的資料」驗證，用真實截圖檢查。", "The test set and the rules were written by the same people, which can bias the result; that is why \"your data\" lets you check with real screenshots.")}</li>
      <li>${L("語音都是合成的，真實電話的雜音、口音、台語會讓語音轉文字更難。", "All voices are synthetic; real calls with noise, accents or Taiwanese Hokkien are harder for speech-to-text.")}</li>
      <li>${L("LLM 結果有快取：重跑相同內容會得到相同答案，但換模型版本後需要重新評估。", "LLM answers are cached, so reruns are identical; a new model version needs a new evaluation.")}</li>
    </ul>`;

  const per = `<details class="card why"><summary>${L(`展開 ${n} 則逐題結果`, `Show all ${n} items`)}</summary>
    ${table(["id", L("答案", "Truth"), L("類別", "Category"), L("規則", "Rules"), L("只用 LLM", "LLM only"), L("LLM＋提示", "LLM + hints"), L("完整", "Full"), L("內容", "Text")],
      r.text.map((x) => [x.id, `<span class="tag tag--${x.label}">${t(x.label)}</span>`, esc(x.category), LV(x.rules, x.rules_score), LV(x.llm_only, x.llm_only_score),
        LV(x.llm_hints, x.llm_hints_score), LV(x.full, x.full_score), `<span class="cell-text">${esc(x.text)}</span>`]), "data--items")}</details>`;

  const usage = table([L("模型", "Model"), L("用途", "Use"), L("呼叫次數", "Calls"), L("輸入 tokens", "Input tokens"), L("輸出 tokens", "Output tokens"), L("平均延遲", "Avg latency")],
    r.usage.map((u) => [`<code>${esc(u.model)}</code>`, esc(u.kind), u.calls, u.in.toLocaleString(), u.out.toLocaleString(), `${(u.avg_ms / 1000).toFixed(1)} s`]));

  return head(L("實驗成果", "Results"), L("測得多準？每個數字都能重現", "How accurate is it? Every number can be reproduced"),
      L("以下數字由 <code>eval/run_eval.py</code>、<code>eval/run_samples.py</code>、<code>eval/live_replay.py</code> 產生，重新整理就會讀到最新結果。", "These numbers come from <code>eval/run_eval.py</code>, <code>eval/run_samples.py</code> and <code>eval/live_replay.py</code>; reload to see the latest run."))
    + stats
    + toc([["r-how", L("準確率怎麼算", "How it is measured")], ["r-abl", L("消融實驗", "Ablation")], ["r-img", L("截圖", "Screenshots")], ["r-live", L("即時旁聽", "Live calls")],
      ["r-smp", L("模擬樣本", "Samples")], ["r-user", L("真實資料", "Real data")], ["r-err", L("錯誤分析", "Errors")], ["r-lim", L("限制", "Limits")], ["r-use", L("API 用量", "API usage")]])
    + section("r-how", L("這個準確率是怎麼算的", "How this accuracy is measured"), how)
    + section("r-abl", L("消融實驗：每一層貢獻多少", "Ablation: what each layer adds"), ablation)
    + section("r-img", L("截圖讀取", "Screenshots"), imgSec)
    + section("r-live", L("通話即時旁聽：第幾秒亮紅燈", "Live listening: when does it turn red"), liveSec)
    + section("r-smp", L("測試模式模擬樣本", "Test-mode samples"), smpSec)
    + section("r-user", L("開發者真實資料（真實截圖）", "The developer's real data (real screenshots)"), userSec)
    + section("r-err", L("錯誤分析", "Error analysis"), errors + per)
    + section("r-lim", L("限制與誠實說明", "Limits"), limits)
    + section("r-use", L("Gemini API 用量（本機紀錄）", "Gemini API usage (local log)"), usage
      + `<p class="note">${L("快取命中的答案不再付費，所以重跑評估幾乎不花額度。", "Cached answers are free, so rerunning the evaluation costs almost nothing.")}</p>`);
}

// ===================================================================
// 參考文獻 / References
// ===================================================================
function refsPage(pp, m) {
  const cards = pp.papers.map((p) => `<article class="card paper">
      ${p.local_shot ? `<img class="paper__shot" src="${esc(p.local_shot)}" alt="${esc(p.title)}" loading="lazy">` : `<div class="paper__badge">${p.id}</div>`}
      <div class="paper__body">
        <p class="eyebrow">${p.id} · ${p.year} · ${esc(p.venue)}</p>
        <h3>${esc(p.title)}</h3>
        <p class="paper__authors">${esc(p.authors)}</p>
        <p>${esc(lang === "en" ? p.summary_en : p.summary)}</p>
        <p class="paper__use"><b>${L("本專案怎麼用：", "How we use it: ")}</b>${esc(lang === "en" ? p.use_en : p.use)}</p>
        <div class="paper__links">
          <a class="button button--ghost" href="${esc(p.url)}" target="_blank" rel="noopener"><svg class="ico"><use href="#i-link"/></svg> ${L("論文頁面", "Paper page")}</a>
          ${p.local_pdf ? `<a class="button button--primary" href="${esc(p.local_pdf)}" target="_blank">${L("開啟本機 PDF", "Open local PDF")}</a>` : ""}
        </div>
      </div>
    </article>`).join("");
  const missing = pp.papers.filter((p) => !p.local_pdf);
  const note = missing.length ? `<div class="card pad empty"><p>${L("想在本機保存論文？把 PDF 用下列檔名存進專案的 <code>papers/</code> 資料夾，重新整理就會出現「開啟本機 PDF」；想放論文截圖就存成 <code>P1.png</code> 等。PDF 不會上傳 GitHub（各出版社授權不同）。",
    "Want local copies? Save the PDFs in the project's <code>papers/</code> folder with these names and reload; a screenshot can be saved as <code>P1.png</code> etc. PDFs are not pushed to GitHub (publishers' licences differ).")}</p>
    <ul class="file-list">${missing.map((p) => `<li><code>papers/${esc(p.file)}</code> ← ${p.pdf ? `<a href="${esc(p.pdf)}" target="_blank" rel="noopener">${esc(p.pdf)}</a>` : `<a href="${esc(p.url)}" target="_blank" rel="noopener">${esc(p.url)}</a>`}</li>`).join("")}</ul></div>` : "";

  const tools = [
    ["Google Gemini API", L("判斷（LLM）、讀截圖、語音轉文字", "Judging (LLM), reading screenshots, speech to text"), "https://ai.google.dev/gemini-api/docs"],
    ["mlx-whisper", L("Apple Silicon 上的離線 Whisper", "Offline Whisper on Apple Silicon"), "https://github.com/ml-explore/mlx-examples/tree/main/whisper"],
    ["edge-tts", L("Microsoft Edge 合成語音（播報與測試樣本）", "Microsoft Edge synthetic voices (spoken answers and test samples)"), "https://github.com/rany2/edge-tts"],
    ["OpenCC", L("簡繁轉換", "Simplified-to-traditional conversion"), "https://github.com/BYVoid/OpenCC"],
    ["FastAPI", L("後端與 WebSocket", "Back end and WebSocket"), "https://fastapi.tiangolo.com/"],
  ];
  return head(L("參考文獻", "References"), L("論文、官方資料與工具", "Papers, official data and tools"),
      L("設計上的每個選擇都有依據：論文說明方法，官方資料決定規則內容。", "Each design choice rests on a source: papers for the methods, official data for the rules."))
    + section("f-papers", L("論文", "Papers"), `<div class="paper-list">${cards}</div>${note}`)
    + section("f-official", L("官方資料與新聞來源", "Official data and news sources"), sourcesTable(m.sources))
    + section("f-tools", L("使用的工具與服務", "Tools and services"), table([L("名稱", "Name"), L("用途", "Use"), L("連結", "Link")],
      tools.map(([n, u, url]) => [`<b>${n}</b>`, u, `<a href="${url}" target="_blank" rel="noopener">${url.replace(/^https:\/\//, "")}</a>`])));
}
