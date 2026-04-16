from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from ..database import Base
from datetime import datetime


class DataDictionary(Base):
    __tablename__ = "data_dictionary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    group_name = Column(String(100), default="default")
    source = Column(String(20), default="manual")  # manual / excel / database
    source_config = Column(JSON, nullable=True)
    version = Column(String(20), default="1.0.0")
    fields = Column(JSON, default=[])  # [{field_name, field_code, field_type, description, values:[{label, code}]}]
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
