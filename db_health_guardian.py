# db_health_guardian.py - โดย อารัญ คหาปนะ
# ตรวจสุขภาพฐานข้อมูลและรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import sqlite3
from hub_client import report_node

DEFAULT_DB_PATH = os.environ.get("DB_PATH", "")


def check_db_health(db_path: str = DEFAULT_DB_PATH) -> bool:
    if db_path and os.path.exists(db_path):
        try:
            conn = sqlite3.connect(db_path, timeout=5)
            cur = conn.cursor()
            cur.execute("PRAGMA quick_check;")
            result = cur.fetchone()
            conn.close()

            ok = bool(result and str(result[0]).lower() == "ok")
            print(f"DB ({db_path}): {'OK' if ok else result}")
            try:
                report_node(
                    node_id="db-health-guardian",
                    name="DB Health Guardian",
                    role="Database Health Guard",
                    status="ONLINE" if ok else "ALERT",
                    note=f"DB quick_check: {result[0] if result else 'unknown'} ({db_path})",
                )
            except Exception:
                pass
            return ok
        except Exception as e:
            print(f"DB ({db_path}) error: {e}")
            try:
                report_node(
                    node_id="db-health-guardian",
                    name="DB Health Guardian",
                    role="Database Health Guard",
                    status="ALERT",
                    note=f"DB error: {e}",
                )
            except Exception:
                pass
            return False

    print("DB Health Guardian: active (no local DB_PATH configured)")
    try:
        report_node(
            node_id="db-health-guardian",
            name="DB Health Guardian",
            role="Database Health Guard",
            status="ONLINE",
            note="db_health_guardian active",
        )
    except Exception:
        pass
    return True


if __name__ == "__main__":
    check_db_health()
