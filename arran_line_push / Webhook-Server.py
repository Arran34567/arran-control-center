"""
Arran LINE Command Bot - พิมพ์สั่งบอทได้เลย
รัน: pip install flask
     python webhook_server.py
     เปิดอีก terminal: ngrok http 5000
     เอา URL https + /callback ไปใส่ LINE Developers > Webhook URL

คำสั่งที่ใช้ได้ (พิมพ์หาบอทใน LINE):
  เช็ค / status / สถานะ  -> เช็ค CPU/RAM/Disk ตอนนี้เลย
  กราฟ / chart          -> ส่งกราฟรูป (ต้องมี GITHUB_TOKEN ไม่งั้นส่งเป็นข้อความบอก)
  รายวัน / daily         -> ส่งรายงานรายวันตอนนี้เลย
  รายสัปดาห์ / weekly    -> ส่งสรุปรายสัปดาห์ตอนนี้เลย
  รายเดือน / monthly     -> ส่งสรุปรายเดือนตอนนี้เลย
  ช่วย / help / เมนู     -> โชว์เมนูคำสั่ง
  hi / สวัสดี            -> ทักทาย + โชว์เมนู + เซฟ userId
"""
import json
import os
import pathlib

try:
    from flask import Flask, request
except ImportError:
    Flask = None
    print("❌ ยังไม่มี Flask รัน: pip install flask")

BASE = pathlib.Path(__file__).parent
try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
try:
    _p = BASE / ".env"
    if _p.exists():
        for _line in _p.read_text(encoding="utf-8").splitlines():
            if "=" in _line and not _line.strip().startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
except Exception:
    pass

import urllib.request
import urllib.error

app = Flask(__name__) if Flask else None

def _reply(reply_token, text):
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
    if not token or not reply_token:
        print(f"[SIMULATED REPLY] {text}")
        return True
    url = "https://api.line.me/v2/bot/message/reply"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    payload = {"replyToken": reply_token, "messages": [{"type": "text", "text": text}]}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req) as resp:
            print(f"✅ Reply สำเร็จ: {resp.status}")
            return True
    except Exception as e:
        print(f"❌ Reply error: {e}")
        return False

MENU = ("👑 Arran AI - เมนูคำสั่ง\n"
        "-----------------------------------\n"
        "พิมพ์คำใดคำหนึ่งส่งมาหาบอท:\n"
        "• เช็ค - เช็ค CPU/RAM/Disk ตอนนี้\n"
        "• กราฟ - ส่งกราฟรูป 24 ชม.\n"
        "• รายวัน - ส่งรายงานรายวัน\n"
        "• รายสัปดาห์ - ส่งสรุปรายสัปดาห์\n"
        "• รายเดือน - ส่งสรุปรายเดือน\n"
        "• ช่วย - โชว์เมนูนี้อีกครั้ง")

def handle_command(text):
    """คืนข้อความตอบกลับตามคำสั่ง - แยกฟังก์ชันไว้เทสได้โดยไม่ต้องมี LINE"""
    t = (text or "").strip().lower()
    # import ช้าๆ ตรงนี้ จะได้ไม่พังถ้าไฟล์อื่นยังไม่พร้อม
    try:
        from daily_report_monitor import get_stats, generate_daily_report, generate_weekly_report, generate_monthly_report
    except Exception as e:
        return f"❌ ระบบยังไม่พร้อม: {e}"
    if t in ("เช็ค", "check", "status", "สถานะ", "เช็คระบบ"):
        s = get_stats()
        ok = "✅ ปกติ" if s["cpu"] < 90 and s["ram"] < 90 and s["disk"] < 90 else "⚠️ มีตัวเกิน 90%!"
        return f"📊 สถานะระบบตอนนี้\n-----------------------------------\n🔥 CPU: {s['cpu']}%\n🧠 RAM: {s['ram']}%\n💾 Disk: {s['disk']}%\n-----------------------------------\n{ok}"
    if t in ("กราฟ", "chart", "graph"):
        try:
            from send_chart_image import send_daily_chart
            ok = send_daily_chart()
            return "✅ ส่งกราฟให้แล้ว ดูข้อความถัดไป 👆" if ok else "⚠️ ส่งกราฟไม่สำเร็จ - เช็คว่ามี GITHUB_TOKEN + GITHUB_REPO ใน .env หรือยัง"
        except Exception as e:
            return f"❌ ส่งกราฟไม่สำเร็จ: {e}"
    if t in ("รายวัน", "daily", "รายงาน"):
        return generate_daily_report()
    if t in ("รายสัปดาห์", "weekly", "สัปดาห์"):
        return generate_weekly_report()
    if t in ("รายเดือน", "monthly", "เดือน"):
        return generate_monthly_report()
    if t in ("ช่วย", "help", "เมนู", "menu", "คำสั่ง"):
        return MENU
    if t in ("hi", "hello", "สวัสดี", "หวัดดี"):
        return f"👋 สวัสดีครับ ผม Arran AI Bot\n\n{MENU}"
    return f"❓ ไม่เข้าใจคำว่า '{text}' ครับ\n\n{MENU}"

if app:
    @app.route("/callback", methods=["POST"])
    def callback():
        body = request.get_json(force=True, silent=True) or {}
        print("\n===== NEW WEBHOOK =====")
        print(json.dumps(body, indent=2, ensure_ascii=False))
        for event in body.get("events", []):
            source = event.get("source", {})
            user_id = source.get("userId")
            msg = event.get("message", {}) or {}
            text = msg.get("text", "") if msg.get("type") == "text" else ""
            reply_token = event.get("replyToken", "")
            print(f"👉 USER_ID: {user_id} | ข้อความ: {text}")
            if user_id:
                (BASE / "user_id.txt").write_text(user_id, encoding="utf-8")
                print(f"✅ เซฟ userId ลง user_id.txt แล้ว")
            if text and reply_token:
                answer = handle_command(text)
                _reply(reply_token, answer)
        return "OK", 200

    @app.route("/", methods=["GET"])
    def home():
        return "Arran LINE Command Bot is running! พิมพ์ เช็ค / กราฟ / รายวัน / ช่วย หาบอทได้เลย"

if __name__ == "__main__":
    print("="*55)
    print("👑 Arran LINE Command Bot")
    print("1. เปิดอีก terminal: ngrok http 5000")
    print("2. เอา URL https + /callback ไปใส่ LINE Developers")
    print("3. พิมพ์ เช็ค / กราฟ / รายวัน / ช่วย หาบอท")
    print("="*55)
    app.run(host="0.0.0.0", port=5000, debug=False)
