# memory_guard.py - โดย อารัญ คหาปนะ
# กัน Memory Leak - Restart ตัวเองเมื่อ RAM เกิน

import os
import psutil
from hub_client import report_node

LIMIT_PERCENT = 85


def check_memory():
    mem = psutil.virtual_memory()
    print(f"RAM: {mem.percent}% ใช้ไปแล้ว")

    if mem.percent > LIMIT_PERCENT:
        print("RAM เกิน 85%! กำลัง Restart ตัวเอง...")
        try:
            report_node(
                node_id="memory-guard",
                name="Memory Guard",
                role="RAM Watchdog",
                status="ALERT",
                note=f"RAM {mem.percent}% > {LIMIT_PERCENT}%, restarting",
            )
        except Exception:
            pass
        os._exit(1)
        return True

    try:
        report_node(
            node_id="memory-guard",
            name="Memory Guard",
            role="RAM Watchdog",
            status="ONLINE",
            note=f"RAM {mem.percent}% normal",
        )
    except Exception:
        pass

    return False


if __name__ == "__main__":
    check_memory()
