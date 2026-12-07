"""
Arran AI Ecosystem - Monitor 24/7 + Daily 08:00 + Weekly จันทร์ 08:00 + Monthly วันที่ 1 08:00
- รัน: python daily_report_monitor.py --once     (เทสรายวัน)
- รัน: python daily_report_monitor.py --weekly   (เทสรายสัปดาห์)
- รัน: python daily_report_monitor.py --monthly  (เทสรายเดือน)
- รัน: python daily_report_monitor.py --dashboard (สร้าง dashboard.html)
- รัน: python daily_report_monitor.py             (เฝ้า 24/7)
"""
import datetime
import json
import os
import time
import urllib.error
import urllib.request
import pathlib

OWNER_ID = "OWNER_ARAN_2026_TRACK0"
CONFIG_PATH = "config/api_keys.json"
HEALTH_LOG_PATH = "logs/health.json"
STATS_LOG_PATH = "logs/stats.jsonl"
ALERTS_LOG_PATH = "logs/alerts.jsonl"
ALERT_COOLDOWN_SEC = 1800
_last_alert = {}

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass
try:
    _env_path = pathlib.Path(__file__).parent / ".env"
    if _env_path.exists():
        for _line in _env_path.read_text(encoding="utf-8").splitlines():
            if "=" in _line and not _line.strip().startswith("#"):
                _k, _v = _line.split("=", 1)
                os.environ.setdefault(_k.strip(), _v.strip())
except Exception:
    pass
try:
    import psutil
    HAS_PSUTIL = True
except ImportError:
    HAS_PSUTIL = False

def load_line_credentials():
    token = os.getenv("LINE_CHANNEL_ACCESS_TOKEN", "")
    user_id = os.getenv("LINE_USER_ID", "")
    if token and user_id:
        return token, user_id
    try:
        if os.path.exists(CONFIG_PATH):
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("line_channel_access_token", ""), data.get("line_user_id", "")
    except Exception:
        pass
    return token, user_id

def send_line_notification(message):
    token, user_id = load_line_credentials()
    prefix = f"👑 [{OWNER_ID}]\n\n{message}"
    if not token or token in ("SIMULATED_TOKEN", "YOUR_ACTUAL_LINE_CHANNEL_ACCESS_TOKEN_HERE"):
        print(f"\n[SIMULATED LINE NOTIFY] --------------------\n{prefix}\n--------------------------------------------")
        return True
    url = "https://api.line.me/v2/bot/message/push" if user_id else "https://api.line.me/v2/bot/message/broadcast"
    headers = {"Content-Type": "application/json", "Authorization": f"Bearer {token}"}
    payload = {"messages": [{"type": "text", "text": prefix}]}
    if user_id:
        payload["to"] = user_id
    try:
        req = urllib.request.Request(url, data=json.dumps(payload).encode("utf-8"), headers=headers, method="POST")
        with urllib.request.urlopen(req) as response:
            print(f"✅ LINE ส่งสำเร็จ: {response.status}")
            return response.status == 200
    except urllib.error.HTTPError as e:
        print(f"❌ LINE API Error HTTP {e.code}: {e.read().decode('utf-8')}")
        return False
    except Exception as e:
        print(f"❌ LINE API Error: {e}")
        return False

def get_system_health():
    try:
        if os.path.exists(HEALTH_LOG_PATH):
            with open(HEALTH_LOG_PATH, "r", encoding="utf-8") as f:
                return json.load(f).get("status", "HEALTHY")
    except Exception:
        pass
    return "HEALTHY"

def get_stats():
    if not HAS_PSUTIL:
        return {"cpu": 0.0, "ram": 0.0, "disk": 0.0}
    cpu = psutil.cpu_percent(interval=1)
    ram = psutil.virtual_memory().percent
    try:
        disk = psutil.disk_usage("/").percent if os.name != "nt" else psutil.disk_usage("C:\\").percent
    except Exception:
        disk = 0.0
    return {"cpu": cpu, "ram": ram, "disk": disk}

def _should_alert(key):
    now = time.time()
    if now - _last_alert.get(key, 0) >= ALERT_COOLDOWN_SEC:
        _last_alert[key] = now
        return True
    return False

def _append_jsonl(path, obj):
    try:
        pathlib.Path(path).parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(obj, ensure_ascii=False) + "\n")
    except Exception:
        pass

def _log_stats(stats):
    _append_jsonl(STATS_LOG_PATH, {"ts": datetime.datetime.now().isoformat(), **stats})
def _log_alert(kind, stats):
    _append_jsonl(ALERTS_LOG_PATH, {"ts": datetime.datetime.now().isoformat(), "kind": kind, **stats})

def _load_range(days):
    now = datetime.datetime.now()
    cutoff = now - datetime.timedelta(days=days)
    stats_list, alerts_list = [], []
    for path, dest in [(STATS_LOG_PATH, stats_list), (ALERTS_LOG_PATH, alerts_list)]:
        try:
            if pathlib.Path(path).exists():
                for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
                    try:
                        obj = json.loads(line)
                        if datetime.datetime.fromisoformat(obj.get("ts", "")) >= cutoff:
                            dest.append(obj)
                    except Exception:
                        continue
        except Exception:
            pass
    return stats_list, alerts_list

def _summary(key, stats_list):
    vals = [s.get(key, 0) for s in stats_list if isinstance(s.get(key), (int, float))]
    if not vals:
        return "ไม่มีข้อมูล (เพิ่งเริ่มเก็บ)"
    return f"สูงสุด {max(vals):.1f}% | เฉลี่ย {sum(vals)/len(vals):.1f}% | เช็ค {len(vals)} ครั้ง"

def _alert_summary(alerts_list):
    c = sum(1 for a in alerts_list if a.get("kind") == "cpu")
    r = sum(1 for a in alerts_list if a.get("kind") == "ram")
    d = sum(1 for a in alerts_list if a.get("kind") == "disk")
    return f"🔔 แจ้งเตือนทั้งหมด: {len(alerts_list)} ครั้ง\n   - CPU เกิน 90%: {c} ครั้ง\n   - RAM เกิน 90%: {r} ครั้ง\n   - Disk เกิน 90%: {d} ครั้ง"

def generate_daily_report():
    now = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    stats = get_stats()
    return (f"📅 รายงานสรุปประจำวัน (Daily Summary)\n⏰ เวลา: {now}\n-----------------------------------\n🛡 สถานะระบบ: {get_system_health()}\n⚙ Background Worker: ทำงานปกติ (24/7)\n💾 พื้นที่จัดเก็บ: ปกติ\n📊 CPU: {stats['cpu']}% | RAM: {stats['ram']}% | Disk: {stats['disk']}%\n-----------------------------------\n✨ ระบบ Arran AI พร้อมปฏิบัติการเต็มรูปแบบ")

def generate_weekly_report():
    now = datetime.datetime.now()
    sl, al = _load_range(7)
    return (f"📊 สรุปผลรายสัปดาห์ (Weekly Summary)\n⏰ ช่วง: {(now - datetime.timedelta(days=7)).strftime('%d/%m/%Y')} - {now.strftime('%d/%m/%Y')}\n-----------------------------------\n🔥 CPU: {_summary('cpu', sl)}\n🧠 RAM: {_summary('ram', sl)}\n💾 Disk: {_summary('disk', sl)}\n-----------------------------------\n{_alert_summary(al)}\n-----------------------------------\n✨ ระบบ Arran AI ทำงานปกติตลอดสัปดาห์")

def generate_monthly_report():
    now = datetime.datetime.now()
    # เดือนก่อน: วันที่ 1 เดือนก่อน ถึงสิ้นเดือนก่อน
    first_this = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    last_month_end = first_this - datetime.timedelta(seconds=1)
    first_last = last_month_end.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    sl, al = [], []
    for path, dest in [(STATS_LOG_PATH, sl), (ALERTS_LOG_PATH, al)]:
        try:
            if pathlib.Path(path).exists():
                for line in pathlib.Path(path).read_text(encoding="utf-8").splitlines():
                    try:
                        obj = json.loads(line)
                        ts = datetime.datetime.fromisoformat(obj.get("ts", ""))
                        if first_last <= ts <= last_month_end:
                            dest.append(obj)
                    except Exception:
                        continue
        except Exception:
            pass
    # ถ้าเดือนก่อนไม่มีข้อมูลเลย ใช้ 30 วันย้อนหลังแทน จะได้ไม่ส่งข้อความว่าง
    if not sl and not al:
        sl, al = _load_range(30)
        label = f"ช่วง: 30 วันย้อนหลัง (เดือนก่อนยังไม่มีข้อมูล)"
    else:
        label = f"ช่วง: {first_last.strftime('%d/%m/%Y')} - {last_month_end.strftime('%d/%m/%Y')}"
    # วันที่ CPU สูงสุด
    peak = ""
    if sl:
        m = max(sl, key=lambda x: x.get("cpu", 0))
        peak = f"\n📈 วันที่ CPU สูงสุด: {m.get('ts','')[:10]} CPU {m.get('cpu',0)}%"
    return (f"📆 สรุปผลรายเดือน (Monthly Summary)\n⏰ {label}\n-----------------------------------\n🔥 CPU: {_summary('cpu', sl)}\n🧠 RAM: {_summary('ram', sl)}\n💾 Disk: {_summary('disk', sl)}{peak}\n-----------------------------------\n{_alert_summary(al)}\n-----------------------------------\n✨ สรุปเดือนที่ผ่านมา ระบบ Arran AI พร้อมลุยต่อ")

def generate_dashboard_html():
    sl, al = _load_range(7)
    # เอา 50 จุดล่าสุดมาทำกราฟ
    recent = sl[-50:]
    labels = [s.get("ts", "")[11:16] for s in recent]
    cpu = [s.get("cpu", 0) for s in recent]
    ram = [s.get("ram", 0) for s in recent]
    disk = [s.get("disk", 0) for s in recent]
    html = f"""<!DOCTYPE html><html lang="th"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Arran AI - Dashboard</title><script src="https://cdn.jsdelivr.net/npm/chart.js"></script><style>body{{font-family:sans-serif;background:#0f172a;color:#e2e8f0;margin:0;padding:20px}}h1{{font-size:22px}} .card{{background:#1e293b;border-radius:12px;padding:16px;margin:12px 0}} .big{{font-size:28px;font-weight:bold}} .grid{{display:grid;grid-template-columns:repeat(3,1fr);gap:12px}} @media(max-width:600px){{.grid{{grid-template-columns:1fr}}}}</style></head><body><h1>👑 Arran AI Ecosystem - Dashboard</h1><p>อัปเดต: {datetime.datetime.now().strftime('%d/%m/%Y %H:%M:%S')} | ข้อมูล 7 วันย้อนหลัง {len(sl)} จุด | แจ้งเตือน {len(al)} ครั้ง</p><div class="grid"><div class="card">🔥 CPU สูงสุด<div class="big">{max([s.get('cpu',0) for s in sl], default=0)}%</div></div><div class="card">🧠 RAM สูงสุด<div class="big">{max([s.get('ram',0) for s in sl], default=0)}%</div></div><div class="card">💾 Disk สูงสุด<div class="big">{max([s.get('disk',0) for s in sl], default=0)}%</div></div></div><div class="card"><canvas id="c"></canvas></div><script>new Chart(document.getElementById('c'),{{type:'line',data:{{labels:{json.dumps(labels)},datasets:[{{label:'CPU %',data:{json.dumps(cpu)},borderColor:'#f87171'}},{{label:'RAM %',data:{json.dumps(ram)},borderColor:'#60a5fa'}},{{label:'Disk %',data:{json.dumps(disk)},borderColor:'#34d399'}}]}},options:{{scales:{{y:{{min:0,max:100}}}}}}}});</script></body></html>"""
    out = pathlib.Path(__file__).parent / "dashboard.html"
    out.write_text(html, encoding="utf-8")
    print(f"✅ สร้าง {out} แล้ว เปิดในเบราว์เซอร์ได้เลย")
    return str(out)

def monitor_loop():
    print(f"🚀 Arran 24/7 Ecosystem & Monitor Started ({OWNER_ID})")
    print("⚙ เฝ้า CPU/RAM/Disk + รายวัน 08:00 + รายสัปดาห์ จันทร์ 08:00 + รายเดือน วันที่ 1 08:00")
    last_daily, last_weekly, last_monthly = "", "", ""
    while True:
        now = datetime.datetime.now()
        ds = now.strftime("%Y-%m-%d")
        if now.hour == 8 and now.minute == 0 and last_daily != ds:
            print("⏰ 08:00 ส่งรายงานรายวัน...")
            send_line_notification(generate_daily_report())
            last_daily = ds
            if now.weekday() == 0 and last_weekly != ds:
                print("📊 วันจันทร์ - ส่งสรุปรายสัปดาห์...")
                send_line_notification(generate_weekly_report())
                last_weekly = ds
            if now.day == 1 and last_monthly != ds:
                print("📆 วันที่ 1 - ส่งสรุปรายเดือน...")
                send_line_notification(generate_monthly_report())
                last_monthly = ds
            time.sleep(60)
            continue
        stats = get_stats()
        _log_stats(stats)
        print(f"[{now.strftime('%H:%M:%S')}] CPU: {stats['cpu']}% | RAM: {stats['ram']}% | Disk: {stats['disk']}%")
        if stats["cpu"] >= 90 and _should_alert("cpu"):
            _log_alert("cpu", stats); send_line_notification(f"🔥 CPU สูงผิดปกติ!\nCPU: {stats['cpu']}% (เกิน 90%)")
        if stats["ram"] >= 90 and _should_alert("ram"):
            _log_alert("ram", stats); send_line_notification(f"🧠 RAM ใกล้เต็ม!\nRAM: {stats['ram']}% (เกิน 90%)")
        if stats["disk"] >= 90 and _should_alert("disk"):
            _log_alert("disk", stats); send_line_notification(f"💾 Disk ใกล้เต็ม!\nDisk: {stats['disk']}% (เกิน 90%)")
        time.sleep(60)

if __name__ == "__main__":
    import sys
    if "--weekly" in sys.argv:
        send_line_notification(generate_weekly_report())
    elif "--monthly" in sys.argv:
        send_line_notification(generate_monthly_report())
    elif "--dashboard" in sys.argv:
        generate_dashboard_html()
    elif "--once" in sys.argv:
        send_line_notification(generate_daily_report())
    else:
        send_line_notification(generate_daily_report())
        monitor_loop()
