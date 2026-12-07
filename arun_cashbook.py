# arun_cashbook.py
# สมุดจดเงินสด อารัญ คหาปนะ - อันนี้แหละ
# ไม่ต้องมีบัญชีธนาคาร ไม่ต้องมี KBank ไม่ต้องมี Z-Score
# มีแค่ 3 ช่อง: รับมาเท่าไหร่ / จ่ายไปเท่าไหร่ / เหลือเท่าไหร่
# เริ่มที่ 0 บาท - ไม่มียอดจำลอง ไม่มียอดเก่า
import json, os
from datetime import datetime, timezone
FILE = "arun_cashbook.jsonl"
OWNER = "อารัญ คหาปนะ"

def load():
    if not os.path.exists(FILE): return []
    out = []
    for line in open(FILE, encoding="utf-8"):
        line = line.strip()
        if line: out.append(json.loads(line))
    return out

def summary(rows=None):
    rows = rows if rows is not None else load()
    inn = sum(r["amount"] for r in rows if r["type"] == "รับ")
    out = sum(r["amount"] for r in rows if r["type"] == "จ่าย")
    return inn, out, inn - out

def add(kind, amount, note):
    if kind not in ("รับ", "จ่าย"):
        print("❌ ต้องพิมพ์แค่ รับ หรือ จ่าย"); return False
    try: amount = int(amount)
    except: print("❌ ยอดต้องเป็นตัวเลข"); return False
    if amount <= 0:
        print("❌ ยอดต้องมากกว่า 0"); return False
    if not note or len(note.strip()) < 2:
        print("❌ ใส่หมายเหตุสั้นๆ ด้วย เช่น ขายเสื้อ / ซื้อข้าว"); return False
    inn, out, bal = summary()
    if kind == "จ่าย" and amount > bal:
        print(f"⚠️ เงินที่มี {bal:,} แต่จะจ่าย {amount:,} = จ่ายเกินตัว")
        print("   ถ้าจะจ่ายจริงๆ ให้พิมพ์ยืนยันว่า จ่ายเกิน ได้ในช่องหมายเหตุ")
        if "จ่ายเกิน" not in note:
            print("❌ ยังไม่บันทึก - ใส่คำว่า จ่ายเกิน ในหมายเหตุถ้าจะจ่ายจริง"); return False
    rec = {"time": datetime.now(timezone.utc).isoformat()[:19], "owner": OWNER, "type": kind, "amount": amount, "note": note.strip()}
    open(FILE, "a", encoding="utf-8").write(json.dumps(rec, ensure_ascii=False) + "\n")
    inn, out, bal = summary()
    print(f"✅ บันทึกแล้ว: {kind} {amount:,} | {note}")
    print(f"📊 รับ {inn:,} - จ่าย {out:,} = เหลือ {bal:,} บาท")
    return True

def show():
    rows = load()
    inn, out, bal = summary(rows)
    print("="*48)
    print(f"📒 สมุดจดเงินสด - {OWNER}")
    print(f"📊 รับ {inn:,} - จ่าย {out:,} = เหลือ {bal:,} บาท")
    print("="*48)
    if not rows:
        print("ยังไม่มีรายการเลย เริ่มที่ 0 บาทครับ")
        print("ตัวอย่าง: add('รับ', 120, 'ขายเสื้อ')")
        return
    for i, r in enumerate(rows, 1):
        mark = "➕" if r["type"] == "รับ" else "➖"
        print(f"{i:>2}. {mark} {r['type']} {r['amount']:>6,} | {r['note']} | {r['time'][:10]}")
    print("="*48)

if __name__ == "__main__":
    show()
