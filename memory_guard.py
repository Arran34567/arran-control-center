# memory_guard.py - โดย อารัญ คหาปนะ
# กัน Memory Leak - Restart ตัวเองเมื่อ RAM เกิน

import os
import psutil
from hub_client import report_node


def _get_limit_percent() -> float:
    raw = os.environ.get("MEMORY_LIMIT_PERCENT", "85")
    try:
        val = float(raw)
        return val if 0 < val <= 100 else 85.0
    except ValueError:
        return 85.0


def _allow_restart() -> bool:
    return os.environ.get("MEMORY_ALLOW_RESTART", "true").strip().lower() in (
        "1",
        "true",
        "yes",
        "on",
    )


LIMIT_PERCENT = _get_limit_percent()


def _safe_report(status: str, note: str) -> None:
    try:
        report_node(
            node_id="memory-guard",
            name="Memory Guard",
            role="RAM Watchdog",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def check_memory(limit_percent: float = LIMIT_PERCENT) -> bool:
    mem = psutil.virtual_memory()
    used_percent = round(float(mem.percent), 2)
    print(f"RAM: {used_percent}% ใช้ไปแล้ว (เกณฑ์ {limit_percent}%)")

    if used_percent > limit_percent:
        should_restart = _allow_restart()
        action_text = "restarting" if should_restart else "alert only"
        print(f"RAM เกิน {limit_percent}%! ({action_text})")
        _safe_report(
            status="ALERT",
            note=f"RAM {used_percent}% > {limit_percent}%, {action_text}",
        )
        if should_restart:
            os._exit(1)
        return True

    _safe_report(
        status="ONLINE",
        note=f"RAM {used_percent}% normal",
    )
    return False


if __name__ == "__main__":
    check_memory()
