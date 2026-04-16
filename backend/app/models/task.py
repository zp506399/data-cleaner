from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from sqlalchemy.orm import relationship
from ..database import Base
from datetime import datetime, timezone


class CleanTask(Base):
    __tablename__ = "clean_task"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    source_type = Column(String(20), nullable=False)  # excel / csv / database
    source_config = Column(JSON, default={})
    status = Column(String(20), default="draft")  # draft/running/completed/failed
    template_id = Column(Integer, nullable=True)
    result_summary = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(DateTime, default=lambda: datetime.now(timezone.utc), onupdate=lambda: datetime.now(timezone.utc))

    field_mappings = relationship("FieldMapping", back_populates="task", cascade="all, delete-orphan")
