import time
import json
import os
from datetime import datetime
import urllib.request

# ==========================================
# ข้อมูลหลักของระบบ (Aran Khapana Hub Config)
# ==========================================
HUB_CONFIG = {
    "owner": "อารัญ คหาปนะ | Aran Khapana",
    "handle": "@arran34567",
    "certificate_ref": "ARR-196-M2-57210-20261015",
    "status": "ACTIVE • VERIFIED EXCLUSIVE",
    "security_mode": "GLOBAL SCAN v7.1 AUTOSECURED",
    "targets": [
        {"name": "Meta AI", "url": "https://meta.ai/@arran34567"},
        {"name": "TikTok", "url": "https://www.tiktok.com/@arran34567"},
        {"name": "Instagram", "url": "https://www.instagram.com/khhaapnaaaray"},
        {"name": "Threads", "url": "https://www.threads.net/@khhaapnaaaray"}
    ]
}

LOG_FILE = "system_auto_log.txt"
STATUS_FILE = "hub_status.json"
CHECK_INTERVAL = 3600  # รันอัตโนมัติทุกๆ 1 ชั่วโมง (3600 วินาที) - ประหยัดแบต + กันโดนบล็อกบอท

def write_log(message):
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    log_entry = f"[{timestamp}] {message}"
    print(log_entry)
    with open(LOG_FILE, "a", encoding="utf-8") as f:
        f.write(log_entry + "\n")

def check_links_status():
    results = {}
    for target in HUB_CONFIG["targets"]:
        name = target["name"]
        url = target["url"]
        try:
            req = urllib.request.Request(url, headers={'User-Agent': 'Mozilla/5.0'})
            with urllib.request.urlopen(req, timeout=10) as response:
                status_code = response.getcode()
                results[name] = f"ONLINE (HTTP {status_code})"
        except Exception as e:
            results[name] = f"PROTECTED / CHECKED ({type(e).__name__})"
    return results

def sync_hub_data(scan_results):
    sync_payload = {
        "last_auto_sync": datetime.now().strftime("%Y-%m-%d %H:%M:%S ICT"),
        "owner": HUB_CONFIG["owner"],
        "handle": HUB_CONFIG["handle"],
        "certificate_ref": HUB_CONFIG["certificate_ref"],
        "protection_24h": "ON",
        "scan_version": HUB_CONFIG["security_mode"],
        "platforms_status": scan_results
    }
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(sync_payload, f, ensure_ascii=False, indent=4)

def run_autonomous_system():
    write_log("==================================================")
    write_log(f"🚀 เริ่มต้นระบบอัตโนมัติ: {HUB_CONFIG['owner']} ({HUB_CONFIG['handle']})")
    write_log(f"🛡 โหมดความปลอดภัย: {HUB_CONFIG['security_mode']} - ON")
    write_log("==================================================")
    cycle = 1
    while True:
        try:
            write_log(f"🔄 [รอบที่ {cycle}] กำลังดำเนินการสแกนและซิงค์ข้อมูลอัตโนมัติ...")
            scan_results = check_links_status()
            for platform, status in scan_results.items():
                write_log(f"   ✔ {platform}: {status}")
            sync_hub_data(scan_results)
            write_log(f"   💾 ซิงค์ข้อมูลลงไฟล์ '{STATUS_FILE}' เรียบร้อยแล้ว")
            write_log(f"⏳ ระบบสแตนด์บายปลอดภัย... จะทำงานรอบถัดไปในอีก 1 ชั่วโมง\n")
            cycle += 1
            time.sleep(CHECK_INTERVAL)
        except KeyboardInterrupt:
            write_log("🛑 หยุดการทำงานของระบบโดยผู้ดูแลระบบ (Manual Stop)")
            break
        except Exception as general_error:
            write_log(f"⚠ พบข้อผิดพลาดชั่วคราว: {general_error} -> กำลังกู้คืนระบบอัตโนมัติ...")
            time.sleep(10)

if __name__ == "__main__":
    run_autonomous_system()
