# app.py - โดย อารัญ คหาปนะ
# Arran Control Center - ระบบตรวจสุขภาพ + ซิงก์ YouTube + แจ้งเตือน LINE
from flask import Flask, jsonify
from health_check import check_health
from youtube_sync import sync_youtube
from backup_manager import run_backup
from disk_watcher import check_disk
from memory_guard import check_memory

app = Flask(__name__)

@app.route("/")
def home():
    return jsonify({"status": "OK", "owner": "อารัญ คหาปนะ", "message": "พี่น้องไม่ทิ้งกัน"})

@app.route("/health")
def health():
    return jsonify(check_health())

@app.route("/youtube")
def youtube():
    return jsonify(sync_youtube())

@app.route("/backup")
def backup():
    return jsonify({"backup": run_backup()})

@app.route("/check")
def check_all():
    check_disk()
    check_memory()
    return jsonify({"disk": "checked", "memory": "checked", "health": check_health()})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000)
