HOME_HTML = """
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
    max-width:640px;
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
.ai-controls{ display:flex; gap:8px; margin-bottom:8px; flex-wrap:wrap; }
input, select, textarea{
    background:#0b0f19;
    color:#e2e8f0;
    border:1px solid #334155;
    border-radius:8px;
    padding:10px;
    font-family:inherit;
    font-size:14px;
}
input{ flex:1; min-width:160px; }
textarea{ width:100%; box-sizing:border-box; resize:vertical; min-height:70px; }
.btn-row{ display:flex; gap:8px; margin-top:8px; }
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
#ai-meta{ font-size:13px; color:#94a3b8; margin-top:8px; }
#ai-reply{
    margin-top:10px;
    background:#0b0f19;
    border:1px solid #1e293b;
    border-radius:8px;
    padding:12px;
    white-space:pre-wrap;
    font-size:14px;
    min-height:44px;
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
  <h3>🤖 ARAN AI ASSISTANT</h3>
  <div class="ai-controls">
    <input type="password" id="api-key" placeholder="ใส่ X-API-Key ของระบบ">
    <select id="ai-model">
      <option value="gpt-6.2-sol">gpt-6.2-sol (แนะนำ)</option>
      <option value="gpt-6-luna">gpt-6-luna (ประหยัด)</option>
      <option value="gpt-6.1-terra">gpt-6.1-terra</option>
      <option value="gpt-6.3-astra">gpt-6.3-astra</option>
    </select>
  </div>
  <textarea id="ai-prompt" placeholder="พิมพ์คำสั่งหรือถามสถานะระบบ 14 โหนดได้เลย..."></textarea>
  <div class="btn-row">
    <button onclick="sendAi()">ส่งคำสั่ง AI</button>
    <button class="sec" onclick="checkAiStatus()">เช็กสถานะ / โควตา</button>
  </div>
  <div id="ai-meta">สถานะ AI: รอตรวจสอบ</div>
  <div id="ai-reply">พร้อมรับคำสั่งครับอารัญ</div>
</div>
</div>

<script>
const keyInput = document.getElementById("api-key");
keyInput.value = localStorage.getItem("arran_api_key") || "";
keyInput.addEventListener("input", () => {
  localStorage.setItem("arran_api_key", keyInput.value.trim());
});

async function checkAiStatus() {
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  meta.textContent = "กำลังตรวจสอบสถานะ AI...";
  try {
    const res = await fetch("/api/ai/status", {
      headers: { "X-API-Key": keyInput.value.trim() }
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      meta.textContent = "⚠️ ตรวจสอบไม่สำเร็จ: " + (data.error || res.status);
      return;
    }
    meta.textContent = `✅ คีย์พร้อม: ${data.has_openai_key ? "YES" : "NO"} | รุ่น: ${data.default_model} | โควตาวันนี้: ${data.daily_used}/${data.daily_limit}`;
    reply.textContent = JSON.stringify(data, null, 2);
  } catch (e) {
    meta.textContent = "❌ เชื่อมต่อไม่ได้: " + e;
  }
}

async function sendAi() {
  const prompt = document.getElementById("ai-prompt").value.trim();
  const model = document.getElementById("ai-model").value;
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  if (!prompt) {
    reply.textContent = "กรุณาพิมพ์ข้อความก่อนกดส่งครับ";
    return;
  }
  reply.textContent = "⏳ กำลังประมวลผล...";
  try {
    const res = await fetch("/api/ai/chat", {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        "X-API-Key": keyInput.value.trim()
      },
      body: JSON.stringify({ message: prompt, model: model, include_nodes: true })
    });
    const data = await res.json();
    if (!res.ok || !data.ok) {
      meta.textContent = "⚠️ แจ้งเตือน: " + (data.error || res.status);
      reply.textContent = data.message || JSON.stringify(data, null, 2);
      return;
    }
    meta.textContent = `✅ รุ่น: ${data.model} | โควตาวันนี้: ${data.daily_used}/${data.daily_limit}`;
    reply.textContent = data.reply || "(ไม่มีข้อความตอบกลับ)";
  } catch (e) {
    reply.textContent = "❌ เกิดข้อผิดพลาด: " + e;
  }
}
</script>
</body>
</html>
"""
