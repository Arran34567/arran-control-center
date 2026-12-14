import json
import os
import time
import urllib.error
import urllib.request
from datetime import datetime, timezone

DEFAULT_HUB_URL = "https://arran-v14.onrender.com/api/nodes"


def _get_hub_urls() -> list[str]:
    multi_raw = os.environ.get("ARRAN_HUB_NODES_URLS", "").strip()
    if multi_raw:
        urls = [u.strip() for u in multi_raw.split(",") if u.strip()]
        if urls:
            return urls

    single_raw = os.environ.get("ARRAN_HUB_NODES_URL", DEFAULT_HUB_URL).strip()
    return [single_raw] if single_raw else [DEFAULT_HUB_URL]


def _get_api_key() -> str:
    for key_name in ("ARRAN_API_KEY", "HUB_API_KEY", "API_KEY"):
        val = os.environ.get(key_name, "").strip()
        if val:
            return val
    return ""


def _post_with_retry(
    target_url: str,
    data: bytes,
    headers: dict[str, str],
    timeout: int,
    retries: int = 2,
) -> bool:
    for attempt in range(1, retries + 1):
        req = urllib.request.Request(
            target_url,
            data=data,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if 200 <= int(resp.status) < 300:
                    return True
                print(f"[hub_client] unexpected HTTP {resp.status} from {target_url}")
                return False
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            print(f"[hub_client] HTTP {e.code} from {target_url}: {body}")
            # ถ้าเป็น 401/403 ไม่ต้องยิงซ้ำ ให้เช็ก API_KEY ใน Render Environment
            if e.code in (401, 403):
                return False
        except Exception as e:
            print(f"[hub_client] attempt {attempt}/{retries} error from {target_url}: {e}")
            if attempt < retries:
                time.sleep(2)
    return False


def report_node(
    node_id: str,
    name: str,
    role: str,
    status: str = "ONLINE",
    url: str = "",
    note: str = "",
    timeout: int = 25,
) -> bool:
    if not node_id or not str(node_id).strip():
        print("[hub_client] missing node_id")
        return False

    payload = {
        "id": str(node_id).strip(),
        "name": str(name or "").strip(),
        "role": str(role or "").strip(),
        "status": str(status or "ONLINE").strip(),
        "url": str(url or "").strip(),
        "note": str(note or "").strip(),
        "reported_at": datetime.now(timezone.utc).isoformat(),
    }
    data = json.dumps(payload).encode("utf-8")

    headers = {"Content-Type": "application/json"}
    api_key = _get_api_key()
    if api_key:
        headers["X-API-Key"] = api_key
    else:
        print("[hub_client] warning: API_KEY is not set in environment")

    any_success = False
    for target_url in _get_hub_urls():
        if _post_with_retry(target_url, data, headers, timeout=timeout, retries=2):
            any_success = True

    return any_success
