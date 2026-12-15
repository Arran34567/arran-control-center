# youtube_sync.py - โดย อารัญ คหาปนะ
# ซิงก์ยอด YouTube Subs / Views / Videos แบบอัปเกรด (มี fallback อ่านข้อมูลสำรองในโปรเจกต์ + SQLite DB)

import json
import os
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
import requests
from hub_client import report_node
from quota_manager import get_cached_data, save_cache

YOUTUBE_CHANNELS_URL = "https://www.googleapis.com/youtube/v3/channels"
DB_PATH = Path(os.getenv("YOUTUBE_DB_PATH") or "youtube_analytics.db")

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


def _read_db_fallback_stats(db_path: Path = DB_PATH) -> dict:
    """อ่านสถิติช่องสำรองจาก youtube_analytics.db หากมี"""
    if not db_path.exists():
        return {"subs": 0, "views": 0, "videos": 0}

    conn = None
    try:
        conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True, timeout=3)
        tables = {
            r[0]
            for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        }

        if "channel_snapshots" in tables:
            row = conn.execute(
                """
                SELECT subs, views, videos
                FROM channel_snapshots
                ORDER BY id DESC
                LIMIT 1
                """
            ).fetchone()
            if row:
                snap = {
                    "subs": int(row[0] or 0),
                    "views": int(row[1] or 0),
                    "videos": int(row[2] or 0),
                }
                if _has_any_stats(snap):
                    return snap

        if "analytics_data" in tables:
            row = conn.execute(
                """
                SELECT COALESCE(SUM(views), 0), COUNT(DISTINCT video_id)
                FROM analytics_data
                """
            ).fetchone()
            if row:
                derived = {
                    "subs": 0,
                    "views": int(row[0] or 0),
                    "videos": int(row[1] or 0),
                }
                if _has_any_stats(derived):
                    return derived
    except Exception:
        return {"subs": 0, "views": 0, "videos": 0}
    finally:
        if conn:
            conn.close()

    return {"subs": 0, "views": 0, "videos": 0}


def _record_channel_snapshot(data: dict, source: str, db_path: Path = DB_PATH) -> None:
    """บันทึก snapshot สถิติช่องลง youtube_analytics.db แบบปลอดภัย"""
    if not _has_any_stats(data):
        return

    conn = None
    try:
        conn = sqlite3.connect(str(db_path), timeout=3)
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS channel_snapshots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                subs INTEGER NOT NULL DEFAULT 0,
                views INTEGER NOT NULL DEFAULT 0,
                videos INTEGER NOT NULL DEFAULT 0,
                source TEXT NOT NULL DEFAULT '',
                recorded_at TEXT NOT NULL
            )
            """
        )
        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        conn.execute(
            """
            INSERT INTO channel_snapshots (subs, views, videos, source, recorded_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                int(data.get("subs", 0) or 0),
                int(data.get("views", 0) or 0),
                int(data.get("videos", 0) or 0),
                source,
                now_iso,
            ),
        )
        conn.commit()
    except Exception as exc:
        print(f"[youtube_sync] บันทึก snapshot ลง DB ไม่สำเร็จ: {exc}")
    finally:
        if conn:
            conn.close()


def _notify_hub(status: str, note: str, enabled: bool = True) -> None:
    if not enabled:
        return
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


def sync_youtube(force_refresh: bool = False, notify: bool = True) -> dict:
    if not force_refresh:
        cached = _normalize_stats(get_cached_data())
        if _has_any_stats(cached):
            _notify_hub(
                "ONLINE",
                f"Cache active · Subs={cached['subs']} Views={cached['views']} Videos={cached['videos']}",
                enabled=notify,
            )
            return cached

    api_key = (os.getenv("YOUTUBE_API_KEY") or "").strip()
    channel_id = (os.getenv("YOUTUBE_CHANNEL_ID") or "").strip()

    if not api_key or not channel_id:
        fallback = _read_local_fallback_stats()
        if not _has_any_stats(fallback):
            fallback = _read_db_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _record_channel_snapshot(fallback, source="fallback_no_api_key")
            _notify_hub(
                "ONLINE",
                f"Fallback active · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
                enabled=notify,
            )
            return fallback

        print("[youtube_sync] ยังไม่ได้ตั้งค่า YOUTUBE_API_KEY หรือ YOUTUBE_CHANNEL_ID และไม่พบข้อมูลสำรอง")
        _notify_hub("ALERT", "Missing YOUTUBE_API_KEY or YOUTUBE_CHANNEL_ID", enabled=notify)
        return {"subs": 0, "views": 0, "videos": 0}

    try:
        resp = requests.get(
            YOUTUBE_CHANNELS_URL,
            params={
                "part": "statistics",
                "id": channel_id,
                "key": api_key,
            },
            timeout=5,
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
            _record_channel_snapshot(data, source="youtube_api")
            _notify_hub(
                "ONLINE",
                f"Live API · Subs={data['subs']} Views={data['views']} Videos={data['videos']}",
                enabled=notify,
            )
            return data

        fallback = _read_local_fallback_stats()
        if not _has_any_stats(fallback):
            fallback = _read_db_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _notify_hub(
                "ONLINE",
                f"Fallback after empty API · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
                enabled=notify,
            )
            return fallback

        _notify_hub("ONLINE", "Live API connected (0 stats)", enabled=notify)
        return data

    except Exception as exc:
        print(f"[youtube_sync] ซิงก์ไม่สำเร็จ: {exc}")
        cached = _normalize_stats(get_cached_data())
        if _has_any_stats(cached):
            _notify_hub(
                "ONLINE",
                f"Stale cache used · Subs={cached['subs']} Views={cached['views']} Videos={cached['videos']}",
                enabled=notify,
            )
            return cached

        fallback = _read_local_fallback_stats()
        if not _has_any_stats(fallback):
            fallback = _read_db_fallback_stats()
        if _has_any_stats(fallback):
            save_cache(fallback)
            _notify_hub(
                "ONLINE",
                f"Fallback used · Subs={fallback['subs']} Views={fallback['views']} Videos={fallback['videos']}",
                enabled=notify,
            )
            return fallback

        _notify_hub("ALERT", f"YouTube sync error: {exc}", enabled=notify)
        return {"subs": 0, "views": 0, "videos": 0}


if __name__ == "__main__":
    print(sync_youtube())
