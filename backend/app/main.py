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
  <title>PRB USSD Simulator</title>
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <style>
    body { font-family: Arial, sans-serif; background: #1e1e2f; color: #fff; display: flex; justify-content: center; padding: 30px; }
    .phone { background: #2a2a40; width: 340px; border-radius: 28px; padding: 20px; box-shadow: 0 10px 30px rgba(0,0,0,.5); }
    .screen { background: #e8f0e8; color: #111; min-height: 150px; border-radius: 10px; padding: 14px; font-family: monospace; font-size: 14px; white-space: pre-wrap; margin-bottom: 14px; }
    .row { display: flex; gap: 8px; margin-bottom: 10px; }
    input { flex: 1; padding: 10px; border-radius: 8px; border: none; font-size: 15px; }
    button { padding: 10px 14px; border-radius: 8px; border: none; cursor: pointer; font-weight: bold; }
    .dial { background: #25d366; color: #000; }
    .send { background: #f5a623; color: #000; }
    .end { background: #e74c3c; color: #fff; }
    .keypad { display: grid; grid-template-columns: repeat(3, 1fr); gap: 8px; margin-top: 10px; }
    .keypad button { background: #3d3d5c; color: #fff; padding: 14px; font-size: 16px; }
    .hint { font-size: 12px; color: #aaa; margin-top: 8px; }
  </style>
</head>
<body>
  <div class="phone">
    <h3 style="margin-top:0;text-align:center;">PRB USSD Phone</h3>
    <div id="screen" class="screen">Enter phone number and press Dial</div>
    <div class="row">
      <input id="phone" value="+2348000000001" placeholder="Phone number" />
    </div>
    <div class="row">
      <input id="input" placeholder="Type choice e.g. 1 then Send" />
      <button class="send" onclick="sendStep()">Send</button>
    </div>
    <div class="row">
      <button class="dial" onclick="dial()">Dial *384*1234#</button>
      <button class="end" onclick="endSession()">End</button>
    </div>
    <div class="keypad">
      <button onclick="press('1')">1</button>
      <button onclick="press('2')">2</button>
      <button onclick="press('3')">3</button>
      <button onclick="press('4')">4</button>
      <button onclick="press('5')">5</button>
      <button onclick="press('6')">6</button>
      <button onclick="press('7')">7</button>
      <button onclick="press('8')">8</button>
      <button onclick="press('9')">9</button>
      <button onclick="press('*')">*</button>
      <button onclick="press('0')">0</button>
      <button onclick="press('#')">#</button>
    </div>
    <div class="hint">USSD: Dial -> 1 -> Send -> 1 -> Send | Weather: 2 | Register: 3 (1 En, 2 Ha, 3 Cancel)</div>
  </div>

<script>
  let sessionId = "local-" + Date.now();
  let steps = [];
  let active = false;

  function press(v) {
    document.getElementById("input").value += v;
  }

  function show(msg) {
    document.getElementById("screen").textContent = msg;
  }

  async function callUssd(text) {
    const phone = document.getElementById("phone").value;
    const body = new URLSearchParams({
      sessionId: sessionId,
      serviceCode: "*384*1234#",
      phoneNumber: phone,
      text: text
    });
    const res = await fetch("/ussd", { method: "POST", body });
    return await res.text();
  }

  async function dial() {
    sessionId = "local-" + Date.now();
    steps = [];
    active = true;
    const reply = await callUssd("");
    show(reply);
  }

  async function sendStep() {
    if (!active) { show("Press Dial first."); return; }
    const val = document.getElementById("input").value.trim();
    if (!val) return;
    steps.push(val);
    document.getElementById("input").value = "";
    const reply = await callUssd(steps.join("*"));
    show(reply);
    if (reply.startsWith("END")) active = false;
  }

  function endSession() {
    active = false;
    steps = [];
    show("Session ended.");
    document.getElementById("input").value = "";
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
    body { font-family: Arial, sans-serif; background: #f4f6f8; color: #222; margin: 0; padding: 24px; }
    .wrap { max-width: 980px; margin: 0 auto; }
    .card { background: #fff; border-radius: 12px; padding: 20px; box-shadow: 0 2px 10px rgba(0,0,0,.08); margin-bottom: 18px; }
    h1, h2 { margin-top: 0; }
    input, select, button { padding: 10px; border-radius: 8px; border: 1px solid #ccc; font-size: 14px; }
    button { background: #0b6e4f; color: #fff; border: none; cursor: pointer; font-weight: bold; }
    table { width: 100%; border-collapse: collapse; margin-top: 10px; font-size: 14px; }
    th, td { text-align: left; padding: 8px; border-bottom: 1px solid #eee; }
    .row { display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 10px; }
    .msg { font-weight: bold; color: #0b6e4f; margin-top: 8px; }
  </style>
</head>
<body>
<div class="wrap">
  <h1>Plateau Rural Bridge - Admin Dashboard</h1>

  <div class="card">
    <h2>1. Admin Token</h2>
    <div class="row">
      <input id="token" value="change-me-please" style="width:260px;" />
      <button onclick="loadAll()">Load / Refresh Data</button>
    </div>
    <div id="tokenMsg" class="msg"></div>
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
    <table>
      <thead><tr><th>Commodity</th><th>Market</th><th>Price (NGN)</th><th>Source</th><th>Updated</th></tr></thead>
      <tbody id="pricesBody"></tbody>
    </table>
  </div>

  <div class="card">
    <h2>4. Users Summary</h2>
    <div id="usersSummary">Click "Load / Refresh Data".</div>
  </div>

  <div class="card">
    <h2>5. SMS Logs (Latest 20)</h2>
    <table>
      <thead><tr><th>Time</th><th>Phone</th><th>Dir</th><th>Lang</th><th>Status</th><th>Body</th></tr></thead>
      <tbody id="smsBody"></tbody>
    </table>
  </div>
</div>

<script>
  let commodities = [];

  async function api(path, opts = {}) {
    const token = document.getElementById("token").value.trim();
    opts.headers = Object.assign({}, opts.headers, { "X-Admin-Token": token });
    const res = await fetch(path, opts);
    if (!res.ok) throw new Error(await res.text());
    return await res.json();
  }

  async function loadAll() {
    try {
      commodities = await api("/admin/commodities");
      const sel = document.getElementById("commodity");
      sel.innerHTML = commodities.map(c => `<option value="${c.slug}">${c.name_en} (${c.unit})</option>`).join("");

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
        `<table><thead><tr><th>Phone</th><th>Language</th><th>Registered</th><th>First Seen</th></tr></thead><tbody>` +
        users.users.map(u => `<tr><td>${u.phone}</td><td>${u.language}</td><td>${u.registered ? "Yes" : "No"}</td><td>${new Date(u.registered_at).toLocaleString()}</td></tr>`).join("") +
        `</tbody></table>`;

      const smsLogs = await api("/sms/logs");
      document.getElementById("smsBody").innerHTML = smsLogs.slice(0, 20).map(s => `<tr>
        <td>${new Date(s.created_at).toLocaleString()}</td>
        <td>${s.phone}</td>
        <td>${s.direction}</td>
        <td>${s.language}</td>
        <td>${s.status}</td>
        <td>${s.body}</td>
      </tr>`).join("");

      document.getElementById("tokenMsg").textContent = "Loaded successfully.";
      document.getElementById("tokenMsg").style.color = "#0b6e4f";
    } catch (e) {
      document.getElementById("tokenMsg").textContent = "Error: " + e.message;
      document.getElementById("tokenMsg").style.color = "#c0392b";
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
</script>
</body>
</html>
"""