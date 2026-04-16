"""
DataScrub 字段映射 API
字段映射与插件绑定的 CRUD
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask, FieldMapping, PluginBinding
from ..schemas.mapping import (
    MappingCreate,
    MappingResponse,
    PluginBindingCreate,
    PluginBindingResponse,
)

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/mappings", tags=["字段映射"])


# ------------------------------------------------------------------
# 创建字段映射（含插件绑定）
# ------------------------------------------------------------------

@router.post("", response_model=MappingResponse, status_code=201)
def create_mapping(body: MappingCreate, db: Session = Depends(get_db)):
    """创建字段映射（可同时创建插件绑定）"""
    mapping = FieldMapping(
        task_id=body.task_id,
        excel_header=body.excel_header,
        db_field=body.db_field,
        is_core=body.is_core,
        sort_order=body.sort_order,
    )
    db.add(mapping)
    db.flush()  # 获取 mapping.id

    for pb in body.plugins:
        binding = PluginBinding(
            mapping_id=mapping.id,
            plugin_name=pb.plugin_name,
            is_required=pb.is_required,
            fail_action=pb.fail_action,
            plugin_params=pb.plugin_params,
            sort_order=pb.sort_order,
        )
        db.add(binding)

    db.commit()
    db.refresh(mapping)
    return mapping


# ------------------------------------------------------------------
# 批量创建字段映射
# ------------------------------------------------------------------

@router.post("/batch", status_code=201)
def batch_create_mappings(
    task_id: int = Query(..., description="任务ID"),
    mappings: List[MappingCreate] = [],
    db: Session = Depends(get_db),
):
    """批量创建字段映射"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    results = []
    for m in mappings:
        mapping = FieldMapping(
            task_id=task_id,
            excel_header=m.excel_header,
            db_field=m.db_field,
            is_core=m.is_core,
            sort_order=m.sort_order,
        )
        db.add(mapping)
        db.flush()

        for pb in m.plugins:
            binding = PluginBinding(
                mapping_id=mapping.id,
                plugin_name=pb.plugin_name,
                is_required=pb.is_required,
                fail_action=pb.fail_action,
                plugin_params=pb.plugin_params,
                sort_order=pb.sort_order,
            )
            db.add(binding)

        results.append(mapping.id)

    db.commit()
    return {"task_id": task_id, "created_count": len(results), "mapping_ids": results}


# ------------------------------------------------------------------
# 获取任务的字段映射列表
# ------------------------------------------------------------------

@router.get("/task/{task_id}", response_model=List[MappingResponse])
def list_mappings(task_id: int, db: Session = Depends(get_db)):
    """获取任务的所有字段映射"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    mappings = (
        db.query(FieldMapping)
        .filter(FieldMapping.task_id == task_id)
        .order_by(FieldMapping.sort_order)
        .all()
    )
    return mappings


# ------------------------------------------------------------------
# 获取单个字段映射
# ------------------------------------------------------------------

@router.get("/{mapping_id}", response_model=MappingResponse)
def get_mapping(mapping_id: int, db: Session = Depends(get_db)):
    """获取字段映射详情"""
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")
    return mapping


# ------------------------------------------------------------------
# 更新字段映射
# ------------------------------------------------------------------

@router.put("/{mapping_id}", response_model=MappingResponse)
def update_mapping(mapping_id: int, body: MappingCreate, db: Session = Depends(get_db)):
    """更新字段映射"""
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")

    mapping.excel_header = body.excel_header
    mapping.db_field = body.db_field
    mapping.is_core = body.is_core
    mapping.sort_order = body.sort_order

    db.commit()
    db.refresh(mapping)
    return mapping


# ------------------------------------------------------------------
# 删除字段映射
# ------------------------------------------------------------------

@router.delete("/{mapping_id}", status_code=204)
def delete_mapping(mapping_id: int, db: Session = Depends(get_db)):
    """删除字段映射（及其插件绑定）"""
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")
    db.delete(mapping)
    db.commit()


# ------------------------------------------------------------------
# 插件绑定 CRUD
# ------------------------------------------------------------------

@router.post("/{mapping_id}/bindings", response_model=PluginBindingResponse, status_code=201)
def add_plugin_binding(mapping_id: int, body: PluginBindingCreate, db: Session = Depends(get_db)):
    """为字段映射添加插件绑定"""
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")

    binding = PluginBinding(
        mapping_id=mapping_id,
        plugin_name=body.plugin_name,
        is_required=body.is_required,
        fail_action=body.fail_action,
        plugin_params=body.plugin_params,
        sort_order=body.sort_order,
    )
    db.add(binding)
    db.commit()
    db.refresh(binding)
    return binding


@router.put("/bindings/{binding_id}", response_model=PluginBindingResponse)
def update_plugin_binding(binding_id: int, body: PluginBindingCreate, db: Session = Depends(get_db)):
    """更新插件绑定"""
    binding = db.query(PluginBinding).filter(PluginBinding.id == binding_id).first()
    if not binding:
        raise HTTPException(status_code=404, detail="插件绑定不存在")

    binding.plugin_name = body.plugin_name
    binding.is_required = body.is_required
    binding.fail_action = body.fail_action
    binding.plugin_params = body.plugin_params
    binding.sort_order = body.sort_order

    db.commit()
    db.refresh(binding)
    return binding


@router.delete("/bindings/{binding_id}", status_code=204)
def delete_plugin_binding(binding_id: int, db: Session = Depends(get_db)):
    """删除插件绑定"""
    binding = db.query(PluginBinding).filter(PluginBinding.id == binding_id).first()
    if not binding:
        raise HTTPException(status_code=404, detail="插件绑定不存在")
    db.delete(binding)
    db.commit()
