# db_health_guardian.py - โดย อารัญ คหาปนะ
# ตรวจสุขภาพฐานข้อมูลและรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import sqlite3
from hub_client import report_node

DEFAULT_DB_PATH = os.environ.get("DB_PATH", "").strip()


def _safe_report(status: str, note: str) -> None:
    try:
        report_node(
            node_id="db-health-guardian",
            name="DB Health Guardian",
            role="Database Health Guard",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def check_db_health(db_path: str = DEFAULT_DB_PATH) -> bool:
    clean_path = (db_path or "").strip()

    if clean_path:
        if not os.path.exists(clean_path):
            msg = f"DB file not found: {clean_path}"
            print(msg)
            _safe_report("ALERT", msg)
            return False

        try:
            with sqlite3.connect(clean_path, timeout=5) as conn:
                cur = conn.cursor()
                cur.execute("PRAGMA quick_check;")
                result = cur.fetchone()

            detail = result[0] if result else "unknown"
            ok = bool(result and str(detail).lower() == "ok")
            print(f"DB ({clean_path}): {'OK' if ok else detail}")
            _safe_report(
                status="ONLINE" if ok else "ALERT",
                note=f"DB quick_check: {detail} ({clean_path})",
            )
            return ok
        except Exception as exc:
            print(f"DB ({clean_path}) error: {exc}")
            _safe_report("ALERT", f"DB error: {exc}")
            return False

    print("DB Health Guardian: active (no local DB_PATH configured)")
    _safe_report("ONLINE", "db_health_guardian active")
    return True


if __name__ == "__main__":
    check_db_health()
