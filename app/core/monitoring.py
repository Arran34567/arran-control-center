from fastapi import APIRouter, Depends
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.scan import ScanRecord

router = APIRouter(tags=["monitoring"])

async def get_db():
    # ใส่ get_db ตัวจริงของคุณตรงนี้
    # from app.core.database import get_db
    yield None

@router.get("/metrics")
async def get_metrics(db: AsyncSession = Depends(get_db)):
    total_result = await db.execute(select(func.count()).select_from(ScanRecord))
    total = total_result.scalar() or 0

    safe_result = await db.execute(
        select(func.count()).select_from(ScanRecord).where(ScanRecord.safe.is_(True))
    )
    safe_count = safe_result.scalar() or 0

    return {
        "total_scans": total,
        "safe_scans": safe_count,
        "unsafe_scans": total - safe_count,
    }
