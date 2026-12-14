# quota_manager.py - โดย อารัญ คหาปนะ
# กัน YouTube Quota หมด - ใช้แคชแทน

import json
import os
from datetime import datetime, timedelta, timezone
from hub_client import report_node


def _get_cache_hours() -> float:
    raw = os.getenv("YOUTUBE_CACHE_HOURS", "6").strip()
    try:
        hours = float(raw)
        return hours if hours > 0 else 6.0
    except ValueError:
        return 6.0


CACHE_FILE = (os.getenv("YOUTUBE_CACHE_FILE") or "./cache/youtube_cache.json").strip() or "./cache/youtube_cache.json"
CACHE_HOURS = _get_cache_hours()


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="quota-manager",
            name="Quota Manager",
            role="YouTube Quota & Cache Guard",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def _parse_iso_utc(raw_ts: str) -> datetime:
    dt = datetime.fromisoformat(str(raw_ts).replace("Z", "+00:00"))
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def get_cached_data():
    if not os.path.exists(CACHE_FILE):
        return None

    try:
        with open(CACHE_FILE, "r", encoding="utf-8") as f:
            payload = json.load(f)

        if not isinstance(payload, dict):
            return None

        saved_raw = payload.get("saved_at")
        if not saved_raw:
            return None

        saved_utc = _parse_iso_utc(saved_raw)
        now_utc = datetime.now(timezone.utc)

        if now_utc - saved_utc < timedelta(hours=CACHE_HOURS):
            print(f"ใช้ข้อมูลจากแคช - ประหยัด Quota ({CACHE_HOURS}h)")
            _notify_hub("ONLINE", f"Cache hit ({CACHE_HOURS}h window)")
            return payload.get("data")

        return None
    except Exception as e:
        print(f"อ่านแคชไม่สำเร็จ: {e}")
        _notify_hub("ALERT", f"Cache read error: {e}")
        return None


def save_cache(data):
    try:
        cache_dir = os.path.dirname(os.path.abspath(CACHE_FILE))
        if cache_dir:
            os.makedirs(cache_dir, exist_ok=True)

        now_iso = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
        with open(CACHE_FILE, "w", encoding="utf-8") as f:
            json.dump(
                {"saved_at": now_iso, "data": data},
                f,
                ensure_ascii=False,
            )

        print("บันทึกแคชแล้ว")
        _notify_hub("ONLINE", "YouTube cache saved")
    except Exception as e:
        print(f"บันทึกแคชไม่สำเร็จ: {e}")
        _notify_hub("ALERT", f"Cache save error: {e}")
        raise


if __name__ == "__main__":
    print(get_cached_data())
