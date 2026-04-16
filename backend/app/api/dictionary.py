import os
from datetime import datetime, timezone
from io import BytesIO
from typing import Any, Optional

from fastapi import APIRouter, Depends, File, HTTPException, Query, UploadFile
from fastapi.responses import StreamingResponse
from openpyxl import Workbook, load_workbook
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import DataDictionary
from ..schemas.dictionary import DictionaryCreate, DictionaryResponse

router = APIRouter(prefix="/api/dictionaries", tags=["数据字典"])


def _normalize_cell(value: Any) -> str:
    if value is None:
        return ""
    return str(value).strip()


def _normalize_value(item: dict[str, Any]) -> dict[str, str]:
    return {
        "label": _normalize_cell(item.get("label")),
        "code": _normalize_cell(item.get("code")),
    }


def _extract_values(raw_values: Any) -> list[dict[str, str]]:
    if not isinstance(raw_values, list):
        return []

    normalized: list[dict[str, str]] = []
    seen_labels: set[str] = set()

    for item in raw_values:
        if not isinstance(item, dict):
            continue

        if "label" in item or "code" in item:
            value = _normalize_value(item)
            if not value["label"] or value["label"] in seen_labels:
                continue
            seen_labels.add(value["label"])
            normalized.append(value)
            continue

        for nested_value in item.get("values", []) or []:
            if not isinstance(nested_value, dict):
                continue
            value = _normalize_value(nested_value)
            if not value["label"] or value["label"] in seen_labels:
                continue
            seen_labels.add(value["label"])
            normalized.append(value)

    return normalized


def _validate_values(values: list[dict[str, Any]]) -> list[dict[str, str]]:
    normalized_values: list[dict[str, str]] = []
    seen_labels: set[str] = set()
    seen_codes: set[str] = set()

    for raw_value in values:
        value = _normalize_value(raw_value)
        if not value["label"] and not value["code"]:
            continue
        if not value["label"] or not value["code"]:
            raise HTTPException(status_code=400, detail="字典值必须同时包含显示值和编码值")
        if value["label"] in seen_labels:
            raise HTTPException(status_code=400, detail=f"显示值重复: {value['label']}")
        if value["code"] in seen_codes:
            raise HTTPException(status_code=400, detail=f"编码值重复: {value['code']}")

        seen_labels.add(value["label"])
        seen_codes.add(value["code"])
        normalized_values.append(value)

    if not normalized_values:
        raise HTTPException(status_code=400, detail="字典至少需要一条有效的显示值/编码值映射")

    return normalized_values


def _get_dictionary_or_404(dict_id: int, db: Session) -> DataDictionary:
    dictionary = db.query(DataDictionary).filter(DataDictionary.id == dict_id).first()
    if not dictionary:
        raise HTTPException(status_code=404, detail="数据字典不存在")
    return dictionary


@router.get("/template/download")
def download_dictionary_template():
    workbook = Workbook()
    worksheet = workbook.active
    worksheet.title = "字典模板"
    worksheet.append(["显示值", "编码值"])
    worksheet.append(["男", "1"])
    worksheet.append(["女", "2"])
    worksheet.append(["未知", "9"])

    output = BytesIO()
    workbook.save(output)
    workbook.close()
    output.seek(0)

    headers = {
        "Content-Disposition": 'attachment; filename="datascrub_dictionary_template.xlsx"'
    }
    return StreamingResponse(
        output,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers=headers,
    )


@router.post("", response_model=DictionaryResponse, status_code=201)
def create_dictionary(body: DictionaryCreate, db: Session = Depends(get_db)):
    dictionary = DataDictionary(
        name=body.name.strip(),
        group_name=(body.group_name or "default").strip() or "default",
        source=body.source,
        source_config=body.source_config,
        version=body.version,
        fields=_validate_values([item.model_dump() for item in body.values]),
    )
    db.add(dictionary)
    db.commit()
    db.refresh(dictionary)
    return dictionary


@router.post("/import/excel", response_model=DictionaryResponse, status_code=201)
def import_dictionary_from_excel(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
):
    filename = file.filename or "dictionary.xlsx"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".xlsx", ".xlsm"):
        raise HTTPException(status_code=400, detail="仅支持 .xlsx 或 .xlsm 字典文件")

    try:
        workbook = load_workbook(file.file, read_only=True, data_only=True)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=f"无法读取 Excel 文件: {exc}")

    try:
        worksheet = workbook.active
        rows = list(worksheet.iter_rows(values_only=True))
    finally:
        workbook.close()

    if len(rows) < 2:
        raise HTTPException(status_code=400, detail="字典文件缺少数据内容")

    header_aliases = {
        "显示值": "label",
        "显示名称": "label",
        "label": "label",
        "编码值": "code",
        "code": "code",
    }

    raw_headers = [_normalize_cell(cell) for cell in rows[0]]
    normalized_headers = [header_aliases.get(item, item) for item in raw_headers]
    required_columns = {"label", "code"}
    if not required_columns.issubset(set(normalized_headers)):
        raise HTTPException(
            status_code=400,
            detail="Excel 列头不符合规范，需要包含“显示值”和“编码值”两列",
        )

    values: list[dict[str, str]] = []
    seen_labels: set[str] = set()
    seen_codes: set[str] = set()

    for row in rows[1:]:
        item = {
            normalized_headers[index]: _normalize_cell(value)
            for index, value in enumerate(row[: len(normalized_headers)])
        }
        label = item.get("label", "")
        code = item.get("code", "")
        if not label and not code:
            continue
        if label in seen_labels or code in seen_codes:
            continue
        seen_labels.add(label)
        seen_codes.add(code)
        values.append({"label": label, "code": code})

    normalized_values = _validate_values(values)
    dictionary = DataDictionary(
        name=os.path.splitext(os.path.basename(filename))[0],
        group_name="excel-import",
        source="excel",
        source_config={
            "filename": filename,
            "imported_at": datetime.now(timezone.utc).isoformat(),
        },
        version="1.0.0",
        fields=normalized_values,
    )
    db.add(dictionary)
    db.commit()
    db.refresh(dictionary)
    return dictionary


@router.get("", response_model=list[DictionaryResponse])
def list_dictionaries(
    group_name: Optional[str] = Query(None, description="按分组筛选"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    db: Session = Depends(get_db),
):
    query = db.query(DataDictionary)
    if group_name:
        query = query.filter(DataDictionary.group_name == group_name)

    offset = (page - 1) * page_size
    return query.order_by(DataDictionary.updated_at.desc()).offset(offset).limit(page_size).all()


@router.get("/meta/groups")
def list_groups(db: Session = Depends(get_db)):
    from sqlalchemy import func

    groups = (
        db.query(DataDictionary.group_name, func.count(DataDictionary.id))
        .group_by(DataDictionary.group_name)
        .all()
    )
    return [{"group_name": group_name, "count": count} for group_name, count in groups]


@router.get("/{dict_id}", response_model=DictionaryResponse)
def get_dictionary(dict_id: int, db: Session = Depends(get_db)):
    return _get_dictionary_or_404(dict_id, db)


@router.put("/{dict_id}", response_model=DictionaryResponse)
def update_dictionary(dict_id: int, body: DictionaryCreate, db: Session = Depends(get_db)):
    dictionary = _get_dictionary_or_404(dict_id, db)

    dictionary.name = body.name.strip()
    dictionary.group_name = (body.group_name or "default").strip() or "default"
    dictionary.source = body.source
    dictionary.source_config = body.source_config
    dictionary.version = body.version
    dictionary.fields = _validate_values([item.model_dump() for item in body.values])

    db.commit()
    db.refresh(dictionary)
    return dictionary


@router.delete("/{dict_id}", status_code=204)
def delete_dictionary(dict_id: int, db: Session = Depends(get_db)):
    dictionary = _get_dictionary_or_404(dict_id, db)
    db.delete(dictionary)
    db.commit()


@router.get("/{dict_id}/values")
def get_dictionary_values(dict_id: int, db: Session = Depends(get_db)):
    dictionary = _get_dictionary_or_404(dict_id, db)
    values = _extract_values(dictionary.fields)
    mapping = {item["label"]: item["code"] for item in values}
    return {"dict_id": dict_id, "values": values, "mapping": mapping}
