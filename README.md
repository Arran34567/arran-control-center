# ARRAN CONTROL CENTER

> 👑 **SOLE OWNER LOCKED - อารัญ คหาปนะ @Arran34567 - สิทธิ์ขาดหนึ่งเดียว 100% - ห้ามผู้ใดแอบอ้าง**

ระบบศูนย์กลางตรวจสอบสถานะเครือข่าย (**15 Nodes** รวม `quota-manager`), สั่งการ **Phuket Grid** (`phuket-h1`, `phuket-h2`, `phuket-h3`), จัดการ **Master Blueprint** (6 เสาหลัก / 16 ระบบย่อย), บันทึกเหตุการณ์ (`events` / `blueprint_logs`), จัดการงาน (`To-Do`) และเชื่อมโยง **Aran AI Assistant (Gemini)** ในระบบของ **อารัญ คหาปนะ**

## สถาปัตยกรรมหลักปัจจุบัน

- **Backend Hub:** `server.py` (Flask + SQLite `nodes.db` + Rate Limiter + CORS)
- **AI & Quota Modules:** `ai_routes.py`, `quota_manager.py`
- **Blueprint & Backup Modules:** `blueprint_integration.py`, `backup_manager.py`, `templates/blueprint_control.html`
- **Frontend Dashboard & Tasks:** `index.html` (Live Nodes Registry, Phuket Grid Command, Aran AI Assistant, Recent Events), `static/todo.html`, `static/phuket-mobile.js`
- **Production Deployment:** Render (`arran-v14.onrender.com` / `arran-control-center.onrender.com`) & Vercel (`arun-real-system.vercel.app`)

## วิธีติดตั้งและรันในเครื่อง

```bash
pip install -r requirements.txt
python server.py
