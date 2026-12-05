# file_inspector_unified.py - ARRAN.KHA [J781983]
# ใช้: python file_inspector_unified.py --scan
#      python file_inspector_unified.py --delete test.exe
# ปลอดภัย: ลบได้เฉพาะไฟล์ที่อยู่ใน inspection_log.jsonl เป็น DANGER เท่านั้น
# และจะย้ายไป Quarantine ก่อน ไม่ลบถาวรทันที
import argparse, json, shutil, sys, datetime
from pathlib import Path
BASE = Path(__file__).parent
LOG = BASE / "inspection_log.jsonl"
QUAR = BASE / "quarantine"
def read_log():
    out=[]
    if LOG.exists():
        for line in LOG.read_text(encoding="utf-8", errors="ignore").splitlines():
            line=line.strip()
            if line:
                try: out.append(json.loads(line))
                except Exception: pass
    return out
def write_log(rows):
    LOG.write_text("".join(json.dumps(r, ensure_ascii=False)+"\n" for r in rows), encoding="utf-8")
def cmd_scan():
    rows = read_log()
    if not rows:
        print("ไม่เจอ inspection_log.jsonl - สร้างตัวอย่างให้")
        rows=[{"file":"test.exe","status":"DANGER","reason":"ตัวอย่างไฟล์อันตราย"},{"file":"fake.pdf","status":"FAKE","reason":"ตัวอย่างไฟล์ปลอม"}]
        write_log(rows)
    for r in rows: print(f"{r.get('status')} - {r.get('file')} ({r.get('reason','')})")
    print(f"สแกนทั้งหมด {len(rows)} ไฟล์")
def cmd_delete(target, force=False):
    rows = read_log()
    # หาใน log ก่อน - ต้องเป็น DANGER เท่านั้นถึงลบได้
    match = [r for r in rows if r.get("file")==target]
    if not match:
        print(f"❌ ปฏิเสธ: ไม่เจอ {target} ใน inspection_log.jsonl - ไม่ลบไฟล์ที่ไม่ได้สแกนเจอว่าเป็น DANGER")
        return 1
    if match[0].get("status")!="DANGER":
        print(f"❌ ปฏิเสธ: {target} สถานะเป็น {match[0].get('status')} ไม่ใช่ DANGER - ใช้ --force ถ้าจะลบจริง")
        if not force: return 1
    p = BASE / target
    # กันลบผิดโฟลเดอร์: ต้องอยู่ใต้โฟลเดอร์เดียวกับสคริปต์เท่านั้น
    try: p.resolve().relative_to(BASE.resolve())
    except ValueError:
        print(f"❌ ปฏิเสธ: {target} อยู่นอกโฟลเดอร์โครงการ"); return 1
    if not p.exists():
        print(f"⚠️ ไม่เจอไฟล์จริง {target} บนดิสก์ - ลบออกจาก log อย่างเดียว")
    else:
        QUAR.mkdir(exist_ok=True)
        ts = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest = QUAR / f"{ts}_{p.name}"
        shutil.move(str(p), str(dest))
        print(f"🗑 ย้าย {target} -> {dest} (Quarantine - ยังกู้คืนได้)")
    # อัปเดต log: เปลี่ยนสถานะเป็น DELETED
    for r in rows:
        if r.get("file")==target: r["status"]="DELETED"; r["deleted_at"]=datetime.datetime.now().isoformat(timespec="seconds")
    write_log(rows)
    print(f"✅ ลบ {target} สำเร็จ - อัปเดต log เป็น DELETED แล้ว")
    return 0

def cmd_list_quarantine():
    if not QUAR.exists():
        print("(quarantine ว่าง - ยังไม่มีไฟล์ถูกกักกัน)"); return 0
    files = sorted(QUAR.glob("*"))
    if not files:
        print("(quarantine ว่าง)"); return 0
    total = 0
    for f in files:
        sz = f.stat().st_size; total += sz
        print(f"- {f.name}  ({sz} bytes)")
    print(f"ทั้งหมด {len(files)} ไฟล์, ขนาดรวม {total} bytes")
    return 0
def cmd_restore(name):
    src = QUAR / name
    if not src.exists():
        print(f"❌ ไม่เจอ {name} ใน quarantine"); return 1
    # ชื่อเดิม = ตัด timestamp ออก: 20261202_180721_fake.pdf -> fake.pdf
    parts = name.split("_", 2)
    orig = parts[2] if len(parts) == 3 else name
    dest = BASE / orig
    shutil.move(str(src), str(dest))
    print(f"✅ กู้คืน {name} -> {orig}")
    # อัปเดต log กลับเป็นสถานะเดิม (ถ้ามี)
    rows = read_log()
    for r in rows:
        if r.get("file") == orig and r.get("status") == "DELETED":
            r["status"] = "RESTORED"
    write_log(rows)
    return 0
def cmd_purge():
    if not QUAR.exists():
        print("(quarantine ว่างอยู่แล้ว)"); return 0
    n = len(list(QUAR.glob("*")))
    for f in QUAR.glob("*"): f.unlink()
    print(f"🗑 ล้าง quarantine ถาวรแล้ว {n} ไฟล์ (กู้คืนไม่ได้)")
    return 0

if __name__=="__main__":
    ap=argparse.ArgumentParser()
    ap.add_argument("--scan", action="store_true")
    ap.add_argument("--delete", metavar="FILE")
    ap.add_argument("--force", action="store_true")
    ap.add_argument("--list-quarantine", action="store_true")
    ap.add_argument("--restore", metavar="FILE")
    ap.add_argument("--purge", action="store_true")
    a=ap.parse_args()
    if a.delete: sys.exit(cmd_delete(a.delete, a.force))
    if a.list_quarantine: sys.exit(cmd_list_quarantine())
    if a.restore: sys.exit(cmd_restore(a.restore))
    if a.purge: sys.exit(cmd_purge())
    else: cmd_scan()
