from datetime import datetime
from typing import Optional

from pydantic import BaseModel, ConfigDict, Field


class DictionaryValue(BaseModel):
    label: str
    code: str


class DictionaryCreate(BaseModel):
    name: str
    group_name: str = "default"
    source: str = "manual"
    source_config: Optional[dict] = None
    version: str = "1.0.0"
    values: list[DictionaryValue] = Field(default_factory=list)


class DictionaryResponse(BaseModel):
    id: int
    name: str
    group_name: str
    source: str
    source_config: Optional[dict] = None
    version: str
    values: list[DictionaryValue]
    created_at: datetime
    updated_at: datetime

    model_config = ConfigDict(from_attributes=True)
