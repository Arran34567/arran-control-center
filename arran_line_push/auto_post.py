# auto_post.py - ARRAN Auto-Post
# เจ้าของสิทธิ์: อารัญ คหาปนะ - พี่น้องไม่ทิ้งกัน
import os, requests

HUB_URL = "https://arran-control-center.onrender.com/api/events"
PAGE_ID = os.getenv("FB_PAGE_ID", "")
PAGE_TOKEN = os.getenv("FB_PAGE_TOKEN", "")

def get_new_events():
    try:
        r = requests.get(HUB_URL, timeout=20)
        print("HUB:", r.status_code)
        return r.json()
    except Exception as e:
        print("เชื่อมส่วนกลางไม่ได้:", e)
        return []

def post_to_facebook(message, link):
    if not PAGE_ID or not PAGE_TOKEN:
        print("ยังไม่มี Token - โหมดทดสอบ")
        print(message)
        return False
    url = f"https://graph.facebook.com/v19.0/{PAGE_ID}/feed"
    data = {"message": message, "link": link, "access_token": PAGE_TOKEN}
    r = requests.post(url, data=data, timeout=20)
    print("FB:", r.status_code, r.text[:200])
    return r.status_code == 200

if __name__ == "__main__":
    print("=== ARRAN Auto-Post เริ่มทำงาน ===")
    events = get_new_events()
    print("เจอ events:", events)
    msg = "👑 สิทธิ์ขาดหนึ่งเดียว - อารัญ คหาปนะ\n\n📚 Aran Kahapa Research v12\n© อารัญ คหาปนะ - พี่น้องไม่ทิ้งกัน"
    link = "https://arran34567.github.io/arran-control-center/Aran_Kahapa_Research_v12/"
    post_to_facebook(msg, link)
    print("=== จบ ===")
