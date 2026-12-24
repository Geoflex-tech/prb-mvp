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
    <div id="usersSummary">Click "Save & Load Dashboard".</div>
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