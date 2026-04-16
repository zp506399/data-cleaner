from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.dictionary import DataDictionary
from app.schemas.dictionary import DictionaryCreate


class DictionaryService:
    """数据字典服务。"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: DictionaryCreate) -> DataDictionary:
        dictionary = DataDictionary(
            name=data.name,
            group_name=data.group_name,
            source=data.source,
            source_config=data.source_config,
            version=data.version,
            fields=[item.model_dump() for item in data.values],
        )
        self.db.add(dictionary)
        self.db.commit()
        self.db.refresh(dictionary)
        return dictionary

    def get_by_id(self, dictionary_id: int) -> Optional[DataDictionary]:
        return self.db.query(DataDictionary).filter(DataDictionary.id == dictionary_id).first()

    def get_list(
        self,
        group_name: Optional[str] = None,
        source: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[DataDictionary]:
        query = self.db.query(DataDictionary)

        if group_name:
            query = query.filter(DataDictionary.group_name == group_name)
        if source:
            query = query.filter(DataDictionary.source == source)

        return query.order_by(DataDictionary.id.desc()).offset(skip).limit(limit).all()

    def count(
        self,
        group_name: Optional[str] = None,
        source: Optional[str] = None,
    ) -> int:
        query = self.db.query(DataDictionary)
        if group_name:
            query = query.filter(DataDictionary.group_name == group_name)
        if source:
            query = query.filter(DataDictionary.source == source)
        return query.count()

    def update(
        self,
        dictionary_id: int,
        data: Dict[str, Any],
    ) -> Optional[DataDictionary]:
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return None

        allowed_fields = {"name", "group_name", "source", "source_config", "version", "fields"}
        for key, value in data.items():
            if key in allowed_fields and value is not None:
                setattr(dictionary, key, value)

        self.db.commit()
        self.db.refresh(dictionary)
        return dictionary

    def delete(self, dictionary_id: int) -> bool:
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return False

        self.db.delete(dictionary)
        self.db.commit()
        return True

    def get_field_mapping(
        self,
        dictionary_id: int,
        field_code: Optional[str] = None,
    ) -> Dict[str, Dict[str, str]]:
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return {}

        mapping = {
            item.get("label", ""): item.get("code", "")
            for item in dictionary.values
            if item.get("label")
        }
        return {"default": mapping}

    def get_field_info(
        self,
        dictionary_id: int,
        field_code: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return []
        return dictionary.values

    def import_from_rows(
        self,
        name: str,
        group_name: str,
        rows: List[Dict[str, Any]],
        label_col: str = "label",
        code_col: str = "code",
    ) -> DataDictionary:
        values: List[Dict[str, str]] = []
        seen_labels: set[str] = set()
        seen_codes: set[str] = set()

        for row in rows:
            label = str(row.get(label_col, "")).strip()
            code = str(row.get(code_col, "")).strip()
            if not label or not code or label in seen_labels or code in seen_codes:
                continue
            seen_labels.add(label)
            seen_codes.add(code)
            values.append({"label": label, "code": code})

        return self.create(DictionaryCreate(
            name=name,
            group_name=group_name,
            source="excel",
            values=values,
        ))
