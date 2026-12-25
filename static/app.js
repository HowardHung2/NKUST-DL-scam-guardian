// 防詐守門員 front end: three inputs, one big light, the answer is always spoken.
const $ = (id) => document.getElementById(id);
const VIEWS = ["home", "live", "voice", "image", "busy", "result"];
const LEVEL_TEXT = { green: "安全", yellow: "小心", red: "詐騙", listening: "聆聽中", idle: "準備中" };
const LEVEL_EYEBROW = { green: "判斷結果：目前看起來安全", yellow: "判斷結果：有可疑的地方", red: "判斷結果：很可能是詐騙" };

let lastVerdict = null;
let lastSpeech = "";

function show(view) {
  for (const v of VIEWS) $(v).hidden = v !== view;
  $("homeBtn").hidden = view === "home";
  window.scrollTo({ top: 0 });
}

function setLight(el, textEl, level) {
  el.dataset.level = level;
  textEl.textContent = LEVEL_TEXT[level] || "";
}

function esc(s) {
  return String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

// ---------- speaking ----------
async function speak(text) {
  if (!text) return;
  try {
    const r = await fetch("/api/speak", {
      method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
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
function renderResult(out) {
  const v = out.verdict;
  lastVerdict = out;
  lastSpeech = out.speech || v.elder_message;
  setLight($("resLight"), $("resLightText"), v.level);
  $("resCard").dataset.level = v.level;
  $("resEyebrow").textContent = LEVEL_EYEBROW[v.level] || "判斷結果";
  $("resMsg").textContent = v.elder_message;

  const parts = [];
  parts.push(`<h4>風險分數 ${v.score}／100</h4><div class="meter" role="img" aria-label="風險分數 ${v.score} 分"><i style="left:${Math.max(1, Math.min(99, v.score))}%"></i></div>`);
  if (v.tactic && v.level !== "green") parts.push(`<div class="chips"><span class="chip">手法：${esc(v.tactic)}</span></div>`);
  if (v.evidence?.length && v.level !== "green") {
    parts.push("<h4>可疑的句子</h4><ul>" +
      v.evidence.map((s) => `<li><span class="quote">${esc(s)}</span></li>`).join("") + "</ul>");
  }
  if (v.url_reasons?.length) {
    parts.push("<h4>網址警訊</h4><ul>" + v.url_reasons.map((s) => `<li>${esc(s)}</li>`).join("") + "</ul>");
  }
  if (v.reasons?.length) {
    parts.push("<h4>判斷理由</h4><ul>" + v.reasons.map((s) => `<li>${esc(s)}</li>`).join("") + "</ul>");
  }
  if (v.official_matches?.length && v.level !== "green") {
    parts.push("<h4>跟 165 官方公布的詐騙話術很像</h4><ul>" +
      v.official_matches.map((m) => `<li>【${esc(m.method)}】${esc(m.phrase)}</li>`).join("") +
      '</ul><p class="src">資料來源：內政部警政署 165 打詐儀錶板</p>');
  }
  const layers = out.layers || {};
  parts.push(`<p class="src">規則 ${v.rule_score} 分` +
    (v.llm_score != null ? `、AI ${v.llm_score} 分` : "") +
    (v.sources?.length ? `｜依據來源代號：${esc(v.sources.join("、"))}` : "") + "</p>");
  if (layers.rules?.phones?.length) parts.push(`<p class="src">出現的電話：${esc(layers.rules.phones.join("、"))}</p>`);
  $("whyBody").innerHTML = parts.join("");
  $("rawText").textContent = out.text || "";
  show("result");
  speak(lastSpeech);
}

async function post(url, body, busyText) {
  $("busyText").textContent = busyText;
  show("busy");
  try {
    const r = await fetch(url, body);
    if (!r.ok) {
      let msg = await r.text();
      try { msg = JSON.parse(msg).detail || msg; } catch {}
      throw new Error(msg);
    }
    renderResult(await r.json());
  } catch (e) {
    alert("抱歉，出了一點問題：" + e.message);
    show("home");
  }
}

function sendFile(url, file, busyText) {
  const fd = new FormData();
  fd.append("file", file, file.name || "upload");
  return post(url, { method: "POST", body: fd }, busyText);
}

// ---------- text ----------
$("pasteGo").onclick = () => {
  const text = $("pasteText").value.trim();
  if (!text) return;
  post("/api/analyze/text", {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ text }),
  }, "正在判斷…");
};

// ---------- screenshot ----------
$("goImage").onclick = () => show("image");
$("imageFile").onchange = (e) => {
  const f = e.target.files[0];
  if (f) sendImage(f);
  e.target.value = "";
};
document.addEventListener("paste", (e) => {
  const item = [...(e.clipboardData?.items || [])].find((i) => i.type.startsWith("image/"));
  if (item) sendImage(item.getAsFile());
});
function sendImage(f) {
  const img = $("imagePreview");
  if (img.src) URL.revokeObjectURL(img.src);
  img.src = URL.createObjectURL(f);
  img.hidden = false;
  sendFile("/api/analyze/image", f, "正在看截圖…");
}

// ---------- voice message ----------
let recorder = null;
$("goVoice").onclick = () => show("voice");
$("voiceFile").onchange = (e) => {
  const f = e.target.files[0];
  if (f) sendFile("/api/analyze/audio", f, "正在聽…");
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
      stream.getTracks().forEach((t) => t.stop());
      $("recBtn").classList.remove("recording");
      $("recBtn").textContent = "⏺ 現場錄音";
      const type = recorder.mimeType || "audio/webm";
      const ext = type.includes("mp4") ? "m4a" : "webm";
      sendFile("/api/analyze/audio", new File(chunks, `recording.${ext}`, { type }), "正在聽…");
    };
    recorder.start();
    $("recBtn").classList.add("recording");
    $("recBtn").textContent = "⏹ 錄好了，停止";
  } catch (e) {
    alert("無法使用麥克風：" + e.message);
  }
};

// ---------- live call listening ----------
const live = { ws: null, ctx: null, stream: null, node: null, t0: 0, timer: null, pending: [], alerted: false };

function fmtTime(s) {
  s = Math.floor(s);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

async function startLive() {
  show("live");
  $("liveTranscript").innerHTML = "";
  $("liveMsg").textContent = "";
  $("liveTimer").textContent = "0:00";
  $("liveHint").textContent = "把電話開擴音，放在麥克風旁邊";
  setLight($("liveLight"), $("liveLightText"), "idle");
  live.alerted = false;
  try {
    live.stream = await navigator.mediaDevices.getUserMedia({
      audio: { channelCount: 1, echoCancellation: false, noiseSuppression: true, autoGainControl: true },
    });
    live.ctx = new AudioContext({ sampleRate: 16000 });
    await live.ctx.audioWorklet.addModule("/static/pcm-worklet.js");
    const src = live.ctx.createMediaStreamSource(live.stream);
    live.node = new AudioWorkletNode(live.ctx, "pcm-tap");
    src.connect(live.node);

    const proto = location.protocol === "https:" ? "wss" : "ws";
    live.ws = new WebSocket(`${proto}://${location.host}/ws/live`);
    live.ws.binaryType = "arraybuffer";
    live.ws.onmessage = (ev) => onLiveEvent(JSON.parse(ev.data));
    live.ws.onclose = () => stopAudio();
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
    live.t0 = performance.now();
    live.timer = setInterval(() => { $("liveTimer").textContent = fmtTime((performance.now() - live.t0) / 1000); }, 500);
    setLight($("liveLight"), $("liveLightText"), "listening");
    $("liveHint").textContent = "正在一起聽，每隔幾秒更新一次";
  } catch (e) {
    alert("無法開始旁聽：" + (e.message || e));
    stopLive();
    show("home");
  }
}

function stopAudio() {
  clearInterval(live.timer);
  live.node?.disconnect();
  live.stream?.getTracks().forEach((t) => t.stop());
  live.ctx?.close().catch(() => {});
  live.node = live.stream = live.ctx = null;
}

function stopLive() {
  if (live.ws?.readyState === WebSocket.OPEN) {
    live.ws.send(JSON.stringify({ type: "stop" }));
    $("liveHint").textContent = "正在整理最後一段…";
  }
  stopAudio();
}

function onLiveEvent(ev) {
  if (ev.type === "transcript") {
    const li = document.createElement("li");
    li.dataset.text = ev.text;
    li.innerHTML = `<span class="t">${fmtTime(ev.start)}</span>${esc(ev.text)}`;
    $("liveTranscript").prepend(li);  // newest first: the light stays on screen
  } else if (ev.type === "risk") {
    const v = ev.verdict;
    if (v.level !== "green") setLight($("liveLight"), $("liveLightText"), v.level);
    else setLight($("liveLight"), $("liveLightText"), "green");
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
    if (ev.verdict) {
      renderResult({
        verdict: ev.verdict, text: ev.transcript,
        speech: ev.verdict.level === "green" ? "這通電話目前沒有聽到明顯的詐騙特徵。" : ev.verdict.elder_message,
      });
    } else {
      alert("沒有聽到清楚的聲音，請把電話開擴音、靠近麥克風再試一次。");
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
      li.querySelector(".t").insertAdjacentHTML("afterend", `<span class="lbl">⚠ ${esc(ev.labels.join("、"))}</span><br>`);
    }
  }
}

function raiseAlert(v) {
  live.alerted = true;
  $("alertFlash").hidden = false;
  navigator.vibrate?.([400, 200, 400, 200, 400]);
  if ($("earphone").checked) speak("注意，這很可能是詐騙。" + (v.elder_message || "請先掛斷電話，再打一六五。"));
}
$("alertFlash").onclick = () => { $("alertFlash").hidden = true; };

$("goLive").onclick = startLive;
$("liveStop").onclick = stopLive;

// ---------- result actions ----------
$("replayBtn").onclick = () => speak(lastSpeech);
$("shareBtn").onclick = async () => {
  if (!lastVerdict) return;
  const v = lastVerdict.verdict;
  const text = `【防詐守門員】判斷結果：${LEVEL_TEXT[v.level]}（${v.score} 分）\n${v.family_summary || v.elder_message}\n\n原始內容：\n${(lastVerdict.text || "").slice(0, 300)}`;
  try {
    if (navigator.share) await navigator.share({ title: "防詐守門員", text });
    else { await navigator.clipboard.writeText(text); alert("已複製，可以貼到 LINE 傳給家人"); }
  } catch {}
};

$("homeBtn").onclick = () => {
  if (live.ws?.readyState === WebSocket.OPEN) stopLive();
  $("player").pause();
  show("home");
};
