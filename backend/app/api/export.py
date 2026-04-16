"""
DataScrub 导出 API
清洗数据导出与报告下载
"""
import os
import logging
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask
from ..services.export import ExportService
from ..schemas.export import ExportResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/export", tags=["数据导出"])


# ------------------------------------------------------------------
# 导出清洗数据
# ------------------------------------------------------------------

@router.post("/data/{task_id}", response_model=ExportResponse)
def export_data(
    task_id: int,
    filename: Optional[str] = Query(None, description="自定义文件名"),
    db: Session = Depends(get_db),
):
    """导出清洗后的数据为 Excel 文件"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed":
        raise HTTPException(status_code=400, detail="清洗尚未完成，无法导出")

    summary = task.result_summary or {}
    # 从 result_summary 中提取数据（如果有的话）
    # 由于数据量可能较大，实际数据存储在文件中
    data_file = summary.get("export_file")
    if not data_file or not os.path.exists(data_file):
        raise HTTPException(status_code=400, detail="导出文件不存在，请重新执行清洗")

    return ExportResponse(task_id=task_id, data_file=data_file)


# ------------------------------------------------------------------
# 导出清洗报告
# ------------------------------------------------------------------

@router.post("/report/{task_id}", response_model=ExportResponse)
def export_report(
    task_id: int,
    filename: Optional[str] = Query(None, description="自定义文件名"),
    db: Session = Depends(get_db),
):
    """导出清洗报告"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status != "completed":
        raise HTTPException(status_code=400, detail="清洗尚未完成，无法导出报告")

    summary = task.result_summary or {}
    total = summary.get("total", 0)
    valid = summary.get("valid_count", 0)
    discarded = summary.get("discarded_count", 0)
    field_stats = summary.get("field_nullified", {})

    # 构建字段统计
    field_stats_list = []
    for field_name, nullified_count in field_stats.items():
        field_stats_list.append({
            "field": field_name,
            "total": total,
            "pass": total - nullified_count,
            "fail": nullified_count,
            "skip": 0,
            "nullify": nullified_count,
            "discard": 0,
        })

    # 从弃用数据构建异常明细
    error_details = summary.get("discarded_data", [])
    if isinstance(error_details, list):
        error_details = error_details[:1000]  # 限制行数
    else:
        error_details = []

    try:
        export_service = ExportService()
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
    except Exception as e:
        logger.error(f"导出报告失败: {e}")
        raise HTTPException(status_code=500, detail=f"导出报告失败: {e}")

    return ExportResponse(task_id=task_id, report_file=report_file)


# ------------------------------------------------------------------
# 下载导出文件
# ------------------------------------------------------------------

@router.get("/download")
def download_file(
    file_path: str = Query(..., description="文件路径"),
):
    """下载导出文件"""
    if not os.path.exists(file_path):
        raise HTTPException(status_code=404, detail="文件不存在")

    # 安全检查：防止路径遍历攻击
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
    return FileResponse(
        path=file_path,
        filename=filename,
        media_type=media_type,
    )
