from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.responses import HTMLResponse
from .db import init_db
from . import ussd, admin

@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    yield

app = FastAPI(title="PRB MVP", lifespan=lifespan)
app.include_router(ussd.router, tags=["ussd"])
app.include_router(admin.router)

@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/simulator", response_class=HTMLResponse)
def simulator_page():
    return 
"""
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
    <div class="hint">Flow: Dial → 1 → Send → 1 → Send</div>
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