from sqlalchemy import Boolean, Column, DateTime, Integer, String, Text
from sqlalchemy.sql import func

from app.core.database import Base

class ScanRecord(Base):
    __tablename__ = "scan_records"

    id = Column(Integer, primary_key=True, index=True)
    sha256 = Column(String(64), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    safe = Column(Boolean, nullable=False, default=True)
    issues = Column(Text, nullable=True, default="[]")
    ai_summary = Column(Text, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())
