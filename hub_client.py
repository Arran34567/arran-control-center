import json
import os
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


def report_node(
    node_id: str,
    name: str,
    role: str,
    status: str = "ONLINE",
    url: str = "",
    note: str = "",
    timeout: int = 15,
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

    any_success = False
    for target_url in _get_hub_urls():
        req = urllib.request.Request(
            target_url,
            data=data,
            headers=headers,
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                ok = 200 <= int(resp.status) < 300
                if ok:
                    any_success = True
                else:
                    print(f"[hub_client] unexpected HTTP {resp.status} from {target_url}")
        except urllib.error.HTTPError as e:
            body = e.read().decode("utf-8", errors="ignore")
            print(f"[hub_client] HTTP {e.code} from {target_url}: {body}")
        except Exception as e:
            print(f"[hub_client] error from {target_url}: {e}")

    return any_success
