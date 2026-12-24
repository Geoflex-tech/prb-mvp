from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .db import init_db
from . import ussd, admin, ivr, sms


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield


app = FastAPI(title="PRB MVP", lifespan=lifespan)
app.include_router(ussd.router, tags=["ussd"])
app.include_router(ivr.router, tags=["ivr"])
app.include_router(sms.router, tags=["sms"])
app.include_router(admin.router)


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/simulator", response_class=HTMLResponse)
def simulator_page():
    return """
<!DOCTYPE html>
<html>
<head>
  <title>PRB Multi-Channel Simulator</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    * { box-sizing: border-box; }
    body {
      font-family: Arial, sans-serif;
      background: #161625;
      color: #fff;
      margin: 0;
      padding: 24px;
    }
    .wrap { max-width: 1080px; margin: 0 auto; }
    h1 { text-align: center; margin-top: 0; font-size: 24px; }
    .tabs { display: flex; gap: 10px; justify-content: center; margin-bottom: 20px; flex-wrap: wrap; }
    .tab-btn {
      padding: 10px 18px;
      border-radius: 999px;
      border: 1px solid #444;
      background: #23233a;
      color: #ddd;
      cursor: pointer;
      font-weight: bold;
      font-size: 14px;
    }
    .tab-btn.active { background: #25d366; color: #000; border-color: #25d366; }
    .panel { display: none; }
    .panel.active { display: block; }
    .grid { display: flex; gap: 24px; justify-content: center; flex-wrap: wrap; align-items: flex-start; }

    .phone {
      background: #2a2a40;
      width: 350px;
      border-radius: 28px;
      padding: 20px;
      box-shadow: 0 10px 30px rgba(0,0,0,.5);
    }
    .screen {
      background: #e8f0e8;
      color: #111;
      min-height: 160px;
      border-radius: 10px;
      padding: 14px;
      font-family: monospace;
      font-size: 14px;
      white-space: pre-wrap;
      margin-bottom: 14px;
    }
    .row { display: flex; gap: 8px; margin-bottom: 10px; }
    input {
      flex: 1;
      padding: 10px;
      border-radius: 8px;
      border: none;
      font-size: 15px;
      color: #111;
    }
    button {
      padding: 10px 14px;
      border-radius: 8px;
      border: none;
      cursor: pointer;
      font-weight: bold;
      font-size: 14px;
    }
    .dial { background: #25d366; color: #000; }
    .send { background: #f5a623; color: #000; }
    .end { background: #e74c3c; color: #fff; }
    .keypad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
    .keypad button { background: #3d3d5c; color: #fff; padding: 14px; font-size: 16px; }
    .hint { font-size: 12px; color: #aaa; margin-top: 8px; text-align: center; }

    .card {
      background: #222238;
      border-radius: 16px;
      padding: 18px;
      width: 460px;
      max-width: 100%;
      box-shadow: 0 6px 20px rgba(0,0,0,.4);
    }
    .card h3 { margin-top: 0; }
    .transcript {
      background: #12121f;
      border-radius: 10px;
      padding: 12px;
      min-height: 140px;
      max-height: 240px;
      overflow-y: auto;
      font-size: 13px;
      line-height: 1.5;
      border: 1px solid #333;
      margin-bottom: 10px;
    }
    .say-line { color: #8ef5b0; margin-bottom: 6px; }
    .meta-line { color: #8ab4f8; font-size: 12px; margin-bottom: 6px; }
    .err-line { color: #ff7b7b; }
    pre.xml-box {
      background: #0d0d16;
      color: #c9d1d9;
      padding: 10px;
      border-radius: 8px;
      font-size: 12px;
      overflow-x: auto;
      white-space: pre-wrap;
      border: 1px solid #333;
      max-height: 160px;
    }

    .chat-box {
      background: #12121f;
      border-radius: 10px;
      padding: 12px;
      min-height: 220px;
      max-height: 320px;
      overflow-y: auto;
      display: flex;
      flex-direction: column;
      gap: 8px;
      margin-bottom: 10px;
      border: 1px solid #333;
    }
    .bubble {
      padding: 8px 12px;
      border-radius: 12px;
      max-width: 85%;
      font-size: 13px;
      line-height: 1.4;
    }
    .bubble.in { background: #2f4b7c; align-self: flex-end; color: #fff; }
    .bubble.out { background: #1e4632; align-self: flex-start; color: #b7f7ce; }
    .preset-btn {
      background: #34345a;
      color: #eee;
      font-size: 12px;
      padding: 6px 10px;
    }
  </style>
</head>
<body>
<div class="wrap">
  <h1>Plateau Rural Bridge — Multi-Channel Simulator</h1>

  <div class="tabs">
    <button class="tab-btn active" onclick="showTab('ussd', this)">1. USSD Phone</button>
    <button class="tab-btn" onclick="showTab('ivr', this)">2. IVR Voice</button>
    <button class="tab-btn" onclick="showTab('sms', this)">3. SMS Chat</button>
  </div>

  <!-- ================= USSD PANEL ================= -->
  <div id="panel-ussd" class="panel active">
    <div class="grid">
      <div class="phone">
        <h3 style="margin-top:0;text-align:center;">PRB USSD Phone</h3>
        <div id="ussdScreen" class="screen">Enter phone number and press Dial</div>
        <div class="row">
          <input id="ussdPhone" value="+2348000000001" placeholder="Phone number" />
        </div>
        <div class="row">
          <input id="ussdInput" placeholder="Type choice e.g. 1 then Send" />
          <button class="send" onclick="ussdSendStep()">Send</button>
        </div>
        <div class="row">
          <button class="dial" onclick="ussdDial()">Dial *384*1234#</button>
          <button class="end" onclick="ussdEnd()">End</button>
        </div>
        <div class="keypad">
          <button onclick="ussdPress('1')">1</button>
          <button onclick="ussdPress('2')">2</button>
          <button onclick="ussdPress('3')">3</button>
          <button onclick="ussdPress('4')">4</button>
          <button onclick="ussdPress('5')">5</button>
          <button onclick="ussdPress('6')">6</button>
          <button onclick="ussdPress('7')">7</button>
          <button onclick="ussdPress('8')">8</button>
          <button onclick="ussdPress('9')">9</button>
          <button onclick="ussdPress('*')">*</button>
          <button onclick="ussdPress('0')">0</button>
          <button onclick="ussdPress('#')">#</button>
        </div>
        <div class="hint">Dial → 1 → Send → 1 → Send | Weather: 2 | Register: 3</div>
      </div>
    </div>
  </div>

  <!-- ================= IVR PANEL ================= -->
  <div id="panel-ivr" class="panel">
    <div class="grid">
      <div class="card">
        <h3>IVR Voice Simulator (English / Hausa)</h3>
        <div class="row">
          <input id="ivrPhone" value="+2348000000005" placeholder="Caller phone" />
          <button class="dial" onclick="ivrStartCall()">Call IVR (Start)</button>
          <button class="end" onclick="ivrEndCall()">Hangup</button>
        </div>
        <div class="row">
          <input id="ivrDigits" placeholder="Enter DTMF digit e.g. 1, 2, or 3" />
          <button class="send" onclick="ivrSendDigit()">Send DTMF</button>
        </div>
        <div class="row">
          <button class="preset-btn" onclick="ivrQuick('1')">Press 1</button>
          <button class="preset-btn" onclick="ivrQuick('2')">Press 2</button>
          <button class="preset-btn" onclick="ivrQuick('3')">Press 3</button>
          <span id="ivrStateBadge" style="font-size:12px;color:#aaa;align-self:center;">Stage: idle</span>
        </div>

        <div class="transcript" id="ivrTranscript">
          <div class="meta-line">Click "Call IVR (Start)" to begin a simulated voice session.</div>
        </div>

        <div style="font-size:12px;color:#aaa;margin-bottom:4px;">Raw Telecom XML Response:</div>
        <pre class="xml-box" id="ivrXml">(waiting for call...)</pre>
      </div>
    </div>
  </div>

  <!-- ================= SMS PANEL ================= -->
  <div id="panel-sms" class="panel">
    <div class="grid">
      <div class="card">
        <h3>SMS Simulator (Inbound Query &amp; Auto-Reply)</h3>
        <div class="row">
          <input id="smsPhone" value="+2348000000009" placeholder="Phone number" />
        </div>
        <div class="row">
          <input id="smsInput" placeholder="Type e.g. PRICE maize or FARASHI masara" />
          <button class="send" onclick="smsSend()">Send SMS</button>
        </div>
        <div class="row" style="flex-wrap:wrap;">
          <button class="preset-btn" onclick="smsPreset('PRICE maize')">PRICE maize</button>
          <button class="preset-btn" onclick="smsPreset('PRICE potato')">PRICE potato</button>
          <button class="preset-btn" onclick="smsPreset('FARASHI masara')">FARASHI masara</button>
          <button class="preset-btn" onclick="smsPreset('Hello')">Hello</button>
        </div>

        <div class="chat-box" id="smsChat">
          <div class="meta-line">Try sending "PRICE maize" or register in Hausa first via USSD/IVR to test Hausa SMS replies.</div>
        </div>
      </div>
    </div>
  </div>
</div>

<script>
  // ---------------- TABS ----------------
  function showTab(name, btn) {
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById("panel-" + name).classList.add("active");
    btn.classList.add("active");
  }

  // ---------------- USSD ----------------
  let ussdSessionId = "local-" + Date.now();
  let ussdSteps = [];
  let ussdActive = false;

  function ussdPress(v) {
    document.getElementById("ussdInput").value += v;
  }

  function ussdShow(msg) {
    document.getElementById("ussdScreen").textContent = msg;
  }

  async function callUssd(text) {
    const phone = document.getElementById("ussdPhone").value;
    const body = new URLSearchParams({
      sessionId: ussdSessionId,
      serviceCode: "*384*1234#",
      phoneNumber: phone,
      text: text
    });
    const res = await fetch("/ussd", { method: "POST", body });
    return await res.text();
  }

  async function ussdDial() {
    ussdSessionId = "local-" + Date.now();
    ussdSteps = [];
    ussdActive = true;
    const reply = await callUssd("");
    ussdShow(reply);
  }

  async function ussdSendStep() {
    if (!ussdActive) { ussdShow("Press Dial first."); return; }
    const val = document.getElementById("ussdInput").value.trim();
    if (!val) return;
    ussdSteps.push(val);
    document.getElementById("ussdInput").value = "";
    const reply = await callUssd(ussdSteps.join("*"));
    ussdShow(reply);
    if (reply.startsWith("END")) ussdActive = false;
  }

  function ussdEnd() {
    ussdActive = false;
    ussdSteps = [];
    ussdShow("Session ended.");
    document.getElementById("ussdInput").value = "";
  }

  // ---------------- IVR ----------------
  let ivrNextStage = "start";
  let ivrCallActive = false;

  function ivrLogSay(text, isError = false) {
    const box = document.getElementById("ivrTranscript");
    const div = document.createElement("div");
    div.className = isError ? "err-line" : "say-line";
    div.textContent = (isError ? "ERROR: " : "🔊 ") + text;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  function ivrLogMeta(text) {
    const box = document.getElementById("ivrTranscript");
    const div = document.createElement("div");
    div.className = "meta-line";
    div.textContent = text;
    box.appendChild(div);
    box.scrollTop = box.scrollHeight;
  }

  function parseXml(xmlText) {
    const parser = new DOMParser();
    const doc = parser.parseFromString(xmlText, "application/xml");
    const says = Array.from(doc.querySelectorAll("Say")).map(el => el.textContent);
    const getDigits = doc.querySelector("GetDigits");
    const action = getDigits ? getDigits.getAttribute("action") : null;
    let nextStage = null;
    if (action) {
      const m = action.match(/stage=([a-zA-Z0-9_]+)/);
      if (m) nextStage = m[1];
    }
    const hangup = !!doc.querySelector("Hangup");
    return { says, nextStage, hangup };
  }

  async function ivrCallStage(stage, dtmf = "") {
    const phone = document.getElementById("ivrPhone").value.trim();
    const body = new URLSearchParams({
      callerNumber: phone,
      sessionState: stage === "start" ? "new" : "active",
      dtmfDigits: dtmf,
      destinationNumber: "1234",
      sessionId: "ivr-" + Date.now(),
      isActive: "true"
    });
    const res = await fetch("/ivr?stage=" + encodeURIComponent(stage), {
      method: "POST",
      body
    });
    const xml = await res.text();
    document.getElementById("ivrXml").textContent = xml;

    const parsed = parseXml(xml);
    parsed.says.forEach(s => ivrLogSay(s));

    if (parsed.hangup || !parsed.nextStage) {
      ivrLogMeta("Call ended by system (<Hangup/>).");
      ivrCallActive = false;
      document.getElementById("ivrStateBadge").textContent = "Stage: ended";
      ivrNextStage = "start";
    } else {
      ivrNextStage = parsed.nextStage;
      document.getElementById("ivrStateBadge").textContent = "Next DTMF stage: " + ivrNextStage;
      ivrLogMeta("Awaiting DTMF input for stage: " + ivrNextStage);
    }
  }

  async function ivrStartCall() {
    document.getElementById("ivrTranscript").innerHTML = "";
    ivrCallActive = true;
    ivrLogMeta("Calling IVR...");
    await ivrCallStage("start");
  }

  async function ivrSendDigit() {
    if (!ivrCallActive) { ivrLogSay("Press 'Call IVR (Start)' first.", true); return; }
    const digit = document.getElementById("ivrDigits").value.trim();
    if (!digit) return;
    document.getElementById("ivrDigits").value = "";
    ivrLogMeta("User pressed DTMF: " + digit + " (sending to stage=" + ivrNextStage + ")");
    await ivrCallStage(ivrNextStage, digit);
  }

  async function ivrQuick(digit) {
    document.getElementById("ivrDigits").value = digit;
    await ivrSendDigit();
  }

  function ivrEndCall() {
    ivrCallActive = false;
    ivrNextStage = "start";
    document.getElementById("ivrStateBadge").textContent = "Stage: idle";
    ivrLogMeta("Call manually ended.");
  }

  // ---------------- SMS ----------------
  function smsAddBubble(text, direction) {
    const chat = document.getElementById("smsChat");
    const b = document.createElement("div");
    b.className = "bubble " + (direction === "in" ? "in" : "out");
    b.textContent = text;
    chat.appendChild(b);
    chat.scrollTop = chat.scrollHeight;
  }

  function smsPreset(text) {
    document.getElementById("smsInput").value = text;
  }

  async function smsSend() {
    const phone = document.getElementById("smsPhone").value.trim();
    const text = document.getElementById("smsInput").value.trim();
    if (!text) return;

    smsAddBubble(text, "in");
    document.getElementById("smsInput").value = "";

    const body = new URLSearchParams({
      from: phone,
      to: "1234",
      text: text
    });
    const res = await fetch("/sms/inbound", { method: "POST", body });
    const data = await res.json();
    if (data && data.reply) {
      smsAddBubble(data.reply, "out");
    } else {
      smsAddBubble("No reply received.", "out");
    }
  }
</script>
</body>
</html>
"""