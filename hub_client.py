import json
import os
import urllib.error
import urllib.request
from datetime import datetime, timezone

HUB_NODES_URL = os.environ.get(
    "ARRAN_HUB_NODES_URL",
    "https://arran-v14.onrender.com/api/nodes",
)


def report_node(
    node_id: str,
    name: str,
    role: str,
    status: str = "ONLINE",
    url: str = "",
    note: str = "",
    timeout: int = 15,
) -> bool:
    if not node_id or not node_id.strip():
        print("[hub_client] missing node_id")
        return False

    payload = {
        "id": node_id.strip(),
        "name": name.strip(),
        "role": role.strip(),
        "status": status.strip(),
        "url": url.strip(),
        "note": note.strip(),
        "reported_at": datetime.now(timezone.utc).isoformat(),
    }

    data = json.dumps(payload).encode("utf-8")
    req = urllib.request.Request(
        HUB_NODES_URL,
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return 200 <= resp.status < 300
    except urllib.error.HTTPError as e:
        print(f"[hub_client] HTTP {e.code}: {e.read().decode('utf-8', errors='ignore')}")
        return False
    except Exception as e:
        print(f"[hub_client] error: {e}")
        return False
