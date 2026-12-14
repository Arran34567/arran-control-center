# backup_manager.py - โดย อารัญ คหาปนะ
# ระบบ Backup อัตโนมัติ + ลบของเก่า

import os
import zipfile
from datetime import datetime, timedelta
from hub_client import report_node


def _get_keep_days() -> int:
    raw = os.getenv("BACKUP_KEEP_DAYS", "7").strip()
    try:
        days = int(raw)
        return days if days >= 1 else 7
    except ValueError:
        return 7


SOURCE = os.getenv("BACKUP_SOURCE", ".").strip() or "."
DEST = os.getenv("BACKUP_DEST", "./backups").strip() or "./backups"
KEEP_DAYS = _get_keep_days()

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "backups"}
SKIP_EXTENSIONS = (".log", ".db", ".sqlite", ".sqlite3")


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="backup-manager",
            name="Backup Manager",
            role="Automated Backup & Retention",
            status=status,
            note=note,
        )
    except Exception as exc:
        print(f"แจ้งเตือนเข้าศูนย์กลางไม่สำเร็จ: {exc}")


def _should_skip_dir(dirname: str) -> bool:
    return dirname in SKIP_DIRS


def run_backup() -> str:
    try:
        os.makedirs(DEST, exist_ok=True)
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_path = os.path.join(DEST, f"backup_{now}.zip")
        dest_abs = os.path.abspath(DEST)

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(SOURCE):
                dirs[:] = [d for d in dirs if not _should_skip_dir(d)]
                if os.path.abspath(root).startswith(dest_abs):
                    continue

                for f in files:
                    if f == ".env" or f.endswith(SKIP_EXTENSIONS):
                        continue
                    full = os.path.join(root, f)
                    if os.path.abspath(full) == os.path.abspath(zip_path):
                        continue
                    rel = os.path.relpath(full, SOURCE)
                    z.write(full, rel)

        print(f"Backup OK: {zip_path}")

        removed_count = 0
        cutoff_ts = (datetime.now() - timedelta(days=KEEP_DAYS)).timestamp()
        for f in os.listdir(DEST):
            fp = os.path.join(DEST, f)
            if os.path.isfile(fp) and os.path.getmtime(fp) < cutoff_ts:
                os.remove(fp)
                removed_count += 1
                print(f"ลบ backup เก่า: {f}")

        _notify_hub(
            "ONLINE",
            f"Backup OK: {os.path.basename(zip_path)}, pruned {removed_count} old files",
        )
        return zip_path
    except Exception as e:
        print(f"Backup failed: {e}")
        _notify_hub("ALERT", f"Backup failed: {e}")
        raise


if __name__ == "__main__":
    run_backup()
