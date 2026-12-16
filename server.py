<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ARRAN CONTROL CENTER</title>
<style>
body{
    background:#0b0f19;
    color:#e2e8f0;
    font-family:Segoe UI,sans-serif;
    display:flex;
    justify-content:center;
    align-items:center;
    min-height:100vh;
    margin:0;
    padding:16px;
    box-sizing:border-box;
}
.card{
    background:#131c31;
    border:1px solid #10b981;
    border-radius:16px;
    padding:24px;
    max-width:680px;
    width:100%;
}
h1{ color:#10b981; margin-top:0; }
.row{
    display:flex;
    justify-content:space-between;
    padding:10px 0;
    border-bottom:1px solid #334155;
}
.ok{ color:#22c55e; font-weight:bold; }
a{ color:#38bdf8; display:inline-block; margin:4px 8px 4px 0; text-decoration:none; }
.ai-box{
    margin-top:20px;
    padding-top:16px;
    border-top:1px solid #334155;
}
.ai-box h3{ margin:0 0 10px 0; color:#38bdf8; }
.ai-controls{ display:flex; gap:8px; margin-bottom:8px; flex-wrap:wrap; align-items:center; }
input, select, textarea{
    background:#0b0f19;
    color:#e2e8f0;
    border:1px solid #334155;
    border-radius:8px;
    padding:10px;
    font-family:inherit;
    font-size:14px;
}
input[type="text"], input[type="password"]{ flex:1; min-width:160px; }
input[type="file"]{ flex:1; min-width:180px; padding:8px; }
textarea{ width:100%; box-sizing:border-box; resize:vertical; min-height:70px; }
.btn-row{ display:flex; gap:8px; margin-top:8px; flex-wrap:wrap; }
button{
    background:#10b981;
    color:#0b0f19;
    border:none;
    border-radius:8px;
    padding:10px 16px;
    font-weight:bold;
    cursor:pointer;
}
button.sec{ background:#334155; color:#e2e8f0; }
button.sky{ background:#0284c7; color:#f8fafc; }
button.amber{ background:#f59e0b; color:#0b0f19; }
#ai-meta, #grid-meta{ font-size:13px; color:#94a3b8; margin-top:8px; }
#ai-reply, #grid-reply{
    margin-top:10px;
    background:#0b0f19;
    border:1px solid #1e293b;
    border-radius:8px;
    padding:12px;
    white-space:pre-wrap;
    font-size:14px;
    min-height:44px;
}
#phuket-live-box{
    margin-top:10px;
    background:#0b0f19;
    border:1px solid #334155;
    border-radius:8px;
    padding:10px;
    font-size:13px;
}
</style>
</head>
<body>
<div class="card">
<h1>🟢 ARRAN CONTROL CENTER</h1>
<div class="row"><span>เจ้าของ</span><strong>{{ status.owner }}</strong></div>
<div class="row"><span>ระบบหลัก</span><strong>{{ status.system }}</strong></div>
<div class="row"><span>สถานะ</span><span class="ok">ONLINE</span></div>
<div class="row"><span>Nodes</span><span class="ok">{{ nodes_count }}</span></div>
<br>
<a href="/health">/health</a>
<a href="/api/status">/api/status</a>
<a href="/api/nodes">/api/nodes</a>
<a href="/api/events">/api/events</a>
<a href="/api/youtube">/api/youtube</a>
<a href="/admin">/admin</a>
<a href="/admin/deep">/admin/deep</a>

<div class="ai-box">
  <h3>🏝️ PHUKET GRID COMMAND (H1 / H2 / H3)</h3>
  <div class="btn-row" style="margin-top:0; margin-bottom:10px;">
    <button type="button" class="sec" onclick="selectPhuketNode('phuket-h1', 'Guests: 4 · Power: 98% · Temp: 27°C · Villa Prime', true)">H1: Villa Prime</button>
    <button type="button" class="sec" onclick="selectPhuketNode('phuket-h2', 'Guests: 2 · Power: 100% · Temp: 26°C · Kata Cliff', true)">H2: Kata Cliff</button>
    <button type="button" class="sec" onclick="selectPhuketNode('phuket-h3', 'Guests: 6 · Power: 95% · Temp: 28°C · Rawai Base', true)">H3: Rawai Base</button>
  </div>
  <div class="ai-controls">
    <select id="grid-node" onchange="selectPhuketNode(this.value, '', true)">
      <option value="phuket-h1">phuket-h1 (Phuket Villa Prime)</option>
      <option value="phuket-h2">phuket-h2 (Kata Cliff House)</option>
      <option value="phuket-h3">phuket-h3 (Rawai Empire Base)</option>
    </select>
    <select id="grid-status">
      <option value="ONLINE">ONLINE</option>
      <option value="ALERT">ALERT</option>
      <option value="OFFLINE">OFFLINE</option>
    </select>
  </div>
  <div class="ai-controls">
    <input type="text" id="grid-note" placeholder="พิมพ์คำสั่งหรือหมายเหตุโหนดภูเก็ต เช่น Eco mode 26C">
    <button type="button" class="amber" onclick="sendGridCommand()">ส่งคำสั่งโหนดภูเก็ต</button>
  </div>
  <div class="btn-row">
    <button type="button" class="sky" onclick="fetchRecentEvents()">ดู Event ล่าสุด</button>
    <button type="button" class="sec" onclick="loadPhuketLiveStatus()">รีเฟรชสถานะ H1–H3</button>
    <button type="button" class="sec" onclick="quickFirePhuketStatus('ONLINE')">ยิง ONLINE</button>
    <button type="button" class="amber" onclick="quickFirePhuketStatus('ALERT')">ยิง ALERT</button>
    <button type="button" class="sec" onclick="quickFirePhuketStatus('OFFLINE')">ยิง OFFLINE</button>
  </div>
  <div id="grid-meta">สถานะคำสั่งโหนด: พร้อมใช้งาน</div>
  <div id="grid-reply">เลือกโหนด H1 / H2 / H3 แล้วกดส่งคำสั่งได้เลยครับ</div>
  <div id="phuket-live-box">กำลังโหลดสถานะสด H1 / H2 / H3...</div>
</div>

<div class="ai-box">
  <h3>🤖 ARAN AI ASSISTANT (GEMINI)</h3>
  <div class="ai-controls">
    <input type="password" id="api-key" placeholder="ใส่ X-API-Key ของระบบ">
    <select id="ai-model">
      <option value="gemini-3.5-flash-lite">gemini-3.5-flash-lite (แนะนำ / เร็ว)</option>
      <option value="gemini-3.5-flash">gemini-3.5-flash (มาตรฐาน)</option>
      <option value="gemini-3.5-pro">gemini-3.5-pro (วิเคราะห์ลึก)</option>
    </select>
  </div>
  <div class="ai-controls">
    <input type="text" id="store-name" placeholder="File Search Store (กดปุ่มสร้าง Store ด้านขวาได้เลย)">
    <button type="button" class="sky" onclick="createStore()">สร้าง Store</button>
  </div>
  <div class="ai-controls">
    <input type="file" id="store-file" accept=".txt,.md,.csv,.json,.pdf,.html,.log">
    <button type="button" class="sky" onclick="uploadToStore()">อัปโหลดเข้า Store</button>
  </div>
  <textarea id="ai-prompt" placeholder="พิมพ์คำสั่งหรือถามสถานะระบบ 14 โหนดได้เลย..."></textarea>
  <div class="btn-row">
    <button type="button" onclick="sendAi()">ส่งคำสั่ง Gemini</button>
    <button type="button" class="sec" onclick="checkAiStatus()">เช็กสถานะ / โควตา</button>
  </div>
  <div id="ai-meta">สถานะ AI: รอตรวจสอบ</div>
  <div id="ai-reply">พร้อมรับคำสั่งครับอารัญ</div>
</div>
</div>

<script>
const keyInput = document.getElementById("api-key");
const storeInput = document.getElementById("store-name");
if (keyInput) keyInput.value = localStorage.getItem("arran_api_key") || "";
if (storeInput) storeInput.value = localStorage.getItem("arran_gemini_store") || "";

if (keyInput) {
  keyInput.addEventListener("input", () => {
    localStorage.setItem("arran_api_key", keyInput.value.trim());
  });
}
if (storeInput) {
  storeInput.addEventListener("input", () => {
    localStorage.setItem("arran_gemini_store", storeInput.value.trim());
  });
}

const PHUKET_DEFAULT_NOTES = {
  "phuket-h1": "Guests: 4 · Power: 98% · Temp: 27°C · Villa Prime",
  "phuket-h2": "Guests: 2 · Power: 100% · Temp: 26°C · Kata Cliff",
  "phuket-h3": "Guests: 6 · Power: 95% · Temp: 28°C · Rawai Base"
};

function selectPhuketNode(nodeId, defaultNote, forceNote) {
  const presetNote = defaultNote || PHUKET_DEFAULT_NOTES[nodeId] || "";
  const nodeSel = document.getElementById("grid-node");
  const noteEl = document.getElementById("grid-note");
  const metaEl = document.getElementById("grid-meta");
  if (nodeSel) nodeSel.value = nodeId;
  if (noteEl && (forceNote || !noteEl.value.trim())) {
    noteEl.value = presetNote;
  }
  if (metaEl) {
    metaEl.textContent = "สถานะคำสั่งโหนด: เลือก " + nodeId + " พร้อมส่งคำสั่ง";
  }
}

async function sendGridCommand() {
  const nodeId = document.getElementById("grid-node")?.value || "phuket-h1";
  const statusVal = document.getElementById("grid-status")?.value || "ONLINE";
  const noteVal = document.getElementById("grid-note")?.value.trim() || "";
  const meta = document.getElementById("grid-meta");
  const reply = document.getElementById("grid-reply");

  if (!noteVal) {
    if (reply) reply.textContent = "กรุณาพิมพ์คำสั่งหรือหมายเหตุก่อนส่งคำสั่งโหนดภูเก็ตครับ";
    return;
  }

  if (meta) meta.textContent = "⏳ กำลังส่งคำสั่งไปที่ " + nodeId + "...";
  try {
    const res = await fetch("/api/grid-command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: nodeId, status: statusVal, note: noteVal })
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ ส่งคำสั่งไม่สำเร็จ: " + (data.error || res.status);
      if (reply) reply.textContent = JSON.stringify(data, null, 2);
      return;
    }
    if (meta) meta.textContent = "✅ อัปเดต " + nodeId + " เป็น " + statusVal + " เรียบร้อยแล้ว";
    if (reply) reply.textContent = JSON.stringify(data, null, 2);
    await loadPhuketLiveStatus();
  } catch (e) {
    if (meta) meta.textContent = "❌ เกิดข้อผิดพลาด: " + e;
    if (reply) reply.textContent = String(e);
  }
}

async function fetchRecentEvents() {
  const meta = document.getElementById("grid-meta");
  const reply = document.getElementById("grid-reply");
  if (meta) meta.textContent = "⏳ กำลังดึง Event ล่าสุดจาก /api/events...";
  try {
    const res = await fetch("/api/events");
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ ดึง Event ไม่สำเร็จ: " + (data.error || res.status);
      if (reply) reply.textContent = JSON.stringify(data, null, 2);
      return;
    }
    const events = Array.isArray(data.events) ? data.events.slice(0, 10) : [];
    if (meta) meta.textContent = `✅ โหลด Event ล่าสุดสำเร็จ (${events.length} รายการ)`;
    if (reply) {
      reply.textContent = events.length
        ? events.map(ev => `[${ev.created_at}] ${ev.node_id} · ${ev.event_type} · ${ev.detail}`).join("\n")
        : "ยังไม่มี Event ในระบบครับ";
    }
  } catch (e) {
    if (meta) meta.textContent = "❌ เกิดข้อผิดพลาด: " + e;
    if (reply) reply.textContent = String(e);
  }
}

async function loadPhuketLiveStatus() {
  const box = document.getElementById("phuket-live-box");
  if (!box) return;
  try {
    const res = await fetch("/api/nodes");
    const data = await res.json();
    if (!res.ok || !data.ok || !data.nodes) {
      box.textContent = "ไม่สามารถดึงสถานะโหนดจาก /api/nodes ได้";
      return;
    }
    const targetIds = ["phuket-h1", "phuket-h2", "phuket-h3"];
    box.innerHTML = targetIds.map((id) => {
      const node = data.nodes[id] || {};
      const st = node.status || "ONLINE";
      const note = node.note || "-";
      const color = st === "ONLINE" ? "#22c55e" : (st === "ALERT" ? "#f59e0b" : "#ef4444");
      return `<div style="padding:4px 0; border-bottom:1px solid #1e293b;">
        <strong>${id}</strong> · <span style="color:${color}; font-weight:bold;">${st}</span> · <span>${note}</span>
      </div>`;
    }).join("");
  } catch (err) {
    box.textContent = "โหลดสถานะโหนดไม่สำเร็จ: " + err;
  }
}

async function quickFirePhuketStatus(targetStatus) {
  const statusEl = document.getElementById("grid-status");
  if (statusEl) statusEl.value = targetStatus;
  await sendGridCommand();
}

async function createStore() {
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  const apiKey = keyInput?.value.trim() || "";
  if (!apiKey) {
    if (reply) reply.textContent = "กรุณาใส่ X-API-Key ก่อนสร้าง Store ครับ";
    return;
  }
  if (meta) meta.textContent = "⏳ กำลังสร้าง File Search Store (arran-knowledge-store)...";
  try {
    const res = await fetch("/api/ai/file-search/stores", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify({
        display_name: "arran-knowledge-store",
        embedding_model: "models/gemini-embedding-2"
      })
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ สร้าง Store ไม่สำเร็จ: " + (data.error || res.status);
      if (reply) reply.textContent = data.message || JSON.stringify(data, null, 2);
      return;
    }
    if (storeInput) storeInput.value = data.store_name || "";
    if (data.store_name) localStorage.setItem("arran_gemini_store", data.store_name);
    if (meta) meta.textContent = "✅ สร้างและผูก Store สำเร็จ: " + data.store_name;
    if (reply) reply.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    if (meta) meta.textContent = "❌ เกิดข้อผิดพลาด: " + e;
    if (reply) reply.textContent = String(e);
  }
}

async function uploadToStore() {
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  const apiKey = keyInput?.value.trim() || "";
  const storeName = storeInput?.value.trim() || "";
  const fileEl = document.getElementById("store-file");
  if (!apiKey || !storeName) {
    if (reply) reply.textContent = "กรุณาใส่ X-API-Key และชื่อ Store ก่อนอัปโหลดไฟล์ครับ";
    return;
  }
  if (!fileEl?.files || !fileEl.files[0]) {
    if (reply) reply.textContent = "กรุณาเลือกไฟล์ก่อนกดอัปโหลดครับ";
    return;
  }
  const formData = new FormData();
  formData.append("store_name", storeName);
  formData.append("file", fileEl.files[0]);
  formData.append("category", "arran-system");

  if (meta) meta.textContent = "⏳ กำลังอัปโหลดและจัดทำดัชนีไฟล์...";
  try {
    const res = await fetch("/api/ai/file-search/upload", {
      method: "POST",
      headers: { "X-API-Key": apiKey },
      body: formData
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ อัปโหลดไม่สำเร็จ: " + (data.error || res.status);
      if (reply) reply.textContent = data.message || JSON.stringify(data, null, 2);
      return;
    }
    if (meta) meta.textContent = "✅ อัปโหลดไฟล์เข้า Store เรียบร้อยแล้ว";
    if (reply) reply.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    if (meta) meta.textContent = "❌ เกิดข้อผิดพลาด: " + e;
    if (reply) reply.textContent = String(e);
  }
}

async function checkAiStatus() {
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  if (meta) meta.textContent = "กำลังตรวจสอบสถานะ AI...";
  try {
    const res = await fetch("/api/ai/status", {
      headers: { "X-API-Key": keyInput?.value.trim() || "" }
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ ตรวจสอบไม่สำเร็จ: " + (data.error || res.status);
      return;
    }
    const gemModel = data.default_gemini_model || "gemini-3.5-flash-lite";
    if (meta) {
      meta.textContent = `✅ Gemini Key: ${data.has_gemini_key ? "YES" : "NO"} | รุ่นเริ่มต้น: ${gemModel} | โควตาวันนี้: ${data.daily_used}/${data.daily_limit}`;
    }
    if (reply) reply.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    if (meta) meta.textContent = "❌ เชื่อมต่อไม่ได้: " + e;
    if (reply) reply.textContent = String(e);
  }
}

async function sendAi() {
  const prompt = document.getElementById("ai-prompt")?.value.trim() || "";
  const model = document.getElementById("ai-model")?.value || "gemini-3.5-flash-lite";
  const storeName = storeInput?.value.trim() || "";
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  if (!prompt) {
    if (reply) reply.textContent = "กรุณาพิมพ์ข้อความก่อนกดส่งครับ";
    return;
  }
  if (reply) reply.textContent = "⏳ กำลังส่งคำสั่งไปที่ Gemini...";
  try {
    const payload = {
      message: prompt,
      model: model,
      gemini_model: model,
      provider: "gemini",
      include_nodes: true
    };
    if (storeName) {
      payload.store_name = storeName;
      payload.store_names = [storeName];
    }

    const res = await fetch("/api/ai/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": keyInput?.value.trim() || ""
      },
      body: JSON.stringify(payload)
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      if (meta) meta.textContent = "⚠️ แจ้งเตือน: " + (data.error || res.status);
      if (reply) reply.textContent = data.message || JSON.stringify(data, null, 2);
      return;
    }
    const usedModel = data.model || data.gemini_model || model;
    if (meta) {
      meta.textContent = `✅ รุ่น: ${usedModel} | โควตาวันนี้: ${data.daily_used ?? "-"}/${data.daily_limit ?? "-"}`;
    }
    if (reply) {
      reply.textContent = data.reply || data.answer || data.text || JSON.stringify(data, null, 2);
    }
  } catch (e) {
    if (reply) reply.textContent = "❌ เกิดข้อผิดพลาด: " + e;
  }
}

document.addEventListener("DOMContentLoaded", () => {
  selectPhuketNode("phuket-h1", PHUKET_DEFAULT_NOTES["phuket-h1"], false);
  loadPhuketLiveStatus();
});
</script>
</body>
</html>
