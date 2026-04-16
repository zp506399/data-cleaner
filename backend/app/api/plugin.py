"""
DataScrub 插件 API
"""

import importlib
import os
import shutil
import zipfile
from typing import Any, Dict

from fastapi import APIRouter, File, HTTPException, UploadFile

from ..config import PLUGIN_DIR
from ..plugins.base import PluginConfig
from ..plugins.manager import get_plugin_manager
from ..schemas.plugin import PluginInfo, PluginListResponse

router = APIRouter(prefix="/api/plugins", tags=["插件管理"])


def _ensure_manager():
    manager = get_plugin_manager()
    if manager.registry.count() == 0:
        manager.initialize()
    return manager


def _reload_manager():
    importlib.invalidate_caches()
    manager = get_plugin_manager()
    manager.registry.clear()
    manager.initialize()
    return manager


@router.get("", response_model=PluginListResponse)
def list_plugins():
    manager = _ensure_manager()
    plugins = manager.list_plugins()
    return PluginListResponse(plugins=[PluginInfo(**item) for item in plugins])


@router.post("/upload")
def upload_plugin(file: UploadFile = File(...)):
    filename = file.filename or "plugin.py"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".py", ".zip"):
        raise HTTPException(status_code=400, detail="仅支持 .py 或 .zip 插件文件")

    os.makedirs(PLUGIN_DIR, exist_ok=True)
    saved_files: list[str] = []

    if ext == ".py":
        target_path = os.path.join(str(PLUGIN_DIR), os.path.basename(filename))
        with open(target_path, "wb") as output:
            shutil.copyfileobj(file.file, output)
        saved_files.append(os.path.basename(target_path))
    else:
        try:
            with zipfile.ZipFile(file.file) as archive:
                python_members = [
                    member
                    for member in archive.namelist()
                    if member.endswith(".py") and not os.path.basename(member).startswith("_")
                ]
                if not python_members:
                    raise HTTPException(status_code=400, detail="压缩包内未找到可加载的 .py 插件文件")

                for member in python_members:
                    target_path = os.path.join(str(PLUGIN_DIR), os.path.basename(member))
                    with archive.open(member) as source, open(target_path, "wb") as output:
                        shutil.copyfileobj(source, output)
                    saved_files.append(os.path.basename(target_path))
        except HTTPException:
            raise
        except Exception as exc:
            raise HTTPException(status_code=400, detail=f"插件压缩包解析失败: {exc}")

    manager = _reload_manager()
    return {
        "message": "插件上传成功",
        "saved_files": saved_files,
        "plugin_count": manager.registry.count(),
    }


@router.get("/{plugin_name}", response_model=PluginInfo)
def get_plugin(plugin_name: str):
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


@router.post("/{plugin_name}/validate-params")
def validate_plugin_params(plugin_name: str, params: Dict[str, Any]):
    manager = _ensure_manager()
    errors = manager.validate_plugin_params(plugin_name, params)
    return {
        "plugin_name": plugin_name,
        "params": params,
        "valid": len(errors) == 0,
        "errors": errors,
    }


@router.post("/{plugin_name}/try-run")
def try_run_plugin(plugin_name: str, body: Dict[str, Any]):
    manager = _ensure_manager()
    plugin = manager.get_plugin(plugin_name)
    if not plugin:
        raise HTTPException(status_code=404, detail=f"插件不存在: {plugin_name}")

    value = body.get("value")
    params = body.get("params", {})
    config = PluginConfig(is_required=False, fail_action="nullify", params=params)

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
    except Exception as exc:
        return {
            "plugin_name": plugin_name,
            "input_value": value,
            "output_value": None,
            "result": "error",
            "message": str(exc),
            "original_value": value,
        }
