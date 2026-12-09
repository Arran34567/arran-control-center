# Copyright (c) 2026 Arran Khahapana. All rights reserved.
# DIP Registration No. ว1.234567
# OWNER_ARAN_2026_TRACK0 - Arran Control Center v1.4 FIXED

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
@app.route("/api/clear-meals", methods=["POST"])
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

@app.route("/api/export")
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
    port = int(os.environ.get("PORT", 5000))
    host = os.environ.get("HOST", "0.0.0.0")
    print("=" * 60)
    print(" Arran Control Center v1.4.1 - Starting...")
    print(f" Owner: {OWNER} / {OWNER_EN}")
    print(f" Open: http://{host}:{port}")
    print("=" * 60)
    app.run(host=host, port=port, debug=False)
