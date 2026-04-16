"""
DataScrub 插件 API
插件列表、参数验证、插件试运行
"""
import logging
from typing import Any, Dict

from fastapi import APIRouter, Depends, HTTPException

from ..plugins.manager import get_plugin_manager
from ..plugins.base import PluginConfig
from ..schemas.plugin import PluginInfo, PluginListResponse

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/plugins", tags=["插件管理"])


# ------------------------------------------------------------------
# 获取插件管理器（确保已初始化）
# ------------------------------------------------------------------

def _ensure_manager():
    manager = get_plugin_manager()
    if manager.registry.count() == 0:
        manager.initialize()
    return manager


# ------------------------------------------------------------------
# 获取所有插件列表
# ------------------------------------------------------------------

@router.get("", response_model=PluginListResponse)
def list_plugins():
    """获取所有已注册插件的信息"""
    manager = _ensure_manager()
    plugins = manager.list_plugins()
    return PluginListResponse(plugins=[PluginInfo(**p) for p in plugins])


# ------------------------------------------------------------------
# 获取单个插件信息
# ------------------------------------------------------------------

@router.get("/{plugin_name}", response_model=PluginInfo)
def get_plugin(plugin_name: str):
    """获取指定插件的详细信息"""
    manager = _ensure_manager()
    plugin = manager.get_plugin(plugin_name)
    if not plugin:
        raise HTTPException(status_code=404, detail=f"插件不存在: {plugin_name}")

    return PluginInfo(
        name=plugin.name,
        description=plugin.description,
        version=plugin.version,
        author=plugin.author,
        params_schema=plugin.params_schema,
    )


# ------------------------------------------------------------------
# 验证插件参数
# ------------------------------------------------------------------

@router.post("/{plugin_name}/validate-params")
def validate_plugin_params(plugin_name: str, params: Dict[str, Any]):
    """验证插件参数是否符合 Schema"""
    manager = _ensure_manager()
    errors = manager.validate_plugin_params(plugin_name, params)
    return {
        "plugin_name": plugin_name,
        "params": params,
        "valid": len(errors) == 0,
        "errors": errors,
    }


# ------------------------------------------------------------------
# 插件试运行（单值）
# ------------------------------------------------------------------

@router.post("/{plugin_name}/try-run")
def try_run_plugin(plugin_name: str, body: Dict[str, Any]):
    """试运行插件，对单个值执行 validate + process

    请求体:
        value: 输入值
        params: 插件参数 (dict)
    """
    manager = _ensure_manager()
    plugin = manager.get_plugin(plugin_name)
    if not plugin:
        raise HTTPException(status_code=404, detail=f"插件不存在: {plugin_name}")

    value = body.get("value")
    params = body.get("params", {})

    config = PluginConfig(
        is_required=False,
        fail_action="nullify",
        params=params,
    )

    try:
        output = plugin.execute(value, config)
        return {
            "plugin_name": plugin_name,
            "input_value": value,
            "output_value": output.value,
            "result": output.result.value if hasattr(output.result, "value") else str(output.result),
            "message": output.message,
            "original_value": output.original_value,
        }
    except Exception as e:
        return {
            "plugin_name": plugin_name,
            "input_value": value,
            "output_value": None,
            "result": "error",
            "message": str(e),
            "original_value": value,
        }
