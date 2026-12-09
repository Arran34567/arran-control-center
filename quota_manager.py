# quota_manager.py - โดย อารัญ คหาปนะ
# กัน YouTube Quota หมด - ใช้แคชแทน

import json
import os
from datetime import datetime, timedelta
from hub_client import report_node

CACHE_FILE = "./cache/youtube_cache.json"
CACHE_HOURS = 6


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="quota-manager",
            name="Quota Manager",
            role="YouTube Quota & Cache Guard",
            status=status,
            note=note,
        )
    except Exception:
        pass


def get_cached_data():
    if not os.path.exists(CACHE_FILE):
        return None
    try:
        with open(CACHE_FILE, encoding="utf-8") as f:
            data = json.load(f)
        saved = datetime.fromisoformat(data.get("saved_at", "2000-01-01"))
        if datetime.now() - saved < timedelta(hours=CACHE_HOURS):
            print("ใช้ข้อมูลจากแคช - ประหยัด Quota")
            _notify_hub("ONLINE", f"Cache hit ({CACHE_HOURS}h window)")
            return data.get("data")
        return None
    except Exception as e:
        print(f"อ่านแคชไม่สำเร็จ: {e}")
        _notify_hub("ALERT", f"Cache read error: {e}")
        return None


def save_cache(data):
    try:
        os.makedirs("./cache", exist_ok=True)
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {"saved_at": datetime.now().isoformat(), "data": data},
                f,
                ensure_ascii=False,
            )
        print("บันทึกแคชแล้ว")
        _notify_hub("ONLINE", "YouTube cache saved")
    except Exception as e:
        print(f"บันทึกแคชไม่สำเร็จ: {e}")
        _notify_hub("ALERT", f"Cache save error: {e}")
        raise


if __name__ == "__main__":
    print(get_cached_data())
