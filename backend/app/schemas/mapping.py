from pydantic import BaseModel, Field


class PluginBindingCreate(BaseModel):
    plugin_name: str
    is_required: bool = False
    fail_action: str = "nullify"
    plugin_params: dict = Field(default_factory=dict)
    sort_order: int = 0


class PluginBindingResponse(BaseModel):
    id: int
    mapping_id: int
    plugin_name: str
    is_required: bool
    fail_action: str
    plugin_params: dict
    sort_order: int

    model_config = {"from_attributes": True}


class MappingCreate(BaseModel):
    task_id: int
    excel_header: str
    db_field: str
    is_core: bool = False
    sort_order: int = 0
    plugins: list[PluginBindingCreate] = Field(default_factory=list)


class MappingUpsert(BaseModel):
    excel_header: str
    db_field: str
    is_core: bool = False
    sort_order: int = 0
    plugins: list[PluginBindingCreate] = Field(default_factory=list)


class MappingResponse(BaseModel):
    id: int
    task_id: int
    excel_header: str
    db_field: str
    is_core: bool
    sort_order: int
    plugin_bindings: list[PluginBindingResponse] = Field(default_factory=list)

    model_config = {"from_attributes": True}


class TaskMappingsReplaceRequest(BaseModel):
    mappings: list[MappingUpsert] = Field(default_factory=list)
