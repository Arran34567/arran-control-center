from datetime import datetime
import shutil, sqlite3
from pathlib import Path
from typing import Optional
DB_PATH = Path("youtube_analytics.db")
BACKUP_VAULT_DIR = Path("youtube_backup_vault")
QUARANTINE_DIR = Path("corrupted_quarantine")
OWNER_ID = "J781983"
OWNER_NAME = "อารัญ คหาปนะ"
HASH_LOCK = "a28d1eb98dbfa186"
class SQLiteHealthGuardian:
    def __init__(self, db_path=DB_PATH, vault_dir=BACKUP_VAULT_DIR):
        self.db_path=Path(db_path); self.vault_dir=Path(vault_dir); self.quarantine_dir=QUARANTINE_DIR
    def ensure_unique_migration(self):
        # Run on every startup: dedupe + UNIQUE index, even on HEALTHY DBs
        conn=sqlite3.connect(str(self.db_path)); cur=conn.cursor()
        try:
            cur.execute("DELETE FROM analytics_data WHERE id NOT IN (SELECT MIN(id) FROM analytics_data GROUP BY video_id)")
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_analytics_video_id ON analytics_data(video_id)")
            conn.commit()
        except sqlite3.Error: conn.rollback()
        finally: conn.close()
    def check_db_integrity(self, target_db: Path) -> bool:
        target_db=Path(target_db)
        if not target_db.exists() or target_db.stat().st_size==0: return False
        conn=None
        try:
            conn=sqlite3.connect(f"file:{target_db}?mode=ro", uri=True, timeout=10)
            cur=conn.cursor()
            cur.execute("PRAGMA integrity_check;")
            rows=cur.fetchall()
            cur.execute("PRAGMA foreign_key_check;")
            fk=cur.fetchall()
            return len(rows)==1 and str(rows[0][0]).lower()=="ok" and not fk
        except sqlite3.Error as e:
            print(f"  [!] SQLite Error: {e}"); return False
        finally:
            if conn: conn.close()
    def backup_current_db(self) -> Optional[Path]:
        if not self.check_db_integrity(self.db_path): return None
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        ts=datetime.now().strftime("%Y%m%d_%H%M%S")
        dest=self.vault_dir/f"youtube_analytics_{ts}.db"
        # sqlite3 backup API = consistent copy even while in use
        src=sqlite3.connect(str(self.db_path)); dst=sqlite3.connect(str(dest))
        try: src.backup(dst)
        finally: src.close(); dst.close()
        return dest if self.check_db_integrity(dest) else None
    def auto_restore_from_vault(self) -> bool:
        if not self.vault_dir.exists(): print("  [✗] Vault missing"); return False
        backups=sorted(list(self.vault_dir.glob("*.db"))+list(self.vault_dir.glob("*.sqlite")), key=lambda p:p.stat().st_mtime, reverse=True)
        if not backups: print("  [✗] No backup in Vault"); return False
        for b in backups:
            print(f"  [*] Testing {b.name}...")
            if self.check_db_integrity(b):
                shutil.copy2(str(b), str(self.db_path)); print(f"  [✓] RESTORED from {b.name}"); return True
            print(f"  [!] {b.name} corrupted, skipping...")
        print("  [✗] CRITICAL: All backups failed"); return False
    def quarantine_corrupted_db(self):
        if self.db_path.exists():
            self.quarantine_dir.mkdir(parents=True, exist_ok=True)
            ts=datetime.now().strftime("%Y%m%d_%H%M%S")
            t=self.quarantine_dir/f"corrupted_{ts}_{self.db_path.name}"
            shutil.move(str(self.db_path), str(t)); print(f"  [🛡] Quarantined -> {t}")
    def initialize_fresh_db(self):
        print("  [*] Initializing fresh DB...")
        conn=sqlite3.connect(str(self.db_path)); cur=conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;"); cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute("""CREATE TABLE IF NOT EXISTS analytics_data(id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT NOT NULL UNIQUE, title TEXT, views INTEGER DEFAULT 0, watch_time_hours REAL DEFAULT 0.0, subscribers_gained INTEGER DEFAULT 0, recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        cur.execute("""CREATE TABLE IF NOT EXISTS guardian_audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id TEXT, hash_lock TEXT, status TEXT, action TEXT, checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        cur.execute("DELETE FROM analytics_data WHERE id NOT IN (SELECT MIN(id) FROM analytics_data GROUP BY video_id)"); cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_analytics_video_id ON analytics_data(video_id)"); conn.commit(); conn.close(); print("  [✓] Fresh DB ready")
    def run_startup_guardian(self) -> dict:
        print("="*65); print(f" 🛡 SQLITE GUARDIAN - TITAN V22.0 [{OWNER_ID} / {OWNER_NAME} / {HASH_LOCK}]"); print("="*65)
        if self.db_path.exists():
            if self.check_db_integrity(self.db_path):
                self.ensure_unique_migration()
                print("  [✓] HEALTHY 100%"); return {"status":"HEALTHY","action":"NONE","owner":OWNER_ID,"hash":HASH_LOCK}
            print("  [🚨] Corruption -> Self-Healing...")
            self.quarantine_corrupted_db()
            if self.auto_restore_from_vault(): return {"status":"RECOVERED","action":"AUTO_RESTORED_FROM_VAULT","owner":OWNER_ID,"hash":HASH_LOCK}
            self.initialize_fresh_db(); return {"status":"RESET","action":"INITIALIZED_FRESH_DB","owner":OWNER_ID,"hash":HASH_LOCK}
        print("  [!] DB missing -> Vault...")
        if self.auto_restore_from_vault(): return {"status":"RECOVERED","action":"RESTORED_MISSING_DB","owner":OWNER_ID,"hash":HASH_LOCK}
        self.initialize_fresh_db(); return {"status":"INITIALIZED","action":"CREATED_NEW_DB","owner":OWNER_ID,"hash":HASH_LOCK}
if __name__=="__main__":
    print(SQLiteHealthGuardian().run_startup_guardian())
