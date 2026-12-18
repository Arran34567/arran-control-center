import os
import threading
import time
from datetime import datetime, timezone
from typing import Callable

_WORKER_STARTED = False
_WORKER_LOCK = threading.Lock()


def _utc_now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")


def start_automation_worker(
    tick_callback: Callable[[str], None],
    interval_seconds: int = 300,
) -> bool:
    global _WORKER_STARTED
    enabled = os.getenv("AUTO_WORKER_ENABLED", "1").strip().lower() in {"1", "true", "yes", "on"}
    if not enabled:
        return False

    with _WORKER_LOCK:
        if _WORKER_STARTED:
            return False
        _WORKER_STARTED = True

    safe_interval = max(60, int(interval_seconds))

    def _loop() -> None:
        while True:
            time.sleep(safe_interval)
            try:
                tick_callback(_utc_now())
            except Exception as exc:
                print(f"[AUTO-WORKER] error: {exc}")

    threading.Thread(target=_loop, name="arran-auto-worker", daemon=True).start()
    print(f"[AUTO-WORKER] started (interval={safe_interval}s)")
    return True
