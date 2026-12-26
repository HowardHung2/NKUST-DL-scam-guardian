// Chinese / English switch.
// Static text: the Chinese in index.html is the source; elements carry
// data-i18n="key" (innerHTML) or data-i18n-attr="attr:key,...". English lives in EN.
// Dynamic text built by app.js / pages.js uses t(key) from MSG.

export const EN = {
  skip: "Skip to main content", backAria: "Back to home", back: "Home", brandAria: "Scam Guardian home",
  brand: "Scam Guardian", brandSub: "防詐守門員", testMode: "Test mode", callAria: "Call the 165 anti-fraud hotline", call165: "165 hotline",
  navAria: "Main pages", navCheck: "Check now", navMethod: "How it works", navResults: "Results", navRefs: "References",
  testBanner: "Test mode: each input page shows sample buttons, and results are checked against the true answer.",
  heroEyebrow: "AI scam checker", heroTitle: "A call, voice message or text<br>you're not sure about? <span class=\"hl\">Ask me.</span>",
  heroLead: "I listen and look with you, show a red, yellow or green light, and read the answer out loud.",
  chooseTitle: "What should I check?",
  liveTitle: "Listen to a call", liveDesc: "On a suspicious call, turn on the speaker and tap here. I'll listen too.", liveGo: "Start listening",
  voiceTitle: "Voice message", voiceDesc: "A LINE voice message or call recording: upload it or record it here.", voiceGo: "Let me listen",
  imageTitle: "Screenshot", imageDesc: "A screenshot of an SMS, LINE chat or e-mail.", imageGo: "Let me look",
  pasteSummary: "Or paste the text", pastePh: "Paste the suspicious message here", pasteGo: "Check it",
  howEyebrow: "How I decide", howTitle: "Three layers, every rule has a source",
  step1T: "Official scam-type rules", step1D: "Follows the 25 scam types published on the police 165 Dashboard: finds red flags such as \"transfer money\" or \"don't tell your family\", and checks links.",
  step2T: "Match official 165 phrases", step2D: "Compares the message with 288 real scam phrases collected by the National Police Agency.",
  step3T: "AI judgement", step3D: "An AI reads the whole message, explains the result in one plain sentence and writes a summary you can send to family.",
  sourceNote: "Rules and phrases come from the National Police Agency 165 Dashboard and Ministry of the Interior notices.",
  sourceMore: "See how it works and every source →",
  earphone: "I'm wearing earphones: also warn me by voice on red", liveMic: "Start with the microphone", liveStop: "Stop listening",
  liveNote: "The warning is not played on the loudspeaker, so the caller can't hear it.",
  heard: "What I heard", newestFirst: "(newest first)", transcriptEmpty: "Nothing heard yet. Sentences appear here as people talk.",
  voiceH: "Let me listen", voiceP: "Upload a LINE voice message or call recording, or record one here.", pickAudio: "Choose audio file",
  voiceNote: "It is checked as soon as you upload or stop recording.",
  imageH: "Show me the screenshot", imageP: "SMS, LINE or e-mail: I'll read it and check the links.", pickImage: "Choose screenshots",
  imageNote: "Does an e-mail need several screenshots? Pick them all at once, or tap again to add more; I'll join them in order and judge them as one message. On a computer you can also paste with Ctrl+V (⌘+V on a Mac).",
  imgClear: "Clear", busyNote: "This usually takes a few seconds", replay: "Hear it again", share: "Send to family",
  whyTitle: "Why this answer?", rawTitle: "What I read / heard",
  callNote: "Still worried? Call the <a href=\"tel:165\">165 anti-fraud hotline</a> or a family member.",
  footEmergency: "<b>In an emergency</b> call <a href=\"tel:165\">165 (anti-fraud)</a> or <a href=\"tel:110\">110 (police)</a>",
  footNote: "For reference only; it does not replace the police. The spoken answers and the test samples use synthetic voices (Microsoft Edge TTS). Course final project; all demo data is made up.",
  alertTitle: "Very likely a scam!", alertBody: "Hang up first, then call 165 to check", alertTap: "Tap to close",
};

const MSG = {
  zh: {
    level: { green: "安全", yellow: "小心", red: "詐騙", listening: "聆聽中", idle: "準備中" },
    eyebrow: { green: "判斷結果：目前看起來安全", yellow: "判斷結果：有可疑的地方", red: "判斷結果：很可能是詐騙" },
    resultEyebrow: "判斷結果", judging: "正在判斷…", reading: "正在看截圖…", listeningBusy: "正在聽…",
    errorPrefix: "抱歉，出了一點問題：", riskScore: "風險分數", tactic: "手法", suspicious: "可疑的句子", urlFlags: "網址警訊",
    reasons: "判斷理由", officialLike: "跟 165 官方公布的詐騙話術很像", officialSrc: "資料來源：內政部警政署 165 打詐儀錶板",
    ruleScore: "規則", aiScore: "AI", points: "分", srcIds: "依據來源代號", phones: "出現的電話", sep: "、",
    rec: "⏺ 現場錄音", recStop: "⏹ 錄好了，停止", micFail: "無法使用麥克風：", liveFail: "無法開始旁聽：",
    hintSpeaker: "把電話開擴音，放在麥克風旁邊", hintListening: "正在一起聽，每隔幾秒更新一次",
    hintSample: "正在播放模擬通話，同時一起聽", hintIdle: "選一個模擬通話，或用麥克風開始",
    hintWrap: "正在整理最後一段…", nothingHeard: "沒有聽到清楚的聲音，請把電話開擴音、靠近麥克風再試一次。",
    callGreen: "這通電話目前沒有聽到明顯的詐騙特徵。", alertSpeak: "注意，這很可能是詐騙。", alertSpeakTail: "請先掛斷電話，再打一六五。",
    copied: "已複製，可以貼到 LINE 傳給家人", shareHead: "【防詐守門員】判斷結果", shareOrig: "原始內容：",
    imgGo: (n) => `開始判斷（${n} 張）`, pickMore: "再加入截圖", tooMany: "一則最多 6 張截圖",
    testEyebrow: "測試模式", testTitle: "模擬樣本", testHint: "按一下就會用這個檔案測試，結果頁會和標準答案比對。",
    testCallHint: "按一下會播放模擬通話（合成語音），同時即時旁聽。",
    answer: "標準答案", scam: "詐騙", legit: "正常", unlabelled: "未標示",
    yourData: "你的資料（samples/user/）", yourDataEmpty: "還沒有你的截圖。把每則訊息的截圖放進 samples/user/ 底下的一個資料夾，資料夾名稱結尾加 _scam 或 _legit，重新整理就會出現。",
    sampleFiles: (n) => `${n} 個檔案`, compareTitle: "對答案", compareGot: "系統判斷", compareOk: "答對了", compareBad: "答錯了",
    compareRule: "黃燈或紅燈都算「判為詐騙」。", loadFail: "資料載入失敗：", colon: "：",
  },
  en: {
    level: { green: "Safe", yellow: "Careful", red: "Scam", listening: "Listening", idle: "Ready" },
    eyebrow: { green: "Result: looks safe", yellow: "Result: something looks suspicious", red: "Result: very likely a scam" },
    resultEyebrow: "Result", judging: "Checking…", reading: "Reading the screenshot…", listeningBusy: "Listening…",
    errorPrefix: "Sorry, something went wrong: ", riskScore: "Risk score", tactic: "Type", suspicious: "Suspicious sentences",
    urlFlags: "Link warnings", reasons: "Reasons", officialLike: "Similar to official 165 scam phrases",
    officialSrc: "Source: National Police Agency 165 Dashboard", ruleScore: "Rules", aiScore: "AI", points: "",
    srcIds: "Source ids", phones: "Phone numbers", sep: ", ",
    rec: "⏺ Record now", recStop: "⏹ Done, stop", micFail: "Can't use the microphone: ", liveFail: "Can't start listening: ",
    hintSpeaker: "Turn on the phone's speaker and put it next to the microphone", hintListening: "Listening with you, updates every few seconds",
    hintSample: "Playing a simulated call and listening to it", hintIdle: "Pick a simulated call, or start with the microphone",
    hintWrap: "Finishing the last part…", nothingHeard: "I couldn't hear clearly. Turn on the speaker, move closer to the microphone and try again.",
    callGreen: "No clear signs of a scam in this call so far.", alertSpeak: "Warning, this is very likely a scam. ",
    alertSpeakTail: "Hang up first, then call 165.", copied: "Copied. Paste it into LINE to send to your family.",
    shareHead: "[Scam Guardian] Result", shareOrig: "Original text:",
    imgGo: (n) => `Check ${n} screenshot${n > 1 ? "s" : ""}`, pickMore: "Add screenshots", tooMany: "At most 6 screenshots per message",
    testEyebrow: "Test mode", testTitle: "Simulated samples", testHint: "Tap one to test with that file; the result is compared with the true answer.",
    testCallHint: "Tap one to play a simulated call (synthetic voices) and listen to it live.",
    answer: "True answer", scam: "Scam", legit: "Legit", unlabelled: "No label",
    yourData: "Your data (samples/user/)", yourDataEmpty: "No screenshots of yours yet. Put each message's screenshots in its own folder under samples/user/, ending the folder name in _scam or _legit, then reload.",
    sampleFiles: (n) => `${n} file${n > 1 ? "s" : ""}`, compareTitle: "Check against the answer", compareGot: "System said",
    compareOk: "Correct", compareBad: "Wrong", compareRule: "Yellow or red both count as \"flagged as scam\".",
    loadFail: "Could not load: ", colon: ": ",
  },
};

export let lang = localStorage.getItem("lang") === "en" ? "en" : "zh";

export function t(key) {
  return MSG[lang][key] ?? MSG.zh[key] ?? key;
}

/** Pick the right language from a {zh, en} pair (used by the long page texts). */
export function L(zh, en) {
  return lang === "en" ? en : zh;
}

export function setLang(next) {
  lang = next === "en" ? "en" : "zh";
  localStorage.setItem("lang", lang);
  applyStatic();
}

export function applyStatic() {
  document.documentElement.lang = lang === "en" ? "en" : "zh-Hant-TW";
  document.title = lang === "en" ? "Scam Guardian" : "防詐守門員 Scam Guardian";
  for (const el of document.querySelectorAll("[data-i18n]")) {
    if (el.dataset.zh === undefined) el.dataset.zh = el.innerHTML;
    el.innerHTML = lang === "en" ? EN[el.dataset.i18n] ?? el.dataset.zh : el.dataset.zh;
  }
  for (const el of document.querySelectorAll("[data-i18n-attr]")) {
    for (const pair of el.dataset.i18nAttr.split(",")) {
      const [attr, key] = pair.split(":");
      const store = "zh" + attr.replace(/[^a-z]/gi, "");
      if (el.dataset[store] === undefined) el.dataset[store] = el.getAttribute(attr) ?? "";
      el.setAttribute(attr, lang === "en" ? EN[key] ?? el.dataset[store] : el.dataset[store]);
    }
  }
}
