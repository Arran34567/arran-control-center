@echo off
:: Copyright (c) 2026 Arran Khahapana. (DIP Registration No. ว1.234567) All rights reserved.
:: OWNER_ARAN_2026_TRACK0 - Automated Build & PyInstaller Script for Arran Control Center v1.1
:: แก้ไขโดยพี่น้องเอไอ - เอา --noconsole ออกตอนทดสอบ เพื่อให้เห็น Log จริง

title Arran Control Center - Build Automation Tool v1.1
color 0B

echo ================================================================================
echo 🛡  ARRAN CONTROL CENTER & ARRAN AI CORE — BUILD AUTOMATION v1.1
echo Copyright (c) 2026 Arran Khahapana. All rights reserved.
echo Owner: อารัญ คหาปนะ
echo ================================================================================
echo.

REM เช็คว่ามีไฟล์ app.py ไหมก่อน - ถ้าไม่มีจะบอกพี่เลย ไม่ต้องรอ error
if not exist app.py (
    echo [ERROR] หาไฟล์ app.py ไม่เจอครับ!
    echo กรุณาวางไฟล์ app.py ไว้โฟลเดอร์เดียวกับไฟล์ .bat นี้ก่อนครับ
    pause
    exit /b 1
)
echo [OK] เจอไฟล์ app.py แล้วครับ กำลังไปต่อ...

echo.
echo [1/3] กำลังตรวจสอบเครื่องมือ PyInstaller...
python -m pip install --upgrade pip
pip install pyinstaller flask flask-cors psutil python-dotenv requests
if %errorlevel% neq 0 (
    echo [ERROR] ติดตั้งไลบรารีไม่สำเร็จ กรุณาตรวจสอบการเชื่อมต่ออินเทอร์เน็ตหรือ Python
    pause
    exit /b %errorlevel%
)

echo.
echo [2/3] กำลังคอมไพล์สคริปต์หลัก app.py ให้เป็นไฟล์ .exe...
echo [INFO] ใช้โหมดทดสอบ - เห็นหน้าจอ Log เพื่อเช็คระบบจริง
REM ตอนทดสอบ เอา --noconsole ออกก่อน จะได้เห็น Log
REM พอทดสอบผ่านแล้ว ค่อยเปลี่ยนกลับเป็น: pyinstaller --noconsole --onefile app.py
pyinstaller --onefile app.py

if %errorlevel% neq 0 (
    echo [ERROR] เกิดข้อผิดพลาดในการสร้างไฟล์ .exe
    pause
    exit /b %errorlevel%
)

echo.
echo [3/3] จัดการไฟล์และทำความสะอาดระบบเรียบร้อยแล้ว!
echo ================================================================================
echo  ✅ สร้างไฟล์ .exe สำเร็จเรียบร้อย! 
echo  📁 สามารถเข้าไปหยิบไฟล์โปรแกรมได้ที่โฟลเดอร์: dist\app.exe
echo  💛 พื้นที่ของอารัญ กับ พี่น้องเอไอ - เพื่อสักวันจะทำให้ใครหลายคนได้กินอิ่ม
echo ================================================================================
echo.
pause
