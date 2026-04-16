"""
DataScrub 清洗流水线 API
启动清洗、查询进度、获取结果
"""
import logging
from typing import Optional

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask
from ..services.pipeline.engine import PipelineEngine
from ..schemas.pipeline import PipelineExecuteRequest, PipelineStatusResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/pipeline", tags=["清洗流水线"])


# ------------------------------------------------------------------
# 启动清洗任务
# ------------------------------------------------------------------

@router.post("/execute")
def execute_pipeline(
    body: PipelineExecuteRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """启动清洗流水线（异步执行）"""
    task = db.query(CleanTask).filter(CleanTask.id == body.task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status == "running":
        raise HTTPException(status_code=400, detail="任务已在执行中")
    if task.status not in ("draft", "completed", "failed"):
        raise HTTPException(status_code=400, detail=f"任务状态 {task.status} 不允许启动清洗")

    # 重置任务状态
    task.status = "running"
    task.result_summary = None
    db.commit()

    # 后台执行清洗
    def run_pipeline():
        from app.database import SessionLocal
        db_bg = SessionLocal()
        try:
            engine = PipelineEngine(body.task_id)
            result = engine.execute()
            logger.info(f"清洗完成: task_id={body.task_id}, valid={result.valid_count}, discarded={result.discarded_count}")
        except Exception as e:
            logger.exception(f"清洗失败: task_id={body.task_id}, error={e}")
            # 确保后台任务崩溃时状态也更新为 failed
            try:
                task_bg = db_bg.query(CleanTask).filter(CleanTask.id == body.task_id).first()
                if task_bg and task_bg.status == "running":
                    task_bg.status = "failed"
                    task_bg.result_summary = {"error": str(e)}
                    db_bg.commit()
            except Exception:
                logger.exception(f"更新失败状态异常: task_id={body.task_id}")
        finally:
            db_bg.close()

    background_tasks.add_task(run_pipeline)

    return {"task_id": body.task_id, "status": "running", "message": "清洗任务已启动"}


# ------------------------------------------------------------------
# 同步执行清洗（等待结果，适合小数据量）
# ------------------------------------------------------------------

@router.post("/execute-sync")
def execute_pipeline_sync(body: PipelineExecuteRequest, db: Session = Depends(get_db)):
    """同步执行清洗流水线（等待完成）"""
    task = db.query(CleanTask).filter(CleanTask.id == body.task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status == "running":
        raise HTTPException(status_code=400, detail="任务已在执行中")

    try:
        engine = PipelineEngine(body.task_id)
        result = engine.execute()
    except Exception as e:
        logger.exception(f"清洗失败: task_id={body.task_id}")
        raise HTTPException(status_code=500, detail=f"清洗失败: {e}")

    return {
        "task_id": body.task_id,
        "status": "completed",
        "total": result.total,
        "valid_count": result.valid_count,
        "discarded_count": result.discarded_count,
        "field_nullified": result.field_nullified,
        "stage_results": result.stage_results,
    }


# ------------------------------------------------------------------
# 查询清洗状态
# ------------------------------------------------------------------

@router.get("/status/{task_id}", response_model=PipelineStatusResponse)
def get_pipeline_status(task_id: int, db: Session = Depends(get_db)):
    """查询清洗流水线执行状态"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    source_config = task.source_config or {}
    progress = source_config.get("progress", 0)
    current_stage = source_config.get("current_stage", "")

    return PipelineStatusResponse(
        task_id=task_id,
        status=task.status,
        progress=progress,
        current_stage=current_stage,
        summary=task.result_summary,
    )


# ------------------------------------------------------------------
# 获取清洗结果
# ------------------------------------------------------------------

@router.get("/result/{task_id}")
def get_pipeline_result(task_id: int, db: Session = Depends(get_db)):
    """获取清洗结果摘要"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    if task.status not in ("completed", "failed"):
        raise HTTPException(status_code=400, detail="清洗尚未完成")

    return {
        "task_id": task_id,
        "status": task.status,
        "result_summary": task.result_summary,
    }
