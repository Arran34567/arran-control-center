# backup_manager.py - โดย อารัญ คหาปนะ
# ระบบ Backup อัตโนมัติ (ซอร์สโค้ด + ฐานข้อมูล SQLite) + กู้คืนอัตโนมัติ + ลบของเก่า

import os
import shutil
import sqlite3
import zipfile
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional

try:
    from hub_client import report_node
except Exception:
    report_node = None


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
    if not report_node:
        return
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


def backup_sqlite_dbs(
    source_dir: str = SOURCE,
    db_dest_dir: str = DB_DEST,
    keep_days: int = KEEP_DAYS,
) -> list[str]:
    """สำรองไฟล์ฐานข้อมูล SQLite ทั้งหมดที่พบใน source_dir แบบปลอดภัย"""
    os.makedirs(db_dest_dir, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    db_dest_abs = os.path.abspath(db_dest_dir)
    dest_abs = os.path.abspath(DEST)
    backed_up: list[str] = []

    for root, dirs, files in os.walk(source_dir):
        dirs[:] = [d for d in dirs if not _should_skip_dir(d)]
        root_abs = os.path.abspath(root)
        if root_abs.startswith(db_dest_abs) or root_abs.startswith(dest_abs):
            continue
        for fname in files:
            if fname.endswith(DB_EXTENSIONS):
                src_full = os.path.join(root, fname)
                if os.path.getsize(src_full) == 0:
                    continue
                saved = _backup_single_sqlite(src_full, db_dest_dir, stamp)
                backed_up.append(saved)
                print(f"DB Backup OK: {saved}")

    removed_db = _prune_old_files(db_dest_dir, keep_days)
    if backed_up:
        print(f"สำรองฐานข้อมูลเสร็จ {len(backed_up)} ไฟล์ (ลบของเก่า {removed_db} ไฟล์)")
    else:
        print("ไม่พบไฟล์ฐานข้อมูล (.db/.sqlite/.sqlite3) ให้สำรอง")
    return backed_up


class BackupManager:
    """ตัวจัดการสำรองและกู้คืนฐานข้อมูล SQLite อัตโนมัติสำหรับ Blueprint & Control Center"""

    def __init__(
        self,
        source_dir: Optional[str] = None,
        db_backup_dir: Optional[str] = None,
        db_paths: Optional[List[str]] = None,
        keep_days: Optional[int] = None,
    ) -> None:
        self.source_dir = Path(source_dir or SOURCE).resolve()
        self.db_backup_dir = Path(db_backup_dir or DB_DEST).resolve()
        self.db_backup_dir.mkdir(parents=True, exist_ok=True)
        self.keep_days = keep_days if keep_days is not None else KEEP_DAYS

        if db_paths:
            self.db_paths = [Path(p).resolve() for p in db_paths]
        else:
            env_grid_db = (os.getenv("DB_PATH") or os.getenv("BLUEPRINT_DB_PATH") or "").strip()
            env_nodes_db = (os.getenv("NODES_DB_PATH") or "").strip()
            raw_candidates: List[Path] = []
            if env_nodes_db:
                raw_candidates.append(
                    Path(env_nodes_db) if os.path.isabs(env_nodes_db) else self.source_dir / env_nodes_db
                )
            if env_grid_db:
                raw_candidates.append(
                    Path(env_grid_db) if os.path.isabs(env_grid_db) else self.source_dir / env_grid_db
                )
            raw_candidates.extend([
                self.source_dir / "phuket_grid.db",
                self.source_dir / "nodes.db",
                self.source_dir / "blueprint.db",
                self.source_dir / "youtube_analytics.db",
            ])
            for f in sorted(self.source_dir.glob("*.db")):
                raw_candidates.append(f)

            unique_dbs: List[Path] = []
            seen_keys: set[str] = set()
            for p in raw_candidates:
                resolved = p.resolve()
                key = str(resolved)
                if key not in seen_keys:
                    seen_keys.add(key)
                    unique_dbs.append(resolved)
            self.db_paths = unique_dbs

    def _latest_db_backup(self, db_path: Path) -> Optional[Path]:
        stem = db_path.stem
        ext = db_path.suffix or ".db"
        matches = list(self.db_backup_dir.glob(f"{stem}_*{ext}")) + list(
            self.db_backup_dir.glob(f"{db_path.name}.*.bak")
        )
        valid = [p for p in matches if p.is_file() and p.stat().st_size > 0]
        if not valid:
            return None
        valid.sort(key=lambda p: p.stat().st_mtime, reverse=True)
        return valid[0]

    def backup_all(self) -> List[str]:
        return backup_sqlite_dbs(
            source_dir=str(self.source_dir),
            db_dest_dir=str(self.db_backup_dir),
            keep_days=self.keep_days,
        )

    def restore_if_needed(self, db_path: Path) -> bool:
        """กู้คืนฐานข้อมูลจากไฟล์สำรองล่าสุด หากไฟล์หลักหายหรือขนาด 0 byte"""
        if db_path.exists() and db_path.stat().st_size > 0:
            return False
        latest = self._latest_db_backup(db_path)
        if not latest:
            return False
        db_path.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(latest, db_path)
        print(f"DB Restore OK: {db_path} <- {latest.name}")
        return True

    def restore_all_if_needed(self) -> List[str]:
        restored: List[str] = []
        for path in self.db_paths:
            if self.restore_if_needed(path):
                restored.append(str(path))
        return restored

    def status_report(self) -> dict:
        items = []
        for path in self.db_paths:
            latest = self._latest_db_backup(path)
            items.append(
                {
                    "db": str(path),
                    "exists": path.exists(),
                    "size_bytes": path.stat().st_size if path.exists() else 0,
                    "latest_backup": str(latest) if latest else None,
                }
            )
        return {
            "source_dir": str(self.source_dir),
            "db_backup_dir": str(self.db_backup_dir),
            "keep_days": self.keep_days,
            "databases": items,
        }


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
