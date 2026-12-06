import hashlib
import json

from fastapi import APIRouter, Depends, File, UploadFile
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scan import ScanRecord

router = APIRouter(prefix="/scans", tags=["scans"])

# ถ้าในโปรเจกต์คุณมี get_db อยู่แล้ว ให้ลบ function นี้ทิ้ง แล้ว import ของเดิมมาใช้แทน
# from app.core.database import get_db
async def get_db():
    # ใส่ get_db ตัวจริงของคุณตรงนี้
    yield None

@router.post("/scan")
async def scan_file(
    file: UploadFile = File(...),
    db: AsyncSession = Depends(get_db)
):
    content = await file.read()

    # คำนวณ sha256
    sha256_value = hashlib.sha256(content).hexdigest()

    # ตัวอย่าง analysis - ถ้าคุณมีฟังก์ชันวิเคราะห์ของเดิม ให้ใช้ของเดิมแทนตรงนี้
    analysis = {
        "sha256": sha256_value,
        "safe": True,
        "issues": [],
    }
    ai_summary = None

    # แปลง safe ให้เป็น bool
    raw_safe = analysis.get('safe')
    if isinstance(raw_safe, str):
        safe_value = raw_safe.lower() in ("safe", "true", "clean", "ok")
    else:
        safe_value = bool(raw_safe)

    record = ScanRecord(
        sha256=analysis['sha256'],
        filename=file.filename,
        safe=safe_value,
        issues=json.dumps(analysis.get('issues') or []),
        ai_summary=ai_summary
    )
    db.add(record)
    await db.commit()
    await db.refresh(record)

    return {
        "id": record.id,
        "sha256": record.sha256,
        "filename": record.filename,
        "safe": record.safe,
        "issues": json.loads(record.issues or "[]"),
        "ai_summary": record.ai_summary,
    }
