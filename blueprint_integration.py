import os
import sqlite3
from flask import Blueprint, jsonify, redirect, render_template, request, url_for

blueprint_bp = Blueprint("master_blueprint", __name__, url_prefix="/api/blueprint")
DB_PATH = (os.getenv("BLUEPRINT_DB_PATH") or os.getenv("NODES_DB_PATH") or "phuket_grid.db").strip() or "phuket_grid.db"

ALLOWED_STATUSES = {"concept", "planned", "active", "paused"}
ALLOWED_TASK_STATUSES = {"todo", "in_progress", "done"}


def get_db():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_blueprint_db():
    conn = get_db()
    cur = conn.cursor()
    cur.executescript("""
        CREATE TABLE IF NOT EXISTS pillars (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pillar_code TEXT NOT NULL UNIQUE,
            pillar_order INTEGER NOT NULL,
            name_en TEXT NOT NULL,
            name_th TEXT NOT NULL,
            core_focus TEXT NOT NULL,
            legend_label TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS subsystems (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            pillar_id INTEGER NOT NULL,
            code TEXT NOT NULL UNIQUE,
            full_name TEXT NOT NULL,
            role_summary TEXT NOT NULL,
            input_spec TEXT NOT NULL,
            process_flow TEXT NOT NULL,
            output_spec TEXT NOT NULL,
            kpi_metrics TEXT NOT NULL,
            status TEXT NOT NULL DEFAULT 'concept',
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (pillar_id) REFERENCES pillars(id)
        );

        CREATE TABLE IF NOT EXISTS blueprint_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subsystem_code TEXT NOT NULL,
            grid_node TEXT,
            log_type TEXT NOT NULL,
            severity TEXT DEFAULT 'normal',
            message TEXT NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (subsystem_code) REFERENCES subsystems(code)
        );

        CREATE TABLE IF NOT EXISTS blueprint_tasks (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            subsystem_code TEXT NOT NULL,
            title TEXT NOT NULL,
            phase TEXT DEFAULT 'Phase 1',
            status TEXT NOT NULL DEFAULT 'todo',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (subsystem_code) REFERENCES subsystems(code)
        );
    """)

    pillars = [
        ("P1", 1, "INTELLIGENCE & PROTECTION", "ข่าวกรองและการปกป้อง",
         "ตรวจจับ วิเคราะห์ และปกป้องสิทธิผ่านข่าวกรอง การป้องกัน และความยืดหยุ่นต่อความเสี่ยง",
         "Protection: Security & Safety"),
        ("P2", 2, "BALANCE & TRANSFORMATION", "ความสมดุลและการเปลี่ยนแปลง",
         "สร้างสมดุลและขับเคลื่อนการเปลี่ยนแปลงไปสู่ความเป็นธรรมและความเท่าเทียม",
         "Balance: Equity & Harmony"),
        ("P3", 3, "INNOVATION & EMPOWERMENT", "นวัตกรรมและการเสริมพลัง",
         "จุดประกายนวัตกรรมและเสริมพลังให้แก่บุคคลและชุมชน",
         "Innovation: Empowerment & Ideas"),
        ("P4", 4, "COLLABORATION & UNITY", "ความร่วมมือและความเป็นหนึ่งเดียว",
         "รวมผู้มีส่วนได้ส่วนเสียและนำไปด้วยกันเพื่อโลกที่เป็นธรรมและกลมกลืน",
         "Collaboration: Unity & Leadership"),
        ("P5", 5, "EXPANSION: FUTURE & ETERNITY", "การขยายขอบเขต: อนาคตและความเป็นนิรันดร์",
         "ขยายขอบเขตให้พ้นพรมแดนเพื่อสร้างมรดกที่ยั่งยืน ข้ามรุ่น และระดับจักรวาล",
         "Expansion: Future & Beyond"),
        ("P6", 6, "TRANSCENDENCE", "การก้าวข้ามขีดจำกัด",
         "ก้าวข้ามขีดจำกัดและสอดประสานกับเป้าหมายสูงสุดสำหรับสรรพสิ่ง",
         "Transcendence: Purpose & Infinity"),
    ]
    cur.executemany("""
        INSERT OR IGNORE INTO pillars (pillar_code, pillar_order, name_en, name_th, core_focus, legend_label)
        VALUES (?, ?, ?, ?, ?, ?)
    """, pillars)

    cur.execute("SELECT id, pillar_code FROM pillars")
    p_map = {row["pillar_code"]: row["id"] for row in cur.fetchall()}

    subsystems = [
        (p_map["P1"], "GRIN", "Global Rights Intelligence Network",
         "เครือข่ายตรวจจับสัญญาณเตือนล่วงหน้าและวิเคราะห์ข้อมูลความเสี่ยงด้านสิทธิ",
         "ข้อมูลเหตุการณ์ สัญญาณความเสี่ยง และรายงานจากแหล่งที่เกี่ยวข้อง",
         "รวบรวม -> คัดกรอง -> วิเคราะห์ระดับความเสี่ยง -> แจ้งเตือน",
         "สัญญาณแจ้งเตือน (Alert) และรายงานวิเคราะห์ความเสี่ยง",
         "ความเร็วในการตรวจจับ, ความแม่นยำในการจัดระดับ, ความครอบคลุม", "concept"),
        (p_map["P1"], "GRDS", "Global Rights Defense System",
         "ระบบตอบสนองและป้องกันเชิงรุกเมื่อเกิดเหตุการณ์หรือภัยคุกคาม",
         "สัญญาณแจ้งเตือนหรือเหตุการณ์ที่เกิดขึ้นจริงจาก GRIN",
         "รับสัญญาณ -> ประเมินความรุนแรง -> เปิดใช้งานมาตรการ -> ติดตามฟื้นฟู",
         "การระงับหรือลดผลกระทบเฉพาะหน้า และสถานะการแก้ไข",
         "เวลาในการตอบสนอง, อัตราการลดความเสียหาย, ความต่อเนื่อง", "concept"),
        (p_map["P1"], "GRRS", "Global Rights Risk Shield",
         "เกราะประเมินจุดอ่อน ความเปราะบาง และสร้างความยืดหยุ่นระยะยาว",
         "แนวโน้มความเสี่ยงจาก GRIN และบทเรียนจากเหตุการณ์ใน GRDS",
         "ค้นหาจุดอ่อน -> กำหนดมาตรการสำรอง/เกราะ -> ทบทวนอัปเดต",
         "แผนลดความเปราะบางและเกราะป้องกันระยะยาว",
         "ความพร้อมรับมือวิกฤต, ลดจุดอ่อนซ้ำซ้อน, ความยืดหยุ่นของระบบ", "concept"),
        (p_map["P2"], "GRHF", "Global Rights Harmony Framework",
         "กรอบสร้างสมดุลระหว่างสิทธิ ความต้องการ และผลประโยชน์ของภาคส่วนต่าง ๆ",
         "ข้อมูลความเสี่ยง/จุดเปราะบางจาก GRRS และจุดตึงเครียดระหว่างผู้มีส่วนได้ส่วนเสีย",
         "ระบุจุดไม่สมดุล -> กำหนดเกณฑ์กลาง -> ติดตามความกลมกลืนต่อเนื่อง",
         "หลักเกณฑ์การรักษาสมดุลและแนวทางลดความขัดแย้ง",
         "ระดับความกลมกลืนในระบบ, การลดลงของความขัดแย้งซ้ำซ้อน", "concept"),
        (p_map["P2"], "GRTR", "Global Rights Transformation Roadmap",
         "แผนเส้นทางและลำดับขั้นในการเปลี่ยนผ่านสู่ระบบที่ดีขึ้นอย่างเป็นระบบ",
         "หลักสมดุลจาก GRHF และเกณฑ์ความเป็นธรรมจาก GREF",
         "กำหนดเป้าหมาย/ระยะเวลา -> แบ่งเฟสที่ทำได้จริง -> ติดตามปรับเส้นทาง",
         "แผนงานเปลี่ยนผ่านแบ่งตามระยะและลำดับความสำคัญ",
         "ความคืบหน้าตามเฟส, ความราบรื่นของการปรับตัว", "concept"),
        (p_map["P2"], "GREF", "Global Rights Equity Framework",
         "กรอบเกณฑ์ด้านความเป็นธรรมและการเข้าถึงอย่างเท่าเทียม",
         "ข้อมูลความเหลื่อมล้ำหรือข้อจำกัดในการเข้าถึงสิทธิและโอกาส",
         "ตรวจจับความเหลื่อมล้ำ -> กำหนดเกณฑ์/มาตรการที่เป็นธรรม -> ประเมินผล",
         "เกณฑ์มาตรฐานด้านความเป็นธรรมและแนวทางลดช่องว่าง",
         "การลดลงของช่องว่างการเข้าถึง, ความเป็นธรรมของกระบวนการ", "concept"),
        (p_map["P3"], "GRIE", "Global Rights Innovation Engine",
         "กลไกขับเคลื่อนการสร้างแนวคิด วิธีการ หรือเครื่องมือใหม่ ๆ",
         "โจทย์ปัญหาหรือจุดติดขัดจากการดำเนินงานในระบบเดิม",
         "รวบรวมโจทย์ -> ออกแบบทดลองแนวทาง/เครื่องมือใหม่ -> คัดกรองขยายผล",
         "แนวคิด โมเดล หรือเครื่องมือนวัตกรรมที่พร้อมใช้งาน",
         "จำนวนเครื่องมือ/แนวทางที่ใช้ได้จริง, ความสามารถแก้ปัญหาซับซ้อน", "concept"),
        (p_map["P3"], "GREP2", "Global Rights Empowerment Platform 2.0",
         "แพลตฟอร์มเสริมศักยภาพและอำนาจในการพึ่งพาตนเองของบุคคลและชุมชน",
         "นวัตกรรมหรือเครื่องมือจาก GRIE และความต้องการพัฒนาศักยภาพ",
         "จัดเตรียมเครื่องมือ/พื้นที่เข้าถึงง่าย -> สนับสนุนใช้จริง -> เก็บฟีดแบ็กอัปเกรด",
         "การยกระดับศักยภาพและการมีส่วนร่วม รวมถึงข้อมูลฟีดแบ็ก",
         "ระดับการมีส่วนร่วม, ความสามารถพึ่งพาตนเอง, การเข้าถึงทั่วถึง", "concept"),
        (p_map["P4"], "GRCA", "Global Rights Collaboration Alliance",
         "เครือข่ายพันธมิตรความร่วมมือระหว่างภาคส่วนและผู้มีส่วนได้ส่วนเสีย",
         "พลังความร่วมมือและศักยภาพจากชุมชน/ผู้มีส่วนได้ส่วนเสีย (ต่อยอดจาก GREP2)",
         "เชื่อมโยงภาคีเป้าหมายร่วม -> กำหนดบทบาทลดซ้ำซ้อน -> แลกเปลี่ยนทรัพยากร",
         "เครือข่ายความร่วมมือที่ทำงานประสานกันและผลลัพธ์ร่วม",
         "จำนวนภาคีต่อเนื่อง, ความร่วมมือข้ามภาคส่วน, ผลลัพธ์ร่วมจริง", "concept"),
        (p_map["P4"], "GRUC", "Global Rights Unity Charter",
         "ธรรมนูญหรือกติกาหลักร่วมกันเพื่อความเข้าใจที่ตรงกันและความเป็นเอกภาพ",
         "หลักสมดุลและความเป็นธรรมจากเสาที่ 2 และมุมมองภาคีเครือข่าย",
         "กำหนดหลักการและกติการ่วม -> สร้างการรับรู้/ยอมรับ -> ทบทวนปรับปรุง",
         "ธรรมนูญหรือกรอบกติการ่วมที่เป็นมาตรฐานเดียวกัน",
         "ระดับการยึดถือหลักการร่วมกัน, ความชัดเจนของกติกา", "concept"),
        (p_map["P4"], "GRLC2", "Global Rights Leadership Council 2.0",
         "คณะผู้นำหรือกลไกกำกับทิศทางร่วมกันเพื่อนำพาความร่วมมือสู่เป้าหมาย",
         "กรอบกติกาจาก GRUC, การประสานจาก GRCA และสถานการณ์ตัดสินใจร่วม",
         "รวมผู้แทนภาคส่วน -> กำหนดทิศทาง/ประสานตัดสินใจ -> ปรับรูปแบบนำร่วม",
         "ทิศทางการขับเคลื่อนร่วมกันและการตัดสินใจในประเด็นสำคัญ",
         "ประสิทธิภาพกำกับทิศทาง, ความเป็นเอกภาพ, ความไว้วางใจ", "concept"),
        (p_map["P5"], "GRFA", "Global Rights Future Accord",
         "ข้อตกลงหรือหลักการมองไปสู่อนาคตระยะยาวเพื่อความยั่งยืนข้ามรุ่น",
         "ฐานความร่วมมือ กติกา และทิศทางจากเสาที่ 4 และแนวโน้มระยะยาว",
         "กำหนดหลักการระยะยาวคำนึงถึงคนรุ่นอนาคต -> สร้างฉันทามติ -> ทบทวน",
         "กรอบข้อตกลงระยะยาวและหลักการส่งต่อคุณค่าข้ามรุ่น",
         "ความชัดเจนของกรอบระยะยาว, ความยั่งยืน, ผลกระทบข้ามรุ่น", "concept"),
        (p_map["P5"], "GREF2", "Global Rights Expansion Framework 2.0",
         "กรอบการขยายขอบเขตของระบบ แนวคิด และโครงสร้างให้กว้างไกลและยืดหยุ่นขึ้น",
         "หลักการระยะยาวจาก GRFA และความพร้อมของระบบ/เครือข่าย",
         "กำหนดขอบเขต/ระยะขยายตัว -> ปรับโครงสร้างรองรับสเกลใหม่ -> ประเมินผล",
         "แผนและมาตรฐานการขยายขอบเขตที่รักษารากฐานแก่นหลักไว้",
         "ขอบเขตขยายตัวตามเป้า, ความเสถียรเมื่อขยายขนาด, ความสอดคล้อง", "concept"),
        (p_map["P5"], "GRIN2", "Global Rights Interstellar Network 2.0",
         "เครือข่ายเชื่อมโยงระดับกว้างไกลและข้ามขอบเขตเพื่อรองรับการขยายตัวสู่อนาคต",
         "กรอบการขยายขอบเขตจาก GREF2 และข้อกำหนดการเชื่อมต่อระยะไกล",
         "ออกแบบโครงข่ายยืดหยุ่น -> เชื่อมโยงโหนด/หน่วยย่อย -> ยกระดับเสถียรภาพ",
         "โครงข่ายการเชื่อมโยงที่รองรับขอบเขตที่กว้างขึ้น",
         "ความครอบคลุมของเครือข่าย, ความเสถียรเชื่อมต่อ, ความพร้อมขยาย", "concept"),
        (p_map["P5"], "GRCF", "Global Rights Cosmic Foundation",
         "ฐานรากแนวคิดและโครงสร้างระยะยาวระดับจักรวาล/สากล",
         "ผลลัพธ์และโครงข่ายการขยายตัวจาก GRFA, GREF2 และ GRIN2",
         "วางหลักฐานรากมั่นคงระยะยาวมาก ๆ -> เชื่อมโยงภาพใหญ่ -> รักษาแก่นหลัก",
         "ฐานรากระยะยาวระดับจักรวาล/สากลที่เป็นเสาเข็มให้การขยายตัว",
         "ความมั่นคงของฐานราก, ความต่อเนื่องระยะยาว, ความสอดคล้องวิสัยทัศน์", "concept"),
        (p_map["P6"], "GRTP", "Global Rights Transcendence Protocol",
         "โปรโตคอลหรือแนวทางปฏิบัติระดับสูงสุดเพื่อยกระดับระบบและเป้าหมายสูงสุด",
         "รากฐานจากเสาที่ 5 และข้อจำกัดหรือจุดติดขัดระดับโครงสร้างของระบบ",
         "กำหนดแนวทางก้าวข้ามข้อจำกัดเดิม -> เชื่อมโยงเป้าหมายสูงสุด -> ยกระดับมาตรฐาน",
         "มาตรฐานการยกระดับระบบและทิศทางเป้าหมายสูงสุดที่ร้อยเรียงทุกเสา",
         "ความสามารถก้าวข้ามข้อจำกัด, ความสอดประสานเป้าหมายสูงสุด, ความยั่งยืน", "concept"),
    ]
    cur.executemany("""
        INSERT OR IGNORE INTO subsystems
        (pillar_id, code, full_name, role_summary, input_spec, process_flow, output_spec, kpi_metrics, status)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, subsystems)

    conn.commit()
    conn.close()


@blueprint_bp.get("/overview")
def get_overview():
    conn = get_db()
    cur = conn.cursor()
    pillars = [dict(r) for r in cur.execute("SELECT * FROM pillars ORDER BY pillar_order").fetchall()]
    subsystems = [dict(r) for r in cur.execute("SELECT * FROM subsystems ORDER BY id").fetchall()]
    conn.close()
    return jsonify({
        "blueprint": "Master Blueprint — Aran Kahapana (Arran)",
        "pillars_count": len(pillars),
        "subsystems_count": len(subsystems),
        "pillars": pillars,
        "subsystems": subsystems,
    })


@blueprint_bp.get("/export")
def export_blueprint():
    conn = get_db()
    cur = conn.cursor()
    data = {
        "pillars": [dict(r) for r in cur.execute("SELECT * FROM pillars ORDER BY pillar_order").fetchall()],
        "subsystems": [dict(r) for r in cur.execute("SELECT * FROM subsystems ORDER BY id").fetchall()],
        "tasks": [dict(r) for r in cur.execute("SELECT * FROM blueprint_tasks ORDER BY id DESC").fetchall()],
        "logs": [dict(r) for r in cur.execute("SELECT * FROM blueprint_logs ORDER BY id DESC").fetchall()],
    }
    conn.close()
    return jsonify({"ok": True, "blueprint": data})


@blueprint_bp.post("/logs")
def create_log():
    data = request.get_json(force=True)
    code = (data.get("subsystem_code") or "").upper().strip()
    message = (data.get("message") or "").strip()
    if not code or not message:
        return jsonify({"error": "subsystem_code and message are required"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
        VALUES (?, ?, ?, ?, ?)
    """, (
        code,
        data.get("grid_node", "control-center"),
        data.get("log_type", "update"),
        data.get("severity", "normal"),
        message,
    ))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id, "status": "recorded"}), 201


@blueprint_bp.post("/tasks")
def create_task():
    data = request.get_json(force=True)
    code = (data.get("subsystem_code") or "").upper().strip()
    title = (data.get("title") or "").strip()
    if not code or not title:
        return jsonify({"error": "subsystem_code and title are required"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        INSERT INTO blueprint_tasks (subsystem_code, title, phase, status)
        VALUES (?, ?, ?, ?)
    """, (code, title, data.get("phase", "Phase 1"), data.get("status", "todo")))
    conn.commit()
    new_id = cur.lastrowid
    conn.close()
    return jsonify({"id": new_id, "status": "created"}), 201


@blueprint_bp.post("/subsystems/<string:code>/status")
def update_subsystem_status(code):
    code = code.upper().strip()
    new_status = (
        request.form.get("status")
        or (request.get_json(silent=True) or {}).get("status")
        or ""
    ).strip().lower()
    if new_status not in ALLOWED_STATUSES:
        return jsonify({"error": "Invalid status"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE subsystems
        SET status = ?, updated_at = CURRENT_TIMESTAMP
        WHERE code = ?
    """, (new_status, code))
    conn.commit()
    updated = cur.rowcount
    conn.close()

    if updated == 0:
        return jsonify({"error": "Subsystem not found"}), 404

    if request.is_json:
        return jsonify({"code": code, "status": new_status})
    return redirect(url_for("master_blueprint.blueprint_view"))


@blueprint_bp.post("/tasks/<int:task_id>/status")
def update_task_status(task_id):
    new_status = (
        request.form.get("status")
        or (request.get_json(silent=True) or {}).get("status")
        or ""
    ).strip().lower()
    if new_status not in ALLOWED_TASK_STATUSES:
        return jsonify({"error": "Invalid task status"}), 400

    conn = get_db()
    cur = conn.cursor()
    cur.execute("""
        UPDATE blueprint_tasks
        SET status = ?
        WHERE id = ?
    """, (new_status, task_id))
    conn.commit()
    updated = cur.rowcount
    conn.close()

    if updated == 0:
        return jsonify({"error": "Task not found"}), 404

    if request.is_json:
        return jsonify({"id": task_id, "status": new_status})
    return redirect(url_for("master_blueprint.blueprint_view"))


@blueprint_bp.get("/view")
def blueprint_view():
    conn = get_db()
    cur = conn.cursor()
    pillars = [dict(r) for r in cur.execute("SELECT * FROM pillars ORDER BY pillar_order").fetchall()]
    subsystems = [dict(r) for r in cur.execute("SELECT * FROM subsystems ORDER BY id").fetchall()]
    tasks = [dict(r) for r in cur.execute("SELECT * FROM blueprint_tasks ORDER BY id DESC").fetchall()]
    logs = [dict(r) for r in cur.execute("SELECT * FROM blueprint_logs ORDER BY id DESC LIMIT 20").fetchall()]
    conn.close()

    pillar_summary = []
    for p in pillars:
        p_subs = [s for s in subsystems if s["pillar_id"] == p["id"]]
        sub_codes = {s["code"] for s in p_subs}
        active_count = sum(1 for s in p_subs if s["status"] == "active")
        p_tasks = [t for t in tasks if t["subsystem_code"] in sub_codes]
        done_count = sum(1 for t in p_tasks if t["status"] == "done")
        pillar_summary.append({
            "pillar_order": p["pillar_order"],
            "name_en": p["name_en"],
            "name_th": p["name_th"],
            "sub_total": len(p_subs),
            "active_count": active_count,
            "done_count": done_count,
            "task_total": len(p_tasks),
        })

    return render_template(
        "blueprint_control.html",
        pillars=pillars,
        subsystems=subsystems,
        tasks=tasks[:20],
        logs=logs,
        pillar_summary=pillar_summary,
    )


@blueprint_bp.post("/quick-action")
def quick_action():
    action_type = request.form.get("action_type", "task")
    code = (request.form.get("subsystem_code") or "").upper().strip()
    grid_node = (request.form.get("grid_node") or "control-center").strip()
    message = (request.form.get("message") or "").strip()

    if not code or not message:
        return redirect(url_for("master_blueprint.blueprint_view"))

    conn = get_db()
    cur = conn.cursor()
    if action_type == "log":
        cur.execute("""
            INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
            VALUES (?, ?, 'update', 'normal', ?)
        """, (code, grid_node, message))
    else:
        cur.execute("""
            INSERT INTO blueprint_tasks (subsystem_code, title, phase, status)
            VALUES (?, ?, 'Phase 1', 'todo')
        """, (code, f"[{grid_node}] {message}"))
    conn.commit()
    conn.close()
    return redirect(url_for("master_blueprint.blueprint_view"))
