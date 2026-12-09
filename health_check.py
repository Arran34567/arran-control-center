# health_check.py - โดย อารัญ คหาปนะ
# ตรวจสุขภาพระบบรวมและรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import urllib.request
from hub_client import report_node

DEFAULT_HEALTH_URL = os.environ.get(
    "ARRAN_HEALTH_URL",
    "https://arran-v14.onrender.com/health",
)


def check_system_health(url: str = DEFAULT_HEALTH_URL, timeout: int = 10) -> bool:
    if url:
        try:
            req = urllib.request.Request(url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ok = 200 <= resp.status < 300
                print(f"Health ({url}): HTTP {resp.status}")
                try:
                    report_node(
                        node_id="health-check",
                        name="Health Check",
                        role="System Health Probe",
                        status="ONLINE" if ok else "ALERT",
                        url=url,
                        note=f"HTTP {resp.status} ({url})",
                    )
                except Exception:
                    pass
                return ok
        except Exception as e:
            print(f"Health ({url}) error: {e}")
            try:
                report_node(
                    node_id="health-check",
                    name="Health Check",
                    role="System Health Probe",
                    status="ALERT",
                    url=url,
                    note=f"Health check failed: {e}",
                )
            except Exception:
                pass
            return False

    print("Health Check: active")
    try:
        report_node(
            node_id="health-check",
            name="Health Check",
            role="System Health Probe",
            status="ONLINE",
            note="health_check active",
        )
    except Exception:
        pass
    return True


if __name__ == "__main__":
    check_system_health()
