"""
DataScrub 任务管理 API
任务的 CRUD 及状态管理
"""
import logging
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask
from ..schemas.task import TaskCreate, TaskResponse, TaskStatusUpdate

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/tasks", tags=["任务管理"])


# ------------------------------------------------------------------
# 创建任务
# ------------------------------------------------------------------

@router.post("", response_model=TaskResponse, status_code=201)
def create_task(body: TaskCreate, db: Session = Depends(get_db)):
    """创建清洗任务"""
    if body.source_type not in ("excel", "csv", "database"):
        raise HTTPException(status_code=400, detail=f"不支持的数据源类型: {body.source_type}")

    task = CleanTask(
        name=body.name,
        source_type=body.source_type,
        source_config=body.source_config,
        template_id=body.template_id,
    )
    db.add(task)
    db.commit()
    db.refresh(task)
    return task


# ------------------------------------------------------------------
# 任务列表
# ------------------------------------------------------------------

@router.get("", response_model=List[TaskResponse])
def list_tasks(
    status: Optional[str] = Query(None, description="按状态筛选"),
    page: int = Query(1, ge=1, description="页码"),
    page_size: int = Query(20, ge=1, le=100, description="每页条数"),
    db: Session = Depends(get_db),
):
    """获取任务列表"""
    query = db.query(CleanTask)
    if status:
        query = query.filter(CleanTask.status == status)
    query = query.order_by(CleanTask.created_at.desc())
    offset = (page - 1) * page_size
    return query.offset(offset).limit(page_size).all()


# ------------------------------------------------------------------
# 任务详情
# ------------------------------------------------------------------

@router.get("/{task_id}", response_model=TaskResponse)
def get_task(task_id: int, db: Session = Depends(get_db)):
    """获取任务详情"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    return task


# ------------------------------------------------------------------
# 更新任务
# ------------------------------------------------------------------

@router.put("/{task_id}", response_model=TaskResponse)
def update_task(task_id: int, body: TaskCreate, db: Session = Depends(get_db)):
    """更新任务配置"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status == "running":
        raise HTTPException(status_code=400, detail="任务执行中，不可修改")

    task.name = body.name
    task.source_type = body.source_type
    task.source_config = body.source_config
    task.template_id = body.template_id
    db.commit()
    db.refresh(task)
    return task


# ------------------------------------------------------------------
# 更新任务状态
# ------------------------------------------------------------------

@router.patch("/{task_id}/status", response_model=TaskResponse)
def update_task_status(task_id: int, body: TaskStatusUpdate, db: Session = Depends(get_db)):
    """更新任务状态"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    valid_transitions = {
        "draft": ["running"],
        "running": ["completed", "failed"],
        "completed": ["draft"],
        "failed": ["draft"],
    }
    if body.status:
        allowed = valid_transitions.get(task.status, [])
        if body.status not in allowed:
            raise HTTPException(
                status_code=400,
                detail=f"不允许的状态变更: {task.status} → {body.status}",
            )
        task.status = body.status

    if body.result_summary is not None:
        task.result_summary = body.result_summary

    db.commit()
    db.refresh(task)
    return task


# ------------------------------------------------------------------
# 删除任务
# ------------------------------------------------------------------

@router.delete("/{task_id}", status_code=204)
def delete_task(task_id: int, db: Session = Depends(get_db)):
    """删除任务（及其关联的字段映射和插件绑定）"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if task.status == "running":
        raise HTTPException(status_code=400, detail="任务执行中，不可删除")
    db.delete(task)
    db.commit()
