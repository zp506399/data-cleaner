from pydantic import BaseModel
from typing import Any


class PluginInfo(BaseModel):
    name: str
    description: str
    version: str
    author: str = ""
    params_schema: dict = {}


class PluginListResponse(BaseModel):
    plugins: list[PluginInfo]
