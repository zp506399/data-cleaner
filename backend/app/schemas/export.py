from pydantic import BaseModel
from typing import Optional


class ExportResponse(BaseModel):
    task_id: int
    data_file: Optional[str] = None
    report_file: Optional[str] = None
