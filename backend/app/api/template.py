import re
from typing import Any, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask, ConfigTemplate, FieldMapping, PluginBinding
from ..schemas.template import (
    TemplateApplyPreviewResponse,
    TemplateApplyRequest,
    TemplateApplyResponse,
    TemplateCreate,
    TemplateResponse,
    TemplateUpdate,
)
from ..services.datasource import create_datasource
from ..utils.crypto import decrypt_config, encrypt_config

router = APIRouter(prefix="/api/templates", tags=["配置模板"])

ALLOWED_COMMON_FIELD_TYPES = {
    "timestamp",
    "data_source",
    "task_id",
    "batch_id",
    "row_uuid",
    "text",
}
ALLOWED_ID_TYPES = {"UUID", "UUID_NO_DASH", "SNOWFLAKE", "CUSTOM"}


def _normalize_db_field(header: str) -> str:
    normalized = re.sub(r"[^0-9a-zA-Z\u4e00-\u9fff]+", "_", header.strip())
    normalized = re.sub(r"_+", "_", normalized).strip("_").lower()
    return normalized or "field"


def _normalize_plugin_binding(item: dict[str, Any], index: int) -> Optional[dict[str, Any]]:
    plugin_name = str(item.get("plugin_name", "")).strip()
    if not plugin_name:
        return None

    fail_action = str(item.get("fail_action", "nullify")).strip().lower()
    if fail_action not in {"nullify", "discard"}:
        fail_action = "nullify"

    plugin_params = item.get("plugin_params", {})
    if not isinstance(plugin_params, dict):
        plugin_params = {}

    return {
        "plugin_name": plugin_name,
        "is_required": bool(item.get("is_required", False)),
        "fail_action": fail_action,
        "plugin_params": plugin_params,
        "sort_order": index,
    }


def _normalize_field_mapping(item: dict[str, Any], index: int) -> Optional[dict[str, Any]]:
    excel_header = str(item.get("excel_header", "")).strip()
    db_field = str(item.get("db_field", "")).strip()
    if not excel_header or not db_field:
        return None

    plugins = []
    raw_plugins = item.get("plugins") or item.get("plugin_bindings") or []
    if isinstance(raw_plugins, list):
        for plugin_index, raw_plugin in enumerate(raw_plugins):
            if not isinstance(raw_plugin, dict):
                continue
            normalized = _normalize_plugin_binding(raw_plugin, plugin_index)
            if normalized:
                plugins.append(normalized)

    return {
        "excel_header": excel_header,
        "db_field": db_field,
        "is_core": bool(item.get("is_core", False)),
        "sort_order": index,
        "plugins": plugins,
    }


def _normalize_common_field(item: dict[str, Any]) -> Optional[dict[str, Any]]:
    field_name = str(item.get("field_name", "")).strip()
    if not field_name:
        return None

    value_type = str(item.get("value_type", "text")).strip()
    if value_type not in ALLOWED_COMMON_FIELD_TYPES:
        value_type = "text"

    value = item.get("value", "")
    if value is None:
        value = ""
    value = str(value)

    return {
        "field_name": field_name,
        "value_type": value_type,
        "value": value if value_type == "text" else "",
    }


def _normalize_id_strategy(item: dict[str, Any], index: int) -> Optional[dict[str, Any]]:
    field_name = str(item.get("field_name") or item.get("target_field") or "").strip()
    if not field_name:
        return None

    id_type = str(item.get("type", "UUID")).strip().upper()
    if id_type not in ALLOWED_ID_TYPES:
        id_type = "UUID"

    return {
        "field_name": field_name,
        "type": id_type,
        "prefix": str(item.get("prefix", "") or ""),
        "sort_order": index,
    }


def _normalize_template_config(config: Optional[dict[str, Any]]) -> dict[str, Any]:
    raw_config = config or {}
    raw_mappings = raw_config.get("field_mappings") or raw_config.get("mappings") or []
    raw_common_fields = raw_config.get("common_fields") or []
    raw_id_strategies = raw_config.get("id_strategies") or []

    normalized_mappings: list[dict[str, Any]] = []
    seen_headers: set[str] = set()
    if isinstance(raw_mappings, list):
        for index, raw_mapping in enumerate(raw_mappings):
            if not isinstance(raw_mapping, dict):
                continue
            mapping = _normalize_field_mapping(raw_mapping, len(normalized_mappings))
            if not mapping or mapping["excel_header"] in seen_headers:
                continue
            seen_headers.add(mapping["excel_header"])
            normalized_mappings.append(mapping)

    normalized_common_fields: list[dict[str, Any]] = []
    seen_common_fields: set[str] = set()
    if isinstance(raw_common_fields, list):
        for raw_field in raw_common_fields:
            if not isinstance(raw_field, dict):
                continue
            field = _normalize_common_field(raw_field)
            if not field or field["field_name"] in seen_common_fields:
                continue
            seen_common_fields.add(field["field_name"])
            normalized_common_fields.append(field)

    normalized_id_strategies: list[dict[str, Any]] = []
    seen_id_fields: set[str] = set()
    if isinstance(raw_id_strategies, list):
        for raw_strategy in raw_id_strategies:
            if not isinstance(raw_strategy, dict):
                continue
            strategy = _normalize_id_strategy(raw_strategy, len(normalized_id_strategies))
            if not strategy or strategy["field_name"] in seen_id_fields:
                continue
            seen_id_fields.add(strategy["field_name"])
            normalized_id_strategies.append(strategy)

    return {
        "schema_version": 2,
        "field_mappings": normalized_mappings,
        "common_fields": normalized_common_fields,
        "id_strategies": normalized_id_strategies,
    }


def _has_effective_config(config: dict[str, Any]) -> bool:
    return any(
        config.get(key)
        for key in ("field_mappings", "common_fields", "id_strategies")
    )


def _serialize_template(template: ConfigTemplate) -> dict[str, Any]:
    return {
        "id": template.id,
        "name": template.name,
        "description": template.description or "",
        "config": _normalize_template_config(template.config or {}),
        "created_at": template.created_at,
        "updated_at": template.updated_at,
    }


def _get_template_or_404(template_id: int, db: Session) -> ConfigTemplate:
    template = db.query(ConfigTemplate).filter(ConfigTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="模板不存在")
    return template


def _get_task_or_404(task_id: int, db: Session) -> CleanTask:
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


def _load_task_headers(task: CleanTask) -> list[str]:
    if not task.source_config:
        raise HTTPException(status_code=400, detail="目标任务尚未配置数据源")

    ds_type = {"excel": "excel", "csv": "csv", "database": "database"}.get(task.source_type)
    if not ds_type:
        raise HTTPException(status_code=400, detail=f"不支持的数据源类型: {task.source_type}")

    try:
        source_config = decrypt_config(task.source_config)
        datasource = create_datasource(ds_type)
        datasource.connect(source_config)
        headers = datasource.get_headers()
        datasource.close()
        return headers
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"读取任务表头失败: {exc}")


def _build_apply_preview(
    template: ConfigTemplate,
    task: CleanTask,
) -> TemplateApplyPreviewResponse:
    normalized_config = _normalize_template_config(template.config or {})
    source_headers = _load_task_headers(task)
    template_mappings = normalized_config["field_mappings"]
    template_headers = [item["excel_header"] for item in template_mappings]

    matched_headers = [header for header in template_headers if header in source_headers]
    missing_in_source = [header for header in template_headers if header not in source_headers]
    new_in_source = [header for header in source_headers if header not in template_headers]

    return TemplateApplyPreviewResponse(
        template_id=template.id,
        template_name=template.name,
        task_id=task.id,
        matched_headers=matched_headers,
        missing_in_source=missing_in_source,
        new_in_source=new_in_source,
        applied_common_fields=normalized_config["common_fields"],
        applied_id_strategies=normalized_config["id_strategies"],
    )


def _replace_task_mappings(
    task: CleanTask,
    normalized_config: dict[str, Any],
    source_headers: list[str],
    db: Session,
) -> int:
    existing_mappings = db.query(FieldMapping).filter(FieldMapping.task_id == task.id).all()
    for mapping in existing_mappings:
        db.delete(mapping)
    db.flush()

    template_by_header = {
        item["excel_header"]: item
        for item in normalized_config["field_mappings"]
    }

    applied_count = 0
    for index, header in enumerate(source_headers):
        template_mapping = template_by_header.get(header)
        mapping = FieldMapping(
            task_id=task.id,
            excel_header=header,
            db_field=(
                template_mapping["db_field"]
                if template_mapping
                else _normalize_db_field(header)
            ),
            is_core=bool(template_mapping["is_core"]) if template_mapping else False,
            sort_order=index,
        )
        db.add(mapping)
        db.flush()

        if template_mapping:
            applied_count += 1
            for plugin_index, plugin in enumerate(template_mapping["plugins"]):
                db.add(
                    PluginBinding(
                        mapping_id=mapping.id,
                        plugin_name=plugin["plugin_name"],
                        is_required=plugin["is_required"],
                        fail_action=plugin["fail_action"],
                        plugin_params=plugin["plugin_params"],
                        sort_order=plugin_index,
                    )
                )

    return applied_count


def _replace_task_clean_config(task: CleanTask, normalized_config: dict[str, Any]) -> None:
    source_config = decrypt_config(task.source_config or {})
    clean_config = source_config.get("clean_config", {}) or {}
    clean_config["common_fields"] = normalized_config["common_fields"]
    clean_config["id_strategies"] = normalized_config["id_strategies"]
    source_config["clean_config"] = clean_config
    task.source_config = encrypt_config(source_config)


@router.post("", response_model=TemplateResponse, status_code=201)
def create_template(body: TemplateCreate, db: Session = Depends(get_db)):
    normalized_config = _normalize_template_config(body.config)
    if not _has_effective_config(normalized_config):
        raise HTTPException(status_code=400, detail="模板至少需要包含一项有效配置")

    template = ConfigTemplate(
        name=body.name.strip(),
        description=body.description,
        config=normalized_config,
    )
    db.add(template)
    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.get("", response_model=list[TemplateResponse])
def list_templates(
    page: int = Query(1, ge=1),
    page_size: int = Query(50, ge=1, le=200),
    keyword: Optional[str] = Query(None),
    db: Session = Depends(get_db),
):
    query = db.query(ConfigTemplate)
    if keyword:
        query = query.filter(ConfigTemplate.name.like(f"%{keyword}%"))

    offset = (page - 1) * page_size
    templates = query.order_by(ConfigTemplate.updated_at.desc()).offset(offset).limit(page_size).all()
    return [_serialize_template(template) for template in templates]


@router.get("/{template_id}", response_model=TemplateResponse)
def get_template(template_id: int, db: Session = Depends(get_db)):
    return _serialize_template(_get_template_or_404(template_id, db))


@router.put("/{template_id}", response_model=TemplateResponse)
def update_template(template_id: int, body: TemplateUpdate, db: Session = Depends(get_db)):
    template = _get_template_or_404(template_id, db)

    if body.name is not None:
        template.name = body.name.strip()
    if body.description is not None:
        template.description = body.description
    if body.config is not None:
        normalized_config = _normalize_template_config(body.config)
        if not _has_effective_config(normalized_config):
            raise HTTPException(status_code=400, detail="模板至少需要包含一项有效配置")
        template.config = normalized_config

    db.commit()
    db.refresh(template)
    return _serialize_template(template)


@router.post("/{template_id}/apply-preview", response_model=TemplateApplyPreviewResponse)
def preview_apply_template(
    template_id: int,
    body: TemplateApplyRequest,
    db: Session = Depends(get_db),
):
    template = _get_template_or_404(template_id, db)
    task = _get_task_or_404(body.task_id, db)
    normalized_config = _normalize_template_config(template.config or {})
    if not _has_effective_config(normalized_config):
        raise HTTPException(status_code=400, detail="该模板没有可应用的配置")
    return _build_apply_preview(template, task)


@router.post("/{template_id}/apply", response_model=TemplateApplyResponse)
def apply_template(
    template_id: int,
    body: TemplateApplyRequest,
    db: Session = Depends(get_db),
):
    template = _get_template_or_404(template_id, db)
    task = _get_task_or_404(body.task_id, db)
    if task.status == "running":
        raise HTTPException(status_code=400, detail="任务执行中，不可应用模板")

    normalized_config = _normalize_template_config(template.config or {})
    if not _has_effective_config(normalized_config):
        raise HTTPException(status_code=400, detail="该模板没有可应用的配置")

    source_headers = _load_task_headers(task)
    applied_mappings = _replace_task_mappings(task, normalized_config, source_headers, db)
    _replace_task_clean_config(task, normalized_config)
    task.template_id = template.id

    db.commit()
    db.refresh(task)

    return TemplateApplyResponse(
        template_id=template.id,
        template_name=template.name,
        task_id=task.id,
        applied_mappings=applied_mappings,
        applied_common_fields=len(normalized_config["common_fields"]),
        applied_id_strategies=len(normalized_config["id_strategies"]),
    )


@router.delete("/{template_id}", status_code=204)
def delete_template(template_id: int, db: Session = Depends(get_db)):
    template = _get_template_or_404(template_id, db)
    db.delete(template)
    db.commit()
