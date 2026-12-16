import base64
import os
import sqlite3
import tempfile
import threading
import time
from datetime import datetime, timezone

from flask import Blueprint, Response, jsonify, request
from google import genai
from google.genai import types
from openai import OpenAI

ai_bp = Blueprint("ai_bp", __name__)

_quota_lock = threading.Lock()
_quota_state = {"day": "", "count": 0}

DEFAULT_GEMINI_MODEL = "gemini-3.5-flash-lite"
FALLBACK_GEMINI_MODELS = [
    "gemini-3.5-flash-lite",
    "gemini-3.5-flash",
    "gemini-3-flash-preview",
]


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


def _get_gemini_client():
    api_key = (os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()
    if not api_key:
        return None
    return genai.Client(api_key=api_key)


def _resolve_gemini_model(raw_model: str | None) -> str:
    candidate = (raw_model or os.getenv("GEMINI_MODEL") or DEFAULT_GEMINI_MODEL).strip()
    deprecated = {"", "gemini-4-hydrogen", "gemini-2.5-flash", "gemini-2.5-pro"}
    if candidate in deprecated or candidate.startswith("gpt-"):
        return DEFAULT_GEMINI_MODEL
    return candidate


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


def _extract_grounding_citations(response) -> list[dict]:
    citations = []
    candidates = getattr(response, "candidates", None) or []
    if not candidates:
        return citations
    grounding = getattr(candidates[0], "grounding_metadata", None)
    chunks = getattr(grounding, "grounding_chunks", None) or []
    for chunk in chunks:
        ctx = getattr(chunk, "retrieved_context", None)
        if not ctx:
            continue
        custom_meta = []
        for m in getattr(ctx, "custom_metadata", None) or []:
            custom_meta.append({
                "key": getattr(m, "key", None),
                "value": getattr(m, "string_value", None) or getattr(m, "numeric_value", None),
            })
        citations.append({
            "title": getattr(ctx, "title", None),
            "page_number": getattr(ctx, "page_number", None),
            "media_id": getattr(ctx, "media_id", None),
            "custom_metadata": custom_meta,
            "snippet": getattr(ctx, "text", None),
        })
    return citations


def _query_gemini_chat(
    client,
    model: str,
    prompt: str,
    system_instruction: str,
    store_names: list[str] | None = None,
    metadata_filter: str | None = None,
) -> tuple[str, list[dict], str]:
    tools = []
    if store_names:
        tool_cfg = types.FileSearch(
            file_search_store_names=store_names,
            metadata_filter=metadata_filter,
        )
        tools.append(types.Tool(file_search=tool_cfg))

    config = types.GenerateContentConfig(
        system_instruction=system_instruction,
        tools=tools if tools else None,
    )

    models_to_try = [model] + [m for m in FALLBACK_GEMINI_MODELS if m != model]
    last_err = None
    for candidate_model in models_to_try:
        try:
            response = client.models.generate_content(
                model=candidate_model,
                contents=prompt,
                config=config,
            )
            reply_text = getattr(response, "text", None) or ""
            citations = _extract_grounding_citations(response) if store_names else []
            return reply_text, citations, candidate_model
        except Exception as exc:
            last_err = exc
            if "404" in str(exc) or "NOT_FOUND" in str(exc):
                continue
            raise
    raise last_err


def _query_gemini_file_search(
    client,
    model: str,
    prompt: str,
    store_names: list[str],
    metadata_filter: str | None = None,
) -> tuple[str, list[dict]]:
    reply_text, citations, _ = _query_gemini_chat(
        client=client,
        model=model,
        prompt=prompt,
        system_instruction=(
            "คุณคือผู้ช่วยประจำระบบ ARRAN CONTROL CENTER ตอบภาษาไทยให้กระชับ ชัดเจน "
            "และอ้างอิงข้อมูลจากฐานความรู้ให้แม่นยำ"
        ),
        store_names=store_names,
        metadata_filter=metadata_filter,
    )
    return reply_text, citations


@ai_bp.route("/api/ai/status", methods=["GET"])
def ai_status():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    limit = max(1, int(os.getenv("AI_DAILY_LIMIT", "60")))
    today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    with _quota_lock:
        used = _quota_state["count"] if _quota_state["day"] == today else 0

    gem_model = _resolve_gemini_model(None)
    return jsonify({
        "ok": True,
        "has_openai_key": bool(os.getenv("OPENAI_API_KEY", "").strip()),
        "has_gemini_key": bool((os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY") or "").strip()),
        "default_model": gem_model,
        "default_gemini_model": gem_model,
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
    include_nodes = bool(data.get("include_nodes", True))
    store_names = data.get("store_names") or ([data["store_name"]] if data.get("store_name") else [])
    metadata_filter = (data.get("metadata_filter") or "").strip() or None
    provider_hint = (data.get("provider") or "").strip().lower()
    raw_model = (data.get("gemini_model") or data.get("model") or "").strip()

    if not prompt:
        return jsonify({"ok": False, "error": "MISSING_MESSAGE", "message": "กรุณาส่งข้อความหรือคำสั่ง"}), 400

    instructions = (
        "คุณคือผู้ช่วยประจำระบบ ARRAN CONTROL CENTER ตอบภาษาไทยให้กระชับ ชัดเจน และเป็นประโยชน์ "
        "หากข้อมูลส่วนไหนไม่แน่ใจให้บอกตามตรง"
    )
    if include_nodes:
        nodes_ctx = _get_nodes_summary()
        instructions = f"{instructions}\n\nสถานะโหนดล่าสุด:\n{nodes_ctx}"

    use_gemini = (
        bool(store_names)
        or provider_hint in ("gemini", "gemini_file_search", "google")
        or raw_model.startswith("gemini")
        or not raw_model.startswith("gpt-")
    )

    if use_gemini:
        gem_client = _get_gemini_client()
        if gem_client is None:
            return jsonify({
                "ok": False,
                "error": "MISSING_GEMINI_API_KEY",
                "message": "ยังไม่ได้ตั้งค่า GEMINI_API_KEY ใน Environment บน Render",
            }), 500

        gemini_model = _resolve_gemini_model(raw_model)
        gem_instructions = instructions
        if metadata_filter:
            gem_instructions = f"{gem_instructions}\nใช้ข้อมูลจากบริบทที่ตรงกับตัวกรอง {metadata_filter} เป็นหลัก"

        try:
            reply_text, citations, actual_model = _query_gemini_chat(
                client=gem_client,
                model=gemini_model,
                prompt=prompt,
                system_instruction=gem_instructions,
                store_names=store_names or None,
                metadata_filter=metadata_filter,
            )
            payload = {
                "ok": True,
                "provider": "gemini_file_search" if store_names else "gemini",
                "model": actual_model,
                "reply": reply_text,
                "daily_used": used,
                "daily_limit": limit,
            }
            if store_names:
                payload["citations"] = citations
            return jsonify(payload), 200
        except Exception as e:
            return jsonify({
                "ok": False,
                "error": "GEMINI_CHAT_ERROR",
                "message": str(e),
            }), 502

    model = raw_model or (os.getenv("OPENAI_MODEL") or "gpt-6.2-sol").strip()
    client = _get_openai_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_OPENAI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า OPENAI_API_KEY ใน Environment บน Render",
        }), 500

    try:
        resp = client.responses.create(
            model=model,
            instructions=instructions,
            input=prompt,
        )
        reply_text = getattr(resp, "output_text", None) or ""
        return jsonify({
            "ok": True,
            "provider": "openai",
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


@ai_bp.route("/api/ai/file-search/stores", methods=["POST"])
def ai_create_file_search_store():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    client = _get_gemini_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_GEMINI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า GEMINI_API_KEY ใน Environment",
        }), 500

    data = request.get_json(silent=True) or {}
    display_name = (data.get("display_name") or "arran-knowledge-store").strip()
    embedding_model = (data.get("embedding_model") or "models/gemini-embedding-2").strip()

    try:
        store = client.file_search_stores.create(
            config={
                "display_name": display_name,
                "embedding_model": embedding_model,
            }
        )
        return jsonify({
            "ok": True,
            "store_name": store.name,
            "display_name": getattr(store, "display_name", display_name),
            "embedding_model": embedding_model,
        }), 201
    except Exception as e:
        return jsonify({"ok": False, "error": "FILE_SEARCH_STORE_ERROR", "message": str(e)}), 502


@ai_bp.route("/api/ai/file-search/upload", methods=["POST"])
def ai_upload_to_file_search_store():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    client = _get_gemini_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_GEMINI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า GEMINI_API_KEY ใน Environment",
        }), 500

    store_name = (request.form.get("store_name") or "").strip()
    doc_name = (request.form.get("display_name") or "").strip()
    category = (request.form.get("category") or "general").strip()
    max_tokens = max(50, int(request.form.get("max_tokens_per_chunk", "300")))
    overlap_tokens = max(0, int(request.form.get("max_overlap_tokens", "30")))
    uploaded = request.files.get("file")

    if not store_name or not uploaded or not uploaded.filename:
        return jsonify({
            "ok": False,
            "error": "INVALID_INPUT",
            "message": "ต้องระบุ store_name และแนบไฟล์ file มาด้วย",
        }), 400

    tmp_path = None
    try:
        suffix = os.path.splitext(uploaded.filename)[1]
        with tempfile.NamedTemporaryFile(delete=False, suffix=suffix) as tmp:
            uploaded.save(tmp.name)
            tmp_path = tmp.name

        operation = client.file_search_stores.upload_to_file_search_store(
            file=tmp_path,
            file_search_store_name=store_name,
            config={
                "display_name": doc_name or uploaded.filename,
                "chunking_config": {
                    "white_space_config": {
                        "max_tokens_per_chunk": max_tokens,
                        "max_overlap_tokens": overlap_tokens,
                    }
                },
                "custom_metadata": [
                    {"key": "owner", "string_value": "Arran"},
                    {"key": "category", "string_value": category},
                ],
            },
        )

        deadline = time.time() + 60
        while not operation.done and time.time() < deadline:
            time.sleep(2)
            operation = client.operations.get(operation)

        if not operation.done:
            return jsonify({
                "ok": True,
                "status": "PROCESSING",
                "operation_name": getattr(operation, "name", None),
                "store_name": store_name,
            }), 202

        return jsonify({
            "ok": True,
            "status": "INDEXED",
            "store_name": store_name,
            "display_name": doc_name or uploaded.filename,
        }), 200
    except Exception as e:
        return jsonify({"ok": False, "error": "FILE_SEARCH_UPLOAD_ERROR", "message": str(e)}), 502
    finally:
        if tmp_path and os.path.exists(tmp_path):
            try:
                os.remove(tmp_path)
            except OSError:
                pass


@ai_bp.route("/api/ai/file-search/query", methods=["POST"])
def ai_query_file_search_store():
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    allowed, used, limit = _check_and_increment_daily_quota()
    if not allowed:
        return jsonify({
            "ok": False,
            "error": "DAILY_QUOTA_EXCEEDED",
            "message": f"ครบโควตาประจำวันแล้ว ({used}/{limit} ครั้ง)",
        }), 429

    client = _get_gemini_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_GEMINI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า GEMINI_API_KEY ใน Environment",
        }), 500

    data = request.get_json(silent=True) or {}
    store_names = data.get("store_names") or ([data["store_name"]] if data.get("store_name") else [])
    question = (data.get("question") or data.get("message") or "").strip()
    model = _resolve_gemini_model(data.get("model"))
    metadata_filter = (data.get("metadata_filter") or "").strip() or None

    if not store_names or not question:
        return jsonify({
            "ok": False,
            "error": "INVALID_INPUT",
            "message": "ต้องระบุ store_name/store_names และคำถาม question/message",
        }), 400

    try:
        answer, citations = _query_gemini_file_search(
            client=client,
            model=model,
            prompt=question,
            store_names=store_names,
            metadata_filter=metadata_filter,
        )
        return jsonify({
            "ok": True,
            "model": model,
            "answer": answer,
            "citations": citations,
            "daily_used": used,
            "daily_limit": limit,
        }), 200
    except Exception as e:
        return jsonify({"ok": False, "error": "FILE_SEARCH_QUERY_ERROR", "message": str(e)}), 502


@ai_bp.route("/api/ai/file-search/media/<path:media_id>", methods=["GET"])
def ai_download_file_search_media(media_id: str):
    if not _is_authorized():
        return jsonify({"ok": False, "error": "UNAUTHORIZED"}), 401

    client = _get_gemini_client()
    if client is None:
        return jsonify({
            "ok": False,
            "error": "MISSING_GEMINI_API_KEY",
            "message": "ยังไม่ได้ตั้งค่า GEMINI_API_KEY ใน Environment",
        }), 500

    clean_media_id = (media_id or "").strip()
    if not clean_media_id:
        return jsonify({
            "ok": False,
            "error": "INVALID_MEDIA_ID",
            "message": "กรุณาระบุ media_id",
        }), 400

    try:
        blob_content = client.file_search_stores.download_media(media_id=clean_media_id)

        if isinstance(blob_content, (bytes, bytearray)):
            raw_bytes = bytes(blob_content)
        elif hasattr(blob_content, "read"):
            raw_bytes = blob_content.read()
        else:
            raw_bytes = bytes(blob_content)

        if (request.args.get("format") or "").lower() == "json":
            return jsonify({
                "ok": True,
                "media_id": clean_media_id,
                "size_bytes": len(raw_bytes),
                "base64": base64.b64encode(raw_bytes).decode("ascii"),
            }), 200

        mime_type = (request.args.get("mime_type") or "application/octet-stream").strip()
        if raw_bytes.startswith(b"\x89PNG\r\n\x1a\n"):
            mime_type = "image/png"
        elif raw_bytes.startswith(b"\xff\xd8\xff"):
            mime_type = "image/jpeg"

        return Response(raw_bytes, mimetype=mime_type), 200
    except Exception as e:
        return jsonify({"ok": False, "error": "FILE_SEARCH_MEDIA_ERROR", "message": str(e)}), 502
