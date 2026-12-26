// 防詐守門員 front end: three inputs, one big light, the answer is always spoken.
// Pages: #/ (check), #/method, #/results, #/refs. Test mode adds sample buttons.
import { applyStatic, lang, setLang, t } from "/static/i18n.js";
import { renderPage } from "/static/pages.js";

const $ = (id) => document.getElementById(id);
const VIEWS = ["home", "live", "voice", "image", "busy", "result", "method", "results", "refs"];
const PAGES = ["method", "results", "refs"];
const MAX_IMAGES = 6;

let lastVerdict = null;
let lastSpeech = "";
let current = "home";
let currentSample = null; // the test sample being checked, for the answer comparison
let testOn = localStorage.getItem("testMode") === "1";
let samplesCache = null;
let meta = null; // names in English, from /api/method

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

function show(view) {
  current = view;
  for (const v of VIEWS) $(v).hidden = v !== view;
  $("homeBtn").hidden = !["live", "voice", "image", "busy", "result"].includes(view);
  const nav = PAGES.includes(view) ? view : "check";
  for (const a of document.querySelectorAll(".site-nav a")) {
    if (a.dataset.nav === nav) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  window.scrollTo({ top: 0 });
}

function setLight(el, textEl, level) {
  el.dataset.level = level;
  textEl.textContent = t("level")[level] || "";
}

async function loadMeta() {
  if (meta) return meta;
  try {
    const m = await (await fetch("/api/method")).json();
    meta = {
      tactic: Object.fromEntries(m.tactics.map((x) => [x.name, x.name_en])),
      flag: Object.fromEntries(m.url_rules.map((x) => [x.id, x.name_en])),
    };
  } catch {
    meta = { tactic: {}, flag: {} };
  }
  return meta;
}

// ---------- routing ----------
function route() {
  const page = location.hash.replace(/^#\/?/, "");
  if (PAGES.includes(page)) {
    leaveCheck();
    show(page);
    renderPage(page, $(page + "Body"));
  } else if (!["live", "voice", "image", "busy", "result"].includes(current) || PAGES.includes(current)) {
    show("home");
  }
}
window.addEventListener("hashchange", route);
document.querySelector('.site-nav a[data-nav="check"]').addEventListener("click", () => {
  if (location.hash.replace(/^#\/?/, "") === "") { leaveCheck(); show("home"); }
});
document.querySelector(".brand").addEventListener("click", () => {
  if (location.hash.replace(/^#\/?/, "") === "") { leaveCheck(); show("home"); }
});

function leaveCheck() {
  if (live.ws || live.ctx) stopLive(true);
  $("player").pause();
}

// ---------- language ----------
$("langSel").value = lang;
$("langSel").onchange = (e) => {
  setLang(e.target.value);
  refreshDynamic();
  if (PAGES.includes(current)) renderPage(current, $(current + "Body"));
};

function refreshDynamic() {
  $("recBtn").textContent = recorder?.state === "recording" ? t("recStop") : t("rec");
  renderQueue();
  if (!live.ws) setLight($("liveLight"), $("liveLightText"), $("liveLight").dataset.level);
  renderTestPanels();
}

// ---------- speaking ----------
async function speak(text) {
  if (!text) return;
  try {
    const r = await fetch("/api/speak", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, lang }),
    });
    if (!r.ok) throw new Error(await r.text());
    const url = URL.createObjectURL(await r.blob());
    const p = $("player");
    p.src = url;
    await p.play();
  } catch (e) {
    console.warn("speech failed", e);
  }
}

// ---------- result page ----------
function urlReasons(out) {
  const v = out.verdict;
  const urls = out.layers?.rules?.urls;
  if (lang !== "en" || !urls) return v.url_reasons || [];
  return urls.filter((u) => u.score >= 30).map((u) => `${u.url}: ${u.flags.map((f) => meta?.flag[f] || f).join("; ")}`);
}

function renderResult(out) {
  const v = out.verdict;
  lastVerdict = out;
  lastSpeech = out.speech || v.elder_message;
  setLight($("resLight"), $("resLightText"), v.level);
  $("resCard").dataset.level = v.level;
  $("resEyebrow").textContent = t("eyebrow")[v.level] || t("resultEyebrow");
  $("resMsg").textContent = v.elder_message;

  const parts = [];
  parts.push(`<h4>${t("riskScore")} ${v.score}／100</h4><div class="meter" role="img" aria-label="${t("riskScore")} ${v.score}"><i style="left:${Math.max(1, Math.min(99, v.score))}%"></i></div>`);
  if (v.tactic && v.level !== "green") parts.push(`<div class="chips"><span class="chip">${t("tactic")}${t("colon")}${esc(v.tactic)}</span></div>`);
  if (v.evidence?.length && v.level !== "green") {
    parts.push(`<h4>${t("suspicious")}</h4><ul>` + v.evidence.map((s) => `<li><span class="quote">${esc(s)}</span></li>`).join("") + "</ul>");
  }
  const ur = urlReasons(out);
  if (ur.length) parts.push(`<h4>${t("urlFlags")}</h4><ul>` + ur.map((s) => `<li>${esc(s)}</li>`).join("") + "</ul>");
  if (v.reasons?.length) parts.push(`<h4>${t("reasons")}</h4><ul>` + v.reasons.map((s) => `<li>${esc(s)}</li>`).join("") + "</ul>");
  if (v.official_matches?.length && v.level !== "green") {
    parts.push(`<h4>${t("officialLike")}</h4><ul>` +
      v.official_matches.map((m) => `<li>【${esc(lang === "en" ? meta?.tactic[m.method] || m.method : m.method)}】${esc(m.phrase)}</li>`).join("") +
      `</ul><p class="src">${t("officialSrc")}</p>`);
  }
  parts.push(`<p class="src">${t("ruleScore")} ${v.rule_score} ${t("points")}` +
    (v.llm_score != null ? `${t("sep")}${t("aiScore")} ${v.llm_score} ${t("points")}` : "") +
    (v.sources?.length ? `｜${t("srcIds")}${t("colon")}${esc(v.sources.join(t("sep")))} <a href="#/method">↗</a>` : "") + "</p>");
  const phones = out.layers?.rules?.phones;
  if (phones?.length) parts.push(`<p class="src">${t("phones")}${t("colon")}${esc(phones.join(t("sep")))}</p>`);
  $("whyBody").innerHTML = parts.join("");
  $("rawText").textContent = out.text || "";
  renderCompare(v);
  show("result");
  speak(lastSpeech);
}

function renderCompare(v) {
  const box = $("testCompare");
  const s = currentSample;
  if (!testOn || !s || !s.label) { box.hidden = true; return; }
  const flagged = v.level !== "green";
  const ok = flagged === (s.label === "scam");
  box.innerHTML = `<p class="eyebrow">${t("testEyebrow")}</p><h3>${t("compareTitle")}</h3>
    <div class="compare">
      <div><span class="compare__k">${t("answer")}</span><span class="tag tag--${s.label}">${t(s.label)}</span></div>
      <div><span class="compare__k">${t("compareGot")}</span><span class="tag tag--level-${v.level}">${t("level")[v.level]} ${v.score}</span></div>
      <div class="compare__verdict compare__verdict--${ok ? "ok" : "bad"}"><svg class="ico"><use href="#i-${ok ? "check" : "x"}"/></svg>${t(ok ? "compareOk" : "compareBad")}</div>
    </div>
    <p class="note">${esc(s.id)}｜${t("compareRule")}</p>`;
  box.hidden = false;
}

async function post(url, body, busyText) {
  $("busyText").textContent = busyText;
  show("busy");
  try {
    await loadMeta();
    const r = await fetch(url, body);
    if (!r.ok) {
      let msg = await r.text();
      try { msg = JSON.parse(msg).detail || msg; } catch {}
      throw new Error(msg);
    }
    renderResult(await r.json());
  } catch (e) {
    alert(t("errorPrefix") + e.message);
    show("home");
  }
}

function sendFile(url, file, busyText) {
  const fd = new FormData();
  fd.append("file", file, file.name || "upload");
  fd.append("lang", lang);
  return post(url, { method: "POST", body: fd }, busyText);
}

// ---------- text ----------
$("pasteGo").onclick = () => {
  const text = $("pasteText").value.trim();
  if (!text) return;
  currentSample = null;
  post("/api/analyze/text", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text, lang }),
  }, t("judging"));
};

// ---------- screenshots: one message may need several pictures ----------
const queue = [];
$("goImage").onclick = () => { show("image"); renderTestPanels(); };
$("imageFile").onchange = (e) => {
  addImages([...e.target.files]);
  e.target.value = "";
};
document.addEventListener("paste", (e) => {
  const items = [...(e.clipboardData?.items || [])].filter((i) => i.type.startsWith("image/"));
  if (!items.length) return;
  if (current !== "image") show("image");
  addImages(items.map((i) => i.getAsFile()));
});

function addImages(files) {
  currentSample = null;
  for (const f of files) {
    if (queue.length >= MAX_IMAGES) { alert(t("tooMany")); break; }
    queue.push({ file: f, url: URL.createObjectURL(f) });
  }
  renderQueue();
}

function renderQueue() {
  $("imgQueue").hidden = queue.length === 0;
  $("pickImageLbl").textContent = queue.length ? t("pickMore") : (lang === "en" ? "Choose screenshots" : "選擇截圖");
  $("imgGo").textContent = t("imgGo")(queue.length);
  $("thumbs").innerHTML = queue.map((q, i) =>
    `<li><img src="${q.url}" alt="${i + 1}"><span class="thumbs__no">${i + 1}</span>
     <button class="thumbs__x" data-i="${i}" aria-label="remove ${i + 1}"><svg class="ico"><use href="#i-x"/></svg></button></li>`).join("");
}
$("thumbs").onclick = (e) => {
  const b = e.target.closest(".thumbs__x");
  if (!b) return;
  const [q] = queue.splice(Number(b.dataset.i), 1);
  URL.revokeObjectURL(q.url);
  renderQueue();
};
$("imgClear").onclick = () => {
  for (const q of queue.splice(0)) URL.revokeObjectURL(q.url);
  renderQueue();
};
$("imgGo").onclick = () => sendImages(queue.map((q) => q.file));

function sendImages(files) {
  const fd = new FormData();
  files.forEach((f, i) => fd.append("files", f, f.name || `screenshot-${i + 1}.png`));
  fd.append("lang", lang);
  return post("/api/analyze/images", { method: "POST", body: fd }, t("reading"));
}

// ---------- voice message ----------
let recorder = null;
$("goVoice").onclick = () => { show("voice"); renderTestPanels(); };
$("voiceFile").onchange = (e) => {
  const f = e.target.files[0];
  currentSample = null;
  if (f) sendFile("/api/analyze/audio", f, t("listeningBusy"));
  e.target.value = "";
};
$("recBtn").onclick = async () => {
  if (recorder?.state === "recording") { recorder.stop(); return; }
  try {
    const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
    const chunks = [];
    recorder = new MediaRecorder(stream);
    recorder.ondataavailable = (ev) => chunks.push(ev.data);
    recorder.onstop = () => {
      stream.getTracks().forEach((tr) => tr.stop());
      $("recBtn").classList.remove("recording");
      $("recBtn").textContent = t("rec");
      const type = recorder.mimeType || "audio/webm";
      const ext = type.includes("mp4") ? "m4a" : "webm";
      currentSample = null;
      sendFile("/api/analyze/audio", new File(chunks, `recording.${ext}`, { type }), t("listeningBusy"));
    };
    recorder.start();
    $("recBtn").classList.add("recording");
    $("recBtn").textContent = t("recStop");
  } catch (e) {
    alert(t("micFail") + e.message);
  }
};

// ---------- live call listening ----------
const live = { ws: null, ctx: null, stream: null, node: null, bufSrc: null, t0: 0, timer: null, pending: [], alerted: false };

function fmtTime(s) {
  s = Math.floor(s);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

function resetLive() {
  $("liveTranscript").innerHTML = "";
  $("liveMsg").textContent = "";
  $("liveTimer").textContent = "0:00";
  setLight($("liveLight"), $("liveLightText"), "idle");
  live.alerted = false;
}

function setLiveRunning(running) {
  $("liveStop").hidden = !running;
  $("liveMic").hidden = running || !testOn;
  $("liveTest").hidden = running || !testOn;
}

function openLive() {
  if (!testOn) { startLive(); return; }
  show("live");
  resetLive();
  setLiveRunning(false);
  $("liveHint").textContent = t("hintIdle");
  renderTestPanels();
}

async function startLive(opts = {}) {
  const sample = opts.sample || null;
  currentSample = sample;
  show("live");
  resetLive();
  setLiveRunning(true);
  $("liveHint").textContent = sample ? t("hintSample") : t("hintSpeaker");
  try {
    // made synchronously inside the click, so the browser lets it play sound
    live.ctx = new AudioContext({ sampleRate: 16000 });
    let src;
    if (sample) {
      const buf = await (await fetch("/samples/" + sample.files[0])).arrayBuffer();
      const audio = await live.ctx.decodeAudioData(buf);
      src = live.ctx.createBufferSource();
      src.buffer = audio;
      src.connect(live.ctx.destination); // you hear the simulated call too
      src.onended = () => setTimeout(() => stopLive(), 600);
      live.bufSrc = src;
    } else {
      live.stream = await navigator.mediaDevices.getUserMedia({
        audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true },
      });
      src = live.ctx.createMediaStreamSource(live.stream);
    }
    await live.ctx.audioWorklet.addModule("/static/pcm-worklet.js");
    live.node = new AudioWorkletNode(live.ctx, "pcm-tap");
    src.connect(live.node);

    const proto = location.protocol === "https:" ? "wss" : "ws";
    live.ws = new WebSocket(`${proto}://${location.host}/ws/live?lang=${lang}`);
    live.ws.binaryType = "arraybuffer";
    live.ws.onmessage = (ev) => onLiveEvent(JSON.parse(ev.data));
    live.ws.onclose = () => { stopAudio(); live.ws = null; };
    await new Promise((res, rej) => { live.ws.onopen = res; live.ws.onerror = rej; });

    // batch 100 ms of samples per WebSocket frame
    live.node.port.onmessage = (ev) => {
      live.pending.push(ev.data);
      const n = live.pending.reduce((a, b) => a + b.length, 0);
      if (n >= 1600 && live.ws?.readyState === WebSocket.OPEN) {
        const pcm = new Int16Array(n);
        let o = 0;
        for (const blk of live.pending) {
          for (let i = 0; i < blk.length; i++) pcm[o++] = Math.max(-1, Math.min(1, blk[i])) * 32767;
        }
        live.pending = [];
        live.ws.send(pcm.buffer);
      }
    };
    if (live.bufSrc) live.bufSrc.start();
    live.t0 = performance.now();
    live.timer = setInterval(() => { $("liveTimer").textContent = fmtTime((performance.now() - live.t0) / 1000); }, 500);
    setLight($("liveLight"), $("liveLightText"), "listening");
    if (!sample) $("liveHint").textContent = t("hintListening");
  } catch (e) {
    alert(t("liveFail") + (e.message || e));
    stopLive(true);
    show("home");
  }
}

function stopAudio() {
  clearInterval(live.timer);
  try { live.bufSrc?.stop(); } catch {}
  live.node?.disconnect();
  live.stream?.getTracks().forEach((tr) => tr.stop());
  live.ctx?.close().catch(() => {});
  live.node = live.stream = live.ctx = live.bufSrc = null;
}

function stopLive(abandon = false) {
  if (live.bufSrc) live.bufSrc.onended = null;
  if (live.ws?.readyState === WebSocket.OPEN) {
    if (abandon) live.ws.close();
    else {
      live.ws.send(JSON.stringify({ type: "stop" }));
      $("liveHint").textContent = t("hintWrap");
    }
  }
  stopAudio();
  $("liveStop").hidden = true;
}

function onLiveEvent(ev) {
  if (ev.type === "transcript") {
    const li = document.createElement("li");
    li.dataset.text = ev.text;
    li.innerHTML = `<span class="t">${fmtTime(ev.start)}</span>${esc(ev.text)}`;
    $("liveTranscript").prepend(li); // newest first: the light stays on screen
  } else if (ev.type === "risk") {
    const v = ev.verdict;
    setLight($("liveLight"), $("liveLightText"), v.level);
    if (v.level !== "green") {
      $("liveMsg").textContent = v.elder_message;
      $("liveMsg").dataset.level = v.level;
    }
    markFlagged(ev.rule_evidence || []);
    if (ev.alert && !live.alerted) raiseAlert(v);
  } else if (ev.type === "error") {
    const li = document.createElement("li");
    li.className = "err";
    li.textContent = ev.message;
    $("liveTranscript").prepend(li);
  } else if (ev.type === "done") {
    live.ws?.close();
    if (current !== "live") return;
    if (ev.verdict) {
      renderResult({
        verdict: ev.verdict, text: ev.transcript,
        speech: ev.verdict.level === "green" ? t("callGreen") : ev.verdict.elder_message,
      });
    } else {
      alert(t("nothingHeard"));
      show("home");
    }
  }
}

function markFlagged(evidence) {
  const items = [...$("liveTranscript").children].filter((x) => x.dataset.text);
  for (const ev of evidence) {
    const li = items.find((x) => ev.sentence.includes(x.dataset.text.slice(0, 8)) || x.dataset.text.includes(ev.sentence.slice(0, 8)));
    if (li && !li.classList.contains("flag")) {
      li.classList.add("flag");
      const labels = lang === "en" && ev.labels_en?.length ? ev.labels_en : ev.labels;
      li.querySelector(".t").insertAdjacentHTML("afterend", `<span class="lbl">⚠ ${esc(labels.join(t("sep")))}</span><br>`);
    }
  }
}

function raiseAlert(v) {
  live.alerted = true;
  $("alertFlash").hidden = false;
  navigator.vibrate?.([400, 200, 400, 200, 400]);
  if ($("earphone").checked) speak(t("alertSpeak") + (v.elder_message || t("alertSpeakTail")));
}
$("alertFlash").onclick = () => { $("alertFlash").hidden = true; };

$("goLive").onclick = openLive;
$("liveMic").onclick = () => startLive();
$("liveStop").onclick = () => stopLive();

// ---------- test mode ----------
$("testMode").checked = testOn;
$("testMode").onchange = (e) => {
  testOn = e.target.checked;
  localStorage.setItem("testMode", testOn ? "1" : "0");
  applyTestMode();
};

function applyTestMode() {
  $("testBanner").hidden = !testOn;
  if (current === "live" && !live.ws) setLiveRunning(false);
  renderTestPanels();
}

async function getSamples(force = false) {
  if (!samplesCache || force) {
    try { samplesCache = await (await fetch("/api/samples")).json(); } catch { samplesCache = { samples: [], user: [] }; }
  }
  return samplesCache;
}

const KIND = { live: "call", voice: "voice", image: "image" };
const ICON = { call: "phone", voice: "mic", image: "image" };

function sampleButton(s) {
  const title = lang === "en" ? s.category_en || s.category : s.category;
  const desc = lang === "en" ? s.description_en || s.description : s.description;
  const tag = s.label ? `<span class="tag tag--${s.label}">${t("answer")}${t("colon")}${t(s.label)}</span>` : `<span class="tag">${t("unlabelled")}</span>`;
  const play = s.type === "voice" ? `<span class="sample__play" role="button" tabindex="0" data-play="${esc(s.files[0])}" aria-label="play"><svg class="ico"><use href="#i-play"/></svg></span>` : "";
  return `<li><button class="sample" data-id="${esc(s.id)}">
    <span class="sample__icon"><svg class="ico"><use href="#i-${ICON[s.type]}"/></svg></span>
    <span class="sample__body"><b>${esc(title)}</b><small>${esc(desc)}</small>${tag}</span>
    <span class="sample__meta">${t("sampleFiles")(s.files.length)}</span>${play}
  </button></li>`;
}

async function renderTestPanels() {
  const panels = { live: $("liveTest"), voice: $("voiceTest"), image: $("imageTest") };
  for (const [view, el] of Object.entries(panels)) {
    el.hidden = !testOn || (view === "live" && !!live.ws);
  }
  if (!testOn || !["live", "voice", "image"].includes(current)) return;
  const data = await getSamples(true);
  const kind = KIND[current];
  const el = panels[current];
  const list = data.samples.filter((s) => s.type === kind);
  let html = `<p class="eyebrow">${t("testEyebrow")}</p><h3>${t("testTitle")}</h3>
    <p class="note">${t(kind === "call" ? "testCallHint" : "testHint")}</p>
    <ul class="sample-list">${list.map(sampleButton).join("")}</ul>`;
  if (kind === "image") {
    html += `<h3 class="sample-sub">${t("yourData")}</h3>` + (data.user.length
      ? `<ul class="sample-list">${data.user.map(sampleButton).join("")}</ul>`
      : `<p class="note">${t("yourDataEmpty")}</p>`);
  }
  el.innerHTML = html;
}

for (const id of ["liveTest", "voiceTest", "imageTest"]) {
  $(id).addEventListener("click", async (e) => {
    const play = e.target.closest("[data-play]");
    if (play) {
      e.stopPropagation();
      const p = $("player");
      p.src = "/samples/" + play.dataset.play;
      p.play();
      return;
    }
    const b = e.target.closest(".sample");
    if (!b) return;
    const data = await getSamples();
    const s = [...data.samples, ...data.user].find((x) => x.id === b.dataset.id);
    if (s) runSample(s);
  });
}

async function runSample(s) {
  $("player").pause();
  if (s.type === "call") { startLive({ sample: s }); return; }
  const blobs = await Promise.all(s.files.map(async (f) => {
    const r = await fetch("/samples/" + f);
    return new File([await r.blob()], f.split("/").pop(), { type: r.headers.get("content-type") || "" });
  }));
  if (s.type === "voice") {
    sendFile("/api/analyze/audio", blobs[0], t("listeningBusy"));
  } else {
    sendImages(blobs);
  }
  currentSample = s; // after sendFile/sendImages started, so it is kept for the result
}

// ---------- result actions ----------
$("replayBtn").onclick = () => speak(lastSpeech);
$("shareBtn").onclick = async () => {
  if (!lastVerdict) return;
  const v = lastVerdict.verdict;
  const text = `${t("shareHead")}：${t("level")[v.level]}（${v.score}）\n${v.family_summary || v.elder_message}\n\n${t("shareOrig")}\n${(lastVerdict.text || "").slice(0, 300)}`;
  try {
    if (navigator.share) await navigator.share({ title: t("shareHead"), text });
    else { await navigator.clipboard.writeText(text); alert(t("copied")); }
  } catch {}
};

$("homeBtn").onclick = () => {
  leaveCheck();
  if (location.hash.replace(/^#\/?/, "") !== "") location.hash = "#/";
  show("home");
};

// ---------- start ----------
applyStatic();
refreshDynamic();
applyTestMode();
route();
loadMeta();
