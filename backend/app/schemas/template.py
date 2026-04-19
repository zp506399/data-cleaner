from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field


class TemplateCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    description: str = ""
    config: dict[str, Any] = Field(default_factory=dict)


class TemplateUpdate(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=200)
    description: str | None = None
    config: dict[str, Any] | None = None


class TemplateApplyRequest(BaseModel):
    task_id: int


class TemplateApplyPreviewResponse(BaseModel):
    template_id: int
    template_name: str
    task_id: int
    matched_headers: list[str] = Field(default_factory=list)
    missing_in_source: list[str] = Field(default_factory=list)
    new_in_source: list[str] = Field(default_factory=list)
    applied_common_fields: list[dict[str, Any]] = Field(default_factory=list)
    applied_id_strategies: list[dict[str, Any]] = Field(default_factory=list)


class TemplateApplyResponse(BaseModel):
    template_id: int
    template_name: str
    task_id: int
    applied_mappings: int
    applied_common_fields: int
    applied_id_strategies: int


class TemplateResponse(BaseModel):
    id: int
    name: str
    description: str
    config: dict[str, Any]
    created_at: datetime
    updated_at: datetime
