# disk_watcher.py - โดย อารัญ คหาปนะ
# ตรวจพื้นที่ดิสก์และรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import shutil
from hub_client import report_node


def _get_limit_percent() -> float:
    raw = os.environ.get("DISK_LIMIT_PERCENT", "85")
    try:
        val = float(raw)
        return val if 0 < val <= 100 else 85.0
    except ValueError:
        return 85.0


LIMIT_PERCENT = _get_limit_percent()
TARGET_PATH = os.environ.get("DISK_WATCH_PATH", "/")


def check_disk(path: str = TARGET_PATH, limit_percent: float = LIMIT_PERCENT) -> bool:
    usage = shutil.disk_usage(path)
    used_percent = round((usage.used / usage.total) * 100, 2) if usage.total > 0 else 0.0
    print(f"Disk ({path}): {used_percent}% ใช้ไปแล้ว (เกณฑ์ {limit_percent}%)")

    is_alert = used_percent > limit_percent
    status = "ALERT" if is_alert else "ONLINE"
    note = (
        f"Disk {used_percent}% > {limit_percent}% ({path})"
        if is_alert
        else f"Disk {used_percent}% normal ({path})"
    )

    if is_alert:
        print(f"Disk เกิน {limit_percent}%! แจ้งเตือนเข้าศูนย์กลาง...")

    try:
        report_node(
            node_id="disk-watcher",
            name="Disk Watcher",
            role="Disk & Log Monitor",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")

    return is_alert


if __name__ == "__main__":
    check_disk()
