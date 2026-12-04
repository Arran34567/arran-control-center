# youtube_sync.py - โดย อารัญ คหาปนะ
# ซิงก์ยอด YouTube Subs / Views / Videos
import os
import requests
from quota_manager import get_cached_data, save_cache

API_KEY = os.getenv("YOUTUBE_API_KEY", "")
CHANNEL_ID = os.getenv("YOUTUBE_CHANNEL_ID", "")

def sync_youtube():
    cached = get_cached_data()
    if cached:
        return cached
    if not API_KEY or not CHANNEL_ID:
        print("ยังไม่ได้ตั้งค่า YOUTUBE_API_KEY")
        return {"subs": 0, "views": 0, "videos": 0}
    try:
        url = "https://www.googleapis.com/youtube/v3/channels"
        r = requests.get(url, params={"part": "statistics", "id": CHANNEL_ID, "key": API_KEY}, timeout=10)
        stats = r.json()["items"][0]["statistics"]
        data = {"subs": int(stats["subscriberCount"]), "views": int(stats["viewCount"]), "videos": int(stats["videoCount"])}
        save_cache(data)
        print(f"ซิงก์ YouTube สำเร็จ: {data}")
        return data
    except Exception as e:
        print(f"ซิงก์ไม่สำเร็จ: {e}")
        return {"subs": 0, "views": 0, "videos": 0}

if __name__ == "__main__":
    print(sync_youtube())
