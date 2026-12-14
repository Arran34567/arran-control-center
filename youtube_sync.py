# youtube_sync.py - โดย อารัญ คหาปนะ
# ซิงก์ยอด YouTube Subs / Views / Videos

import os
import requests
from hub_client import report_node
from quota_manager import get_cached_data, save_cache

API_KEY = os.getenv("YOUTUBE_API_KEY", "").strip()
CHANNEL_ID = os.getenv("YOUTUBE_CHANNEL_ID", "").strip()
YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="youtube-sync",
            name="YouTube Sync",
            role="YouTube Metrics Sync",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def sync_youtube(force_refresh: bool = False) -> dict:
    if not force_refresh:
        cached = get_cached_data()
        if isinstance(cached, dict) and any(
            int(cached.get(k, 0) or 0) > 0 for k in ("subs", "views", "videos")
        ):
            _notify_hub("ONLINE", "YouTube sync served from cache")
            return {
                "subs": int(cached.get("subs", 0) or 0),
                "views": int(cached.get("views", 0) or 0),
                "videos": int(cached.get("videos", 0) or 0),
            }

    api_key = os.getenv("YOUTUBE_API_KEY", API_KEY).strip()
    channel_id = os.getenv("YOUTUBE_CHANNEL_ID", CHANNEL_ID).strip()

    if not api_key or not channel_id:
        print("ยังไม่ได้ตั้งค่า YOUTUBE_API_KEY หรือ YOUTUBE_CHANNEL_ID")
        _notify_hub("ALERT", "Missing YOUTUBE_API_KEY or YOUTUBE_CHANNEL_ID")
        return {"subs": 0, "views": 0, "videos": 0}

    try:
        resp = requests.get(
            YOUTUBE_CHANNELS_URL,
            params={
                "part": "statistics",
                "id": channel_id,
                "key": api_key,
            },
            timeout=10,
        )
        resp.raise_for_status()
        payload = resp.json() or {}
        items = payload.get("items") or []
        if not items:
            raise ValueError(f"No channel found for ID: {channel_id}")

        stats = items[0].get("statistics") or {}
        data = {
            "subs": int(stats.get("subscriberCount", 0) or 0),
            "views": int(stats.get("viewCount", 0) or 0),
            "videos": int(stats.get("videoCount", 0) or 0),
        }
        save_cache(data)
        print(f"ซิงก์ YouTube สำเร็จ: {data}")
        _notify_hub(
            "ONLINE",
            f"Subs={data['subs']} Views={data['views']} Videos={data['videos']}",
        )
        return data
    except Exception as exc:
        print(f"ซิงก์ไม่สำเร็จ: {exc}")
        _notify_hub("ALERT", f"YouTube sync error: {exc}")
        return {"subs": 0, "views": 0, "videos": 0}


if __name__ == "__main__":
    print(sync_youtube())
