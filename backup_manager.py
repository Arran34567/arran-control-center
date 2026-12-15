# backup_manager.py - โดย อารัญ คหาปนะ
# ระบบ Backup อัตโนมัติ (ซอร์สโค้ด + ฐานข้อมูล SQLite) + ลบของเก่า

import os
import sqlite3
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
DB_DEST = os.getenv("DB_BACKUP_DEST", "./db_backups").strip() or "./db_backups"
KEEP_DAYS = _get_keep_days()

SKIP_DIRS = {".git", "__pycache__", ".venv", "venv", "node_modules", "backups", "db_backups"}
SKIP_EXTENSIONS = (".log", ".db", ".sqlite", ".sqlite3")
DB_EXTENSIONS = (".db", ".sqlite", ".sqlite3")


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


def _prune_old_files(folder: str, keep_days: int) -> int:
    if not os.path.isdir(folder):
        return 0
    removed_count = 0
    cutoff_ts = (datetime.now() - timedelta(days=keep_days)).timestamp()
    for fname in os.listdir(folder):
        fpath = os.path.join(folder, fname)
        if os.path.isfile(fpath) and os.path.getmtime(fpath) < cutoff_ts:
            try:
                os.remove(fpath)
                removed_count += 1
                print(f"ลบไฟล์เก่า: {fname}")
            except OSError as exc:
                print(f"ลบไฟล์เก่าไม่สำเร็จ ({fname}): {exc}")
    return removed_count


def _backup_single_sqlite(src_db: str, out_dir: str, stamp: str) -> str:
    base_name = os.path.splitext(os.path.basename(src_db))[0]
    ext = os.path.splitext(src_db)[1] or ".db"
    dst_db = os.path.join(out_dir, f"{base_name}_{stamp}{ext}")

    src_conn = sqlite3.connect(src_db)
    dst_conn = sqlite3.connect(dst_db)
    try:
        src_conn.backup(dst_conn)
    finally:
        dst_conn.close()
        src_conn.close()

    return dst_db


def backup_sqlite_dbs() -> list[str]:
    """สำรองไฟล์ฐานข้อมูล SQLite ทั้งหมดที่พบใน SOURCE แบบปลอดภัย"""
    os.makedirs(DB_DEST, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_dest_abs = os.path.abspath(DB_DEST)
    dest_abs = os.path.abspath(DEST)
    backed_up: list[str] = []

    for root, dirs, files in os.walk(SOURCE):
        dirs[:] = [d for d in dirs if not _should_skip_dir(d)]
        root_abs = os.path.abspath(root)
        if root_abs.startswith(db_dest_abs) or root_abs.startswith(dest_abs):
            continue

        for fname in files:
            if fname.endswith(DB_EXTENSIONS):
                src_full = os.path.join(root, fname)
                saved = _backup_single_sqlite(src_full, DB_DEST, stamp)
                backed_up.append(saved)
                print(f"DB Backup OK: {saved}")

    removed_db = _prune_old_files(DB_DEST, KEEP_DAYS)
    if backed_up:
        print(f"สำรองฐานข้อมูลเสร็จ {len(backed_up)} ไฟล์ (ลบของเก่า {removed_db} ไฟล์)")
    else:
        print("ไม่พบไฟล์ฐานข้อมูล (.db/.sqlite/.sqlite3) ให้สำรอง")
    return backed_up


def run_backup(include_db: bool = True) -> str:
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

        db_files = backup_sqlite_dbs() if include_db else []
        removed_count = _prune_old_files(DEST, KEEP_DAYS)

        _notify_hub(
            "ONLINE",
            f"Backup OK: {os.path.basename(zip_path)}, dbs={len(db_files)}, pruned={removed_count}",
        )
        return zip_path
    except Exception as e:
        print(f"Backup failed: {e}")
        _notify_hub("ALERT", f"Backup failed: {e}")
        raise


if __name__ == "__main__":
    run_backup()
