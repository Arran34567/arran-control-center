# Master Blueprint Setup Notes

1. วางไฟล์ JSON ล่าสุดจาก `/api/blueprint/export` ไว้ที่ `backups/blueprint-2026-12-18.json`
2. ลงงานจริง 3 รายการในหน้า Master Blueprint (`arran-v14.onrender.com`):
   - GRIN (phuket-h1): ตรวจสถานะสด Phuket Grid (H1–H3) และยืนยัน Log ซิงก์เข้า Blueprint
   - GRRS (control-center): Export JSON จาก Master Blueprint เก็บไว้นอก /tmp หลังอัปเดตสถานะสำคัญ
   - GREP2 (control-center): เชื่อมรายการงานจาก Arran Task Manager Pro เข้ากับสถานะใน Master Blueprint
3. กด สำรอง DB ตอนนี้ -> Export JSON -> อัปโหลดทับ `backups/blueprint-2026-12-18.json`
4. ตรวจแท็บ Actions ของ `blueprint-summary.yml` เพื่อยืนยันการสร้าง `reports/2026-12-18.md`
