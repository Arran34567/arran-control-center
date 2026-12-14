# line_notify.py - โดย อารัญ คหาปนะ
# แจ้งเตือน LINE เมื่อระบบมีปัญหา

import os
import requests

TOKEN = os.getenv("LINE_TOKEN", "").strip()
USER_ID = os.getenv("LINE_USER_ID", "").strip()
LINE_PUSH_URL = "https://api.line.me/v2/bot/message/push"
MAX_TEXT_LEN = 5000


def send_line(message: str) -> bool:
    text = str(message or "").strip()
    if not text:
        print("ไม่มีข้อความสำหรับส่ง LINE")
        return False

    if len(text) > MAX_TEXT_LEN:
        text = text[: MAX_TEXT_LEN - 3] + "..."

    token = os.getenv("LINE_TOKEN", TOKEN).strip()
    user_id = os.getenv("LINE_USER_ID", USER_ID).strip()

    if not token or not user_id:
        print("ยังไม่ได้ตั้งค่า LINE_TOKEN / LINE_USER_ID")
        print(f"[จำลองส่ง LINE] {text}")
        return False

    try:
        r = requests.post(
            LINE_PUSH_URL,
            headers={
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json",
            },
            json={
                "to": user_id,
                "messages": [{"type": "text", "text": text}],
            },
            timeout=10,
        )
        print(f"ส่ง LINE แล้ว: {r.status_code}")
        if r.status_code != 200:
            print(f"รายละเอียดจาก LINE: {r.text}")
        return r.status_code == 200
    except Exception as e:
        print(f"ส่ง LINE ไม่สำเร็จ: {e}")
        return False


if __name__ == "__main__":
    send_line("ทดสอบแจ้งเตือนจาก Arran Control Center - พี่น้องไม่ทิ้งกัน")
