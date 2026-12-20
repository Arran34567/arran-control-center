import os
import json
import time
import shutil
import platform
import sqlite3
import secrets
import tempfile
import threading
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

try:
    from blueprint_integration import (
        restore_and_sync_databases as _restore_and_sync_databases,
        save_blueprint_snapshot as _save_blueprint_snapshot,
        get_backup_status as _get_backup_status,
        ensure_blueprint_seeded as _ensure_blueprint_seeded,
    )
except Exception as e:
    _restore_and_sync_databases = None
    _save_blueprint_snapshot = None
    _get_backup_status = None
    _ensure_blueprint_seeded = None
    print(f"[BACKUP_INTEGRATION] Warning: {e}")

try:
    from arran_ai_engine import ArranAIEngine
    from automation_worker import start_automation_worker
    from command_dispatcher import CommandDispatcher, CommandResult
except Exception as e:
    ArranAIEngine = None
    start_automation_worker = None
    CommandDispatcher = None
    CommandResult = None
    print(f"[ARRAN_ENGINE] Warning: {e}")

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
    app.register_blueprint(blueprint_bp)
except Exception as e:
    blueprint_bp = None
    init_blueprint_db = None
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
BLUEPRINT_DB_PATH = (os.getenv("BLUEPRINT_DB_PATH") or "/tmp/phuket_grid.db").strip() or "/tmp/phuket_grid.db"
BACKUP_DEST = (os.getenv("DB_BACKUP_DEST") or "/tmp/db_backups").strip() or "/tmp/db_backups"

_LAST_SNAPSHOT_TS = time.monotonic()
_SNAPSHOT_LOCK = threading.Lock()
_SNAPSHOT_COOLDOWN_SEC = 30.0


def _connect_db():
    Path(DB_FILE).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(DB_FILE, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def _connect_blueprint_db():
    Path(BLUEPRINT_DB_PATH).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(BLUEPRINT_DB_PATH, timeout=30)
    conn.row_factory = sqlite3.Row
    return conn


def _snapshot_after_write(force: bool = False):
    global _LAST_SNAPSHOT_TS
    if not _save_blueprint_snapshot:
        return
    with _SNAPSHOT_LOCK:
        now = time.monotonic()
        if not force and (now - _LAST_SNAPSHOT_TS) < _SNAPSHOT_COOLDOWN_SEC:
            return
        _LAST_SNAPSHOT_TS = now
        try:
            _save_blueprint_snapshot()
        except Exception as exc:
            print(f"[BACKUP_SNAPSHOT] Warning: {exc}")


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
    _snapshot_after_write()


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


def save_node(node_id, node_data, trigger_snapshot: bool = True):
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
    if trigger_snapshot:
        _snapshot_after_write()


if _restore_and_sync_databases:
    try:
        print("[BACKUP_RESTORE]", _restore_and_sync_databases())
    except Exception as exc:
        print(f"[BACKUP_RESTORE] Warning: {exc}")

if _ensure_blueprint_seeded:
    try:
        _ensure_blueprint_seeded()
        with _connect_blueprint_db() as _bp_c:
            p_cnt = _bp_c.execute("SELECT COUNT(*) FROM pillars").fetchone()[0]
            s_cnt = _bp_c.execute("SELECT COUNT(*) FROM subsystems").fetchone()[0]
            print(f"[MASTER_BLUEPRINT_SEEDED] pillars={p_cnt} subsystems={s_cnt}")
    except Exception as e:
        print(f"[MASTER_BLUEPRINT_INIT] Warning: {e}")
elif init_blueprint_db:
    try:
        init_blueprint_db()
    except Exception as e:
        print(f"[MASTER_BLUEPRINT_INIT] Warning: {e}")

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
    inserted_any = False
    for node_id, node_data in NODES_REGISTRY.items():
        if node_id not in current_db:
            save_node(node_id, node_data, trigger_snapshot=False)
            inserted_any = True
    if inserted_any:
        _snapshot_after_write(force=True)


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


HOME_SCRIPT = """<script>
(function () {
  const DEFAULT_STORE_NAME = "fileSearchStores/arranknowledgestore-66ey6szcoz1z";
  const PHUKET_DEFAULT_NOTES = {
    "phuket-h1": "Guests: 4 · Power: 98% · Temp: 27°C · Villa Prime",
    "phuket-h2": "Guests: 2 · Power: 100% · Temp: 26°C · Kata Cliff",
    "phuket-h3": "Guests: 6 · Power: 95% · Temp: 28°C · Rawai Base"
  };

  const $ = (id) => document.getElementById(id);
  let canUndoOnce = false;
  let isBusy = false;

  function setGridStatus(msg, isErr = false) {
    const el = $("grid-meta");
    if (el) el.textContent = (isErr ? "❌ " : "") + msg;
  }

  function setAiStatus(msg, isErr = false) {
    const el = $("ai-meta");
    if (el) el.textContent = (isErr ? "❌ " : "") + msg;
  }

  function setUndoEnabled(enabled) {
    canUndoOnce = Boolean(enabled);
    const btn = $("btn-undo-grid");
    if (btn) btn.disabled = !canUndoOnce;
  }

  async function fetchJson(url, opts = {}, timeoutMs = 8000) {
    const ctrl = new AbortController();
    const timer = setTimeout(() => ctrl.abort(), timeoutMs);
    try {
      const res = await fetch(url, { ...opts, signal: ctrl.signal });
      const text = await res.text();
      let data = {};
      try { data = text ? JSON.parse(text) : {}; } catch (_) { data = { raw: text }; }
      return { ok: res.ok && data.ok !== false, status: res.status, data };
    } finally {
      clearTimeout(timer);
    }
  }

  function selectPhuketNode(nodeId, forceNote = true) {
    const sel = $("grid-node");
    const note = $("grid-note");
    if (sel) sel.value = nodeId;
    if (note && (forceNote || !note.value.trim())) {
      note.value = PHUKET_DEFAULT_NOTES[nodeId] || "";
    }
    setGridStatus("สถานะคำสั่งโหนด: เลือก " + nodeId + " พร้อมใช้งาน");
  }

  async function loadPhuketLiveStatus() {
    const box = $("phuket-live-box");
    if (!box) return;
    box.textContent = "⏳ กำลังโหลดสถานะสด H1 / H2 / H3...";
    try {
      const r = await fetchJson("/api/nodes", { cache: "no-store" });
      const rawNodes = (r.data && r.data.nodes) || {};
      const nodeMap = Array.isArray(rawNodes)
        ? Object.fromEntries(rawNodes.map(n => [n.id, n]))
        : rawNodes;

      if (!r.ok || !Object.keys(nodeMap).length) {
        box.textContent = "⚠️ ยังโหลดโหนดไม่ได้ (HTTP " + r.status + ") — กดรีเฟรชอีกครั้ง";
        return;
      }

      const ids = ["phuket-h1", "phuket-h2", "phuket-h3"];
      box.innerHTML = ids.map((id) => {
        const n = nodeMap[id] || {};
        const st = (n.status || "ONLINE").toUpperCase();
        const color = st === "ONLINE" ? "#22c55e" : (st === "ALERT" ? "#f59e0b" : "#ef4444");
        return `<div style="display:flex;justify-content:space-between;gap:8px;padding:6px 4px;border-bottom:1px solid #1e293b;">
          <span><strong>${n.name || id}</strong> (${id}) · ${n.note || "-"}</span>
          <span style="color:${color};font-weight:bold;white-space:nowrap;">${st}</span>
        </div>`;
      }).join("");
      setGridStatus("อัปเดตสถานะสด H1–H3 เรียบร้อยแล้ว");
    } catch (err) {
      box.textContent = "⚠️ หมดเวลาโหลดสถานะ — กด 'รีเฟรชสถานะ H1–H3' อีกครั้ง";
      setGridStatus("โหลดสถานะช้า/หมดเวลา", true);
    }
  }

  async function sendGridCommand(overrideStatus = null) {
    const nodeId = $("grid-node")?.value || "phuket-h1";
    const statusVal = (overrideStatus || $("grid-status")?.value || "ONLINE").toUpperCase();
    const noteVal = ($("grid-note")?.value || "").trim() || PHUKET_DEFAULT_NOTES[nodeId] || ("Command " + statusVal);
    if ($("grid-status")) $("grid-status").value = statusVal;

    setGridStatus("⏳ กำลังส่งคำสั่ง " + nodeId + " -> " + statusVal + "...");
    const r = await fetchJson("/api/grid-command", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: nodeId, status: statusVal, note: noteVal })
    });
    const reply = $("grid-reply");
    if (reply) reply.textContent = JSON.stringify(r.data, null, 2);

    if (!r.ok) {
      setGridStatus("ส่งคำสั่งไม่สำเร็จ (HTTP " + r.status + ")", true);
      return;
    }
    setUndoEnabled(true);
    setGridStatus("✅ อัปเดต " + nodeId + " เป็น " + statusVal + " แล้ว");
    await loadPhuketLiveStatus();
  }

  async function undoGridCommand() {
    if (!canUndoOnce) return;
    setUndoEnabled(false);
    const nodeId = $("grid-node")?.value || "phuket-h1";
    setGridStatus("⏳ กำลังย้อนกลับ " + nodeId + " (1 ครั้ง)...");
    const r = await fetchJson("/api/grid-undo", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ id: nodeId })
    });
    const reply = $("grid-reply");
    if (reply) reply.textContent = JSON.stringify(r.data, null, 2);
    if (!r.ok) {
      setGridStatus("ย้อนกลับไม่สำเร็จ (HTTP " + r.status + ")", true);
      return;
    }
    setGridStatus("✅ ย้อนกลับ " + nodeId + " เป็น " + (r.data.reverted_to || "ONLINE") + " แล้ว");
    await loadPhuketLiveStatus();
  }

  async function fetchEvents() {
    setGridStatus("⏳ กำลังโหลด /api/events...");
    const r = await fetchJson("/api/events", { cache: "no-store" });
    const events = Array.isArray(r.data.events) ? r.data.events.slice(0, 10) : [];
    const reply = $("grid-reply");
    if (reply) {
      reply.textContent = events.length
        ? events.map(ev => `[${ev.created_at || "-"}] ${ev.node_id || "-"} · ${ev.event_type || "-"} · ${ev.detail || ""}`).join("\\n")
        : "ยังไม่มี Event ในระบบครับ";
    }
    setGridStatus(r.ok ? `✅ โหลด Event แล้ว (${events.length} รายการ)` : `โหลด Event พลาด (HTTP ${r.status})`, !r.ok);
  }

  function getApiKey() {
    return ($("api-key")?.value || "").trim();
  }
  function getStoreName() {
    return ($("store-name")?.value || "").trim() || DEFAULT_STORE_NAME;
  }

  async function createStore() {
    const apiKey = getApiKey();
    const reply = $("ai-reply");
    if (!apiKey) {
      setAiStatus("กรุณาใส่ X-API-Key ก่อนสร้าง Store", true);
      if (reply) reply.textContent = "กรุณาใส่ X-API-Key ก่อนสร้าง Store ครับ";
      return;
    }
    setAiStatus("⏳ กำลังสร้าง File Search Store...");
    const r = await fetchJson("/api/ai/file-search/stores", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify({ display_name: "arran-knowledge-store", embedding_model: "models/gemini-embedding-2" })
    }, 15000);
    if (r.ok && r.data.store_name && $("store-name")) {
      $("store-name").value = r.data.store_name;
      try { localStorage.setItem("arran_gemini_store", r.data.store_name); } catch (_) {}
    }
    if (reply) reply.textContent = JSON.stringify(r.data, null, 2);
    setAiStatus(r.ok ? "✅ สร้าง Store สำเร็จ" : `สร้าง Store ไม่สำเร็จ (HTTP ${r.status})`, !r.ok);
  }

  async function uploadStore() {
    const apiKey = getApiKey();
    const fileEl = $("store-file");
    const reply = $("ai-reply");
    if (!apiKey || !fileEl?.files?.[0]) {
      setAiStatus("ต้องใส่ X-API-Key และเลือกไฟล์ก่อน", true);
      if (reply) reply.textContent = "กรุณาใส่ X-API-Key และเลือกไฟล์ก่อนอัปโหลดครับ";
      return;
    }
    const fd = new FormData();
    fd.append("store_name", getStoreName());
    fd.append("file", fileEl.files[0]);
    fd.append("category", "arran-system");
    setAiStatus("⏳ กำลังอัปโหลดไฟล์...");
    const r = await fetchJson("/api/ai/file-search/upload", {
      method: "POST",
      headers: { "X-API-Key": apiKey },
      body: fd
    }, 20000);
    if (reply) reply.textContent = JSON.stringify(r.data, null, 2);
    setAiStatus(r.ok ? "✅ อัปโหลดเข้า Store สำเร็จ" : `อัปโหลดไม่สำเร็จ (HTTP ${r.status})`, !r.ok);
  }

  async function checkAiStatus() {
    const apiKey = getApiKey();
    const reply = $("ai-reply");
    setAiStatus("⏳ กำลังเช็กสถานะ AI...");
    const r = await fetchJson("/api/ai/status", { headers: { "X-API-Key": apiKey } });
    if (reply) reply.textContent = JSON.stringify(r.data, null, 2);
    setAiStatus(r.ok ? `✅ รุ่น: ${r.data.default_gemini_model || "gemini-3.5-flash-lite"}` : `เช็กสถานะไม่สำเร็จ (HTTP ${r.status})`, !r.ok);
  }

  async function sendAi() {
    const apiKey = getApiKey();
    const prompt = ($("ai-prompt")?.value || "").trim();
    const model = $("ai-model")?.value || "gemini-3.5-flash-lite";
    const reply = $("ai-reply");
    if (!prompt) {
      setAiStatus("กรุณาพิมพ์ข้อความก่อนส่ง", true);
      if (reply) reply.textContent = "กรุณาพิมพ์ข้อความก่อนกดส่งครับ";
      return;
    }
    setAiStatus("⏳ กำลังส่งคำสั่งไปที่ Gemini...");
    const storeName = getStoreName();
    const r = await fetchJson("/api/ai/chat", {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": apiKey },
      body: JSON.stringify({
        message: prompt,
        model,
        gemini_model: model,
        provider: "gemini",
        include_nodes: true,
        store_name: storeName,
        store_names: [storeName]
      })
    }, 20000);
    if (reply) reply.textContent = r.data.reply || r.data.answer || r.data.text || JSON.stringify(r.data, null, 2);
    setAiStatus(r.ok ? `✅ ตอบกลับแล้ว (${r.data.model || model})` : `Gemini แจ้งเตือน (HTTP ${r.status})`, !r.ok);
  }

  async function runGuarded(btn, fn) {
    if (isBusy) return;
    isBusy = true;
    const allButtons = Array.from(document.querySelectorAll("button"));
    allButtons.forEach(b => { b.disabled = true; });
    try {
      await fn();
    } catch (err) {
      const msg = (err && err.name === "AbortError") ? "หมดเวลาเชื่อมต่อ (Render อาจกำลังตื่น)" : String(err);
      setGridStatus(msg, true);
      setAiStatus(msg, true);
    } finally {
      isBusy = false;
      allButtons.forEach(b => {
        if (b.id === "btn-undo-grid") {
          b.disabled = !canUndoOnce;
        } else {
          b.disabled = false;
        }
      });
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    try {
      if ($("api-key")) $("api-key").value = localStorage.getItem("arran_api_key") || "";
      if ($("store-name")) $("store-name").value = localStorage.getItem("arran_gemini_store") || DEFAULT_STORE_NAME;
    } catch (_) {}

    $("api-key")?.addEventListener("input", e => {
      try { localStorage.setItem("arran_api_key", e.target.value.trim()); } catch (_) {}
    });
    $("store-name")?.addEventListener("input", e => {
      try { localStorage.setItem("arran_gemini_store", e.target.value.trim() || DEFAULT_STORE_NAME); } catch (_) {}
    });

    document.querySelectorAll("[data-phuket-select]").forEach(btn => {
      btn.addEventListener("click", () => selectPhuketNode(btn.getAttribute("data-phuket-select"), true));
    });
    $("grid-node")?.addEventListener("change", e => selectPhuketNode(e.target.value, true));

    $("btn-send-grid")?.addEventListener("click", e => runGuarded(e.currentTarget, () => sendGridCommand()));
    $("btn-events")?.addEventListener("click", e => runGuarded(e.currentTarget, fetchEvents));
    $("btn-refresh-h13")?.addEventListener("click", e => runGuarded(e.currentTarget, loadPhuketLiveStatus));
    $("btn-undo-grid")?.addEventListener("click", e => runGuarded(e.currentTarget, undoGridCommand));

    document.querySelectorAll("[data-quick-status]").forEach(btn => {
      btn.addEventListener("click", e => runGuarded(e.currentTarget, () => sendGridCommand(btn.getAttribute("data-quick-status"))));
    });

    $("btn-create-store")?.addEventListener("click", e => runGuarded(e.currentTarget, createStore));
    $("btn-upload-store")?.addEventListener("click", e => runGuarded(e.currentTarget, uploadStore));
    $("btn-send-ai")?.addEventListener("click", e => runGuarded(e.currentTarget, sendAi));
    $("btn-ai-status")?.addEventListener("click", e => runGuarded(e.currentTarget, checkAiStatus));

    selectPhuketNode("phuket-h1", false);
    loadPhuketLiveStatus();
  });
})();
</script>"""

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
.nav-links{
    display:flex;
    flex-wrap:wrap;
    gap:8px;
    margin:12px 0 16px;
}
a{
    color:#38bdf8;
    display:inline-flex;
    align-items:center;
    padding:6px 10px;
    border-radius:8px;
    background:#0b0f19;
    border:1px solid #1e293b;
    text-decoration:none;
    font-size:13px;
    white-space:nowrap;
}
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
.btn-row{ display:flex; gap:10px; margin-top:10px; flex-wrap:wrap; align-items:center; }
button{
    background:#10b981;
    color:#0b0f19;
    border:none;
    border-radius:8px;
    padding:10px 14px;
    font-weight:bold;
    cursor:pointer;
    pointer-events:auto;
    white-space:nowrap;
    flex:0 0 auto;
}
button:disabled{ opacity:0.55; cursor:not-allowed; }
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
<div class="nav-links">
  <a href="/health">/health</a>
  <a href="/api/status">/api/status</a>
  <a href="/api/nodes">/api/nodes</a>
  <a href="/api/events">/api/events</a>
  <a href="/api/youtube">/api/youtube</a>
  <a href="/api/blueprint/view">🧭 Master Blueprint</a>
  <a href="/admin">/admin</a>
  <a href="/admin/deep">/admin/deep</a>
  <a href="/static/todo.html">📝 To-Do</a>
  <a href="/verified">🛰️ Verified</a>
</div>

<div class="ai-box">
  <h3>🏝️ PHUKET GRID COMMAND (H1 / H2 / H3)</h3>
  <div class="btn-row" style="margin-top:0; margin-bottom:10px;">
    <button type="button" class="sec" data-phuket-select="phuket-h1">H1: Villa Prime</button>
    <button type="button" class="sec" data-phuket-select="phuket-h2">H2: Kata Cliff</button>
    <button type="button" class="sec" data-phuket-select="phuket-h3">H3: Rawai Base</button>
  </div>
  <div class="ai-controls">
    <select id="grid-node">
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
    <button type="button" class="amber" id="btn-send-grid">ส่งคำสั่งโหนดภูเก็ต</button>
  </div>
  <div class="btn-row">
    <button type="button" class="sky" id="btn-events">ดู Event ล่าสุด</button>
    <button type="button" class="sec" id="btn-refresh-h13">รีเฟรชสถานะ H1–H3</button>
    <button type="button" class="sec" data-quick-status="ONLINE">ยิง ONLINE</button>
    <button type="button" class="amber" data-quick-status="ALERT">ยิง ALERT</button>
    <button type="button" class="sec" data-quick-status="OFFLINE">ยิง OFFLINE</button>
    <button type="button" class="sec" id="btn-undo-grid" disabled>↩️ ย้อนกลับ (1 ครั้ง)</button>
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
    <button type="button" class="sky" id="btn-create-store">สร้าง Store</button>
  </div>
  <div class="ai-controls">
    <input type="file" id="store-file" accept=".txt,.md,.csv,.json,.pdf,.html,.log">
    <button type="button" class="sky" id="btn-upload-store">อัปโหลดเข้า Store</button>
  </div>
  <textarea id="ai-prompt" placeholder="พิมพ์คำสั่งหรือถามสถานะระบบ 15 โหนดได้เลย..."></textarea>
  <div class="btn-row">
    <button type="button" id="btn-send-ai">ส่งคำสั่ง Gemini</button>
    <button type="button" class="sec" id="btn-ai-status">เช็กสถานะ / โควตา</button>
  </div>
  <div id="ai-meta">สถานะ AI: รอตรวจสอบ</div>
  <div id="ai-reply">พร้อมรับคำสั่งครับอารัญ</div>
</div>
</div>
__ARRAN_SCRIPT__
</body>
</html>
"""

VERIFIED_HTML = """<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>ARRAN VERIFIED - อารัญ คหาปนะ</title>
<style>
body{margin:0;font-family:sans-serif;background:#0a0a0a;color:#fff;text-align:center;padding:20px}
.card{max-width:520px;margin:20px auto;background:#111;border:2px solid #FFD700;border-radius:20px;padding:24px}
.radar{width:120px;height:120px;border-radius:50%;border:3px solid #FFD700;margin:15px auto;display:flex;align-items:center;justify-content:center;font-size:48px}
h1{color:#FFD700}
.code{background:#000;border:1px dashed #FFD700;padding:12px;border-radius:10px;margin:15px 0;font-size:18px;word-break:break-word}
.ok{color:#00FF88;font-weight:bold;font-size:20px}
.meta{color:#bbb;font-size:13px;line-height:1.6}
</style>
</head>
<body>
<div class="card">
<div class="radar">🛰️</div>
<h1>✅ VERIFIED</h1>
<p class="ok">● ระบบทำงานปกติ</p>
<h2>อารัญ คหาปนะ</h2>
<p>ARRAN CONTROL CENTER<br>พี่น้องไม่ทิ้งกัน<br>เจ้าของ: อารัญ คหาปนะ - สิทธิ์ขาดหนึ่งเดียว</p>
<div class="code">@Aran2001 • @arran.ai • phuket-h1 / h2 / h3</div>
<p class="meta">Master Blueprint: 16/16 ACTIVE<br>Status: ONLINE</p>
</div>
</body>
</html>"""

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
            _snapshot_after_write()
        except Exception as _bp_err:
            print(f"[BLUEPRINT_LOG_SYNC] {_bp_err}")
        notify_line_safe(
            f"[ARRAN GRID] {PHUKET_NAMES[node_id]} | สถานะ: {status} | คำสั่ง: {note}"
        )

        return jsonify({"ok": True, "node": updated}), 200
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.route("/api/grid-undo", methods=["POST"])
@limiter.limit("20 per minute")
def api_grid_undo():
    payload = request.get_json(silent=True) or {}
    node_id = (payload.get("id") or "").strip()

    if node_id not in PHUKET_NAMES:
        return jsonify({"ok": False, "error": "Invalid Phuket house node id"}), 400

    try:
        with _connect_db() as conn:
            rows = conn.execute(
                """
                SELECT detail, created_at FROM events
                WHERE node_id = ? AND event_type = 'GRID_COMMAND'
                ORDER BY id DESC LIMIT 2
                """,
                (node_id,),
            ).fetchall()

        prev_status = "ONLINE"
        prev_note = NODES_REGISTRY.get(node_id, {}).get("note") or f"Restored {node_id}"

        if len(rows) >= 2:
            prev_detail = rows[1]["detail"] or ""
            if "status=" in prev_detail:
                parts = prev_detail.split(" note=", 1)
                st_part = parts[0].replace("status=", "", 1).strip().upper()
                if st_part in ("ONLINE", "ALERT", "OFFLINE"):
                    prev_status = st_part
                if len(parts) == 2 and parts[1].strip():
                    prev_note = parts[1].strip()

        current = NODES_REGISTRY.get(node_id, {})
        restored = {
            "name": PHUKET_NAMES[node_id],
            "role": current.get("role", "Phuket Grid"),
            "url": current.get("url", ""),
            "status": prev_status,
            "note": f"[UNDO] {prev_note}",
            "last_seen": utc_now_iso(),
        }
        NODES_REGISTRY[node_id] = restored
        save_node(node_id, restored)
        log_event(node_id, "GRID_UNDO", f"reverted_to={prev_status} note={prev_note}")

        return jsonify({"ok": True, "node": restored, "reverted_to": prev_status}), 200
    except Exception as exc:
        return jsonify({"ok": False, "error": str(exc)}), 502


@app.route("/")
def home():
    status = load_arun_status()
    html = HOME_HTML.replace("__ARRAN_SCRIPT__", HOME_SCRIPT)
    return render_template_string(
        html,
        status=status,
        nodes_count=len(get_nodes())
    )


@app.route("/verified")
@limiter.exempt
def verified_page():
    return render_template_string(VERIFIED_HTML)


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
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    if not _raw_load_csv_to_analytics:
        return jsonify({"ok": False, "error": "CSV_LOADER_UNAVAILABLE"}), 503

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
        return jsonify({"ok": True, "data": summary}), 200
    except Exception as exc:
        log_event(
            "csv-loader",
            "CSV_IMPORT_ERROR",
            f"file={uploaded.filename} error={str(exc)[:120]}"
        )
        return jsonify({"ok": False, "error": str(exc)}), 500
    finally:
        if tmp_path:
            Path(tmp_path).unlink(missing_ok=True)


@app.route("/api/nodes", methods=["GET", "POST"])
@limiter.exempt
def api_nodes():
    if request.method == "POST":
        if not verify_api_key():
            return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

        payload = request.get_json(silent=True) or {}
        node_id = str(payload.get("id", "")).strip()
        if not node_id:
            return jsonify({"ok": False, "error": "MISSING_NODE_ID"}), 400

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

        log_event(node_id, "HEARTBEAT_UPDATE", f"status={new_status} note={new_note}")

        if new_status in ("ALERT", "OFFLINE") and prev_status != new_status:
            notify_line_safe(
                f"[ARRAN ALERT] {new_name} ({node_id}) สถานะ {new_status}: {new_note}"
            )

        return jsonify({"ok": True, "node": updated})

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
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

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
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    return jsonify({
        "panel": "ARRAN ADMIN",
        "owner": "อารัญ คหาปนะ",
        "status": load_arun_status(),
        "endpoints": [
            "/",
            "/verified",
            "/health",
            "/api/status",
            "/api/youtube",
            "/api/analytics/import-csv",
            "/api/nodes",
            "/api/nodes/check",
            "/api/events",
            "/api/blueprint/view",
            "/api/commands",
            "/api/commands/status",
            "/admin",
            "/admin/deep"
        ]
    })


@app.route("/admin/deep")
@limiter.limit("3 per minute")
def admin_deep():
    if not verify_admin():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    required_files = [
        "server.py",
        "csv_loader.py",
        "ARUN_STATUS.json",
        "Procfile",
        "requirements.txt"
    ]
    files_check = {f: os.path.exists(f) for f in required_files}
    backup_info = _get_backup_status() if _get_backup_status else None

    return jsonify({
        "diagnostic": "DEEP_SYSTEM_CHECK",
        "files_integrity": files_check,
        "backup_status": backup_info,
        "metrics": get_system_metrics(),
        "nodes": get_nodes()
    })


def _get_blueprint_snapshot() -> dict:
    snap = {"recent_logs": [], "tasks": [], "subsystems": []}
    try:
        with _connect_blueprint_db() as conn:
            tables = {r["name"] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            if "blueprint_logs" in tables:
                rows = conn.execute("SELECT * FROM blueprint_logs ORDER BY id DESC LIMIT 30").fetchall()
                snap["recent_logs"] = [dict(r) for r in rows]
            if "blueprint_tasks" in tables:
                rows = conn.execute("SELECT * FROM blueprint_tasks ORDER BY id DESC LIMIT 100").fetchall()
                snap["tasks"] = [dict(r) for r in rows]
            if "subsystems" in tables:
                rows = conn.execute("SELECT * FROM subsystems").fetchall()
                snap["subsystems"] = [dict(r) for r in rows]
    except Exception as exc:
        print(f"[SNAPSHOT-ERR] {exc}")
    return snap


def _write_blueprint_log(node: str, subsystem: str, kind: str, status: str, note: str) -> None:
    try:
        from blueprint_integration import get_db as _bp_get_db
        with _bp_get_db() as conn:
            conn.execute(
                """
                INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    subsystem,
                    node,
                    kind,
                    "normal" if status in ("OK", "ONLINE") else "high",
                    f"status={status} note={note}",
                ),
            )
            conn.commit()
        _snapshot_after_write()
    except Exception as exc:
        print(f"[BP-LOG-ERR] {exc}")


def _create_blueprint_task(subsystem: str, title: str) -> dict:
    with _connect_blueprint_db() as conn:
        cur = conn.execute(
            "INSERT INTO blueprint_tasks (subsystem_code, title, status) VALUES (?, ?, 'todo')",
            (subsystem, title),
        )
        conn.commit()
        return {"id": cur.lastrowid, "subsystem": subsystem, "title": title, "status": "todo"}


def _run_db_backup(reason: str = "manual") -> dict:
    src = Path(BLUEPRINT_DB_PATH)
    dst_dir = Path(BACKUP_DEST)
    dst_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
    dst = dst_dir / f"phuket_grid_{reason}_{stamp}.db"
    if src.exists():
        s_conn = sqlite3.connect(str(src))
        d_conn = sqlite3.connect(str(dst))
        try:
            s_conn.backup(d_conn)
        finally:
            d_conn.close()
            s_conn.close()
    saved_snapshots = []
    if _save_blueprint_snapshot:
        try:
            saved_snapshots = _save_blueprint_snapshot()
        except Exception as exc:
            print(f"[BACKUP_SNAPSHOT] Warning: {exc}")
    return {
        "backup_file": str(dst),
        "exists": dst.exists(),
        "snapshots": saved_snapshots,
    }


dispatcher = CommandDispatcher() if CommandDispatcher else None
ai_engine = ArranAIEngine() if ArranAIEngine else None

if dispatcher and ai_engine and CommandResult:
    def _cmd_ai_analyze(payload: dict) -> CommandResult:
        snapshot = payload.get("snapshot") or _get_blueprint_snapshot()
        plan = ai_engine.evaluate_and_plan(snapshot)
        auto_exec = os.getenv("AUTO_AI_EXECUTE", "0").strip().lower() in {"1", "true", "yes", "on"}
        executed = []
        if auto_exec:
            for act in plan.recommended_actions:
                if act["action"] == "db.backup":
                    res = dispatcher.dispatch("db.backup", act.get("payload") or {})
                    executed.append({"action": act["action"], "ok": res.ok, "message": res.message})
        return CommandResult(
            ok=True,
            action="ai.analyze",
            message=plan.summary,
            data={
                "risk_score": plan.risk_score,
                "level": plan.level,
                "prioritized_tasks": plan.prioritized_tasks,
                "recommended_actions": plan.recommended_actions,
                "executed": executed,
            },
        )

    def _cmd_task_create(payload: dict) -> CommandResult:
        subsystem = (payload.get("subsystem") or "GRIN").strip().upper()
        title = (payload.get("title") or "").strip()
        if not title:
            return CommandResult(ok=False, action="task.create", message="ต้องระบุชื่องาน")
        created = _create_blueprint_task(subsystem=subsystem, title=title)
        _snapshot_after_write(force=True)
        return CommandResult(ok=True, action="task.create", message=f"สร้างงาน [{subsystem}] {title}", data=created)

    def _cmd_db_backup(payload: dict) -> CommandResult:
        info = _run_db_backup(reason=str(payload.get("reason") or "manual"))
        return CommandResult(ok=True, action="db.backup", message="สำรองฐานข้อมูลเรียบร้อย", data=info)

    def _cmd_blueprint_status(payload: dict) -> CommandResult:
        code = (payload.get("subsystem") or "").strip().upper()
        status = (payload.get("status") or "").strip().lower()
        if status not in {"concept", "planned", "active", "paused"}:
            return CommandResult(ok=False, action="blueprint.set_status", message=f"สถานะไม่ถูกต้อง: {status}")
        with _connect_blueprint_db() as conn:
            conn.execute(
                "UPDATE subsystems SET status=?, updated_at=CURRENT_TIMESTAMP WHERE code=?",
                (status, code),
            )
            conn.commit()
        _snapshot_after_write(force=True)
        return CommandResult(ok=True, action="blueprint.set_status", message=f"{code} -> {status}")

    dispatcher.register("ai.analyze", _cmd_ai_analyze)
    dispatcher.register("task.create", _cmd_task_create)
    dispatcher.register("db.backup", _cmd_db_backup)
    dispatcher.register("blueprint.set_status", _cmd_blueprint_status)


@app.route("/api/commands/status", methods=["GET"])
def api_commands_status():
    return jsonify({
        "ok": True,
        "supported_actions": dispatcher.supported_actions() if dispatcher else [],
        "auto_worker_enabled": os.getenv("AUTO_WORKER_ENABLED", "1"),
        "auto_ai_execute": os.getenv("AUTO_AI_EXECUTE", "0"),
        "db_path": BLUEPRINT_DB_PATH,
    })


@app.route("/api/commands", methods=["POST"])
@limiter.limit("30 per minute")
def api_commands():
    if API_KEY and not verify_api_key():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401
    if not dispatcher:
        return jsonify({"ok": False, "error": "DISPATCHER_UNAVAILABLE"}), 503
    body = request.get_json(silent=True) or {}
    action = body.get("action", "")
    payload = body.get("payload") or {}
    res = dispatcher.dispatch(action, payload)
    try:
        _write_blueprint_log(
            node="control-center",
            subsystem="GRIN",
            kind="command",
            status="OK" if res.ok else "ERROR",
            note=f"{action}: {res.message}",
        )
    except Exception:
        pass
    return jsonify({"ok": res.ok, "action": res.action, "message": res.message, "data": res.data}), (200 if res.ok else 400)


if start_automation_worker and dispatcher:
    def _auto_tick(ts: str) -> None:
        res = dispatcher.dispatch("ai.analyze", {})
        print(f"[AUTO-AI] {ts} -> {res.message}")

    start_automation_worker(_auto_tick, interval_seconds=int(os.getenv("AUTO_WORKER_INTERVAL", "300")))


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
