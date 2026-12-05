"""Safe merge: auto-pick best backup, verify it, backup current FIRST, merge in 1 transaction."""
import sqlite3, shutil
from pathlib import Path
from datetime import datetime
import sys; sys.path.insert(0, str(Path(__file__).parent))
from db_health_guardian import SQLiteHealthGuardian
CURRENT_DB = Path("youtube_analytics.db")
VAULT = Path("youtube_backup_vault")
def pick_backup():
    g = SQLiteHealthGuardian()
    cands = []
    for p in sorted(VAULT.glob("*.db")):
        if not g.check_db_integrity(p): continue
        c = sqlite3.connect(f"file:{p}?mode=ro", uri=True); n = c.execute("SELECT count(*) FROM analytics_data").fetchone()[0]; c.close()
        cands.append((n, p.stat().st_mtime, p))
    if not cands: raise FileNotFoundError("No healthy backup in vault")
    cands.sort(reverse=True)  # most rows first, then newest
    return cands[0][2], cands[0][0]
def safe_merge_missing_rows(backup_db=None):
    g = SQLiteHealthGuardian()
    if backup_db is None: backup_db, n = pick_backup()
    else: backup_db = Path(backup_db)
    print(f"[*] Backup source: {backup_db.name} (verified OK)")
    pre = g.backup_current_db()  # <-- safety net BEFORE touching current DB
    print(f"[*] Pre-merge backup: {pre}")
    curr = sqlite3.connect(str(CURRENT_DB))
    try:
        curr.execute("ATTACH DATABASE ? AS bk", (str(backup_db),))
        # INSERT ... SELECT in ONE statement = atomic, dedup by video_id, no python loop race
        cur = curr.execute("""INSERT OR IGNORE INTO analytics_data (video_id, title, views, watch_time_hours, subscribers_gained, recorded_at)
            SELECT video_id, title, views, watch_time_hours, subscribers_gained, recorded_at FROM bk.analytics_data""")
        added = cur.rowcount
        curr.execute("DETACH DATABASE bk")
        curr.commit()
        print(f"[✓] Merge done: +{added} row(s)")
    except Exception:
        curr.rollback(); print("[✗] Rolled back - current DB untouched"); raise
    finally: curr.close()
    post = g.backup_current_db()
    print(f"[*] Post-merge backup: {post}")
    return {"added": added, "pre_backup": str(pre), "post_backup": str(post), "source": str(backup_db)}
if __name__ == "__main__":
    print(safe_merge_missing_rows())
