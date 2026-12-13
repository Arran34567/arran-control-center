# ARRAN CONTROL CENTER

👑 **SOLE OWNER LOCKED - อารัญ คหาปนะ @Arran34567 - สิทธิ์ขาดหนึ่งเดียว 100% - ห้ามผู้ใดแอบอ้าง**

ระบบศูนย์กลางตรวจสอบสถานะเครือข่าย (14 Nodes), สั่งการ Phuket Grid (`phuket-h1`, `phuket-h2`, `phuket-h3`), บันทึกเหตุการณ์ (`events`) และเชื่อมโยงบริการในระบบของ **อารัญ คหาปนะ**

## สถาปัตยกรรมหลักปัจจุบัน
- **Backend Hub:** `server.py` (Flask + SQLite `nodes.db` + Rate Limiter + CORS)
- **Frontend Dashboard:** `index.html` (Live Nodes Registry, Phuket Grid Command, Recent Events)
- **Production Deployment:** Render (`arran-v14.onrender.com` / `arran-control-center.onrender.com`) & Vercel (`arun-real-system.vercel.app`)

## วิธีติดตั้งและรันในเครื่อง
```bash
pip install -r requirements.txt
python server.py
