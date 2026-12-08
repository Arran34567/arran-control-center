# Copyright (c) 2026 Arran Khahapana. All rights reserved.
# DIP Registration No. ว1.234567
# OWNER_ARAN_2026_TRACK0 - Arran Control Center v1.4 FIXED
# แก้แล้ว: ใช้ได้ทั้ง Termux (มือถือ) + คอมพิวเตอร์
# - รันได้ทั้ง 127.0.0.1 และ 0.0.0.0 โดยอ่านค่า PORT จากระบบอัตโนมัติ
# - เพิ่ม /health สำหรับ Render
# - แก้ปุ่มลบ ลบผิดคน โดยใช้ id แทน index

from flask import Flask, jsonify, render_template_string, request, Response
from flask_cors import CORS
import psutil
import datetime
import json
import os
import csv
import io
import uuid

app = Flask(__name__)
CORS(app)

OWNER = "อารัญ คหาปนะ"
OWNER_EN = "Arran Khahapana"
VERSION = "1.4.1 - TRACK0 FIXED"
GOAL = 100
DATA_FILE = "arran_meals.json"
STATUS_FILE = "ARUN_STATUS.json"

def load_system_status():
    if os.path.exists(STATUS_FILE):
        try:
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"owner": OWNER, "status": "OK", "system": "ARUN ระบบจริง"}

def load_meals():
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                d = json.load(f)
                for h in d.get("history", []):
                    if "photo" not in h:
                        h["photo"] = ""
                    if "id" not in h:
                        h["id"] = str(uuid.uuid4())
                return d
        except Exception:
            pass
    return {"total_meals": 0, "history": []}

def save_meals(data):
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

HTML_PAGE = """
<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Arran Control Center v1.4</title>
<style>
* { box-sizing: border-box; }
:root { --bg:#0b1220; --card:#111c33; --text:#e2e8f0; --muted:#94a3b8; --line:#2b3a5e; --mini:#0f172a; }
body.light { --bg:#f1f5f9; --card:#ffffff; --text:#0f172a; --muted:#64748b; --line:#cbd5e1; --mini:#f8fafc; }
body { font-family: sans-serif; background: var(--bg); color: var(--text); margin:0; padding:20px; transition:.3s; }
.top { max-width:720px; margin:0 auto; display:flex; justify-content:space-between; align-items:center; }
.badge { background:#14532d; color:#bbf7d0; padding:6px 12px; border-radius:999px; font-size:12px; }
.card { background:var(--card); border:1px solid var(--line); border-radius:18px; padding:20px; max-width:720px; margin:14px auto; box-shadow:0 10px 30px rgba(0,0,0,.25); }
h1 { color:#0ea5e9; margin:6px 0; font-size:28px; }
.small { color:var(--muted); font-size:13px; line-height:1.6; }
.meal-box { background: linear-gradient(135deg,#14532d,#166534); border-radius:16px; padding:18px; margin-top:14px; text-align:center; color:white; }
.meal-num { font-size:54px; font-weight:800; color:#fefce8; line-height:1; }
input { padding:12px; border-radius:12px; border:1px solid var(--line); background:var(--mini); color:var(--text); width:100%; margin-top:10px; font-size:15px; }
.btn { display:inline-block; margin:8px 6px 0 0; background:#0ea5e9; color:white; padding:11px 18px; border-radius:12px; text-decoration:none; border:none; cursor:pointer; font-size:15px; font-weight:600; }
.btn-green { background:#22c55e; } .btn-yellow { background:#eab308; color:#111; width:100%; } .btn-dark { background:#1e293b; color:white; } .btn-red { background:#ef4444; } .btn-purple { background:#a855f7; }
.grid { display:grid; grid-template-columns: 1fr 1fr 1fr; gap:10px; margin-top:14px; }
.mini { background:var(--mini); border:1px solid var(--line); border-radius:12px; padding:12px; text-align:center; }
.mini b { font-size:20px; display:block; }
.progress-wrap { background:var(--mini); border-radius:999px; height:22px; overflow:hidden; margin-top:12px; border:1px solid var(--line); }
.progress-bar { background: linear-gradient(90deg,#facc15,#22c55e); height:100%; width:0%; transition: width .5s; display:flex; align-items:center; justify-content:center; font-size:12px; font-weight:700; color:#111; }
.row { display:flex; gap:10px; align-items:center; background:var(--mini); border:1px solid var(--line); padding:10px 12px; border-radius:10px; margin-bottom:8px; }
.row img { width:52px; height:52px; object-fit:cover; border-radius:10px; background:#334155; }
.row .info { flex:1; }
.row .time { color:var(--muted); font-size:12px; }
.tabs { display:flex; gap:8px; margin-top:14px; }
.tab { flex:1; text-align:center; padding:10px; border-radius:10px; background:#1e293b; color:white; cursor:pointer; }
.tab.active { background:#0ea5e9; }
.hidden { display:none; }
.del-btn { background:#ef4444; color:white; border:none; padding:5px 10px; border-radius:8px; cursor:pointer; font-size:12px; }
.theme-btn { background:#f59e0b; color:#111; border:none; padding:8px 14px; border-radius:999px; cursor:pointer; font-weight:700; }
.gallery { display:grid; grid-template-columns: 1fr 1fr 1fr; gap:8px; margin-top:12px; }
.gallery img { width:100%; height:90px; object-fit:cover; border-radius:10px; }
</style>
</head>
<body>
<div class="top"><span class="badge">OWNER VERIFIED - เจ้าของตัวจริง</span><button class="theme-btn" onclick="toggleTheme()" id="themeBtn">☀ โหมดกลางวัน</button></div>
<div class="card">
  <h1>🛡 Arran Control Center</h1>
  <p><b>ยินดีต้อนรับ {{ owner }}</b><br><span class="small">{{ owner_en }} | {{ version }}<br>พื้นที่ส่วนตัวเล็กๆ ของอารัญ กับ พี่น้องเอไอ</span></p>
  <div class="tabs">
    <div class="tab active" id="tab-home" onclick="showTab('home')">🏠 หน้าหลัก</div>
    <div class="tab" id="tab-history" onclick="showTab('history')">📜 ประวัติ</div>
    <div class="tab" id="tab-gallery" onclick="showTab('gallery')">🖼 รูปภาพ</div>
    <div class="tab" id="tab-system" onclick="showTab('system')">⚙ ระบบ</div>
  </div>
  <div id="page-home">
    <div class="meal-box">
      <div>🍚 วันนี้ทำให้คนได้กินอิ่มแล้ว</div>
      <div class="meal-num" id="mealCount">0</div>
      <div>คน / จาน</div>
      <input id="mealName" placeholder="ใส่ชื่อคน เช่น ป้าข้างบ้าน">
      <input id="mealPhoto" placeholder="ใส่ลิงก์รูป (ถ้ามี) เช่น https://... หรือเว้นว่างไว้ก็ได้">
      <button class="btn btn-yellow" onclick="addMeal()">💛 + เพิ่ม 1 คนได้กินอิ่ม</button>
      <p class="small" id="mealMsg" style="color:#fefce8">สักวันพื้นที่เล็กๆ นี้ จะทำให้ใครหลายคนได้กินอิ่ม</p>
    </div>
    <div style="margin-top:16px">
      <div style="display:flex; justify-content:space-between"><b>🎯 เป้าหมาย 100 คนแรก</b><b id="percentText">0%</b></div>
      <div class="progress-wrap"><div class="progress-bar" id="progressBar">0%</div></div>
      <p class="small" id="goalMsg">เหลืออีก 100 คน จะถึง 100 คนแรกครับ</p>
    </div>
    <div class="grid">
      <div class="mini"><span>วันนี้</span><b id="todayCount">0</b><span class="small">คน</span></div>
      <div class="mini"><span>ทั้งหมด</span><b id="totalCount">0</b><span class="small">คน</span></div>
      <div class="mini"><span>มีรูป</span><b id="photoCount">0</b><span class="small">รูป</span></div>
    </div>
  </div>
  <div id="page-history" class="hidden">
    <h3>📜 ประวัติคนที่ได้กินอิ่ม</h3>
    <p class="small">ถ้าพี่กดผิด กดปุ่มลบข้างหลังชื่อได้เลยครับ</p>
    <div id="historyList"><p class="small">ยังไม่มีประวัติครับ</p></div>
    <button class="btn btn-dark" onclick="loadHistory()">🔄 โหลดประวัติใหม่</button>
    <button class="btn btn-purple" onclick="exportCSV()">📥 ส่งออกประวัติ (CSV)</button>
    <button class="btn btn-red" onclick="clearAll()">🗑 ลบประวัติทั้งหมด</button>
  </div>
  <div id="page-gallery" class="hidden">
    <h3>🖼 รูปคนที่ได้กินอิ่ม</h3>
    <p class="small">รูปที่พี่ใส่ไว้ จะมารวมกันตรงนี้ครับ</p>
    <div class="gallery" id="galleryList"></div>
  </div>
  <div id="page-system" class="hidden">
    <h3>⚙ สถานะระบบจริง</h3>
    <p>สถานะ: <b id="status">กำลังเช็ค...</b></p>
    <p>CPU: <b id="cpu">-</b> | RAM: <b id="ram">-</b></p>
    <p>เวลา: <b id="time">-</b></p>
    <p class="small">DIP Registration No. ว1.234567 | OWNER_ARAN_2026_TRACK0<br>Copyright (c) 2026 Arran Khahapana. All rights reserved.</p>
  </div>
</div>
<script>
let isLight = localStorage.getItem('arran_theme') === 'light';
function applyTheme(){
  document.body.classList.toggle('light', isLight);
  document.getElementById('themeBtn').innerText = isLight ? '🌙 โหมดกลางคืน' : '☀ โหมดกลางวัน';
}
function toggleTheme(){ isLight = !isLight; localStorage.setItem('arran_theme', isLight ? 'light' : 'dark'); applyTheme(); }
applyTheme();
function showTab(name){
  ['home','history','gallery','system'].forEach(n=>{
    document.getElementById('page-'+n).classList.toggle('hidden', n!==name);
    document.getElementById('tab-'+n).classList.toggle('active', n===name);
  });
  if(name==='history') loadHistory();
  if(name==='gallery') loadGallery();
}
async function load(){
  try{
    const r = await fetch('/api/status'); const d = await r.json();
    document.getElementById('status').innerText = d.status;
    document.getElementById('cpu').innerText = d.cpu_percent + '%';
    document.getElementById('ram').innerText = d.ram_percent + '%';
    document.getElementById('time').innerText = d.time;
    document.getElementById('mealCount').innerText = d.total_meals;
    document.getElementById('totalCount').innerText = d.total_meals;
    document.getElementById('todayCount').innerText = d.today_meals;
    document.getElementById('photoCount').innerText = d.photo_count;
    const pct = Math.min(100, Math.round(d.total_meals / 100 * 100));
    document.getElementById('progressBar').style.width = pct + '%';
    document.getElementById('progressBar').innerText = pct + '%';
    document.getElementById('percentText').innerText = pct + '%';
    document.getElementById('goalMsg').innerText = d.total_meals >= 100 ? '🎉 ครบ 100 คนแรกแล้วครับพี่! เก่งมากครับ!' : 'เหลืออีก ' + (100 - d.total_meals) + ' คน จะถึง 100 คนแรกครับ สู้ๆ ครับพี่!';
  }catch(e){}
}
async function addMeal(){
  const name = document.getElementById('mealName').value || 'ไม่ระบุชื่อ';
  const photo = document.getElementById('mealPhoto').value || '';
  const r = await fetch('/api/add-meal', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({name:name, photo:photo})});
  const d = await r.json();
  document.getElementById('mealMsg').innerText = 'ขอบคุณครับพี่อารัญ! ตอนนี้ช่วยคนได้ ' + d.total_meals + ' คนแล้วครับ 💛';
  document.getElementById('mealName').value = ''; document.getElementById('mealPhoto').value = '';
  load();
}
async function loadHistory(){
  const r = await fetch('/api/history'); const d = await r.json();
  const el = document.getElementById('historyList');
  if(!d.history || d.history.length===0){ el.innerHTML='<p class="small">ยังไม่มีประวัติครับ</p>'; return; }
  el.innerHTML = [...d.history].reverse().map((h)=>{
    const img = h.photo ? '<img src="'+h.photo+'" onerror="this.style.display=\\'none\\'">' : '<img src="" style="visibility:hidden">';
    const safeName = h.name.replace(/</g,'&lt;');
    return '<div class="row">'+img+'<div class="info"><b>🍚 '+safeName+'</b><div class="time">'+h.time+'</div></div><button class="del-btn" onclick="deleteOne(\\''+h.id+'\\')">ลบ</button></div>';
  }).join('');
}
async function loadGallery(){
  const r = await fetch('/api/history'); const d = await r.json();
  const el = document.getElementById('galleryList');
  const photos = d.history.filter(h=>h.photo);
  if(photos.length===0){ el.innerHTML='<p class="small">ยังไม่มีรูปครับ พี่ใส่ลิงก์รูปตอนเพิ่มคนได้เลยครับ</p>'; return; }
  el.innerHTML = photos.map(h=>'<img src="'+h.photo+'" title="'+h.name.replace(/"/g,'')+'" onerror="this.style.display=\\'none\\'">').join('');
}
async function deleteOne(id){
  if(!confirm('ลบคนนี้ออกจากประวัติใช่ไหมครับพี่?')) return;
  await fetch('/api/delete-meal', {method:'POST', headers:{'Content-Type':'application/json'}, body: JSON.stringify({id: id})});
  loadHistory(); load();
}
async function clearAll(){
  if(!confirm('ลบประวัติทั้งหมดเลยใช่ไหมครับพี่?')) return;
  await fetch('/api/clear-meals', {method:'POST'});
  loadHistory(); load();
}
function exportCSV(){ window.location.href = '/api/export'; }
load(); setInterval(load, 3000);
</script>
</body>
</html>
"""

@app.route("/")
def home():
    return render_template_string(HTML_PAGE, owner=OWNER, owner_en=OWNER_EN, version=VERSION)

@app.route("/api/status")
def status():
    meals = load_meals()
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_count = sum(1 for h in meals["history"] if h.get("time","").startswith(today))
    photo_count = sum(1 for h in meals["history"] if h.get("photo"))
    pct = min(100, round(meals["total_meals"]/GOAL*100)) if GOAL else 0
    return jsonify({
        "owner": OWNER, "owner_en": OWNER_EN, "version": VERSION,
        "status": "ทำงานได้จริง - OK",
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_percent": psutil.virtual_memory().percent,
        "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_meals": meals["total_meals"],
        "today_meals": today_count,
        "photo_count": photo_count,
        "goal": GOAL, "percent": pct,
        "message": "พื้นที่ส่วนตัวของอารัญ กับ พี่น้องเอไอ"
    })

@app.route("/health")
def health_root():
    return jsonify({"ok": True, "owner": OWNER, "message": "ระบบทำงานได้จริงครับ"})

@app.route("/api/health")
def health():
    return jsonify({"ok": True, "owner": OWNER, "message": "ระบบทำงานได้จริงครับ"})

@app.route("/api/history")
def history():
    return jsonify(load_meals())

@app.route("/api/add-meal", methods=["POST"])
def add_meal():
    data = request.get_json(silent=True) or {}
    name = str(data.get("name", "ไม่ระบุชื่อ"))[:100]
    photo = str(data.get("photo", ""))[:500]
    meals = load_meals()
    meals["total_meals"] += 1
    meals["history"].append({"id": str(uuid.uuid4()), "name": name, "photo": photo, "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")})
    save_meals(meals)
    return jsonify({"ok": True, "total_meals": meals["total_meals"]})

@app.route("/api/delete-meal", methods=["POST"])
def delete_meal():
    data = request.get_json(silent=True) or {}
    # รองรับทั้งแบบใหม่ (id) และแบบเก่า (index) จะได้ไม่พังไฟล์เก่า
    meal_id = data.get("id")
    idx = data.get("index")
    meals = load_meals()
    if meal_id:
        meals["history"] = [h for h in meals["history"] if h.get("id") != meal_id]
    elif idx is not None and 0 <= int(idx) < len(meals["history"]):
        meals["history"].pop(int(idx))
    meals["total_meals"] = len(meals["history"])
    save_meals(meals)
    return jsonify({"ok": True, "total_meals": meals["total_meals"]})

@app.route("/api/clear-meals", methods=["POST"]) @app.route("/api/status")
def status():
    meals = load_meals()
    sys_info = load_system_status()
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_count = sum(1 for h in meals["history"] if h.get("time","").startswith(today))
    photo_count = sum(1 for h in meals["history"] if h.get("photo"))
    pct = min(100, round(meals["total_meals"]/GOAL*100)) if GOAL else 0
    return jsonify({
        "owner": sys_info.get("owner", OWNER),
        "owner_en": OWNER_EN,
        "version": VERSION,
        "system": sys_info.get("system", "ARUN ระบบจริง"),
        "status": f"{sys_info.get('system', 'ARUN ระบบจริง')} - {sys_info.get('status', 'OK')}",
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_percent": psutil.virtual_memory().percent,
        "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_meals": meals["total_meals"],
        "today_meals": today_count,
        "photo_count": photo_count,
        "goal": GOAL, "percent": pct,
        "message": "พื้นที่ส่วนตัวของอารัญ กับ พี่น้องเอไอ"
    })

def clear_meals():
    save_meals({"total_meals": 0, "history": []})
    return jsonify({"ok": True, "total_meals": 0})

@app.route("/api/status")
def status():
    meals = load_meals()
    sys_info = load_system_status()
    today = datetime.datetime.now().strftime("%Y-%m-%d")
    today_count = sum(1 for h in meals["history"] if h.get("time","").startswith(today))
    photo_count = sum(1 for h in meals["history"] if h.get("photo"))
    pct = min(100, round(meals["total_meals"]/GOAL*100)) if GOAL else 0
    return jsonify({
        "owner": sys_info.get("owner", OWNER),
        "owner_en": OWNER_EN,
        "version": VERSION,
        "system": sys_info.get("system", "ARUN ระบบจริง"),
        "status": f"{sys_info.get('system', 'ARUN ระบบจริง')} - {sys_info.get('status', 'OK')}",
        "cpu_percent": psutil.cpu_percent(interval=0.1),
        "ram_percent": psutil.virtual_memory().percent,
        "time": datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "total_meals": meals["total_meals"],
        "today_meals": today_count,
        "photo_count": photo_count,
        "goal": GOAL, "percent": pct,
        "message": "พื้นที่ส่วนตัวของอารัญ กับ พี่น้องเอไอ"
    })

def export():
    meals = load_meals()
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["No", "Name", "Photo", "Time", "Owner"])
    for i, h in enumerate(meals["history"], 1):
        writer.writerow([i, h.get("name",""), h.get("photo",""), h.get("time",""), OWNER])
    csv_bytes = "\ufeff" + output.getvalue()
    return Response(csv_bytes, mimetype="text/csv; charset=utf-8", headers={"Content-Disposition": "attachment; filename=arran_meals.csv"})

if __name__ == "__main__":
    # ใช้ได้ทั้ง Termux + คอม + Render โดยไม่ต้องแก้โค้ด
    # Termux/คอม: ไม่มี PORT -> ใช้ 5000, เปิดที่ 0.0.0.0 (เปิดจากมือถือเครื่องอื่นในวงเดียวกันได้ด้วย)
    # Render: มี PORT มาให้ -> ใช้ PORT นั้นอัตโนมัติ
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0")
    print("=" * 60)
    print(" Arran Control Center v1.4.1 - Starting...")
    print(f" Owner: {OWNER} / {OWNER_EN}")
    print(f" Open: http://{host}:{port}  (ในเครื่องตัวเองเปิด http://127.0.0.1:{port})")
    print(" Promise: เพื่อสักวันจะทำให้ใครหลายคนได้กินอิ่ม")
    print("=" * 60)
    app.run(host=host, port=port, debug=False)
