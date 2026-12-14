# health_check.py - โดย อารัญ คหาปนะ
# ตรวจสุขภาพระบบรวมและรายงานสถานะเข้า ARRAN CONTROL CENTER

import os
import urllib.request
from urllib.parse import urlparse
from hub_client import report_node

DEFAULT_HEALTH_URL = os.environ.get(
    "ARRAN_HEALTH_URL",
    "https://arran-v14.onrender.com/health",
).strip()


def _safe_report(status: str, note: str, url: str | None = None) -> None:
    try:
        report_node(
            node_id="health-check",
            name="Health Check",
            role="System Health Probe",
            status=status,
            url=url,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def check_system_health(url: str = DEFAULT_HEALTH_URL, timeout: int = 10) -> bool:
    clean_url = (url or "").strip()

    if clean_url:
        parsed = urlparse(clean_url)
        if parsed.scheme not in ("http", "https") or not parsed.netloc:
            msg = f"Invalid health URL: {clean_url}"
            print(msg)
            _safe_report("ALERT", msg, url=clean_url)
            return False

        try:
            req = urllib.request.Request(clean_url, method="GET")
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                status_code = getattr(resp, "status", None) or resp.getcode() or 0
                ok = 200 <= int(status_code) < 300
                print(f"Health ({clean_url}): HTTP {status_code}")
                _safe_report(
                    status="ONLINE" if ok else "ALERT",
                    note=f"HTTP {status_code} ({clean_url})",
                    url=clean_url,
                )
                return ok
        except Exception as exc:
            print(f"Health ({clean_url}) error: {exc}")
            _safe_report(
                status="ALERT",
                note=f"Health check failed: {exc}",
                url=clean_url,
            )
            return False

    print("Health Check: active")
    _safe_report("ONLINE", "health_check active")
    return True


if __name__ == "__main__":
    check_system_health()
