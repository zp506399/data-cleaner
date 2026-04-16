from pydantic import BaseModel
from typing import Optional


class PipelineExecuteRequest(BaseModel):
    task_id: int


class PipelineStatusResponse(BaseModel):
    task_id: int
    status: str
    progress: int
    current_stage: Optional[str] = None
    summary: Optional[dict] = None
