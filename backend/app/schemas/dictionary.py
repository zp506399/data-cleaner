from pydantic import BaseModel
from typing import Optional, Any
from datetime import datetime


class DictionaryCreate(BaseModel):
    name: str
    group_name: str = "default"
    source: str = "manual"
    source_config: Optional[dict] = None
    version: str = "1.0.0"
    fields: list[dict] = []


class DictionaryResponse(BaseModel):
    id: int
    name: str
    group_name: str
    source: str
    source_config: Optional[dict] = None
    version: str
    fields: list[dict]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
