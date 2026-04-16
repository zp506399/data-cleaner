"""
DataScrub 数据字典 API
字典的 CRUD 及字段值管理
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DataDictionary
from ..schemas.dictionary import DictionaryCreate, DictionaryResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/dictionaries", tags=["数据字典"])


# ------------------------------------------------------------------
# 创建字典
# ------------------------------------------------------------------

@router.post("", response_model=DictionaryResponse, status_code=201)
def create_dictionary(body: DictionaryCreate, db: Session = Depends(get_db)):
    """创建数据字典"""
    dictionary = DataDictionary(
        name=body.name,
        group_name=body.group_name,
        source=body.source,
        source_config=body.source_config,
        version=body.version,
        fields=body.fields,
    )
    db.add(dictionary)
    db.commit()
    db.refresh(dictionary)
    return dictionary


# ------------------------------------------------------------------
# 字典列表
# ------------------------------------------------------------------

@router.get("", response_model=List[DictionaryResponse])
def list_dictionaries(
    group_name: Optional[str] = Query(None, description="按分组筛选"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    db: Session = Depends(get_db),
):
    """获取数据字典列表"""
    query = db.query(DataDictionary)
    if group_name:
        query = query.filter(DataDictionary.group_name == group_name)
    query = query.order_by(DataDictionary.updated_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


# ------------------------------------------------------------------
# 字典详情
# ------------------------------------------------------------------

@router.get("/{dict_id}", response_model=DictionaryResponse)
def get_dictionary(dict_id: int, db: Session = Depends(get_db)):
    """获取数据字典详情"""
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")
    return dictionary


# ------------------------------------------------------------------
# 更新字典
# ------------------------------------------------------------------

@router.put("/{dict_id}", response_model=DictionaryResponse)
def update_dictionary(dict_id: int, body: DictionaryCreate, db: Session = Depends(get_db)):
    """更新数据字典"""
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")

    dictionary.name = body.name
    dictionary.group_name = body.group_name
    dictionary.source = body.source
    dictionary.source_config = body.source_config
    dictionary.version = body.version
    dictionary.fields = body.fields

    db.commit()
    db.refresh(dictionary)
    return dictionary


# ------------------------------------------------------------------
# 删除字典
# ------------------------------------------------------------------

@router.delete("/{dict_id}", status_code=204)
def delete_dictionary(dict_id: int, db: Session = Depends(get_db)):
    """删除数据字典"""
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")
    db.delete(dictionary)
    db.commit()


# ------------------------------------------------------------------
# 获取字典字段列表
# ------------------------------------------------------------------

@router.get("/{dict_id}/fields")
def get_dictionary_fields(dict_id: int, db: Session = Depends(get_db)):
    """获取数据字典的字段列表"""
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")
    return {"dict_id": dict_id, "fields": dictionary.fields or []}


# ------------------------------------------------------------------
# 获取字典字段的值映射
# ------------------------------------------------------------------

@router.get("/{dict_id}/fields/{field_code}/values")
def get_field_values(dict_id: int, field_code: str, db: Session = Depends(get_db)):
    """获取字典中指定字段的值映射 (label → code)"""
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")

    fields = dictionary.fields or []
    for field in fields:
        if field.get("field_code") == field_code:
            values = field.get("values", [])
            # 返回 label → code 映射
            mapping = {v.get("label"): v.get("code") for v in values if v.get("label")}
            return {
                "dict_id": dict_id,
                "field_code": field_code,
                "values": values,
                "mapping": mapping,
            }

    raise HTTPException(status_code=404, detail=f"字段 {field_code} 不存在于字典中")


# ------------------------------------------------------------------
# 获取所有字典的分组列表
# ------------------------------------------------------------------

@router.get("/meta/groups")
def list_groups(db: Session = Depends(get_db)):
    """获取所有字典分组"""
    from sqlalchemy import func
    groups = (
        db.query(DataDictionary.group_name, func.count(DataDictionary.id))
        .group_by(DataDictionary.group_name)
        .all()
    )
    return [{"group_name": g, "count": c} for g, c in groups]
