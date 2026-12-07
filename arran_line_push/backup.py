"""
Arran - Backup ผ่าน LINE
พิมพ์ "backup" / "แบ็คอัพ" หาบอท หรือรัน: python backup.py
จะได้ไฟล์ backups/backup-YYYYMMDD-HHMM.zip + อัปโหลดขึ้น GitHub แล้วส่งลิงก์เข้า LINE

สิ่งที่ Backup:
  ✅ ไฟล์ .py ทั้งหมด, README, requirements, .env.example
  ✅ logs/stats.jsonl + logs/alerts.jsonl (ประวัติระบบ)
  ✅ config/ ถ้ามี
สิ่งที่ "ไม่" Backup (เพื่อความปลอดภัย):
  ❌ .env (มี Token ตัวจริง ห้ามหลุด!)
  ❌ __pycache__, .git, chart.png, voice_summary.mp3, dashboard.html, backups เก่า
"""
import datetime
import json
import os
import pathlib
import time
import urllib.error
import urllib.request
import zipfile

BASE = pathlib.Path(__file__).parent
BACKUP_DIR = BASE / "backups"

EXCLUDE_DIRS = {"__pycache__", ".git", "backups", ".venv", "venv"}
EXCLUDE_FILES = {".env", "chart.png", "voice_summary.mp3", "dashboard.html", "user_id.txt"}

def make_backup():
    BACKUP_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = BACKUP_DIR / f"backup-{stamp}.zip"
    count = 0
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(BASE.rglob("*")):
            if not p.is_file():
                continue
            rel = p.relative_to(BASE)
            if any(part in EXCLUDE_DIRS for part in rel.parts):
                continue
            if p.name in EXCLUDE_FILES:
                continue
            if p.suffix in (".pyc",):
                continue
            # ใช้ writestr + วันที่ปลอดภัย กันไฟล์ timestamp เก่าก่อน 1980 ทำให้ zip พัง
            import datetime as _dt
            _info = zipfile.ZipInfo(str(rel), date_time=(2026, 1, 1, 0, 0, 0))
            z.writestr(_info, p.read_bytes())
            count += 1
    size_kb = out.stat().st_size / 1024
    print(f"✅ Backup สำเร็จ: {out} | {count} ไฟล์ | {size_kb:.1f} KB")
    print(f"   ⚠️ ไฟล์ .env ไม่ได้รวมใน Backup เพื่อความปลอดภัย")
    return str(out), count, size_kb

def upload_backup_to_github(zip_path):
    """อัปโหลด zip ขึ้น GitHub แล้วคืนลิงก์ดาวน์โหลด"""
    import base64
    repo = os.getenv("GITHUB_REPO", "")
    token = os.getenv("GITHUB_TOKEN", "")
    if not repo or not token:
        print("⚠️ ยังไม่มี GITHUB_TOKEN/GITHUB_REPO - เก็บไฟล์ Backup ไว้ในเครื่องอย่างเดียว")
        return None
    import datetime as dt
    stamp = dt.datetime.now().strftime("%Y%m%d-%H%M%S")
    remote = f"backups/backup-{stamp}.zip"
    data = pathlib.Path(zip_path).read_bytes()
    if len(data) > 90 * 1024 * 1024:
        print("❌ ไฟล์ Backup ใหญ่เกิน 90MB อัปโหลดขึ้น GitHub ไม่ได้")
        return None
    b64 = base64.b64encode(data).decode("utf-8")
    url = f"https://api.github.com/repos/{repo}/contents/{remote}"
    headers = {"Authorization": f"Bearer {token}", "Accept": "application/vnd.github+json", "Content-Type": "application/json"}
    payload = {"message": f"Arran backup {stamp}", "content": b64, "branch": os.getenv("GITHUB_BRANCH", "main")}
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="PUT")
        with urllib.request.urlopen(req) as resp:
            print(f"✅ อัปโหลด Backup ขึ้น GitHub แล้ว: {resp.status}")
    except urllib.error.HTTPError as e:
        print(f"❌ GitHub upload error {e.code}: {e.read().decode('utf-8')[:400]}")
        return None
    link = f"https://github.com/{repo}/blob/{os.getenv('GITHUB_BRANCH','main')}/{remote}"
    return link

def do_backup_and_notify():
    zip_path, count, size_kb = make_backup()
    link = upload_backup_to_github(zip_path)
    from daily_report_monitor import send_line_notification
    if link:
        send_line_notification(f"💾 Backup สำเร็จแล้ว ✅\n-----------------------------------\n📦 ไฟล์: {count} ไฟล์ | ขนาด {size_kb:.1f} KB\n📁 ไฟล์ในเครื่อง: {pathlib.Path(zip_path).name}\n🔗 ดาวน์โหลด: {link}\n⚠️ .env ไม่ได้รวมใน Backup (ปลอดภัย)")
    else:
        send_line_notification(f"💾 Backup สำเร็จแล้ว ✅\n-----------------------------------\n📦 ไฟล์: {count} ไฟล์ | ขนาด {size_kb:.1f} KB\n📁 ไฟล์ในเครื่อง: {pathlib.Path(zip_path).name}\n⚠️ ยังไม่ได้อัปโหลดขึ้น GitHub (ไม่มี GITHUB_TOKEN) แต่ไฟล์อยู่ในเครื่องแล้ว\n⚠️ .env ไม่ได้รวมใน Backup (ปลอดภัย)")
    return zip_path

if __name__ == "__main__":
    do_backup_and_notify()
