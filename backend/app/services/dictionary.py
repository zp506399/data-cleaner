"""
DataScrub 数据字典服务
提供数据字典的 CRUD 操作和字段映射获取
"""
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.models.dictionary import DataDictionary
from app.schemas.dictionary import DictionaryCreate


class DictionaryService:
    """数据字典服务"""

    def __init__(self, db: Session):
        self.db = db

    def create(self, data: DictionaryCreate) -> DataDictionary:
        """
        创建数据字典

        Args:
            data: 字典创建参数

        Returns:
            DataDictionary: 创建的字典对象
        """
        dictionary = DataDictionary(
            name=data.name,
            group_name=data.group_name,
            source=data.source,
            source_config=data.source_config,
            version=data.version,
            fields=data.fields,
        )
        self.db.add(dictionary)
        self.db.commit()
        self.db.refresh(dictionary)
        return dictionary

    def get_by_id(self, dictionary_id: int) -> Optional[DataDictionary]:
        """
        根据 ID 获取数据字典

        Args:
            dictionary_id: 字典 ID

        Returns:
            DataDictionary 或 None
        """
        return self.db.query(DataDictionary).filter(
            DataDictionary.id == dictionary_id
        ).first()

    def get_list(
        self,
        group_name: Optional[str] = None,
        source: Optional[str] = None,
        skip: int = 0,
        limit: int = 100,
    ) -> List[DataDictionary]:
        """
        获取数据字典列表, 支持按分组和来源筛选

        Args:
            group_name: 按分组名筛选
            source: 按来源筛选
            skip: 跳过条数
            limit: 返回条数

        Returns:
            List[DataDictionary]: 字典列表
        """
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
        """
        统计数据字典数量

        Args:
            group_name: 按分组名筛选
            source: 按来源筛选

        Returns:
            int: 数量
        """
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
        """
        更新数据字典

        Args:
            dictionary_id: 字典 ID
            data: 更新字段字典

        Returns:
            DataDictionary 或 None
        """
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
        """
        删除数据字典

        Args:
            dictionary_id: 字典 ID

        Returns:
            bool: 是否删除成功
        """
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
        """
        获取数据字典的字段值映射

        返回格式: {field_code: {label: code, ...}, ...}

        Args:
            dictionary_id: 字典 ID
            field_code: 指定字段 code, None 则返回所有字段

        Returns:
            Dict[str, Dict[str, str]]: 字段编码到标签-编码映射的字典
        """
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return {}

        fields = dictionary.fields or []
        result: Dict[str, Dict[str, str]] = {}

        for field in fields:
            code = field.get("field_code", "")
            if field_code and code != field_code:
                continue

            values = field.get("values", [])
            mapping: Dict[str, str] = {}
            for val in values:
                label = val.get("label", "")
                val_code = val.get("code", "")
                if label:
                    mapping[label] = val_code

            result[code] = mapping

        return result

    def get_field_info(
        self,
        dictionary_id: int,
        field_code: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        """
        获取数据字典的字段详细信息

        Args:
            dictionary_id: 字典 ID
            field_code: 指定字段 code, None 则返回所有字段

        Returns:
            List[Dict]: 字段信息列表
        """
        dictionary = self.get_by_id(dictionary_id)
        if not dictionary:
            return []

        fields = dictionary.fields or []
        if field_code:
            return [f for f in fields if f.get("field_code") == field_code]
        return fields

    def import_from_rows(
        self,
        name: str,
        group_name: str,
        rows: List[Dict[str, Any]],
        field_code_col: str = "field_code",
        field_name_col: str = "field_name",
        label_col: str = "label",
        code_col: str = "code",
    ) -> DataDictionary:
        """
        从行数据导入创建数据字典

        适用于从 Excel/CSV 中读取的字典数据。

        Args:
            name: 字典名
            group_name: 分组名
            rows: 行数据列表
            field_code_col: 字段编码列名
            field_name_col: 字段名称列名
            label_col: 标签列名
            code_col: 编码列名

        Returns:
            DataDictionary: 创建的字典对象
        """
        fields_map: Dict[str, Dict[str, Any]] = {}

        for row in rows:
            f_code = str(row.get(field_code_col, "")).strip()
            if not f_code:
                continue

            if f_code not in fields_map:
                fields_map[f_code] = {
                    "field_code": f_code,
                    "field_name": str(row.get(field_name_col, f_code)).strip(),
                    "field_type": "string",
                    "description": "",
                    "values": [],
                }

            label = str(row.get(label_col, "")).strip()
            val_code = str(row.get(code_col, "")).strip()

            if label and val_code:
                fields_map[f_code]["values"].append({
                    "label": label,
                    "code": val_code,
                })

        fields = list(fields_map.values())

        return self.create(DictionaryCreate(
            name=name,
            group_name=group_name,
            source="excel",
            fields=fields,
        ))
