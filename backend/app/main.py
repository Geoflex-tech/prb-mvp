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
    body { font-family: Arial, sans-serif; background: #161625; color: #fff; margin: 0; padding: 24px; }
    .wrap { max-width: 1080px; margin: 0 auto; }
    h1 { text-align: center; margin-top: 0; font-size: 24px; }
    .tabs { display: flex; gap: 10px; justify-content: center; margin-bottom: 20px; flex-wrap: wrap; }
    .tab-btn { padding: 10px 18px; border-radius: 999px; border: 1px solid #444; background: #23233a; color: #ddd; cursor: pointer; font-weight: bold; font-size: 14px; }
    .tab-btn.active { background: #25d366; color: #000; border-color: #25d366; }
    .panel { display: none; }
    .panel.active { display: block; }
    .grid { display: flex; gap: 24px; justify-content: center; flex-wrap: wrap; align-items: flex-start; }

    .phone { background: #2a2a40; width: 350px; border-radius: 28px; padding: 20px; box-shadow: 0 10px 30px rgba(0,0,0,.5); }
    .screen { background: #e8f0e8; color: #111; min-height: 160px; border-radius: 10px; padding: 14px; font-family: monospace; font-size: 14px; white-space: pre-wrap; margin-bottom: 14px; }
    .row { display: flex; gap: 8px; margin-bottom: 10px; }
    input { flex: 1; padding: 10px; border-radius: 8px; border: none; font-size: 15px; color: #111; }
    button { padding: 10px 14px; border-radius: 8px; border: none; cursor: pointer; font-weight: bold; font-size: 14px; }
    .dial { background: #25d366; color: #000; }
    .send { background: #f5a623; color: #000; }
    .end { background: #e74c3c; color: #fff; }
    .keypad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
    .keypad button { background: #3d3d5c; color: #fff; padding: 14px; font-size: 16px; }
    .hint { font-size: 12px; color: #aaa; margin-top: 8px; text-align: center; }

    .card { background: #222238; border-radius: 16px; padding: 18px; width: 460px; max-width: 100%; box-shadow: 0 6px 20px rgba(0,0,0,.4); }
    .card h3 { margin-top: 0; }
    .transcript { background: #12121f; border-radius: 10px; padding: 12px; min-height: 140px; max-height: 240px; overflow-y: auto; font-size: 13px; line-height: 1.5; border: 1px solid #333; margin-bottom: 10px; }
    .say-line { color: #8ef5b0; margin-bottom: 6px; }
    .meta-line { color: #8ab4f8; font-size: 12px; margin-bottom: 6px; }
    .err-line { color: #ff7b7b; }
    pre.xml-box { background: #0d0d16; color: #c9d1d9; padding: 10px; border-radius: 8px; font-size: 12px; overflow-x: auto; white-space: pre-wrap; border: 1px solid #333; max-height: 160px; }

    .chat-box { background: #12121f; border-radius: 10px; padding: 12px; min-height: 220px; max-height: 320px; overflow-y: auto; display: flex; flex-direction: column; gap: 8px; margin-bottom: 10px; border: 1px solid #333; }
    .bubble { padding: 8px 12px; border-radius: 12px; max-width: 85%; font-size: 13px; line-height: 1.4; }
    .bubble.in { background: #2f4b7c; align-self: flex-end; color: #fff; }
    .bubble.out { background: #1e4632; align-self: flex-start; color: #b7f7ce; }
    .preset-btn { background: #34345a; color: #eee; font-size: 12px; padding: 6px 10px; }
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
  function showTab(name, btn) {
    document.querySelectorAll(".panel").forEach(p => p.classList.remove("active"));
    document.querySelectorAll(".tab-btn").forEach(b => b.classList.remove("active"));
    document.getElementById("panel-" + name).classList.add("active");
    btn.classList.add("active");
  }

  let ussdSessionId = "local-" + Date.now();
  let ussdSteps = [];
  let ussdActive = false;

  function ussdPress(v) { document.getElementById("ussdInput").value += v; }
  function ussdShow(msg) { document.getElementById("ussdScreen").textContent = msg; }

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
    const res = await fetch("/ivr?stage=" + encodeURIComponent(stage), { method: "POST", body });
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

  function smsAddBubble(text, direction) {
    const chat = document.getElementById("smsChat");
    const b = document.createElement("div");
    b.className = "bubble " + (direction === "in" ? "in" : "out");
    b.textContent = text;
    chat.appendChild(b);
    chat.scrollTop = chat.scrollHeight;
  }

  function smsPreset(text) { document.getElementById("smsInput").value = text; }

  async function smsSend() {
    const phone = document.getElementById("smsPhone").value.trim();
    const text = document.getElementById("smsInput").value.trim();
    if (!text) return;
    smsAddBubble(text, "in");
    document.getElementById("smsInput").value = "";
    const body = new URLSearchParams({ from: phone, to: "1234", text: text });
    const res = await fetch("/sms/inbound", { method: "POST", body });
    const data = await res.json();
    if (data && data.reply) smsAddBubble(data.reply, "out");
    else smsAddBubble("No reply received.", "out");
  }
</script>
</body>
</html>
"""


@app.get("/admin-ui", response_class=HTMLResponse)
def admin_ui():
    return """
<!DOCTYPE html>
<html>
<head>
  <title>PRB Admin Dashboard</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    * { box-sizing: border-box; }
    body { font-family: Arial, sans-serif; background: #f4f6f8; color: #222; margin: 0; padding: 24px; }
    .wrap { max-width: 1120px; margin: 0 auto; }
    .card { background: #fff; border-radius: 12px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,.08); margin-bottom: 18px; }
    h1, h2, h3 { margin-top: 0; }
    input, select, button, textarea { padding: 10px; border-radius: 8px; border: 1px solid #ccc; font-size: 14px; }
    button { background: #0b6e4f; color: #fff; border: none; cursor: pointer; font-weight: bold; }
    button.secondary { background: #3b4a6b; }
    button.warn { background: #b45309; }
    button.small { padding: 6px 10px; font-size: 12px; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 13px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid #eee; }
    .row { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; align-items: center; }
    .msg { font-weight: bold; color: #0b6e4f; margin-top: 8px; }
    .kpis { display: grid; grid-template-columns: repeat(auto-fit, minmax(170px, 1fr)); gap: 12px; }
    .kpi { background: #f8fafc; border: 1px solid #e2e8f0; border-radius: 10px; padding: 14px; }
    .kpi .label { font-size: 12px; color: #64748b; text-transform: uppercase; letter-spacing: .04em; }
    .kpi .val { font-size: 24px; font-weight: bold; margin-top: 4px; color: #0b6e4f; }
    textarea { width: 100%; min-height: 70px; }
    .pill { padding: 2px 8px; border-radius: 999px; font-size: 12px; font-weight: bold; }
    .pill-yes { background: #dcfce7; color: #166534; }
    .pill-no { background: #fee2e2; color: #991b1b; }
    .scroll { max-height: 320px; overflow-y: auto; }
  </style>
</head>
<body>
<div class="wrap">
  <h1>Plateau Rural Bridge — Admin Dashboard</h1>

  <div class="card">
    <div class="row">
      <label><strong>Admin Token:</strong></label>
      <input id="token" style="width:280px;" placeholder="Admin token" />
      <button onclick="saveAndLoad()">Save &amp; Load Dashboard</button>
      <button class="secondary" onclick="clearToken()">Clear Saved Token</button>
    </div>
    <div id="tokenMsg" class="msg"></div>
  </div>

  <div class="card">
    <h2>Dashboard Overview</h2>
    <div class="kpis" id="kpiBox">
      <div class="kpi"><div class="label">Users</div><div class="val">-</div></div>
    </div>
  </div>

  <div class="card">
    <h2>Channel Analytics</h2>
    <div class="kpis" id="analyticsKpiBox">
      <div class="kpi"><div class="label">Events</div><div class="val">-</div></div>
    </div>
    <div class="row" style="margin-top:12px;">
      <button class="secondary small" onclick="exportTableCSV('actionsTable', 'analytics_actions.csv')">Export Actions CSV</button>
      <button class="secondary small" onclick="exportTableCSV('recentEventsTable', 'analytics_events.csv')">Export Events CSV</button>
    </div>
    <div class="row">
      <div style="flex:1;min-width:280px;">
        <h3>By Action</h3>
        <div class="scroll"><table id="actionsTable">
          <thead><tr><th>Action</th><th>Count</th></tr></thead>
          <tbody id="actionsBody"></tbody>
        </table></div>
      </div>
      <div style="flex:1;min-width:280px;">
        <h3>By Outcome</h3>
        <div class="scroll"><table id="outcomesTable">
          <thead><tr><th>Outcome</th><th>Count</th></tr></thead>
          <tbody id="outcomesBody"></tbody>
        </table></div>
      </div>
    </div>
    <h3 style="margin-top:14px;">Recent Events (Last 20)</h3>
    <div class="scroll"><table id="recentEventsTable">
      <thead><tr><th>Time</th><th>Channel</th><th>Phone</th><th>Action</th><th>Outcome</th><th>Lang</th></tr></thead>
      <tbody id="recentEventsBody"></tbody>
    </table></div>
  </div>

  <div class="card">
    <h2>1. Commodity Management</h2>
    <div class="row">
      <input id="newSlug" placeholder="slug e.g. pepper" />
      <input id="newNameEn" placeholder="English name e.g. Pepper" />
      <input id="newNameLocal" placeholder="Hausa/local name e.g. Barkono" />
      <input id="newUnit" placeholder="Unit e.g. bag" value="bag" style="width:110px;" />
      <button onclick="createCommodity()">Add Commodity</button>
    </div>
    <div id="commodityMsg" class="msg"></div>
    <div class="scroll">
      <table>
        <thead>
          <tr><th>ID</th><th>Slug</th><th>English</th><th>Local (Hausa)</th><th>Unit</th><th>Active</th><th>Action</th></tr>
        </thead>
        <tbody id="commoditiesBody"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>2. Update Market Price</h2>
    <div class="row">
      <select id="commodity"></select>
      <input id="market" value="Jos Market" placeholder="Market" />
      <input id="price" type="number" placeholder="Price NGN" />
      <input id="source" value="market_assoc" placeholder="Source" />
      <button onclick="addPrice()">Save Price</button>
    </div>
    <div id="priceMsg" class="msg"></div>
  </div>

  <div class="card">
    <h2>3. Latest Prices</h2>
    <div class="row">
      <button class="secondary small" onclick="exportTableCSV('pricesTable', 'prices.csv')">Export Prices CSV</button>
    </div>
    <div class="scroll">
      <table id="pricesTable">
        <thead><tr><th>Commodity</th><th>Market</th><th>Price (NGN)</th><th>Source</th><th>Updated</th></tr></thead>
        <tbody id="pricesBody"></tbody>
      </table>
    </div>
  </div>

  <div class="card">
    <h2>4. Broadcast SMS / Alert</h2>
    <div class="row">
      <select id="broadcastLang">
        <option value="all">All Languages</option>
        <option value="en">English only</option>
        <option value="ha">Hausa only</option>
      </select>
      <label><input type="checkbox" id="broadcastRegistered" checked /> Registered users only</label>
    </div>
    <textarea id="broadcastMsgInput" placeholder="Type alert message e.g. PRB Alert: Irish potato price at Jos Market is now N52,000 per bag."></textarea>
    <div class="row" style="margin-top:10px;">
      <button class="warn" onclick="sendBroadcast()">Send Broadcast SMS</button>
    </div>
    <div id="broadcastResult" class="msg"></div>
  </div>

  <div class="card">
    <h2>5. Users Summary</h2>
    <div class="row">
      <button class="secondary small" onclick="exportTableCSV('usersTable', 'users.csv')">Export Users CSV</button>
    </div>
    <div id="usersSummary">Click "Save &amp; Load Dashboard".</div>
  </div>

  <div class="card">
    <h2>6. SMS Logs (Latest 50)</h2>
    <div class="row">
      <button class="secondary small" onclick="exportTableCSV('smsTable', 'sms_logs.csv')">Export SMS Logs CSV</button>
    </div>
    <div class="scroll">
      <table id="smsTable">
        <thead><tr><th>Time</th><th>Phone</th><th>Dir</th><th>Lang</th><th>Status</th><th>Body</th></tr></thead>
        <tbody id="smsBody"></tbody>
      </table>
    </div>
  </div>
</div>

<script>
  let commodities = [];

  window.addEventListener("DOMContentLoaded", () => {
    const saved = localStorage.getItem("prb_admin_token");
    if (saved) {
      document.getElementById("token").value = saved;
      loadAll();
    } else {
      document.getElementById("token").value = "change-me-please";
    }
  });

  function saveAndLoad() {
    const token = document.getElementById("token").value.trim();
    localStorage.setItem("prb_admin_token", token);
    loadAll();
  }

  function clearToken() {
    localStorage.removeItem("prb_admin_token");
    document.getElementById("tokenMsg").textContent = "Saved token cleared.";
    document.getElementById("tokenMsg").style.color = "#b45309";
  }

  async function api(path, opts = {}) {
    const token = document.getElementById("token").value.trim();
    opts.headers = Object.assign({}, opts.headers, { "X-Admin-Token": token });
    const res = await fetch(path, opts);
    if (!res.ok) throw new Error(await res.text());
    return await res.json();
  }

  async function loadAll() {
    try {
      const stats = await api("/admin/stats");
      document.getElementById("kpiBox").innerHTML = `
        <div class="kpi"><div class="label">Total Users</div><div class="val">${stats.users_total}</div></div>
        <div class="kpi"><div class="label">Registered</div><div class="val">${stats.users_registered}</div></div>
        <div class="kpi"><div class="label">English Users</div><div class="val">${stats.users_english}</div></div>
        <div class="kpi"><div class="label">Hausa Users</div><div class="val">${stats.users_hausa}</div></div>
        <div class="kpi"><div class="label">Active Commodities</div><div class="val">${stats.commodities_active}/${stats.commodities_total}</div></div>
        <div class="kpi"><div class="label">SMS Logs</div><div class="val">${stats.sms_total}</div></div>
      `;

      const analytics = await api("/admin/analytics");
      const c = analytics.by_channel || {};
      document.getElementById("analyticsKpiBox").innerHTML = `
        <div class="kpi"><div class="label">Total Events</div><div class="val">${analytics.total_events}</div></div>
        <div class="kpi"><div class="label">USSD</div><div class="val">${c.ussd || 0}</div></div>
        <div class="kpi"><div class="label">IVR</div><div class="val">${c.ivr || 0}</div></div>
        <div class="kpi"><div class="label">SMS</div><div class="val">${c.sms || 0}</div></div>
      `;
      document.getElementById("actionsBody").innerHTML =
        Object.entries(analytics.by_action || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("");
      document.getElementById("outcomesBody").innerHTML =
        Object.entries(analytics.by_outcome || {}).map(([k, v]) => `<tr><td>${k}</td><td>${v}</td></tr>`).join("");
      document.getElementById("recentEventsBody").innerHTML =
        (analytics.recent || []).map(e => `<tr>
          <td>${new Date(e.created_at).toLocaleString()}</td>
          <td>${e.channel}</td>
          <td>${e.phone}</td>
          <td>${e.action}</td>
          <td>${e.outcome}</td>
          <td>${e.language}</td>
        </tr>`).join("");

      commodities = await api("/admin/commodities");
      const sel = document.getElementById("commodity");
      sel.innerHTML = commodities.map(c => `<option value="${c.slug}">${c.name_en} (${c.unit})</option>`).join("");

      document.getElementById("commoditiesBody").innerHTML = commodities.map(c => `
        <tr>
          <td>${c.id}</td>
          <td>${c.slug}</td>
          <td>${c.name_en}</td>
          <td>${c.name_local || "-"}</td>
          <td>${c.unit}</td>
          <td><span class="pill ${c.active ? 'pill-yes' : 'pill-no'}">${c.active ? "Active" : "Inactive"}</span></td>
          <td><button class="small ${c.active ? 'warn' : ''}" onclick="toggleCommodity(${c.id}, ${!c.active})">${c.active ? "Deactivate" : "Activate"}</button></td>
        </tr>
      `).join("");

      const prices = await api("/admin/prices");
      const map = Object.fromEntries(commodities.map(c => [c.id, c]));
      document.getElementById("pricesBody").innerHTML = prices.map(p => {
        const c = map[p.commodity_id] || { name_en: "Unknown" };
        return `<tr>
          <td>${c.name_en}</td>
          <td>${p.market}</td>
          <td>N${p.price_ngn.toLocaleString()}</td>
          <td>${p.source}</td>
          <td>${new Date(p.updated_at).toLocaleString()}</td>
        </tr>`;
      }).join("");

      const users = await api("/admin/users");
      document.getElementById("usersSummary").innerHTML =
        `<p><strong>Total users:</strong> ${users.count} &nbsp;|&nbsp; <strong>Registered:</strong> ${users.registered_count}</p>` +
        `<div class="scroll"><table id="usersTable">
          <thead><tr><th>Phone</th><th>Language</th><th>Registered</th><th>First Seen</th></tr></thead>
          <tbody>` +
          users.users.map(u => `<tr><td>${u.phone}</td><td>${u.language}</td><td>${u.registered ? "Yes" : "No"}</td><td>${new Date(u.registered_at).toLocaleString()}</td></tr>`).join("") +
        `</tbody></table></div>`;

      const smsLogs = await api("/sms/logs");
      document.getElementById("smsBody").innerHTML = smsLogs.slice(0, 50).map(s => `<tr>
        <td>${new Date(s.created_at).toLocaleString()}</td>
        <td>${s.phone}</td>
        <td>${s.direction}</td>
        <td>${s.language}</td>
        <td>${s.status}</td>
        <td>${s.body}</td>
      </tr>`).join("");

      document.getElementById("tokenMsg").textContent = "Dashboard loaded successfully.";
      document.getElementById("tokenMsg").style.color = "#0b6e4f";
    } catch (e) {
      document.getElementById("tokenMsg").textContent = "Error: " + e.message;
      document.getElementById("tokenMsg").style.color = "#c0392b";
    }
  }

  async function createCommodity() {
    try {
      const payload = {
        slug: document.getElementById("newSlug").value.trim(),
        name_en: document.getElementById("newNameEn").value.trim(),
        name_local: document.getElementById("newNameLocal").value.trim(),
        unit: document.getElementById("newUnit").value.trim() || "bag",
        active: true
      };
      if (!payload.slug || !payload.name_en) throw new Error("Slug and English name are required.");
      await api("/admin/commodities", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      document.getElementById("commodityMsg").textContent = "Commodity added.";
      document.getElementById("commodityMsg").style.color = "#0b6e4f";
      document.getElementById("newSlug").value = "";
      document.getElementById("newNameEn").value = "";
      document.getElementById("newNameLocal").value = "";
      await loadAll();
    } catch (e) {
      document.getElementById("commodityMsg").textContent = "Error: " + e.message;
      document.getElementById("commodityMsg").style.color = "#c0392b";
    }
  }

  async function toggleCommodity(id, active) {
    try {
      await api(`/admin/commodities/${id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ active })
      });
      await loadAll();
    } catch (e) {
      alert("Error: " + e.message);
    }
  }

  async function addPrice() {
    try {
      const payload = {
        commodity_slug: document.getElementById("commodity").value,
        market: document.getElementById("market").value.trim(),
        price_ngn: parseInt(document.getElementById("price").value, 10),
        source: document.getElementById("source").value.trim() || "manual"
      };
      if (!payload.price_ngn) throw new Error("Enter a valid price.");
      await api("/admin/prices", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      document.getElementById("priceMsg").textContent = "Price saved!";
      document.getElementById("priceMsg").style.color = "#0b6e4f";
      document.getElementById("price").value = "";
      await loadAll();
    } catch (e) {
      document.getElementById("priceMsg").textContent = "Error: " + e.message;
      document.getElementById("priceMsg").style.color = "#c0392b";
    }
  }

  async function sendBroadcast() {
    try {
      const message = document.getElementById("broadcastMsgInput").value.trim();
      if (!message) throw new Error("Enter a broadcast message.");
      const payload = {
        message,
        language: document.getElementById("broadcastLang").value,
        registered_only: document.getElementById("broadcastRegistered").checked
      };
      const res = await api("/admin/broadcast", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(payload)
      });
      document.getElementById("broadcastResult").textContent =
        `Broadcast queued to ${res.queued_sms} user(s).`;
      document.getElementById("broadcastResult").style.color = "#0b6e4f";
      document.getElementById("broadcastMsgInput").value = "";
      await loadAll();
    } catch (e) {
      document.getElementById("broadcastResult").textContent = "Error: " + e.message;
      document.getElementById("broadcastResult").style.color = "#c0392b";
    }
  }

  function exportTableCSV(tableId, filename) {
    const table = document.getElementById(tableId);
    if (!table) { alert("Table not found."); return; }
    const rows = Array.from(table.querySelectorAll("tr"));
    const csv = rows.map(r =>
      Array.from(r.querySelectorAll("th,td"))
        .map(cell => `"${cell.textContent.replace(/"/g, '""')}"`)
        .join(",")
    ).join("\\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    a.click();
    URL.revokeObjectURL(url);
  }
</script>
</body>
</html>
"""