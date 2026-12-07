ARAN LINE PUSH - RUN ต่อ (ฉบับสมบูรณ์ล่าสุด)
STEP 1: pip install python-dotenv psutil
STEP 2: copy .env.example -> .env แล้วใส่ Token + UserId จริง
STEP 3: python test_line.py -> เทสส่ง 1 ข้อความ
STEP 4: python arran_alert.py -> เทส Alert ครบทุกแบบ
STEP 5: python daily_report_monitor.py --once -> เทสรายวัน
STEP 6: python daily_report_monitor.py --weekly -> เทสรายสัปดาห์
STEP 7: python daily_report_monitor.py --monthly -> เทสรายเดือน
STEP 8: python daily_report_monitor.py --dashboard -> สร้าง dashboard.html ดูกราฟ
STEP 9: python daily_report_monitor.py -> รันจริง 24/7 (รายวัน 08:00 + สัปดาห์ จันทร์ 08:00 + เดือน วันที่ 1 08:00)
STEP 10: AUTO-START: setup_autostart_windows.bat / setup_autostart_linux.sh
