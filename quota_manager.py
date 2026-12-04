# quota_manager.py - โดย อารัญ คหาปนะ
# กัน YouTube Quota หมด - ใช้แคชแทน
import json
import os
from datetime import datetime, timedelta

CACHE_FILE = "./cache/youtube_cache.json"
CACHE_HOURS = 6

def get_cached_data():
    if not os.path.exists(CACHE_FILE):
        return None
    with open(CACHE_FILE, encoding="utf-8") as f:
        data = json.load(f)
    saved = datetime.fromisoformat(data.get("saved_at", "2000-01-01"))
    if datetime.now() - saved < timedelta(hours=CACHE_HOURS):
        print("ใช้ข้อมูลจากแคช - ประหยัด Quota")
        return data.get("data")
    return None

def save_cache(data):
    os.makedirs("./cache", exist_ok=True)
    with open(CACHE_FILE, "w", encoding="utf-8") as f:
        json.dump({"saved_at": datetime.now().isoformat(), "data": data}, f, ensure_ascii=False)
    print("บันทึกแคชแล้ว")

if __name__ == "__main__":
    print(get_cached_data())
