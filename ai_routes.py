import os
import sqlite3
import threading
from datetime import datetime, timezone
from flask import Blueprint, jsonify, request
from openai import OpenAI

ai_bp = Blueprint("ai_bp", __name__)

_quota_lock = threading.Lock()
_quota_state = {"day": "", "count": 0}


def _get_service_api_key() -> str:
    return (
        os.getenv("API_KEY")
        or os.getenv("ARRAN_API_KEY")
        or os.getenv("HUB_API_KEY")
        or ""
    ).strip()


def _is_authorized() -> bool:
    expected = _get_service_api_key()
    if not expected:
        return False
    provided = (request.headers.get("X-API-Key") or "").strip()
    return provided == expected


def _check_and_increment_daily_quota() -> tuple[bool, int, int]:
    limit = max(1, int(os.getenv("AI_DAILY_LIMIT", "60")))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _quota_lock:
        if _quota_state["day"] != today:
            _quota_state["day"] = today
            _quota_state["count"] = 0
        if _quota_state["count"] >= limit:
            return False, _quota_state["count"], limit
        _quota_state["count"] += 1
        return True, _quota_state["count"], limit


def _get_openai_client():
    api_key = os.getenv("OPENAI_API_KEY", "").strip()
    if not api_key:
        return None
    return OpenAI(api_key=api_key, timeout=25.0, max_retries=2)


def _get_nodes_summary(db_path: str = "nodes.db") -> str:
    if not os.path.exists(db_path):
        return "ไม่มีไฟล์ฐานข้อมูล nodes.db"
    try:
        conn = sqlite3.connect(db_path)
        cur = conn.cursor()
        rows = cur.execute("SELECT name, status, role FROM nodes").fetchall()
        conn.close()
        if not rows:
            return "ยังไม่มีข้อมูลโหนดในฐานข้อมูล"
        lines = [f"- {name} ({role or 'node'}): {status}" for name, status, role in rows[:20]]
        return "\n".join(lines)
    except Exception as e:
        return f"อ่านสถานะโหนดไม่ได้: {e}"


@ai_bp.route("/api/ai/status", methods=["GET"])
def ai_status():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401
    limit = max(1, int(os.getenv("AI_DAILY_LIMIT", "60")))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _quota_lock:
        used = _quota_state["count"] if _quota_state["day"] == today else 0
    return jsonify({
        "ok": True,
        "has_openai_key": bool(os.getenv("OPENAI_API_KEY", "").strip()),
        "default_model": (os.getenv("OPENAI_MODEL") or "gpt-6.2-sol").strip(),
        "daily_used": used,
        "daily_limit": limit,
    }), 200


@ai_bp.route("/api/ai/chat", methods=["POST"])
def ai_chat():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    allowed, used, limit = _check_and_increment_daily_quota()
    if not allowed:
        return jsonify({
            "ok": False,
            "error": "DAILY_QUOTA_EXCEEDED",
            "message": f"ครบโควตาประจำวันแล้ว ({used}/{limit} ครั้ง)",
        }), 429

    data = request.get_json(silent=True) or {}
    prompt = (data.get("message") or data.get("prompt") or "").strip()
    model = (data.get("model") or os.getenv("OPENAI_MODEL") or "gpt-6.2-sol").strip()
    include_nodes = bool(data.get("include_nodes", True))

    if not prompt:
        return jsonify({"ok": False, "error": "MISSING_MESSAGE", "message": "กรุณาส่งข้อความหรือคำสั่ง"}), 400

    client = _get_openai_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_OPENAI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า OPENAI_API_KEY ใน Environment บน Render"
        }), 500

    instructions = (
        "คุณคือผู้ช่วยประจำระบบ ARRAN CONTROL CENTER ตอบภาษาไทยให้กระชับ ชัดเจน และเป็นประโยชน์ "
        "หากข้อมูลส่วนไหนไม่แน่ใจให้บอกตามตรง"
    )
    if include_nodes:
        nodes_ctx = _get_nodes_summary()
        instructions = f"{instructions}\n\nสถานะโหนดล่าสุด:\n{nodes_ctx}"

    try:
        resp = client.responses.create(
            model=model,
            instructions=instructions,
            input=prompt,
        )
        reply_text = getattr(resp, "output_text", None) or ""
        return jsonify({
            "ok": True,
            "model": model,
            "reply": reply_text,
            "daily_used": used,
            "daily_limit": limit,
        }), 200
    except Exception as e:
        err_str = str(e)
        status_code = 502
        err_code = "OPENAI_API_ERROR"
        if "429" in err_str or "insufficient_quota" in err_str.lower() or "credit" in err_str.lower():
            status_code = 402
            err_code = "INSUFFICIENT_QUOTA_OR_CREDIT"
        elif "401" in err_str or "invalid_api_key" in err_str.lower():
            status_code = 401
            err_code = "INVALID_OPENAI_API_KEY"

        return jsonify({
            "ok": False,
            "error": err_code,
            "message": err_str,
        }), status_code
