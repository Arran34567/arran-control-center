"""TITAN V22.0 - YouTube Analytics Manager - Sovereign Production Core - V12 FIXED
Fixes vs pasted V12: (1) missing `import json` -> would crash on login,
(2) hardcoded SECRET + passwords removed -> env only, (3) SHA256 unsalted -> PBKDF2+salt,
(4) OWNER_ARAN_2026_TRACK0 -> J781983 + HASH lock, (5) @on_event -> lifespan,
(6) Guardian: conn leak + fetchone-only -> fetchall + finally close + FK check + WAL,
(7) seed-sample now auto-backups immediately (Failover Drill lesson).
Run: ARAN_RBAC_SECRET=... ARAN_ADMIN_PASSWORD=... ARAN_VIEWER_PASSWORD=... uvicorn main_v12:app --host 127.0.0.1 --port 8000
"""
import base64, hashlib, hmac, json, os, secrets, shutil, sqlite3
from contextlib import asynccontextmanager
from datetime import datetime, timezone, timedelta
from pathlib import Path
from typing import Optional
from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel
VERSION = "V12.0-SOVEREIGN-FIXED"
SYSTEM_OWNER = "อารัญ คหาปนะ"
OWNER_ID = "J781983"
HASH_LOCK = "a28d1eb98dbfa186"
SECRET_KEY = os.getenv("ARAN_RBAC_SECRET")
if not SECRET_KEY: raise RuntimeError("Set ARAN_RBAC_SECRET env var - no default secret allowed")
DB_PATH = Path("youtube_analytics.db"); BACKUP_VAULT_DIR = Path("youtube_backup_vault"); QUARANTINE_DIR = Path("corrupted_quarantine")
def _hash(pw: str, salt: str) -> str: return hashlib.pbkdf2_hmac("sha256", pw.encode(), salt.encode(), 200_000).hex()
def _make_user(pw: str, role: str, display: str):
    s = secrets.token_hex(16); return {"salt": s, "password_hash": _hash(pw, s), "role": role, "display_name": display}
def load_users():
    ap, vp = os.getenv("ARAN_ADMIN_PASSWORD"), os.getenv("ARAN_VIEWER_PASSWORD")
    if not ap or not vp: raise RuntimeError("Set ARAN_ADMIN_PASSWORD and ARAN_VIEWER_PASSWORD env vars")
    return {"admin": _make_user(ap, "admin", "อารัญ คหาปนะ (Master Admin)"), "viewer": _make_user(vp, "viewer", "Analytics Viewer (Read-Only)")}
# --- Guardian (fixed) ---
class SQLiteHealthGuardian:
    def __init__(self, db_path=DB_PATH, vault_dir=BACKUP_VAULT_DIR):
        self.db_path = Path(db_path); self.vault_dir = Path(vault_dir); self.quarantine_dir = QUARANTINE_DIR
    def ensure_unique_migration(self):
        conn = sqlite3.connect(str(self.db_path)); cur = conn.cursor()
        try:
            cur.execute("DELETE FROM analytics_data WHERE id NOT IN (SELECT MIN(id) FROM analytics_data GROUP BY video_id)")
            cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_analytics_video_id ON analytics_data(video_id)")
            conn.commit()
        except sqlite3.Error: conn.rollback()
        finally: conn.close()
    def check_db_integrity(self, target_db: Path) -> bool:
        target_db = Path(target_db)
        if not target_db.exists() or target_db.stat().st_size == 0: return False
        conn = None
        try:
            conn = sqlite3.connect(f"file:{target_db}?mode=ro", uri=True, timeout=10); cur = conn.cursor()
            cur.execute("PRAGMA integrity_check;"); rows = cur.fetchall()
            cur.execute("PRAGMA foreign_key_check;"); fk = cur.fetchall()
            return len(rows) == 1 and str(rows[0][0]).lower() == "ok" and not fk
        except sqlite3.Error: return False
        finally:
            if conn: conn.close()
    def backup_current_db(self) -> Optional[Path]:
        if not self.check_db_integrity(self.db_path): return None
        self.vault_dir.mkdir(parents=True, exist_ok=True)
        dest = self.vault_dir / f"youtube_analytics_{datetime.now().strftime('%Y%m%d_%H%M%S')}.db"
        src = sqlite3.connect(str(self.db_path)); dst = sqlite3.connect(str(dest))
        try: src.backup(dst)
        finally: src.close(); dst.close()
        return dest if self.check_db_integrity(dest) else None
    def auto_restore_from_vault(self) -> bool:
        if not self.vault_dir.exists(): return False
        backups = sorted(list(self.vault_dir.glob("*.db")) + list(self.vault_dir.glob("*.sqlite")), key=lambda p: p.stat().st_mtime, reverse=True)
        for b in backups:
            if self.check_db_integrity(b): shutil.copy2(str(b), str(self.db_path)); return True
        return False
    def quarantine_corrupted_db(self):
        if self.db_path.exists():
            self.quarantine_dir.mkdir(parents=True, exist_ok=True)
            shutil.move(str(self.db_path), str(self.quarantine_dir / f"corrupted_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{self.db_path.name}"))
    def initialize_fresh_db(self):
        conn = sqlite3.connect(str(self.db_path)); cur = conn.cursor()
        cur.execute("PRAGMA journal_mode=WAL;"); cur.execute("PRAGMA synchronous=NORMAL;")
        cur.execute("""CREATE TABLE IF NOT EXISTS analytics_data(id INTEGER PRIMARY KEY AUTOINCREMENT, video_id TEXT NOT NULL UNIQUE, title TEXT, views INTEGER DEFAULT 0, watch_time_hours REAL DEFAULT 0.0, subscribers_gained INTEGER DEFAULT 0, recorded_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        # Migrate old DBs (created before UNIQUE): dedupe keeping lowest id, then add UNIQUE index
        cur.execute("DELETE FROM analytics_data WHERE id NOT IN (SELECT MIN(id) FROM analytics_data GROUP BY video_id)")
        cur.execute("CREATE UNIQUE INDEX IF NOT EXISTS ux_analytics_video_id ON analytics_data(video_id)")
        cur.execute("""CREATE TABLE IF NOT EXISTS guardian_audit_log(id INTEGER PRIMARY KEY AUTOINCREMENT, owner_id TEXT, hash_lock TEXT, status TEXT, action TEXT, checked_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP)""")
        conn.commit(); conn.close()
    def run_startup_guardian(self) -> dict:
        if self.db_path.exists():
            if self.check_db_integrity(self.db_path):
                self.ensure_unique_migration()
                return {"status": "HEALTHY", "action": "NONE", "owner": OWNER_ID, "hash": HASH_LOCK}
            self.quarantine_corrupted_db()
            if self.auto_restore_from_vault(): return {"status": "RECOVERED", "action": "AUTO_RESTORED_FROM_VAULT", "owner": OWNER_ID, "hash": HASH_LOCK}
            self.initialize_fresh_db(); return {"status": "RESET", "action": "INITIALIZED_FRESH_DB", "owner": OWNER_ID, "hash": HASH_LOCK}
        if self.auto_restore_from_vault(): return {"status": "RECOVERED", "action": "RESTORED_MISSING_DB", "owner": OWNER_ID, "hash": HASH_LOCK}
        self.initialize_fresh_db(); return {"status": "INITIALIZED", "action": "CREATED_NEW_DB", "owner": OWNER_ID, "hash": HASH_LOCK}
# --- RBAC (fixed) ---
class RBACManager:
    @staticmethod
    def verify_password(plain: str, user: dict) -> bool: return hmac.compare_digest(_hash(plain, user["salt"]), user["password_hash"])
    @staticmethod
    def create_access_token(username: str, role: str, expires_minutes: int = 480) -> str:
        exp = int((datetime.now(timezone.utc) + timedelta(minutes=expires_minutes)).timestamp())
        payload = {"sub": username, "role": role, "owner": OWNER_ID, "hash": HASH_LOCK, "exp": exp}
        b64 = base64.urlsafe_b64encode(json.dumps(payload).encode()).decode()
        sig = hmac.new(SECRET_KEY.encode(), b64.encode(), hashlib.sha256).hexdigest()
        return f"{b64}.{sig}"
    @staticmethod
    def decode_and_verify_token(token: str) -> dict:
        try:
            b64, sig = token.split(".")
            if not hmac.compare_digest(sig, hmac.new(SECRET_KEY.encode(), b64.encode(), hashlib.sha256).hexdigest()): raise ValueError("Invalid signature")
            payload = json.loads(base64.urlsafe_b64decode(b64.encode()).decode())
            if datetime.now(timezone.utc).timestamp() > payload.get("exp", 0): raise ValueError("Token expired")
            if payload.get("owner") != OWNER_ID: raise ValueError("Wrong owner")
            return payload
        except HTTPException: raise
        except Exception as e: raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=f"Authentication failed: {e}")
security_scheme = HTTPBearer(auto_error=False)
def get_current_user(credentials: HTTPAuthorizationCredentials = Depends(security_scheme)) -> dict:
    if not credentials: raise HTTPException(status_code=401, detail="Missing Bearer Token")
    return RBACManager.decode_and_verify_token(credentials.credentials)
def require_admin(user: dict = Depends(get_current_user)) -> dict:
    if user.get("role") != "admin": raise HTTPException(status_code=403, detail="Admin access required (403 Forbidden)")
    return user
# --- App ---
@asynccontextmanager
async def lifespan(app: FastAPI):
    g = SQLiteHealthGuardian(); app.state.guardian_report = g.run_startup_guardian()
    if app.state.guardian_report["status"] == "HEALTHY": g.backup_current_db()
    app.state.users = load_users(); yield
app = FastAPI(title="YouTube Analytics Manager - Sovereign Production Core", version=VERSION, lifespan=lifespan)
class LoginRequest(BaseModel): username: str; password: str
@app.post("/api/login")
async def login(data: LoginRequest):
    user = app.state.users.get(data.username)
    if not user or not RBACManager.verify_password(data.password, user): raise HTTPException(status_code=401, detail="ชื่อผู้ใช้หรือรหัสผ่านไม่ถูกต้อง")
    return {"access_token": RBACManager.create_access_token(data.username, user["role"]), "token_type": "bearer", "role": user["role"], "display_name": user["display_name"], "sovereign_owner": SYSTEM_OWNER}
@app.get("/api/analytics/dashboard")
async def view_dashboard(user: dict = Depends(get_current_user)):
    conn = sqlite3.connect(str(DB_PATH)); cur = conn.cursor()
    cur.execute("SELECT COUNT(*), COALESCE(SUM(views),0) FROM analytics_data"); row = cur.fetchone(); conn.close()
    return {"status": "SUCCESS", "current_user": user["sub"], "role": user["role"], "owner": SYSTEM_OWNER, "metrics": {"total_records": row[0], "total_views": row[1]}}
@app.post("/api/analytics/seed-sample")
async def seed_sample_data(admin: dict = Depends(require_admin)):
    conn = sqlite3.connect(str(DB_PATH)); cur = conn.cursor()
    cur.execute("INSERT OR IGNORE INTO analytics_data (video_id, title, views, watch_time_hours, subscribers_gained) VALUES (?,?,?,?,?)", ("dQw4w9WgXcQ", "Sample Sovereign Video", 1337, 42.5, 100))
    conn.commit(); conn.close()
    backup = SQLiteHealthGuardian().backup_current_db()  # auto-backup right after write
    return {"status": "SUCCESS", "message": "เพิ่มข้อมูลตัวอย่างสำเร็จโดย Admin", "backup": str(backup) if backup else None}
@app.get("/health/db")
async def health(): return getattr(app.state, "guardian_report", {"status": "UNKNOWN"})
