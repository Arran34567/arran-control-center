# backup_manager.py - โดย อารัญ คหาปนะ
# ระบบ Backup อัตโนมัติ + ลบของเก่า

import os
import shutil
import zipfile
from datetime import datetime, timedelta
from hub_client import report_node

SOURCE = os.getenv("BACKUP_SOURCE", ".")
DEST = os.getenv("BACKUP_DEST", "./backups")
KEEP_DAYS = int(os.getenv("BACKUP_KEEP_DAYS", "7"))


def _notify_hub(status: str, note: str) -> None:
    try:
        report_node(
            node_id="backup-manager",
            name="Backup Manager",
            role="Automated Backup & Retention",
            status=status,
            note=note,
        )
    except Exception:
        pass


def run_backup():
    try:
        os.makedirs(DEST, exist_ok=True)
        now = datetime.now().strftime("%Y%m%d_%H%M%S")
        zip_path = os.path.join(DEST, f"backup_{now}.zip")

        with zipfile.ZipFile(zip_path, "w", zipfile.ZIP_DEFLATED) as z:
            for root, dirs, files in os.walk(SOURCE):
                if "backups" in root or "__pycache__" in root:
                    continue
                for f in files:
                    if f.endswith((".log", ".db")):
                        continue
                    full = os.path.join(root, f)
                    z.write(full, os.path.relpath(full, SOURCE))

        print(f"Backup OK: {zip_path}")

        # ลบไฟล์เก่าเกิน 7 วัน
        removed_count = 0
        cutoff = datetime.now() - timedelta(days=KEEP_DAYS)
        for f in os.listdir(DEST):
            fp = os.path.join(DEST, f)
            if os.path.getmtime(fp) < cutoff.timestamp():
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
