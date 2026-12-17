import os
import json
import time
import platform
import sqlite3
import secrets
import tempfile
import urllib.parse
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

from flask import Flask, jsonify, render_template_string, request
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address

try:
    import psutil
except ImportError:
    psutil = None

try:
    from line_notify import send_line as _raw_send_line
except Exception:
    _raw_send_line = None

try:
    from youtube_sync import sync_youtube as _raw_sync_youtube
except Exception:
    _raw_sync_youtube = None

try:
    from csv_loader import load_csv_to_analytics as _raw_load_csv_to_analytics
except Exception:
    _raw_load_csv_to_analytics = None

app = Flask(__name__)
START_TIME = time.time()

try:
    from flask_cors import CORS
    CORS(app)
except ImportError:
    pass

try:
    from ai_routes import ai_bp
    app.register_blueprint(ai_bp)
except Exception as e:
    print(f"[AI_ROUTES] Warning: {e}")

try:
    from blueprint_integration import blueprint_bp, init_blueprint_db
    init_blueprint_db()
    app.register_blueprint(blueprint_bp)
except Exception as e:
    print(f"[MASTER_BLUEPRINT] Warning: {e}")


@app.after_request
def add_cors_headers(response):
    response.headers["Access-Control-Allow-Origin"] = "*"
    response.headers["Access-Control-Allow-Methods"] = "GET, POST, OPTIONS"
    response.headers["Access-Control-Allow-Headers"] = "Content-Type, X-API-Key, X-Admin-Key, X-Admin-Token"
    return response


limiter = Limiter(
    key_func=get_remote_address,
    default_limits=["100 per hour"]
)
limiter.init_app(app)

ADMIN_TOKEN = (os.getenv("ADMIN_TOKEN") or "").strip()
API_KEY = (os.getenv("API_KEY") or "").strip()
DB_FILE = (os.getenv("NODES_DB_PATH") or "nodes.db").strip() or "nodes.db"


def _connect_db():
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def notify_line_safe(message):
    if not _raw_send_line:
        return
    try:
        _raw_send_line(message)
    except Exception:
        pass


def utc_now_iso():
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def init_db():
    with _connect_db() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS nodes (
                id TEXT PRIMARY KEY,
                name TEXT,
                role TEXT,
                url TEXT,
                status TEXT,
                note TEXT,
                last_seen TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                node_id TEXT,
                event_type TEXT,
                detail TEXT,
                created_at TEXT
            )
        """)
        conn.commit()


def prune_old_events(keep_limit: int = 200):
    try:
        with _connect_db() as conn:
            conn.execute(
                "DELETE FROM events WHERE created_at < strftime('%Y-%m-%dT%H:%M:%fZ', 'now', '-7 days')"
            )
            conn.execute(
                "DELETE FROM events WHERE id NOT IN (SELECT id FROM events ORDER BY id DESC LIMIT ?)",
                (int(keep_limit),),
            )
            conn.commit()
            conn.execute("VACUUM")
    except Exception:
        pass


def log_event(node_id, event_type, detail):
    with _connect_db() as conn:
        conn.execute("""
            INSERT INTO events (node_id, event_type, detail, created_at)
            VALUES (?, ?, ?, ?)
        """, (
            node_id,
            event_type,
            detail,
            utc_now_iso()
        ))
        conn.commit()


def get_recent_events(limit=50):
    with _connect_db() as conn:
        rows = conn.execute(
            "SELECT * FROM events ORDER BY id DESC LIMIT ?",
            (limit,)
        ).fetchall()
        return [dict(row) for row in rows]


def get_nodes():
    with _connect_db() as conn:
        rows = conn.execute("SELECT * FROM nodes").fetchall()
        return {row["id"]: dict(row) for row in rows}


def save_node(node_id, node_data):
    with _connect_db() as conn:
        conn.execute("""
            INSERT OR REPLACE INTO nodes (
                id,
                name,
                role,
                url,
                status,
                note,
                last_seen
            )
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            node_id,
            node_data["name"],
            node_data["role"],
            node_data["url"],
            node_data["status"],
            node_data["note"],
            node_data["last_seen"]
        ))
        conn.commit()


init_db()
prune_old_events()


def make_nodes_registry():
    now_iso = utc_now_iso()
    return {
        "arran-control-center": {
            "name": "ARRAN CONTROL CENTER",
            "role": "Core Hub",
            "url": "https://arran-v14.onrender.com",
            "status": "ONLINE",
            "note": "Primary Control Center synced",
            "last_seen": now_iso
        },
        "ai-guardian": {
            "name": "AI Guardian Bot",
            "role": "AI Security & Guard",
            "url": "https://arran-v14.onrender.com/admin",
            "status": "ONLINE",
            "note": "Owner lock & DB guardian active",
            "last_seen": now_iso
        },
        "ai-orchestrator": {
            "name": "AI Orchestrator",
            "role": "AI Task & Flow Router",
            "url": "https://arran-v14.onrender.com/api/status",
            "status": "ONLINE",
            "note": "Workflow router & auto-sync active",
            "last_seen": now_iso
        },
        "monitor-24h": {
            "name": "System Monitor 24h",
            "role": "CPU/RAM/Disk Watchdog",
            "url": "https://arran-v14.onrender.com/api/status",
            "status": "ONLINE",
            "note": "24h resource & disk watchdog active",
            "last_seen": now_iso
        },
        "web-frontend": {
            "name": "Web Dashboard",
            "role": "Frontend / Vercel",
            "url": "https://arun-real-system.vercel.app",
            "status": "ONLINE",
            "note": "Verified web front",
            "last_seen": now_iso
        },
        "ai-agent-studio": {
            "name": "AI Agent Studio",
            "role": "4-Agent Content Studio",
            "url": "https://arun-real-system.vercel.app",
            "status": "ONLINE",
            "note": "Connected to ARRAN Control Center",
            "last_seen": now_iso
        },
        "db-health-guardian": {
            "name": "DB Health Guardian",
            "role": "Database Health Guard",
            "url": "",
            "status": "ONLINE",
            "note": "db_health_guardian active",
            "last_seen": now_iso
        },
        "disk-watcher": {
            "name": "Disk Watcher",
            "role": "Disk & Log Monitor",
            "url": "",
            "status": "ONLINE",
            "note": "Disk & log monitor active",
            "last_seen": now_iso
        },
        "github-actions-runner": {
            "name": "GitHub Actions Signal",
            "role": "CI/CD Heartbeat",
            "url": "https://github.com/Arran34567/arran-control-center",
            "status": "ONLINE",
            "note": "Auto heartbeat & pipeline sync active",
            "last_seen": now_iso
        },
        "health-check": {
            "name": "System Health Probe",
            "role": "Endpoint Watchdog",
            "url": "https://arran-v14.onrender.com/health",
            "status": "ONLINE",
            "note": "HTTP 200 Verified",
            "last_seen": now_iso
        },
        "arun-echoes": {
            "name": "ARUN ECHOES",
            "role": "Music & Media Node",
            "url": "https://arun-real-system.vercel.app",
            "status": "ONLINE",
            "note": "Electronic / Cinematic Single · FIRST LIGHT",
            "last_seen": now_iso
        },
        "quota-manager": {
            "name": "AI Quota & Usage Guard",
            "role": "Gemini Quota Monitor",
            "url": "https://arran-v14.onrender.com/api/ai/status",
            "status": "ONLINE",
            "note": "Daily quota & usage tracker active",
            "last_seen": now_iso
        },
        "phuket-h1": {
            "name": "Phuket Villa Prime (H1)",
            "role": "Phuket Grid · Villa",
            "url": "",
            "status": "ONLINE",
            "note": "Guests: 4 · Power: 98% · Temp: 27°C",
            "last_seen": now_iso
        },
        "phuket-h2": {
            "name": "Kata Cliff House (H2)",
            "role": "Phuket Grid · Cliff House",
            "url": "",
            "status": "ONLINE",
            "note": "Guests: 2 · Power: 100% · Temp: 26°C",
            "last_seen": now_iso
        },
        "phuket-h3": {
            "name": "Rawai Empire Base (H3)",
            "role": "Phuket Grid · Empire Base",
            "url": "",
            "status": "ONLINE",
            "note": "Guests: 6 · Power: 95% · Temp: 28°C",
            "last_seen": now_iso
        }
    }


NODES_REGISTRY = make_nodes_registry()


def sync_default_nodes():
    current_db = get_nodes()
    for node_id, node_data in NODES_REGISTRY.items():
        if node_id not in current_db:
            save_node(node_id, node_data)


sync_default_nodes()


def verify_admin():
    token = (request.headers.get("X-Admin-Token") or "").strip()
    if not ADMIN_TOKEN or not token:
        return False
    return secrets.compare_digest(token, ADMIN_TOKEN)


def verify_api_key():
    api_key = (request.headers.get("X-API-Key") or "").strip()
    if not API_KEY or not api_key:
        return False
    return secrets.compare_digest(api_key, API_KEY)


def load_arun_status():
    status_file = "ARUN_STATUS.json"
    default_data = {
        "owner": "อารัญ คหาปนะ",
        "handle": "@Arran34567",
        "status": "OK",
        "system": "ARUN ระบบจริง",
        "version": "v1.4-production"
    }

    if os.path.exists(status_file):
        try:
            with open(status_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, dict):
                default_data.update(data)
        except Exception as e:
            default_data["file_warning"] = str(e)

    return default_data


def get_system_metrics():
    uptime_sec = int(time.time() - START_TIME)
    metrics = {
        "uptime_seconds": uptime_sec,
        "platform": platform.system(),
        "python_version": platform.python_version(),
        "timestamp": utc_now_iso()
    }

    if psutil:
        try:
            metrics["cpu_percent"] = psutil.cpu_percent(interval=0.1)
            mem = psutil.virtual_memory()
            metrics["ram_percent"] = mem.percent
            metrics["ram_used_mb"] = round(mem.used / (1024 * 1024), 1)
            disk = psutil.disk_usage("/")
            metrics["disk_percent"] = disk.percent
        except Exception as e:
            metrics["psutil_warning"] = str(e)

    return metrics


def _fetch_youtube_stats():
    if _raw_sync_youtube:
        try:
            raw = _raw_sync_youtube(notify=False)
            if isinstance(raw, dict):
                nested = raw.get("youtube") if isinstance(raw.get("youtube"), dict) else raw
                subs = int(nested.get("subs", nested.get("subscriberCount", 0)) or 0)
                views = int(nested.get("views", nested.get("viewCount", 0)) or 0)
                videos = int(nested.get("videos", nested.get("videoCount", 0)) or 0)
                if any(v > 0 for v in (subs, views, videos)):
                    return subs, views, videos
        except Exception as exc:
            print(f"[_fetch_youtube_stats] _raw_sync_youtube error: {exc}")

    yt_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    ch_id = (os.getenv("YOUTUBE_CHANNEL_ID") or "").strip()
    if not yt_key or not ch_id:
        raise RuntimeError("Missing YOUTUBE_API_KEY or YOUTUBE_CHANNEL_ID")

    api_url = (
        "https://www.googleapis.com/youtube/v3/channels"
        f"?part=statistics&id={urllib.parse.quote(ch_id)}&key={urllib.parse.quote(yt_key)}"
    )
    with urllib.request.urlopen(api_url, timeout=5) as resp:
        payload = json.loads(resp.read().decode())

    items = payload.get("items") or []
    if not items:
        raise RuntimeError(f"Channel not found: {ch_id}")

    stats = items[0].get("statistics") or {}
    subs = int(stats.get("subscriberCount", 0) or 0)
    views = int(stats.get("viewCount", 0) or 0)
    videos = int(stats.get("videoCount", 0) or 0)
    return subs, views, videos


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
<a href="/api/blueprint/view">🧭 Master Blueprint</a>
<a href="/admin">/admin</a>
<a href="/admin/deep">/admin/deep</a>
<a href="/static/todo.html">📝 To-Do</a>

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
  <textarea id="ai-prompt" placeholder="พิมพ์คำสั่งหรือถามสถานะระบบ 15 โหนดได้เลย..."></textarea>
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

function selectPhuketNode(nodeId, defaultNote, forceNote = true) {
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
<script src="/static/phuket-mobile.js"></script>
<script>
window.addEventListener("load", async function () {
  const box = document.getElementById("phuket-live-box");
  if (box) {
    try {
      const r = await fetch("/api/nodes", { cache: "no-store" });
      const d = await r.json();
      if (d && d.nodes) {
        box.innerHTML = ["phuket-h1", "phuket-h2", "phuket-h3"].map(function (id) {
          const n = d.nodes[id] || {};
          return "<div><b>" + id + "</b>: " + (n.status || "ONLINE") + " — " + (n.note || "-") + "</div>";
        }).join("");
      }
    } catch (e) {
      box.textContent = "Error: " + e.message;
    }
  }
});
document.addEventListener("click", async function (e) {
  const b = e.target.closest("button");
  if (!b) return;
  const t = (b.textContent || "").trim();
  const id = (document.getElementById("grid-node") && document.getElementById("grid-node").value) || "phuket-h1";
  const stEl = document.getElementById("grid-status");
  const noteEl = document.getElementById("grid-note");
  const meta = document.getElementById("grid-meta");
  const reply = document.getElementById("grid-reply");

  async function fire(nodeId, st, nt) {
    if (meta) meta.textContent = "⏳ ส่ง " + nodeId + " -> " + st;
    const r = await fetch("/api/grid-command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: nodeId, status: st, note: nt })
    });
    const j = await r.json().catch(() => ({}));
    if (reply) reply.textContent = JSON.stringify(j, null, 2);
    if (meta) meta.textContent = j.ok ? ("✅ " + nodeId + " -> " + st) : ("⚠️ " + (j.error || r.status));
    window.dispatchEvent(new Event("load"));
  }

  if (t.includes("รีเฟรชสถานะ H1–H3")) { e.preventDefault(); await window.dispatchEvent(new Event("load")); }
  else if (t.includes("ดู Event ล่าสุด")) {
    e.preventDefault();
    const r = await fetch("/api/events", { cache: "no-store" });
    const j = await r.json().catch(() => ({}));
    if (reply) reply.textContent = JSON.stringify((j.events || []).slice(0, 10), null, 2);
  }
  else if (t.includes("ยิง ONLINE")) { e.preventDefault(); if (stEl) stEl.value = "ONLINE"; await fire(id, "ONLINE", (noteEl && noteEl.value.trim()) || "Quick ONLINE"); }
  else if (t.includes("ยิง ALERT")) { e.preventDefault(); if (stEl) stEl.value = "ALERT"; await fire(id, "ALERT", (noteEl && noteEl.value.trim()) || "Quick ALERT"); }
  else if (t.includes("ยิง OFFLINE")) { e.preventDefault(); if (stEl) stEl.value = "OFFLINE"; await fire(id, "OFFLINE", (noteEl && noteEl.value.trim()) || "Quick OFFLINE"); }
  else if (t.includes("ส่งคำสั่งโหนดภูเก็ต")) { e.preventDefault(); await fire(id, (stEl && stEl.value) || "ONLINE", (noteEl && noteEl.value.trim()) || "Command"); }
}, true);
</script>
<script>
document.addEventListener("click", async function (e) {
  const btn = e.target.closest("button");
  if (!btn) return;

  const t = (btn.textContent || "").replace(/\s+/g, " ").trim();
  const meta = document.getElementById("ai-meta");
  const reply = document.getElementById("ai-reply");
  const keyEl = document.getElementById("api-key");
  const modelEl = document.getElementById("ai-model");
  const storeEl = document.getElementById("store-name");
  const promptEl = document.getElementById("ai-prompt");

  function getHeaders(isJson = true) {
    const h = {};
    if (isJson) h["Content-Type"] = "application/json";
    const k = (keyEl && keyEl.value ? keyEl.value : "").trim();
    if (k) h["X-API-Key"] = k;
    return h;
  }

  async function readJsonSafe(res) {
    const raw = await res.text();
    try {
      return JSON.parse(raw);
    } catch (_) {
      return { raw: raw };
    }
  }

  if (t.includes("เช็กสถานะ / โควตา")) {
    e.preventDefault();
    if (meta) meta.textContent = "⏳ กำลังเช็กสถานะ AI / โควตา...";
    if (reply) reply.textContent = "⏳ กำลังเรียก /api/ai/status ...";
    try {
      const res = await fetch("/api/ai/status", { headers: getHeaders(false) });
      const data = await readJsonSafe(res);
      if (meta) meta.textContent = (res.ok && data.ok !== false ? "✅ " : "⚠️ ") + "สถานะ AI (HTTP " + res.status + ")";
      if (reply) reply.textContent = JSON.stringify(data, null, 2);
    } catch (err) {
      if (meta) meta.textContent = "❌ เชื่อมต่อ /api/ai/status ไม่ได้";
      if (reply) reply.textContent = String(err);
    }
    return;
  }

  if (t.includes("สร้าง Store")) {
    e.preventDefault();
    if (meta) meta.textContent = "⏳ กำลังสร้าง Store...";
    if (reply) reply.textContent = "⏳ กำลังเรียก /api/ai/file-search/stores ...";
    try {
      const res = await fetch("/api/ai/file-search/stores", {
        method: "POST",
        headers: getHeaders(true),
        body: JSON.stringify({
          display_name: "arran-knowledge-store",
          embedding_model: "models/gemini-embedding-2"
        })
      });
      const data = await readJsonSafe(res);
      if (data && data.store_name && storeEl) {
        storeEl.value = data.store_name;
        try { localStorage.setItem("arran_gemini_store", data.store_name); } catch (_) {}
      }
      if (meta) meta.textContent = (res.ok && data.ok !== false ? "✅ " : "⚠️ ") + "สร้าง Store (HTTP " + res.status + ")";
      if (reply) reply.textContent = JSON.stringify(data, null, 2);
    } catch (err) {
      if (meta) meta.textContent = "❌ สร้าง Store ไม่สำเร็จ";
      if (reply) reply.textContent = String(err);
    }
    return;
  }

  if (t.includes("ส่งคำสั่ง Gemini")) {
    e.preventDefault();
    const msg = (promptEl && promptEl.value ? promptEl.value : "").trim();
    if (!msg) {
      if (reply) reply.textContent = "กรุณาพิมพ์ข้อความในช่องคำสั่ง Gemini ก่อนครับ";
      return;
    }
    const mdl = (modelEl && modelEl.value) || "gemini-3.5-flash-lite";
    const stName = (storeEl && storeEl.value ? storeEl.value : "").trim();
    if (meta) meta.textContent = "⏳ กำลังส่งคำสั่งไปที่ " + mdl + "...";
    if (reply) reply.textContent = "⏳ กำลังรอคำตอบจาก /api/ai/chat ...";
    try {
      const payload = {
        message: msg,
        model: mdl,
        gemini_model: mdl,
        provider: "gemini",
        include_nodes: true
      };
      if (stName) {
        payload.store_name = stName;
        payload.store_names = [stName];
      }
      const res = await fetch("/api/ai/chat", {
        method: "POST",
        headers: getHeaders(true),
        body: JSON.stringify(payload)
      });
      const data = await readJsonSafe(res);
      if (meta) meta.textContent = (res.ok && data.ok !== false ? "✅ " : "⚠️ ") + "Gemini (HTTP " + res.status + ")";
      if (reply) reply.textContent = data.reply || data.answer || data.text || JSON.stringify(data, null, 2);
    } catch (err) {
      if (meta) meta.textContent = "❌ ส่งคำสั่ง Gemini ไม่สำเร็จ";
      if (reply) reply.textContent = String(err);
    }
    return;
  }
}, true);
</script>
</body>
</html>
"""

HUB_URL = (os.getenv("HUB_URL") or "https://arran-v14.onrender.com").rstrip("/")

PHUKET_NAMES = {
    "phuket-h1": "Phuket Villa Prime (H1)",
    "phuket-h2": "Kata Cliff House (H2)",
    "phuket-h3": "Rawai Empire Base (H3)",
}


@app.route("/api/grid-command", methods=["POST"])
@limiter.limit("30 per minute")
def api_grid_command():
    payload = request.get_json(silent=True) or {}
    node_id = (payload.get("id") or "").strip()
    status = (payload.get("status") or "ONLINE").strip().upper()
    note = (payload.get("note") or "").strip()

    if node_id not in PHUKET_NAMES:
        return jsonify({"ok": False, "error": "Invalid Phuket house node id"}), 400

    if not note:
        return jsonify({"ok": False, "error": "Command note is required"}), 400

    try:
        current = NODES_REGISTRY.get(node_id, {})
        updated = {
            "name": PHUKET_NAMES[node_id],
            "role": current.get("role", "Phuket Grid"),
            "url": current.get("url", ""),
            "status": status,
            "note": note,
            "last_seen": utc_now_iso(),
        }
        NODES_REGISTRY[node_id] = updated
        save_node(node_id, updated)
        log_event(node_id, "GRID_COMMAND", f"status={status} note={note}")
        try:
            from blueprint_integration import get_db as _bp_get_db
            with _bp_get_db() as _bp_conn:
                _bp_conn.execute(
                    """
                    INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
                    VALUES (?, ?, ?, ?, ?)
                    """,
                    (
                        "GRIN",
                        node_id,
                        "grid_command",
                        "normal" if status == "ONLINE" else "high",
                        f"status={status} note={note}",
                    ),
                )
                _bp_conn.commit()
        except Exception as _bp_err:
            print(f"[BLUEPRINT_LOG_SYNC] {_bp_err}")
        notify_line_safe(
            f"[ARRAN GRID] {PHUKET_NAMES[node_id]} | สถานะ: {status} | คำสั่ง: {note}"
        )

        return jsonify({"ok": True, "node": updated}), 200
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.route("/")
def home():
    status = load_arun_status()
    return render_template_string(
        HOME_HTML,
        status=status,
        nodes_count=len(get_nodes())
    )


@app.route("/health")
@limiter.exempt
def health():
    return jsonify({
        "ok": True,
        "service": "arran-control-center",
        "status": "OK"
    })


@app.route("/api/status")
@limiter.exempt
def api_status():
    return jsonify({
        "ok": True,
        "arun_status": load_arun_status(),
        "metrics": get_system_metrics(),
        "connected_nodes_count": len(get_nodes())
    })


@app.route("/api/youtube", methods=["GET", "POST"])
@limiter.exempt
def api_youtube():
    try:
        subs, views, videos = _fetch_youtube_stats()
        if any(v > 0 for v in (subs, views, videos)):
            log_event(
                "youtube-sync",
                "YOUTUBE_SYNC",
                f"subs={subs} views={views} videos={videos}"
            )
        return jsonify({
            "ok": True,
            "youtube": {
                "subs": subs,
                "views": views,
                "videos": videos
            },
            "subscribers": subs,
            "views": views,
            "videos": videos
        }), 200
    except Exception as exc:
        return jsonify({
            "ok": False,
            "error": str(exc),
            "youtube": {"subs": 0, "views": 0, "videos": 0},
            "subscribers": 0,
            "views": 0,
            "videos": 0
        }), 502


@app.route("/api/analytics/import-csv", methods=["POST"])
@limiter.limit("20 per minute")
def api_import_analytics_csv():
    if not verify_api_key():
        return jsonify({
            "ok": False,
            "error": "UNAUTHORIZED"
        }), 401

    if not _raw_load_csv_to_analytics:
        return jsonify({
            "ok": False,
            "error": "CSV_LOADER_UNAVAILABLE"
        }), 503

    if "file" not in request.files:
        return jsonify({
            "ok": False,
            "error": "MISSING_CSV_FILE",
            "message": "กรุณาแนบไฟล์ CSV ในฟิลด์ 'file'"
        }), 400

    uploaded = request.files["file"]
    if not uploaded.filename or not uploaded.filename.lower().endswith(".csv"):
        return jsonify({
            "ok": False,
            "error": "INVALID_FILE_TYPE",
            "message": "รองรับเฉพาะไฟล์นามสกุล .csv เท่านั้น"
        }), 400

    update_existing = str(request.form.get("update_existing", "true")).strip().lower() != "false"
    backup_first = str(request.form.get("backup_first", "true")).strip().lower() != "false"

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=".csv") as tmp:
            tmp_path = tmp.name
            uploaded.save(tmp_path)

        summary = _raw_load_csv_to_analytics(
            csv_path=tmp_path,
            backup_first=backup_first,
            update_existing=update_existing,
        )
        log_event(
            "csv-loader",
            "CSV_IMPORT",
            f"file={uploaded.filename} imported={summary.get('imported', 0)} skipped={summary.get('skipped', 0)}"
        )
        return jsonify({
            "ok": True,
            "data": summary
        }), 200
    except Exception as exc:
        log_event(
            "csv-loader",
            "CSV_IMPORT_ERROR",
            f"file={uploaded.filename} error={str(exc)[:120]}"
        )
        return jsonify({
            "ok": False,
            "error": str(exc)
        }), 500
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


@app.route("/api/nodes", methods=["GET", "POST"])
@limiter.exempt
def api_nodes():
    if request.method == "POST":
        if not verify_api_key():
            return jsonify({
                "ok": False,
                "error": "UNAUTHORIZED"
            }), 401

        payload = request.get_json(silent=True) or {}
        node_id = str(payload.get("id", "")).strip()
        if not node_id:
            return jsonify({
                "ok": False,
                "error": "MISSING_NODE_ID"
            }), 400

        current_db = get_nodes()
        prev_node = current_db.get(node_id) or NODES_REGISTRY.get(node_id) or {}
        prev_status = str(prev_node.get("status") or "").upper()

        new_status = str(payload.get("status") or "ONLINE").strip().upper()
        new_name = str(payload.get("name") or prev_node.get("name") or node_id).strip()
        new_role = str(payload.get("role") or prev_node.get("role") or "Connected System").strip()
        new_url = str(payload.get("url") if payload.get("url") is not None else prev_node.get("url", "")).strip()
        new_note = str(payload.get("note") if payload.get("note") is not None else prev_node.get("note", "")).strip()

        updated = {
            "name": new_name,
            "role": new_role,
            "url": new_url,
            "status": new_status,
            "note": new_note,
            "last_seen": utc_now_iso()
        }

        NODES_REGISTRY[node_id] = updated
        save_node(node_id, updated)

        log_event(
            node_id,
            "HEARTBEAT_UPDATE",
            f"status={new_status} note={new_note}"
        )

        if new_status in ("ALERT", "OFFLINE") and prev_status != new_status:
            notify_line_safe(
                f"[ARRAN ALERT] {new_name} ({node_id}) สถานะ {new_status}: {new_note}"
            )

        return jsonify({
            "ok": True,
            "node": updated
        })

    nodes = get_nodes()
    return jsonify({
        "ok": True,
        "count": len(nodes),
        "nodes": nodes
    })


@app.route("/api/nodes/check", methods=["POST"])
@limiter.limit("10 per minute")
def check_nodes_health():
    if not verify_api_key():
        return jsonify({
            "ok": False,
            "error": "UNAUTHORIZED"
        }), 401

    nodes = get_nodes()
    results = {}

    for node_id, node in nodes.items():
        url = (node.get("url") or "").strip()
        if not url.startswith(("http://", "https://")):
            results[node_id] = {
                "status": node.get("status", "ONLINE"),
                "checked": False,
                "reason": "NO_HTTP_URL"
            }
            continue

        try:
            req = urllib.request.Request(
                url,
                headers={"User-Agent": "ARRAN-Control-Center/1.4"}
            )
            with urllib.request.urlopen(req, timeout=4) as resp:
                code = resp.getcode()
                is_ok = 200 <= code < 400
                new_status = "ONLINE" if is_ok else "OFFLINE"
                now_iso = utc_now_iso()
                updated = {
                    **node,
                    "status": new_status,
                    "note": f"HTTP {code} verified",
                    "last_seen": now_iso if is_ok else node.get("last_seen")
                }
                save_node(node_id, updated)
                if not is_ok:
                    log_event(node_id, "HEALTH_CHECK_FAIL", f"HTTP {code} at {url}")
                    notify_line_safe(
                        f"[ARRAN ALERT] {node.get('name', node_id)} ({node_id}) ตอบกลับ HTTP {code}"
                    )
                results[node_id] = {
                    "status": new_status,
                    "checked": True,
                    "http_status": code
                }
        except Exception as e:
            updated = {
                **node,
                "status": "OFFLINE",
                "note": f"Check error: {str(e)[:80]}"
            }
            save_node(node_id, updated)
            log_event(node_id, "HEALTH_CHECK_ERROR", f"{url} -> {str(e)[:120]}")
            notify_line_safe(
                f"[ARRAN ALERT] {node.get('name', node_id)} ({node_id}) ออฟไลน์/ผิดพลาด: {str(e)[:80]}"
            )
            results[node_id] = {
                "status": "OFFLINE",
                "checked": True,
                "error": str(e)[:120]
            }

    return jsonify({
        "ok": True,
        "checked_count": len(results),
        "results": results
    })


@app.route("/api/events")
@limiter.exempt
def api_events():
    return jsonify({
        "ok": True,
        "events": get_recent_events(50)
    })


@app.route("/admin")
@limiter.limit("5 per minute")
def admin():
    if not verify_admin():
        return jsonify({
            "ok": False,
            "error": "UNAUTHORIZED"
        }), 401

    return jsonify({
        "panel": "ARRAN ADMIN",
        "owner": "อารัญ คหาปนะ",
        "status": load_arun_status(),
        "endpoints": [
            "/",
            "/health",
            "/api/status",
            "/api/youtube",
            "/api/analytics/import-csv",
            "/api/nodes",
            "/api/nodes/check",
            "/api/events",
            "/api/blueprint/view",
            "/admin",
            "/admin/deep"
        ]
    })


@app.route("/admin/deep")
@limiter.limit("3 per minute")
def admin_deep():
    if not verify_admin():
        return jsonify({
            "ok": False,
            "error": "UNAUTHORIZED"
        }), 401

    required_files = [
        "server.py",
        "csv_loader.py",
        "ARUN_STATUS.json",
        "Procfile",
        "requirements.txt"
    ]

    files_check = {
        f: os.path.exists(f)
        for f in required_files
    }

    return jsonify({
        "diagnostic": "DEEP_SYSTEM_CHECK",
        "files_integrity": files_check,
        "metrics": get_system_metrics(),
        "nodes": get_nodes()
    })


@app.errorhandler(429)
def ratelimit_handler(e):
    return jsonify({
        "ok": False,
        "error": "RATE_LIMIT_EXCEEDED",
        "message": "Too many requests"
    }), 429


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(
        host="0.0.0.0",
        port=port
    )
