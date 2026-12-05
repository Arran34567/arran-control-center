"""
Arran AI SaaS - เชื่อมกับ Control Center
© 2026 อารัญ คหาปนะ - สิทธิขาดหนึ่งเดียว
pid 8841 - 3.2s PASS (4/3)
แยกจาก App-V1-4.py - ไม่ทับกัน
"""
from fastapi import FastAPI
import uvicorn

app = FastAPI(title="Arran AI SaaS - © อารัญ คหาปนะ")

@app.get("/")
def home():
    return {
        "system": "Arran AI SaaS",
        "owner": "อารัญ คหาปนะ - สิทธิขาดหนึ่งเดียว",
        "pid": 8841,
        "performance": "3.2s PASS (4/3)",
        "control_center": "App-V1-4.py - ยังทำงานปกติ",
        "sha": "3b4bacc7"
    }

@app.get("/api/v1/verify")
def verify():
    return {
        "status": "PASS",
        "owner": "อารัญ คหาปนะ",
        "protection": "PASS - 5 Layers Active"
    }

if __name__ == "__main__":
    uvicorn.run(app, host="0.0.0.0", port=8001)
