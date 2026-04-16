from pydantic import BaseModel, Field
from typing import Optional, Any, Literal
from datetime import datetime


class TaskCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200, description="任务名称")
    source_type: Literal["excel", "csv", "database"] = Field(..., description="数据源类型")
    source_config: dict = Field(default_factory=dict)
    template_id: Optional[int] = None


class TaskUpdate(BaseModel):
    """任务更新 Schema（独立于 TaskCreate，限制可修改字段）"""
    name: Optional[str] = Field(None, min_length=1, max_length=200, description="任务名称")
    source_config: Optional[dict] = None
    template_id: Optional[int] = None


class TaskResponse(BaseModel):
    id: int
    name: str
    source_type: str
    source_config: dict
    status: str
    template_id: Optional[int] = None
    result_summary: Optional[dict] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class TaskStatusUpdate(BaseModel):
    status: Literal["draft", "running", "completed", "failed"] | None = None
    result_summary: Optional[dict] = None
