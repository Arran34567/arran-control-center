# Arran Control Center
ระบบตรวจสุขภาพ + ซิงก์ YouTube + แจ้งเตือน LINE โดย อารัญ คหาปนะ

## ไฟล์ตัวใหม่ล่าสุด
**ตัวจริงตอนนี้คือ `App-V1-4.py` ครับ**
ตัวเก่า `app.py` เก็บไว้เฉยๆ ไม่ต้องใช้แล้วครับ

## วิธีรัน ตัวใหม่ v1.4
```bash
pip install -r requirements.txt
python App-V1-4.py
```

---
## TITAN V22.0 - ใหม่ล่าสุด

ระบบ TITAN V22.0 สำหรับ YouTube + ฐานข้อมูล ป้องกันข้อมูลซ้ำ กันไฟล์พัง

**ไฟล์หลัก:**
- `main_v12.py` - โปรแกรมหลัก TITAN V22.0
- `db_health_guardian.py` - ตรวจสุขภาพฐานข้อมูลก่อนรันทุกครั้ง
- `safe_merge.py` - รวมข้อมูลแบบปลอดภัย ไม่ทับของเก่า
- `auto_sync_6h.py` - ซิงก์อัตโนมัติทุก 6 ชั่วโมง + แบ็กอัพ
- `TITAN_BASE_V3_CORRECTED_STRUCTURE.json` - โครงสร้างฐานข้อมูล
- `CLOUD_SYNC_LOG_V31.json` - ประวัติการซิงก์

**วิธีรัน:**
```bash
pip install -r requirements.txt
python main_v12.py
```

---
**เจ้าของ:** อารัญ คหาปนะ - สิทธิ์ขาดหนึ่งเดียว
