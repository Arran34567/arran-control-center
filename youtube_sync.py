# youtube_sync.py - โดย อารัญ คหาปนะ
# ซิงก์ยอด YouTube Subs / Views / Videos แบบอัปเกรด (มี fallback อ่านข้อมูลสำรองในโปรเจกต์)

import json
import os
import requests

from hub_client import report_node
from quota_manager import get_cached_data, save_cache

YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
FALLBACK_JSON_FILES = (
    "CLOUD_SYNC_LOG_V31.json",
    "ARUN_STATUS.json",
    "ARRAN_PROOF.json",
)


def _normalize_stats(raw: dict | None) -> dict:
    if not isinstance(raw, dict):
        return {"subs": 0, "views": 0, "videos": 0}

    nested = raw.get("youtube") if isinstance(raw.get("youtube"), dict) else raw
    subs = int(
        nested.get("subs", nested.get("subscribers", nested.get("subscriberCount", 0)))
        or 0
    )
    views = int(
        nested.get("views", nested.get("viewCount", 0))
        or 0
    )
    videos = int(
        nested.get("videos", nested.get("videoCount", 0))
        or 0
    )
    return {"subs": subs, "views": views, "videos": videos}


def _has_any_stats(data: dict) -> bool:
    return any(int(data.get(k, 0) or 0) > 0 for k in ("subs", "views", "videos"))


def _read_local_fallback_stats() -> dict:
    for path in FALLBACK_JSON_FILES:
        if not os.path.exists(path):
            continue
        try:
            with open(path, "r", encoding="utf-8") as f:
                payload = json.load(f)
            if isinstance(payload, dict):
                stats = _normalize_stats(payload)
                if _has_any_stats(stats):
                    return stats
                for key in ("youtube_stats", "channel", "stats", "data"):
                    if isinstance(payload.get(key), dict):
                        nested_stats = _normalize_stats(payload[key])
                        if _has_any_stats(nested_stats):
                            return nested_stats
        except Exception:
            continue
    return {"subs": 0, "views": 0, "videos": 0}


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="youtube-sync",
            name="YouTube Sync",
            role="YouTube Metrics Sync",
            status=status,
            note=note[:180],
        )
    except Exception as exc:
        print(f"[youtube_sync] แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def sync_youtube(force_refresh: bool = False) -> dict:
    if not force_refresh:
        cached = _normalize_stats(get_cached_data())
        if _has_any_stats(cached):
            _notify_hub(
                "ONLINE",
                f"Cache active · Subs={cached['subs']} Views={cached['views']} Videos={cached['videos']}",
            )
            return cached

    api_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    channel_id = (os.getenv("YOUTUBE_CHANNEL_ID") or "").strip()

    if not api_key or not channel_id:
        fallback = _read_local_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _notify_hub(
                "ONLINE",
                f"Local fallback · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
            )
            return fallback

        print("[youtube_sync] ยังไม่ได้ตั้งค่า YOUTUBE_API_KEY หรือ YOUTUBE_CHANNEL_ID และไม่พบข้อมูลสำรอง")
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

        stats_raw = items[0].get("statistics") or {}
        data = {
            "subs": int(stats_raw.get("subscriberCount", 0) or 0),
            "views": int(stats_raw.get("viewCount", 0) or 0),
            "videos": int(stats_raw.get("videoCount", 0) or 0),
        }

        if _has_any_stats(data):
            save_cache(data)
            _notify_hub(
                "ONLINE",
                f"Live API · Subs={data['subs']} Views={data['views']} Videos={data['videos']}",
            )
            return data

        fallback = _read_local_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _notify_hub(
                "ONLINE",
                f"Fallback after empty API · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
            )
            return fallback

        _notify_hub("ONLINE", "Live API connected (0 stats)")
        return data

    except Exception as exc:
        print(f"[youtube_sync] ซิงก์ไม่สำเร็จ: {exc}")
        cached = _normalize_stats(get_cached_data())
        if _has_any_stats(cached):
            _notify_hub(
                "ONLINE",
                f"Stale cache used · Subs={cached['subs']} Views={cached['views']} Videos={cached['videos']}",
            )
            return cached

        fallback = _read_local_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _notify_hub(
                "ONLINE",
                f"Local fallback used · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
            )
            return fallback

        _notify_hub("ALERT", f"YouTube sync error: {exc}")
        return {"subs": 0, "views": 0, "videos": 0}


if __name__ == "__main__":
    print(sync_youtube())
