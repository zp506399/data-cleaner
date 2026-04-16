"""
DataScrub 导出 API
"""

import os
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask
from ..schemas.export import ExportResponse
from ..services.export import ExportService

router = APIRouter(prefix="/api/export", tags=["数据导出"])


@router.post("/data/{task_id}", response_model=ExportResponse)
def export_data(
    task_id: int,
    filename: Optional[str] = Query(None, description="自定义文件名"),
    db: Session = Depends(get_db),
):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed":
        raise HTTPException(status_code=400, detail="清洗尚未完成，无法导出")

    summary = task.result_summary or {}
    data_file = summary.get("export_file")
    if not data_file:
        export_stage = summary.get("stage_results", {}).get("数据导出", {})
        if isinstance(export_stage, dict):
            data_file = export_stage.get("details", {}).get("output_file")

    if not data_file or not os.path.exists(data_file):
        raise HTTPException(status_code=400, detail="导出文件不存在，请重新执行清洗")

    return ExportResponse(task_id=task_id, data_file=data_file)


@router.post("/report/{task_id}", response_model=ExportResponse)
def export_report(
    task_id: int,
    filename: Optional[str] = Query(None, description="自定义文件名"),
    db: Session = Depends(get_db),
):
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed":
        raise HTTPException(status_code=400, detail="清洗尚未完成，无法导出报告")

    summary = task.result_summary or {}
    total = summary.get("total", 0)
    valid = summary.get("valid_count", 0)
    discarded = summary.get("discarded_count", 0)
    field_nullified = summary.get("field_nullified", {})

    # 统计各字段丢弃数量
    discarded_data = summary.get("discarded_data", [])
    field_discard_count = {}
    for item in discarded_data:
        field = item.get("failed_field", "")
        if field:
            field_discard_count[field] = field_discard_count.get(field, 0) + 1

    # 合并所有字段（置空 + 丢弃）
    all_fields = set(field_nullified.keys()) | set(field_discard_count.keys())
    field_stats_list = []
    for field_name in all_fields:
        nullify_count = field_nullified.get(field_name, 0)
        discard_count = field_discard_count.get(field_name, 0)
        fail_count = nullify_count + discard_count
        field_stats_list.append(
            {
                "field": field_name,
                "total": total,
                "pass": total - fail_count,
                "fail": fail_count,
                "skip": 0,
                "nullify": nullify_count,
                "discard": discard_count,
            }
        )

    # 转换 discarded_data 格式为 error_details 格式
    error_details = []
    if isinstance(discarded_data, list):
        for item in discarded_data[:1000]:  # 限制最多 1000 条
            row_data = item.get("row_data", {})
            # 尝试从 row_data 中获取行号
            row_num = row_data.get("序号", row_data.get("id", ""))
            error_details.append({
                "row": row_num,
                "field": item.get("failed_field", ""),
                "original_value": str(row_data.get(item.get("failed_field", ""), "")),
                "plugin": "",
                "message": item.get("reason", ""),
            })

    export_service = ExportService()
    try:
        report_file = export_service.export_report(
            task_id=task_id,
            task_name=task.name,
            total_rows=total,
            success_rows=valid,
            fail_rows=discarded,
            skip_rows=0,
            field_stats=field_stats_list,
            error_details=error_details,
            filename=filename,
        )
    except Exception as exc:
        raise HTTPException(status_code=500, detail=f"导出报告失败: {exc}")

    return ExportResponse(task_id=task_id, report_file=report_file)


@router.get("/download")
def download_file(file_path: str = Query(..., description="文件路径")):
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    from ..config import EXPORT_DIR

    abs_path = os.path.abspath(file_path)
    abs_export = os.path.abspath(str(EXPORT_DIR))
    if not abs_path.startswith(abs_export):
        raise HTTPException(status_code=403, detail="无权访问该文件")

    filename = os.path.basename(file_path)
    media_type = (
        "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
        if filename.endswith(".xlsx")
        else "text/csv"
    )
    return FileResponse(path=file_path, filename=filename, media_type=media_type)
