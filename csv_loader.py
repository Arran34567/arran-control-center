import csv
from datetime import datetime, timezone
from pathlib import Path
import sqlite3
import sys

sys.path.insert(0, str(Path(__file__).parent))
from db_health_guardian import SQLiteHealthGuardian

CURRENT_DB = Path("youtube_analytics.db")


def _to_int(value: str | None) -> int:
    if value is None:
        return 0
    cleaned = str(value).strip().replace(",", "")
    if not cleaned:
        return 0
    try:
        return int(float(cleaned))
    except ValueError:
        return 0


def _to_float(value: str | None) -> float:
    if value is None:
        return 0.0
    cleaned = str(value).strip().replace(",", "")
    if not cleaned:
        return 0.0
    try:
        return float(cleaned)
    except ValueError:
        return 0.0


def ensure_analytics_table(conn: sqlite3.Connection) -> None:
    conn.execute(
        """
        CREATE TABLE IF NOT EXISTS analytics_data (
            video_id TEXT PRIMARY KEY,
            title TEXT NOT NULL DEFAULT '',
            views INTEGER NOT NULL DEFAULT 0,
            watch_time_hours REAL NOT NULL DEFAULT 0.0,
            subscribers_gained INTEGER NOT NULL DEFAULT 0,
            recorded_at TEXT NOT NULL DEFAULT ''
        )
        """
    )
    conn.commit()


def load_csv_to_analytics(
    csv_path: str,
    db_path: Path = CURRENT_DB,
    backup_first: bool = True,
    update_existing: bool = True,
) -> dict:
    """ตรวจสอบและโหลดไฟล์ CSV เข้าตาราง analytics_data ใน youtube_analytics.db"""
    src_csv = Path(csv_path)
    if not src_csv.exists():
        raise FileNotFoundError(f"ไม่พบไฟล์ CSV: {src_csv}")

    if backup_first and db_path.exists():
        guardian = SQLiteHealthGuardian()
        pre_backup = guardian.backup_current_db()
        print(f"[csv_loader] Pre-load backup: {pre_backup}")

    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
    required_cols = {"video_id", "views"}
    imported = 0
    skipped = 0

    conn = sqlite3.connect(str(db_path))
    try:
        ensure_analytics_table(conn)

        with src_csv.open("r", encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            headers = {h.strip() for h in (reader.fieldnames or []) if h}
            missing = required_cols - headers
            if missing:
                raise ValueError(f"ไฟล์ CSV ขาดคอลัมน์จำเป็น: {sorted(missing)}")

            for row in reader:
                normalized = {
                    (k or "").strip(): (v.strip() if isinstance(v, str) else "")
                    for k, v in row.items()
                }
                video_id = normalized.get("video_id", "")
                if not video_id:
                    skipped += 1
                    continue

                recorded_at = normalized.get("recorded_at") or now_iso
                record = (
                    video_id,
                    normalized.get("title", ""),
                    _to_int(normalized.get("views")),
                    _to_float(normalized.get("watch_time_hours")),
                    _to_int(normalized.get("subscribers_gained")),
                    recorded_at,
                )

                if update_existing:
                    conn.execute(
                        """
                        INSERT INTO analytics_data (
                            video_id, title, views, watch_time_hours,
                            subscribers_gained, recorded_at
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        ON CONFLICT(video_id) DO UPDATE SET
                            title = excluded.title,
                            views = excluded.views,
                            watch_time_hours = excluded.watch_time_hours,
                            subscribers_gained = excluded.subscribers_gained,
                            recorded_at = excluded.recorded_at
                        """,
                        record,
                    )
                else:
                    conn.execute(
                        """
                        INSERT OR IGNORE INTO analytics_data (
                            video_id, title, views, watch_time_hours,
                            subscribers_gained, recorded_at
                        ) VALUES (?, ?, ?, ?, ?, ?)
                        """,
                        record,
                    )
                imported += 1

        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()

    result = {
        "imported": imported,
        "skipped": skipped,
        "db": str(db_path),
        "update_existing": update_existing,
    }
    print(f"[csv_loader] เสร็จสิ้น: {result}")
    return result


if __name__ == "__main__":
    load_csv_to_analytics("analytics_data.csv")
