# disk_watcher.py - โดย อารัญ คหาปนะ
# กัน Disk เต็ม - ลบ Log เก่าอัตโนมัติ
import os
import shutil
import time
from datetime import datetime, timedelta

LOG_DIR = "./logs"
LIMIT_PERCENT = 85
KEEP_DAYS = 7

def check_disk():
    total, used, free = shutil.disk_usage("/")
    percent = used / total * 100
    print(f"Disk: {percent:.1f}% ใช้ไปแล้ว")
    if percent > LIMIT_PERCENT:
        print("Disk ใกล้เต็ม! กำลังลบ Log เก่า...")
        cutoff = datetime.now() - timedelta(days=KEEP_DAYS)
        if os.path.exists(LOG_DIR):
            for f in os.listdir(LOG_DIR):
                fp = os.path.join(LOG_DIR, f)
                if os.path.getmtime(fp) < cutoff.timestamp():
                    os.remove(fp)
                    print(f"ลบ Log เก่า: {f}")
        return True
    return False

if __name__ == "__main__":
    check_disk()
