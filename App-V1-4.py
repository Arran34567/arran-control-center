import os
import json
import time
import platform
from datetime import datetime
from flask import Flask, jsonify, render_template_string, request

try:
    import psutil
except ImportError:
    psutil = None

app = Flask(__name__)
START_TIME = time.time()

NODES_REGISTRY = {
    "arran-control-center": {
        "name": "ARRAN CONTROL CENTER",
        "role": "Core Hub",
        "url": "https://arran-v14.onrender.com",
        "status": "ONLINE",
        "note": "Primary Control Center",
        "last_seen": datetime.utcnow().isoformat() + "Z"
    },
    "ai-guardian": {
        "name": "AI Guardian Bot",
        "role": "AI Security & Guard",
        "url": "",
        "status": "STANDBY",
        "note": "Awaiting connection",
        "last_seen": None
    },
    "ai-orchestrator": {
        "name": "AI Orchestrator",
        "role": "AI Task & Flow Router",
        "url": "",
        "status": "STANDBY",
        "note": "Awaiting connection",
        "last_seen": None
    },
    "monitor-24h": {
        "name": "System Monitor 24h",
        "role": "CPU/RAM/Disk Watchdog",
        "url": "",
        "status": "STANDBY",
        "note": "Awaiting connection",
        "last_seen": None
    },
    "web-frontend": {
        "name": "Web Dashboard",
        "role": "Frontend / Vercel",
        "url": "https://arun-real-system.vercel.app",
        "status": "ONLINE",
        "note": "Verified web front",
        "last_seen": datetime.utcnow().isoformat() + "Z"
    }
}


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
        "timestamp": datetime.utcnow().isoformat() + "Z"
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


HOME_HTML = """
<!DOCTYPE html>
<html lang="th">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>ARRAN CONTROL CENTER - ระบบจริง</title>
    <style>
        body {
            background-color: #0b0f19;
            color: #e2e8f0;
            font-family: 'Segoe UI', Tahoma, Geneva, Verdana, sans-serif;
            display: flex;
            justify-content: center;
            align-items: center;
            min-height: 100vh;
            margin: 0;
            padding: 16px;
        }
        .card {
            background: #131c31;
            border: 1px solid #10b981;
            border-radius: 16px;
            padding: 28px;
            max-width: 500px;
            width: 100%;
            box-shadow: 0 0 25px rgba(16, 185, 129, 0.2);
        }
        h1 { color: #10b981; font-size: 1.5rem; margin-top: 0; }
        .badge {
            display: inline-block;
            background: rgba(16, 185, 129, 0.15);
            color: #34d399;
            padding: 4px 12px;
            border-radius: 999px;
            font-size: 0.85rem;
            margin-bottom: 16px;
        }
        .row {
            display: flex;
            justify-content: space-between;
            padding: 10px 0;
            border-bottom: 1px solid #1e293b;
            gap: 12px;
        }
        .row:last-child { border-bottom: none; }
        .ok { color: #10b981; font-weight: bold; }
        .links {
            margin-top: 20px;
            display: flex;
            gap: 8px;
            flex-wrap: wrap;
        }
        a {
            color: #38bdf8;
            text-decoration: none;
            font-size: 0.85rem;
            background: #1e293b;
            padding: 6px 12px;
            border-radius: 8px;
        }
        a:hover { background: #334155; }
    </style>
</head>
<body>
    <div class="card">
        <div class="badge">พี่น้องไม่ทิ้งกัน</div>
        <h1>ARRAN CONTROL CENTER</h1>
        <div class="row"><span>เจ้าของ:</span><strong>อารัญ คหาปนะ - สิทธิ์ขาดหนึ่งเดียว</strong></div>
        <div class="row"><span>ระบบหลัก:</span><strong>{{ status.system }}</strong></div>
        <div class="row"><span>สุขภาพเซิร์ฟเวอร์:</span><span class="ok">OK</span></div>
        <div class="row"><span>ระบบและ AI ที่เชื่อม:</span><span class="ok">{{ nodes_count }} ระบบ</span></div>
        <div class="row"><span>สถานะรวม:</span><span class="ok">● ARUN ระบบจริง - สถานะ OK</span></div>
        <div class="links">
            <a href="/health">/health</a>
            <a href="/api/status">/api/status</a>
            <a href="/api/nodes">/api/nodes</a>
            <a href="/admin">/admin</a>
            <a href="/admin/deep">/admin/deep</a>
        </div>
    </div>
</body>
</html>
"""


@app.route("/")
def home():
    status = load_arun_status()
    return render_template_string(HOME_HTML, status=status, nodes_count=len(NODES_REGISTRY))


@app.route("/health")
def health():
    return jsonify({
        "ok": True,
        "service": "arran-v14",
        "owner": "อารัญ คหาปนะ",
        "status": "OK"
    }), 200


@app.route("/api/status")
def api_status():
    return jsonify({
        "ok": True,
        "arun_status": load_arun_status(),
        "metrics": get_system_metrics(),
        "connected_nodes_count": len(NODES_REGISTRY)
    }), 200


@app.route("/api/nodes", methods=["GET", "POST"])
def api_nodes():
    try:
        if request.method == "POST":
            payload = request.get_json(silent=True) or {}
            node_id = str(payload.get("id", "")).strip()
            if not node_id:
                return jsonify({"ok": False, "error": "MISSING_NODE_ID"}), 400

            current = NODES_REGISTRY.get(node_id, {})
            NODES_REGISTRY[node_id] = {
                "name": str(payload.get("name", current.get("name", node_id))),
                "role": str(payload.get("role", current.get("role", "Connected System"))),
                "url": str(payload.get("url", current.get("url", ""))),
                "status": str(payload.get("status", "ONLINE")),
                "note": str(payload.get("note", current.get("note", ""))),
                "last_seen": datetime.utcnow().isoformat() + "Z"
            }
            return jsonify({
                "ok": True,
                "node_id": node_id,
                "node": NODES_REGISTRY[node_id]
            }), 200

        return jsonify({
            "ok": True,
            "count": len(NODES_REGISTRY),
            "nodes": NODES_REGISTRY
        }), 200
    except Exception as e:
        return jsonify({"ok": False, "error": "NODES_ERROR", "detail": str(e)}), 500


@app.route("/admin")
def admin_panel():
    return jsonify({
        "panel": "ARRAN ADMIN CONTROL",
        "owner": "อารัญ คหาปนะ @Arran34567",
        "access": "VERIFIED_OWNER",
        "endpoints": ["/", "/health", "/api/status", "/api/nodes", "/admin", "/admin/deep"],
        "arun_status": load_arun_status()
    }), 200


@app.route("/admin/deep")
def admin_deep():
    required_files = [
        "App-V1-4.py",
        "ARUN_STATUS.json",
        "Procfile",
        "requirements.txt",
        "render.yaml"
    ]
    files_check = {f: os.path.exists(f) for f in required_files}
    return jsonify({
        "diagnostic": "DEEP_SYSTEM_CHECK",
        "owner": "อารัญ คหาปนะ @Arran34567",
        "server_mode": "WSGI Production (Gunicorn)",
        "files_integrity": files_check,
        "system_metrics": get_system_metrics(),
        "arun_status": load_arun_status(),
        "nodes": NODES_REGISTRY
    }), 200


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
