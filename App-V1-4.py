from flask import Flask, jsonify
import json
import os

app = Flask(__name__)

OWNER = "อารัญ คหาปนะ"
STATUS_FILE = "ARUN_STATUS.json"

def load_system_status():
    if os.path.exists(STATUS_FILE):
        try:
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"owner": OWNER, "status": "OK", "system": "ARUN ระบบจริง"}

@app.route("/")
def home():
    sys_info = load_system_status()
    owner_name = sys_info.get("owner", OWNER)
    sys_name = sys_info.get("system", "ARUN ระบบจริง")
    sys_status = sys_info.get("status", "OK")

    return f"""
    <html>
    <head>
        <meta charset="utf-8">
        <meta name="viewport" content="width=device-width, initial-scale=1">
        <title>ARRAN CONTROL CENTER</title>
    </head>
    <body style="background:#0f172a;color:white;text-align:center;font-family:sans-serif;padding:50px;">
        <h1>🟢 ARRAN CONTROL CENTER</h1>
        <h2>พี่น้องไม่ทิ้งกัน</h2>
        <p>เจ้าของ: {owner_name} - สิทธิ์ขาดหนึ่งเดียว</p>
        <p>ระบบหลัก: {sys_name}</p>
        <p>สุขภาพเซิร์ฟเวอร์: {sys_status}</p>
        <p>YouTube Sync: พร้อม</p>
        <p>LINE Notify: พร้อม</p>
        <br><br>
        <p style="color:#22c55e;">● {sys_name} - สถานะ {sys_status}</p>
    </body>
    </html>
    """

@app.route("/health")
@app.route("/api/status")
def status():
    sys_info = load_system_status()
    return jsonify({
        "ok": True,
        "owner": sys_info.get("owner", OWNER),
        "system": sys_info.get("system", "ARUN ระบบจริง"),
        "status": sys_info.get("status", "OK")
    })

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port)
