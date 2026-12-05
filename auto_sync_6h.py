# auto_sync_6h.py - TITAN V22.0 CLOUD SYNC 6H
# เจ้าของ: อารัญ คหาปนะ / J781983
import json, shutil
from datetime import datetime, timedelta, timezone
from pathlib import Path
from db_health_guardian import SQLiteHealthGuardian

BASE = Path(__file__).parent
TZ = timezone(timedelta(hours=7))

def run_cycle():
    g = SQLiteHealthGuardian()
    guardian = g.run_startup_guardian()
    vault = BASE / "youtube_backup_vault"
    vault.mkdir(exist_ok=True)
    ts = datetime.now(TZ).strftime("%Y%m%d_%H%M%S")
    backup = vault / f"youtube_analytics_{ts}.db"
    if Path(g.db_path).exists():
        shutil.copy2(g.db_path, backup)
    now = datetime.now(TZ)
    nxt = now + timedelta(hours=6)
    log_path = BASE / "CLOUD_SYNC_LOG_V31.json"
    log = json.loads(log_path.read_text()) if log_path.exists() else {"sync_history": []}
    entry = {"sync": now.strftime("%Y-%m-%d %H:%M:%S +07:00"), "next_sync": nxt.strftime("%Y-%m-%d %H:%M:%S +07:00"), "guardian": guardian, "backup": str(backup), "status": "SYNC SUCCESS"}
    log.setdefault("sync_history", []).append(entry)
    log["last_sync"] = entry["sync"]
    log["next_sync"] = entry["next_sync"]
    log_path.write_text(json.dumps(log, ensure_ascii=False, indent=2))
    print(f"SYNC DONE {entry['sync']} -> next {entry['next_sync']} | guardian={guardian} | backup={backup}")
    return entry

if __name__ == "__main__":
    run_cycle()
