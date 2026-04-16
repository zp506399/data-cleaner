"""
DataScrub 字段映射 API
"""

import re
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask, FieldMapping, PluginBinding
from ..schemas.mapping import (
    MappingCreate,
    MappingResponse,
    PluginBindingCreate,
    PluginBindingResponse,
    TaskMappingsReplaceRequest,
)
from ..services.datasource import create_datasource
from ..utils.crypto import decrypt_config

router = APIRouter(prefix="/api/mappings", tags=["字段映射"])


def _normalize_db_field(header: str) -> str:
    normalized = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "_", header.strip())
    normalized = re.sub(r"_+", "_", normalized).strip("_").lower()
    return normalized or "field"


def _serialize_binding(binding: PluginBinding) -> dict[str, Any]:
    return {
        "id": binding.id,
        "mapping_id": binding.mapping_id,
        "plugin_name": binding.plugin_name,
        "is_required": binding.is_required,
        "fail_action": binding.fail_action,
        "plugin_params": binding.plugin_params or {},
        "sort_order": binding.sort_order,
    }


def _serialize_mapping(mapping: FieldMapping) -> dict[str, Any]:
    bindings = sorted(mapping.plugin_bindings or [], key=lambda item: item.sort_order)
    serialized_bindings = [_serialize_binding(binding) for binding in bindings]
    return {
        "id": mapping.id,
        "task_id": mapping.task_id,
        "excel_header": mapping.excel_header,
        "db_field": mapping.db_field,
        "is_core": mapping.is_core,
        "sort_order": mapping.sort_order,
        "plugin_bindings": serialized_bindings,
        "plugins": serialized_bindings,
    }


@router.post("", response_model=MappingResponse, status_code=201)
def create_mapping(body: MappingCreate, db: Session = Depends(get_db)):
    mapping = FieldMapping(
        task_id=body.task_id,
        excel_header=body.excel_header,
        db_field=body.db_field,
        is_core=body.is_core,
        sort_order=body.sort_order,
    )
    db.add(mapping)
    db.flush()

    for item in body.plugins:
        db.add(
            PluginBinding(
                mapping_id=mapping.id,
                plugin_name=item.plugin_name,
                is_required=item.is_required,
                fail_action=item.fail_action,
                plugin_params=item.plugin_params,
                sort_order=item.sort_order,
            )
        )

    db.commit()
    db.refresh(mapping)
    return mapping


@router.post("/batch", status_code=201)
def batch_create_mappings(
    task_id: int = Query(..., description="任务 ID"),
    mappings: list[MappingCreate] = [],
    db: Session = Depends(get_db),
):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    created_ids = []
    for item in mappings:
        mapping = FieldMapping(
            task_id=task_id,
            excel_header=item.excel_header,
            db_field=item.db_field,
            is_core=item.is_core,
            sort_order=item.sort_order,
        )
        db.add(mapping)
        db.flush()
        created_ids.append(mapping.id)

        for plugin in item.plugins:
            db.add(
                PluginBinding(
                    mapping_id=mapping.id,
                    plugin_name=plugin.plugin_name,
                    is_required=plugin.is_required,
                    fail_action=plugin.fail_action,
                    plugin_params=plugin.plugin_params,
                    sort_order=plugin.sort_order,
                )
            )

    db.commit()
    return {"task_id": task_id, "created_count": len(created_ids), "mapping_ids": created_ids}


@router.put("/task/{task_id}")
def replace_task_mappings(
    task_id: int,
    body: TaskMappingsReplaceRequest,
    db: Session = Depends(get_db),
):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    existing_mappings = db.query(FieldMapping).filter(FieldMapping.task_id == task_id).all()
    for mapping in existing_mappings:
        db.delete(mapping)
    db.flush()

    for index, item in enumerate(body.mappings):
        mapping = FieldMapping(
            task_id=task_id,
            excel_header=item.excel_header,
            db_field=item.db_field,
            is_core=item.is_core,
            sort_order=index,
        )
        db.add(mapping)
        db.flush()

        for plugin_index, plugin in enumerate(item.plugins):
            db.add(
                PluginBinding(
                    mapping_id=mapping.id,
                    plugin_name=plugin.plugin_name,
                    is_required=plugin.is_required,
                    fail_action=plugin.fail_action,
                    plugin_params=plugin.plugin_params,
                    sort_order=plugin_index,
                )
            )

    db.commit()

    mappings = (
        db.query(FieldMapping)
        .filter(FieldMapping.task_id == task_id)
        .order_by(FieldMapping.sort_order)
        .all()
    )
    return {"task_id": task_id, "mappings": [_serialize_mapping(item) for item in mappings]}


@router.get("/task/{task_id}", response_model=list[MappingResponse])
def list_mappings(task_id: int, db: Session = Depends(get_db)):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    return (
        db.query(FieldMapping)
        .filter(FieldMapping.task_id == task_id)
        .order_by(FieldMapping.sort_order)
        .all()
    )


@router.post("/auto-suggest/{task_id}")
def auto_suggest_mappings(task_id: int, db: Session = Depends(get_db)):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not task.source_config:
        raise HTTPException(status_code=400, detail="任务尚未配置数据源")

    ds_type = {"excel": "excel", "csv": "csv", "database": "database"}.get(task.source_type)
    if not ds_type:
        raise HTTPException(status_code=400, detail=f"不支持的数据源类型: {task.source_type}")

    try:
        source_config = decrypt_config(task.source_config)
        datasource = create_datasource(ds_type)
        datasource.connect(source_config)
        headers = datasource.get_headers()
        datasource.close()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"读取数据源失败: {exc}")

    current = (
        db.query(FieldMapping)
        .filter(FieldMapping.task_id == task_id)
        .order_by(FieldMapping.sort_order)
        .all()
    )
    current_by_header = {item.excel_header: item for item in current}

    suggestions = []
    for index, header in enumerate(headers):
        existing = current_by_header.get(header)
        if existing:
            suggestions.append(_serialize_mapping(existing))
            continue

        suggestions.append(
            {
                "excel_header": header,
                "db_field": _normalize_db_field(header),
                "is_core": False,
                "sort_order": index,
                "plugin_bindings": [],
                "plugins": [],
            }
        )

    return {"task_id": task_id, "mappings": suggestions}


@router.get("/{mapping_id}", response_model=MappingResponse)
def get_mapping(mapping_id: int, db: Session = Depends(get_db)):
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")
    return mapping


@router.put("/{mapping_id}", response_model=MappingResponse)
def update_mapping(mapping_id: int, body: MappingCreate, db: Session = Depends(get_db)):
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


@router.delete("/{mapping_id}", status_code=204)
def delete_mapping(mapping_id: int, db: Session = Depends(get_db)):
    mapping = db.query(FieldMapping).filter(FieldMapping.id == mapping_id).first()
    if not mapping:
        raise HTTPException(status_code=404, detail="字段映射不存在")
    db.delete(mapping)
    db.commit()


@router.post("/{mapping_id}/bindings", response_model=PluginBindingResponse, status_code=201)
def add_plugin_binding(mapping_id: int, body: PluginBindingCreate, db: Session = Depends(get_db)):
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
    binding = db.query(PluginBinding).filter(PluginBinding.id == binding_id).first()
    if not binding:
        raise HTTPException(status_code=404, detail="插件绑定不存在")
    db.delete(binding)
    db.commit()
