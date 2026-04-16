from datetime import datetime

from sqlalchemy import Column, DateTime, Integer, JSON, String, Text

from ..database import Base


class DataDictionary(Base):
    __tablename__ = "data_dictionary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    group_name = Column(String(100), default="default")
    source = Column(String(20), default="manual")  # manual / excel / database
    source_config = Column(JSON, nullable=True)
    version = Column(String(20), default="1.0.0")
    # The column name is kept for backward compatibility, but new records store
    # a flat list like [{"label": "...", "code": "..."}].
    fields = Column(JSON, default=[])
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    @property
    def values(self):
        raw_values = self.fields or []
        if not isinstance(raw_values, list):
            return []

        normalized = []
        seen_labels = set()

        for item in raw_values:
            if not isinstance(item, dict):
                continue

            if "label" in item or "code" in item:
                label = str(item.get("label", "")).strip()
                code = str(item.get("code", "")).strip()
                if not label or label in seen_labels:
                    continue
                seen_labels.add(label)
                normalized.append({"label": label, "code": code})
                continue

            for value in item.get("values", []) or []:
                if not isinstance(value, dict):
                    continue
                label = str(value.get("label", "")).strip()
                code = str(value.get("code", "")).strip()
                if not label or label in seen_labels:
                    continue
                seen_labels.add(label)
                normalized.append({"label": label, "code": code})

        return normalized
