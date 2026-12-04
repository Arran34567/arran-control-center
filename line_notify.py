# line_notify.py - โดย อารัญ คหาปนะ
# แจ้งเตือน LINE เมื่อระบบมีปัญหา
import os
import requests

TOKEN = os.getenv("LINE_TOKEN", "")
USER_ID = os.getenv("LINE_USER_ID", "")

def send_line(message):
    if not TOKEN or not USER_ID:
        print("ยังไม่ได้ตั้งค่า LINE_TOKEN / LINE_USER_ID")
        print(f"[จำลองส่ง LINE] {message}")
        return False
    try:
        r = requests.post(
            "https://api.line.me/v2/bot/message/push",
            headers={"Authorization": f"Bearer {TOKEN}", "Content-Type": "application/json"},
            json={"to": USER_ID, "messages": [{"type": "text", "text": message}]},
            timeout=10,
        )
        print(f"ส่ง LINE แล้ว: {r.status_code}")
        return r.status_code == 200
    except Exception as e:
        print(f"ส่ง LINE ไม่สำเร็จ: {e}")
        return False

if __name__ == "__main__":
    send_line("ทดสอบแจ้งเตือนจาก Arran Control Center - พี่น้องไม่ทิ้งกัน")
