# disk_watcher.py - โดย อารัญ คหาปนะ
# ตรวจพื้นที่ดิสก์และรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import shutil
from hub_client import report_node

LIMIT_PERCENT = 85
TARGET_PATH = os.environ.get("DISK_WATCH_PATH", "/")


def check_disk(path: str = TARGET_PATH, limit_percent: float = LIMIT_PERCENT) -> bool:
    usage = shutil.disk_usage(path)
    used_percent = round((usage.used / usage.total) * 100, 2) if usage.total > 0 else 0.0
    print(f"Disk ({path}): {used_percent}% ใช้ไปแล้ว")

    if used_percent > limit_percent:
        print(f"Disk เกิน {limit_percent}%! แจ้งเตือนเข้าศูนย์กลาง...")
        try:
            report_node(
                node_id="disk-watcher",
                name="Disk Watcher",
                role="Disk & Log Monitor",
                status="ALERT",
                note=f"Disk {used_percent}% > {limit_percent}% ({path})",
            )
        except Exception:
            pass
        return True

    try:
        report_node(
            node_id="disk-watcher",
            name="Disk Watcher",
            role="Disk & Log Monitor",
            status="ONLINE",
            note=f"Disk {used_percent}% normal ({path})",
        )
    except Exception:
        pass

    return False


if __name__ == "__main__":
    check_disk()
