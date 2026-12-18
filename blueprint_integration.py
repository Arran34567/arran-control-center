import json
import os
import shutil
import sqlite3
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from flask import Blueprint, jsonify, redirect, render_template, request, url_for

blueprint_bp = Blueprint("master_blueprint", __name__, url_prefix="/api/blueprint")

DB_PATH = (
    os.getenv("BLUEPRINT_DB_PATH")
    or os.getenv("NODES_DB_PATH")
    or "/tmp/phuket_grid.db"
).strip() or "/tmp/phuket_grid.db"

BACKUP_DIR = (
    os.getenv("DB_BACKUP_DEST")
    or "/tmp/db_backups"
).strip() or "/tmp/db_backups"

DEFAULT_SUBSYSTEM_STATUS = (
    os.getenv("BLUEPRINT_DEFAULT_STATUS") or "active"
).strip().lower()

ALLOWED_STATUSES = {"concept", "planned", "active", "paused"}
ALLOWED_TASK_STATUSES = {"todo", "in_progress", "done"}
MAX_TASK_TITLE_LEN = 200
MAX_LOG_MESSAGE_LEN = 500

if DEFAULT_SUBSYSTEM_STATUS not in ALLOWED_STATUSES:
    DEFAULT_SUBSYSTEM_STATUS = "active"

try:
    from db_backup_manager import BackupManager as _ExternalBackupManager
except Exception:
    _ExternalBackupManager = None

PILLARS_SEED = [
    (
        "P1", 1, "INTELLIGENCE & PROTECTION", "ข่าวกรองและการปกป้อง",
        "ตรวจจับ วิเคราะห์ และปกป้องสิทธิผ่านข่าวกรอง การป้องกัน และความยืดหยุ่นต่อความเสี่ยง",
        "Protection: Security & Safety",
    ),
    (
        "P2", 2, "BALANCE & TRANSFORMATION", "ความสมดุลและการเปลี่ยนแปลง",
        "สร้างสมดุลและขับเคลื่อนการเปลี่ยนแปลงไปสู่ความเป็นธรรมและความเท่าเทียม",
        "Balance: Equity & Harmony",
    ),
    (
        "P3", 3, "INNOVATION & EMPOWERMENT", "นวัตกรรมและการเสริมพลัง",
        "จุดประกายนวัตกรรมและเสริมพลังให้แก่บุคคลและชุมชน",
        "Innovation: Empowerment & Ideas",
    ),
    (
        "P4", 4, "COLLABORATION & UNITY", "ความร่วมมือและความเป็นหนึ่งเดียว",
        "รวมผู้มีส่วนได้ส่วนเสียและนำไปด้วยกันเพื่อโลกที่เป็นธรรมและกลมกลืน",
        "Collaboration: Unity & Leadership",
    ),
    (
        "P5", 5, "EXPANSION: FUTURE & ETERNITY", "การขยายขอบเขต: อนาคตและความเป็นนิรันดร์",
        "ขยายขอบเขตให้พ้นพรมแดนเพื่อสร้างมรดกที่ยั่งยืน ข้ามรุ่น และระดับจักรวาล",
        "Expansion: Future & Beyond",
    ),
    (
        "P6", 6, "TRANSCENDENCE", "การก้าวข้ามขีดจำกัด",
        "ก้าวข้ามขีดจำกัดและสอดประสานกับเป้าหมายสูงสุดสำหรับสรรพสิ่ง",
        "Transcendence: Purpose & Infinity",
    ),
]

SUBSYSTEMS_TEMPLATE = [
    (
        "P1", "GRIN", "Global Rights Intelligence Network",
        "เครือข่ายตรวจจับสัญญาณเตือนล่วงหน้าและวิเคราะห์ข้อมูลความเสี่ยงด้านสิทธิ",
        "ข้อมูลเหตุการณ์ สัญญาณความเสี่ยง และรายงานจากแหล่งที่เกี่ยวข้อง",
        "รวบรวม -> คัดกรอง -> วิเคราะห์ระดับความเสี่ยง -> แจ้งเตือน",
        "สัญญาณแจ้งเตือน (Alert) และรายงานวิเคราะห์ความเสี่ยง",
        "ความเร็วในการตรวจจับ, ความแม่นยำในการจัดระดับ, ความครอบคลุม",
    ),
    (
        "P1", "GRDS", "Global Rights Defense System",
        "ระบบตอบสนองและป้องกันเชิงรุกเมื่อเกิดเหตุการณ์หรือภัยคุกคาม",
        "สัญญาณแจ้งเตือนหรือเหตุการณ์ที่เกิดขึ้นจริงจาก GRIN",
        "รับสัญญาณ -> ประเมินความรุนแรง -> เปิดใช้งานมาตรการ -> ติดตามฟื้นฟู",
        "การระงับหรือลดผลกระทบเฉพาะหน้า และสถานะการแก้ไข",
        "เวลาในการตอบสนอง, อัตราการลดความเสียหาย, ความต่อเนื่อง",
    ),
    (
        "P1", "GRRS", "Global Rights Risk Shield",
        "เกราะประเมินจุดอ่อน ความเปราะบาง และสร้างความยืดหยุ่นระยะยาว",
        "แนวโน้มความเสี่ยงจาก GRIN และบทเรียนจากเหตุการณ์ใน GRDS",
        "ค้นหาจุดอ่อน -> กำหนดมาตรการสำรอง/เกราะ -> ทบทวนอัปเดต",
        "แผนลดความเปราะบางและเกราะป้องกันระยะยาว",
        "ความพร้อมรับมือวิกฤต, ลดจุดอ่อนซ้ำซ้อน, ความยืดหยุ่นของระบบ",
    ),
    (
        "P2", "GRHF", "Global Rights Harmony Framework",
        "กรอบสร้างสมดุลระหว่างสิทธิ ความต้องการ และผลประโยชน์ของภาคส่วนต่าง ๆ",
        "ข้อมูลความเสี่ยง/จุดเปราะบางจาก GRRS และจุดตึงเครียดระหว่างผู้มีส่วนได้ส่วนเสีย",
        "ระบุจุดไม่สมดุล -> กำหนดเกณฑ์กลาง -> ติดตามความกลมกลืนต่อเนื่อง",
        "หลักเกณฑ์การรักษาสมดุลและแนวทางลดความขัดแย้ง",
        "ระดับความกลมกลืนในระบบ, การลดลงของความขัดแย้งซ้ำซ้อน",
    ),
    (
        "P2", "GRTR", "Global Rights Transformation Roadmap",
        "แผนเส้นทางและลำดับขั้นในการเปลี่ยนผ่านสู่ระบบที่ดีขึ้นอย่างเป็นระบบ",
        "หลักสมดุลจาก GRHF และเกณฑ์ความเป็นธรรมจาก GREF",
        "กำหนดเป้าหมาย/ระยะเวลา -> แบ่งเฟสที่ทำได้จริง -> ติดตามปรับเส้นทาง",
        "แผนงานเปลี่ยนผ่านแบ่งตามระยะและลำดับความสำคัญ",
        "ความคืบหน้าตามเฟส, ความราบรื่นของการปรับตัว",
    ),
    (
        "P2", "GREF", "Global Rights Equity Framework",
        "กรอบเกณฑ์ด้านความเป็นธรรมและการเข้าถึงอย่างเท่าเทียม",
        "ข้อมูลความเหลื่อมล้ำหรือข้อจำกัดในการเข้าถึงสิทธิและโอกาส",
        "ตรวจจับความเหลื่อมล้ำ -> กำหนดเกณฑ์/มาตรการที่เป็นธรรม -> ประเมินผล",
        "เกณฑ์มาตรฐานด้านความเป็นธรรมและแนวทางลดช่องว่าง",
        "การลดลงของช่องว่างการเข้าถึง, ความเป็นธรรมของกระบวนการ",
    ),
    (
        "P3", "GRIE", "Global Rights Innovation Engine",
        "กลไกขับเคลื่อนการสร้างแนวคิด วิธีการ หรือเครื่องมือใหม่ ๆ",
        "โจทย์ปัญหาหรือจุดติดขัดจากการดำเนินงานในระบบเดิม",
        "รวบรวมโจทย์ -> ออกแบบทดลองแนวทาง/เครื่องมือใหม่ -> คัดกรองขยายผล",
        "แนวคิด โมเดล หรือเครื่องมือนวัตกรรมที่พร้อมใช้งาน",
        "จำนวนเครื่องมือ/แนวทางที่ใช้ได้จริง, ความสามารถแก้ปัญหาซับซ้อน",
    ),
    (
        "P3", "GREP2", "Global Rights Empowerment Platform 2.0",
        "แพลตฟอร์มเสริมศักยภาพและอำนาจในการพึ่งพาตนเองของบุคคลและชุมชน",
        "นวัตกรรมหรือเครื่องมือจาก GRIE และความต้องการพัฒนาศักยภาพ",
        "จัดเตรียมเครื่องมือ/พื้นที่เข้าถึงง่าย -> สนับสนุนใช้จริง -> เก็บฟีดแบ็กอัปเกรด",
        "การยกระดับศักยภาพและการมีส่วนร่วม รวมถึงข้อมูลฟีดแบ็ก",
        "ระดับการมีส่วนร่วม, ความสามารถพึ่งพาตนเอง, การเข้าถึงทั่วถึง",
    ),
    (
        "P4", "GRCA", "Global Rights Collaboration Alliance",
        "เครือข่ายพันธมิตรความร่วมมือระหว่างภาคส่วนและผู้มีส่วนได้ส่วนเสีย",
        "พลังความร่วมมือและศักยภาพจากชุมชน/ผู้มีส่วนได้ส่วนเสีย (ต่อยอดจาก GREP2)",
        "เชื่อมโยงภาคีเป้าหมายร่วม -> กำหนดบทบาทลดซ้ำซ้อน -> แลกเปลี่ยนทรัพยากร",
        "เครือข่ายความร่วมมือที่ทำงานประสานกันและผลลัพธ์ร่วม",
        "จำนวนภาคีต่อเนื่อง, ความร่วมมือข้ามภาคส่วน, ผลลัพธ์ร่วมจริง",
    ),
    (
        "P4", "GRUC", "Global Rights Unity Charter",
        "ธรรมนูญหรือกติกาหลักร่วมกันเพื่อความเข้าใจที่ตรงกันและความเป็นเอกภาพ",
        "หลักสมดุลและความเป็นธรรมจากเสาที่ 2 และมุมมองภาคีเครือข่าย",
        "กำหนดหลักการและกติการ่วม -> สร้างการรับรู้/ยอมรับ -> ทบทวนปรับปรุง",
        "ธรรมนูญหรือกรอบกติการ่วมที่เป็นมาตรฐานเดียวกัน",
        "ระดับการยึดถือหลักการร่วมกัน, ความชัดเจนของกติกา",
    ),
    (
        "P4", "GRLC2", "Global Rights Leadership Council 2.0",
        "คณะผู้นำหรือกลไกกำกับทิศทางร่วมกันเพื่อนำพาความร่วมมือสู่เป้าหมาย",
        "กรอบกติกาจาก GRUC, การประสานจาก GRCA และสถานการณ์ตัดสินใจร่วม",
        "ประเมินสถานการณ์ -> กำหนดแนวทางร่วม -> ติดตามผลและปรับทิศทาง",
        "มติทิศทางร่วมและแผนขับเคลื่อนระดับเครือข่าย",
        "ความต่อเนื่องของมติ, ประสิทธิภาพการประสานงาน",
    ),
    (
        "P5", "GRFA", "Global Rights Future Accord",
        "ข้อตกลงหรือหลักการมองไปสู่อนาคตระยะยาวเพื่อความยั่งยืนข้ามรุ่น",
        "บทเรียนจากเครือข่าย GRCA/GRLC2 และแนวโน้มการเปลี่ยนแปลงระยะยาว",
        "สังเคราะห์แนวโน้ม -> กำหนดข้อตกลงระยะยาว -> ทบทวนตามยุคสมัย",
        "กรอบข้อตกลงและหลักการคุ้มครองสิทธิข้ามรุ่น",
        "ความครอบคลุมมิติอนาคต, ความยืดหยุ่นของข้อตกลง",
    ),
    (
        "P5", "GREF2", "Global Rights Expansion Framework 2.0",
        "กรอบการขยายขอบเขตของระบบ แนวคิด และโครงสร้างให้กว้างไกลและยืดหยุ่นขึ้น",
        "ข้อตกลงจาก GRFA และข้อจำกัดของโครงสร้างเดิม",
        "ออกแบบสถาปัตยกรรมขยายตัว -> ทดสอบความเข้ากันได้ -> ปรับใช้เป็นขั้น",
        "พิมพ์เขียวการขยายขอบเขตระบบและโครงสร้างรองรับ",
        "ความสามารถรองรับการเติบโต, ลดคอขวดเชิงโครงสร้าง",
    ),
    (
        "P5", "GRIN2", "Global Rights Interstellar Network 2.0",
        "เครือข่ายเชื่อมโยงระดับกว้างไกลและข้ามขอบเขตเพื่อรองรับการขยายตัวสู่อนาคต",
        "โครงสร้างจาก GREF2 และความต้องการเชื่อมโยงข้อมูลข้ามพื้นที่/มิติ",
        "กำหนดโปรโตคอลเชื่อมโยง -> ทดสอบความเสถียร -> ดูแลรักษาต่อเนื่อง",
        "เครือข่ายเชื่อมโยงระยะไกลและมาตรฐานการสื่อสาร",
        "ความเสถียรของการเชื่อมโยง, ความหน่วงและการกู้คืน",
    ),
    (
        "P6", "GRCF", "Global Rights Cosmic Foundation",
        "ฐานรากแนวคิดและโครงสร้างระยะยาวระดับจักรวาล/สากล",
        "เครือข่ายจาก GRIN2 และหลักการสากลด้านศักดิ์ศรีและสิทธิ",
        "วางรากฐานคุณค่า -> กำหนดมาตรฐานสากล -> ตรวจสอบความสอดคล้อง",
        "ฐานรากหลักการสากลและโครงสร้างอ้างอิงระยะยาว",
        "ความมั่นคงของหลักการ, ความสอดคล้องข้ามระบบ",
    ),
    (
        "P6", "GRTP", "Global Rights Transcendence Protocol",
        "โปรโตคอลหรือแนวทางปฏิบัติระดับสูงสุดเพื่อยกระดับระบบและเป้าหมายสูงสุด",
        "ฐานรากจาก GRCF และผลลัพธ์รวมจากทั้ง 5 เสาหลักก่อนหน้า",
        "ประเมินภาพรวม -> กำหนดโปรโตคอลยกระดับ -> ทบทวนและสอดประสาน",
        "แนวปฏิบัติระดับสูงสุดและรายงานความก้าวหน้ารวม",
        "ระดับการบรรลุเป้าหมายรวม, ความสอดประสานทั้งระบบ",
    ),
]


def _sanitize_blueprint_text(raw_text: str, max_len: int) -> str:
    cleaned = " ".join((raw_text or "").split()).strip()
    if not cleaned:
        return ""
    if cleaned.startswith("Master Blueprint —"):
        trimmed = cleaned[:max_len]
        cleaned = trimmed.rsplit(" ", 1)[0] if " " in trimmed else trimmed
    return cleaned[:max_len]


def get_db() -> sqlite3.Connection:
    db_file = Path(DB_PATH)
    db_file.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(str(db_file), timeout=30)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def cleanup_bloated_tasks(max_len: int = 300) -> int:
    conn = get_db()
    try:
        cur = conn.execute(
            """
            DELETE FROM blueprint_tasks
            WHERE length(title) > ?
               OR title LIKE '%Master Blueprint — Aran Kahapana%'
            """,
            (int(max_len),),
        )
        conn.commit()
        return cur.rowcount
    finally:
        conn.close()


def _db_has_meaningful_state(db_path: Path) -> bool:
    if not db_path.exists() or db_path.stat().st_size == 0:
        return False
    conn = sqlite3.connect(str(db_path), timeout=10)
    try:
        tables = {
            r[0]
            for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")
        }
        if "subsystems" in tables:
            non_concept = conn.execute(
                "SELECT COUNT(*) FROM subsystems WHERE lower(status) != 'concept'"
            ).fetchone()[0]
            if non_concept > 0:
                return True
        if "blueprint_tasks" in tables:
            task_count = conn.execute("SELECT COUNT(*) FROM blueprint_tasks").fetchone()[0]
            if task_count > 0:
                return True
        if "blueprint_logs" in tables:
            log_count = conn.execute(
                """
                SELECT COUNT(*) FROM blueprint_logs
                WHERE message NOT LIKE '%db.backup%'
                  AND message NOT LIKE '%ai.analyze%'
                """
            ).fetchone()[0]
            if log_count > 0:
                return True
        return False
    except Exception:
        return False
    finally:
        conn.close()


def _create_blueprint_schema_and_seed(conn: sqlite3.Connection) -> None:
    cur = conn.cursor()
    cur.executescript(
        """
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
            status TEXT NOT NULL DEFAULT 'active',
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
        """
    )

    cur.executemany(
        """
        INSERT OR IGNORE INTO pillars (pillar_code, pillar_order, name_en, name_th, core_focus, legend_label)
        VALUES (?, ?, ?, ?, ?, ?)
        """,
        PILLARS_SEED,
    )

    cur.execute("SELECT id, pillar_code FROM pillars")
    p_map = {row["pillar_code"]: row["id"] for row in cur.fetchall()}

    subsystems_rows = [
        (
            p_map[p_code],
            code,
            full_name,
            role_summary,
            input_spec,
            process_flow,
            output_spec,
            kpi_metrics,
            DEFAULT_SUBSYSTEM_STATUS,
        )
        for (
            p_code,
            code,
            full_name,
            role_summary,
            input_spec,
            process_flow,
            output_spec,
            kpi_metrics,
        ) in SUBSYSTEMS_TEMPLATE
    ]
    cur.executemany(
        """
        INSERT OR IGNORE INTO subsystems (
            pillar_id, code, full_name, role_summary, input_spec,
            process_flow, output_spec, kpi_metrics, status
        )
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        subsystems_rows,
    )
    conn.commit()


def init_blueprint_db() -> None:
    conn = get_db()
    try:
        _create_blueprint_schema_and_seed(conn)
    finally:
        conn.close()


def ensure_blueprint_seeded() -> None:
    init_blueprint_db()
    conn = get_db()
    try:
        p_count = conn.execute("SELECT COUNT(*) FROM pillars").fetchone()[0]
        s_count = conn.execute("SELECT COUNT(*) FROM subsystems").fetchone()[0]
        if p_count < len(PILLARS_SEED) or s_count < len(SUBSYSTEMS_TEMPLATE):
            _create_blueprint_schema_and_seed(conn)
    finally:
        conn.close()


def _build_overview_payload() -> dict[str, Any]:
    ensure_blueprint_seeded()
    conn = get_db()
    try:
        pillars_rows = conn.execute(
            "SELECT * FROM pillars ORDER BY pillar_order ASC"
        ).fetchall()
        subsystems_rows = conn.execute(
            "SELECT * FROM subsystems ORDER BY id ASC"
        ).fetchall()
        tasks_rows = conn.execute(
            "SELECT * FROM blueprint_tasks ORDER BY id DESC LIMIT 100"
        ).fetchall()
        logs_rows = conn.execute(
            "SELECT * FROM blueprint_logs ORDER BY id DESC LIMIT 50"
        ).fetchall()

        subs_by_pillar: dict[int, list[dict[str, Any]]] = {}
        active_subsystems = 0
        for row in subsystems_rows:
            item = dict(row)
            if (item.get("status") or "").lower() == "active":
                active_subsystems += 1
            subs_by_pillar.setdefault(item["pillar_id"], []).append(item)

        tasks = [dict(r) for r in tasks_rows]
        logs = [dict(r) for r in logs_rows]

        pillars_out = []
        for p in pillars_rows:
            p_dict = dict(p)
            p_subs = subs_by_pillar.get(p_dict["id"], [])
            p_codes = {s["code"] for s in p_subs}
            p_tasks = [t for t in tasks if t["subsystem_code"] in p_codes]
            done_tasks = sum(1 for t in p_tasks if t["status"] == "done")
            active_subs = sum(1 for s in p_subs if (s.get("status") or "").lower() == "active")
            p_dict["subsystems"] = p_subs
            p_dict["active_subsystems"] = active_subs
            p_dict["total_subsystems"] = len(p_subs)
            p_dict["done_tasks"] = done_tasks
            p_dict["total_tasks"] = len(p_tasks)
            pillars_out.append(p_dict)

        return {
            "ok": True,
            "owner": "Arran Kahapana (Arran)",
            "summary": {
                "pillars": len(pillars_out),
                "subsystems": len(subsystems_rows),
                "active_subsystems": active_subsystems,
                "tasks": len(tasks),
                "done_tasks": sum(1 for t in tasks if t["status"] == "done"),
                "logs": len(logs),
            },
            "pillars": pillars_out,
            "tasks": tasks,
            "logs": logs,
        }
    finally:
        conn.close()


@blueprint_bp.route("/overview", methods=["GET"])
def get_overview():
    return jsonify(_build_overview_payload()), 200


@blueprint_bp.route("/export", methods=["GET"])
def export_blueprint():
    payload = _build_overview_payload()
    payload["exported_at"] = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return jsonify(payload), 200


@blueprint_bp.route("/import", methods=["POST"])
def import_blueprint():
    body = request.get_json(silent=True) or {}
    subsystems = body.get("subsystems") or []
    tasks = body.get("tasks") or []

    ensure_blueprint_seeded()
    conn = get_db()
    try:
        updated_subs = 0
        for item in subsystems:
            code = (item.get("code") or "").strip().upper()
            status = (item.get("status") or "").strip().lower()
            if code and status in ALLOWED_STATUSES:
                cur = conn.execute(
                    "UPDATE subsystems SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE code = ?",
                    (status, code),
                )
                updated_subs += cur.rowcount

        inserted_tasks = 0
        for task in tasks:
            code = (task.get("subsystem_code") or "").strip().upper()
            title = _sanitize_blueprint_text(task.get("title") or "", MAX_TASK_TITLE_LEN)
            phase = _sanitize_blueprint_text(task.get("phase") or "Phase 1", 60) or "Phase 1"
            status = (task.get("status") or "todo").strip().lower()
            if status not in ALLOWED_TASK_STATUSES:
                status = "todo"
            if code and title:
                exists = conn.execute(
                    "SELECT 1 FROM subsystems WHERE code = ?",
                    (code,),
                ).fetchone()
                if exists:
                    conn.execute(
                        """
                        INSERT INTO blueprint_tasks (subsystem_code, title, phase, status)
                        VALUES (?, ?, ?, ?)
                        """,
                        (code, title, phase, status),
                    )
                    inserted_tasks += 1

        conn.commit()
    finally:
        conn.close()

    save_blueprint_snapshot()
    return jsonify(
        {
            "ok": True,
            "updated_subsystems": updated_subs,
            "inserted_tasks": inserted_tasks,
        }
    ), 200


@blueprint_bp.route("/logs", methods=["POST"])
def create_log():
    body = request.get_json(silent=True) or {}
    code = (body.get("subsystem_code") or "GRIN").strip().upper()
    grid_node = (body.get("grid_node") or "").strip() or None
    log_type = _sanitize_blueprint_text(body.get("log_type") or "signal", 40) or "signal"
    severity = (body.get("severity") or "normal").strip().lower()
    message = _sanitize_blueprint_text(body.get("message") or "", MAX_LOG_MESSAGE_LEN)
    if not message:
        return jsonify({"ok": False, "error": "message is required"}), 400

    ensure_blueprint_seeded()
    conn = get_db()
    try:
        if not conn.execute("SELECT 1 FROM subsystems WHERE code = ?", (code,)).fetchone():
            return jsonify({"ok": False, "error": f"Unknown subsystem: {code}"}), 404
        cur = conn.execute(
            """
            INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
            VALUES (?, ?, ?, ?, ?)
            """,
            (code, grid_node, log_type, severity, message),
        )
        conn.commit()
        row_id = cur.lastrowid
    finally:
        conn.close()

    save_blueprint_snapshot()
    return jsonify({"ok": True, "id": row_id, "subsystem_code": code}), 201


@blueprint_bp.route("/tasks", methods=["POST"])
def create_task():
    body = request.get_json(silent=True) or {}
    code = (body.get("subsystem_code") or "GRIN").strip().upper()
    title = _sanitize_blueprint_text(body.get("title") or "", MAX_TASK_TITLE_LEN)
    phase = _sanitize_blueprint_text(body.get("phase") or "Phase 1", 60) or "Phase 1"
    status = (body.get("status") or "todo").strip().lower()
    if status not in ALLOWED_TASK_STATUSES:
        status = "todo"
    if not title:
        return jsonify({"ok": False, "error": "title is required"}), 400

    ensure_blueprint_seeded()
    conn = get_db()
    try:
        if not conn.execute("SELECT 1 FROM subsystems WHERE code = ?", (code,)).fetchone():
            return jsonify({"ok": False, "error": f"Unknown subsystem: {code}"}), 404
        cur = conn.execute(
            """
            INSERT INTO blueprint_tasks (subsystem_code, title, phase, status)
            VALUES (?, ?, ?, ?)
            """,
            (code, title, phase, status),
        )
        conn.commit()
        task_id = cur.lastrowid
    finally:
        conn.close()

    save_blueprint_snapshot()
    return jsonify({"ok": True, "id": task_id, "subsystem_code": code, "status": status}), 201


@blueprint_bp.route("/subsystems/<code>/status", methods=["POST"])
def update_subsystem_status(code: str):
    code_u = (code or "").strip().upper()
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    status = (body.get("status") or "").strip().lower()
    if status not in ALLOWED_STATUSES:
        return jsonify({"ok": False, "error": "Invalid status"}), 400

    ensure_blueprint_seeded()
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE subsystems SET status = ?, updated_at = CURRENT_TIMESTAMP WHERE code = ?",
            (status, code_u),
        )
        conn.commit()
        if cur.rowcount == 0:
            return jsonify({"ok": False, "error": "Subsystem not found"}), 404
    finally:
        conn.close()

    save_blueprint_snapshot()
    if request.is_json:
        return jsonify({"ok": True, "code": code_u, "status": status}), 200
    return redirect(url_for("master_blueprint.blueprint_view"))


@blueprint_bp.route("/tasks/<int:task_id>/status", methods=["POST"])
def update_task_status(task_id: int):
    body = request.get_json(silent=True) or request.form.to_dict() or {}
    status = (body.get("status") or "").strip().lower()
    if status not in ALLOWED_TASK_STATUSES:
        return jsonify({"ok": False, "error": "Invalid task status"}), 400

    ensure_blueprint_seeded()
    conn = get_db()
    try:
        cur = conn.execute(
            "UPDATE blueprint_tasks SET status = ? WHERE id = ?",
            (status, task_id),
        )
        conn.commit()
        if cur.rowcount == 0:
            return jsonify({"ok": False, "error": "Task not found"}), 404
    finally:
        conn.close()

    save_blueprint_snapshot()
    if request.is_json:
        return jsonify({"ok": True, "id": task_id, "status": status}), 200
    return redirect(url_for("master_blueprint.blueprint_view"))


@blueprint_bp.route("/tasks/<int:task_id>", methods=["DELETE"])
@blueprint_bp.route("/tasks/<int:task_id>/delete", methods=["POST"])
def delete_blueprint_task(task_id: int):
    ensure_blueprint_seeded()
    conn = get_db()
    try:
        row = conn.execute(
            "SELECT id, subsystem_code, title, status FROM blueprint_tasks WHERE id = ?",
            (task_id,),
        ).fetchone()
        if not row:
            return jsonify({"ok": False, "error": "TASK_NOT_FOUND"}), 404

        conn.execute("DELETE FROM blueprint_tasks WHERE id = ?", (task_id,))
        conn.execute(
            """
            INSERT INTO blueprint_logs (subsystem_code, grid_node, log_type, severity, message)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                row["subsystem_code"],
                "control-center",
                "task_delete",
                "normal",
                f"deleted task #{task_id}: {row['title']}",
            ),
        )
        conn.commit()
    finally:
        conn.close()

    saved = save_blueprint_snapshot()
    if request.is_json or request.method == "DELETE":
        return jsonify({"ok": True, "deleted_id": task_id, "saved": saved}), 200
    return redirect(url_for("master_blueprint.blueprint_view"))


@blueprint_bp.route("/view", methods=["GET"])
def blueprint_view():
    data = _build_overview_payload()
    try:
        return render_template("blueprint_control.html", data=data)
    except Exception:
        return jsonify(data), 200


@blueprint_bp.route("/action", methods=["POST"])
def quick_action():
    action = (request.form.get("action") or "").strip()
    if action == "backup":
        saved = save_blueprint_snapshot()
        return jsonify({"ok": True, "action": "backup", "saved": saved}), 200
    return jsonify({"ok": False, "error": "Unsupported action"}), 400


class _BlueprintBackupHelper:
    def __init__(self) -> None:
        self.backup_dir = Path(BACKUP_DIR)
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        self.db_paths: list[Path] = []
        for raw in (DB_PATH, os.getenv("NODES_DB_PATH") or ""):
            cleaned = (raw or "").strip()
            if cleaned:
                p = Path(cleaned)
                if p not in self.db_paths:
                    self.db_paths.append(p)

    def _latest_snapshot(self, db_path: Path) -> Path | None:
        if not self.backup_dir.exists():
            return None
        candidates = sorted(
            self.backup_dir.glob(f"{db_path.stem}_*{db_path.suffix or '.db'}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        return candidates[0] if candidates else None

    def _prune_old(self, db_path: Path, keep: int = 10) -> None:
        if not self.backup_dir.exists():
            return
        candidates = sorted(
            self.backup_dir.glob(f"{db_path.stem}_*{db_path.suffix or '.db'}"),
            key=lambda p: p.stat().st_mtime,
            reverse=True,
        )
        for old in candidates[keep:]:
            try:
                old.unlink(missing_ok=True)
            except Exception:
                pass

    def backup_all(self, allow_overwrite_empty: bool = False) -> list[str]:
        saved: list[str] = []
        stamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        for db_path in self.db_paths:
            if not db_path.exists() or db_path.stat().st_size == 0:
                continue
            if db_path.stem == Path(DB_PATH).stem and not allow_overwrite_empty:
                latest = self._latest_snapshot(db_path)
                if latest and _db_has_meaningful_state(latest) and not _db_has_meaningful_state(db_path):
                    continue
            out_path = self.backup_dir / f"{db_path.stem}_{stamp}{db_path.suffix or '.db'}"
            out_path.parent.mkdir(parents=True, exist_ok=True)
            src = sqlite3.connect(str(db_path))
            dst = sqlite3.connect(str(out_path))
            try:
                src.backup(dst)
            finally:
                dst.close()
                src.close()
            self._prune_old(db_path)
            saved.append(str(out_path))
        return saved

    def restore_all_if_needed(self) -> list[str]:
        restored: list[str] = []
        for db_path in self.db_paths:
            latest = self._latest_snapshot(db_path)
            if not latest:
                continue
            should_restore = (
                not db_path.exists()
                or db_path.stat().st_size == 0
                or (
                    db_path.stem == Path(DB_PATH).stem
                    and _db_has_meaningful_state(latest)
                    and not _db_has_meaningful_state(db_path)
                )
            )
            if should_restore:
                db_path.parent.mkdir(parents=True, exist_ok=True)
                shutil.copy2(latest, db_path)
                restored.append(str(db_path))
        return restored

    def status_report(self) -> dict[str, Any]:
        return {
            "backup_dir": str(self.backup_dir),
            "default_subsystem_status": DEFAULT_SUBSYSTEM_STATUS,
            "databases": [
                {
                    "db": str(p),
                    "exists": p.exists(),
                    "size_bytes": p.stat().st_size if p.exists() else 0,
                    "has_meaningful_state": _db_has_meaningful_state(p),
                    "latest_backup": str(self._latest_snapshot(p)) if self._latest_snapshot(p) else None,
                }
                for p in self.db_paths
            ],
        }


_bp_backup_instance: Any = None


def _get_bp_backup_instance() -> Any:
    global _bp_backup_instance
    if _bp_backup_instance is None:
        if _ExternalBackupManager is not None:
            try:
                mgr = _ExternalBackupManager()
                if hasattr(mgr, "restore_all_if_needed") and hasattr(mgr, "status_report"):
                    _bp_backup_instance = mgr
                    return _bp_backup_instance
            except Exception as exc:
                print(f"[BACKUP_MANAGER_FALLBACK] {exc}")
        _bp_backup_instance = _BlueprintBackupHelper()
    return _bp_backup_instance


def restore_and_sync_databases() -> dict[str, Any]:
    """เรียกก่อนเปิดใช้งานฐานข้อมูลตอนเริ่มแอป (ไม่ทับ snapshot ด้วย DB ที่ยังไม่ active)"""
    mgr = _get_bp_backup_instance()
    restored = mgr.restore_all_if_needed()
    try:
        backed_up = mgr.backup_all(allow_overwrite_empty=False)
    except TypeError:
        backed_up = mgr.backup_all()
    return {
        "ok": True,
        "restored": restored,
        "backed_up": backed_up,
    }


def save_blueprint_snapshot() -> list[str]:
    """เรียกหลังมีการบันทึก/อัปเดตสถานะโหนด, Blueprint, Task หรือ Log"""
    mgr = _get_bp_backup_instance()
    try:
        return mgr.backup_all(allow_overwrite_empty=True)
    except TypeError:
        return mgr.backup_all()


def get_backup_status() -> dict[str, Any]:
    return _get_bp_backup_instance().status_report()
