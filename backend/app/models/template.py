from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from ..database import Base
from datetime import datetime


class ConfigTemplate(Base):
    __tablename__ = "config_template"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    config = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
