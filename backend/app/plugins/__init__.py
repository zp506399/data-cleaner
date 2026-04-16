"""
DataScrub 插件系统

提供插件基类、注册中心和管理器。
"""
from .base import (
    BasePlugin,
    PluginConfig,
    PluginOutput,
    ValidateResult,
    FailAction,
)
from .registry import PluginRegistry, get_registry
from .manager import PluginManager, get_plugin_manager

__all__ = [
    "BasePlugin",
    "PluginConfig",
    "PluginOutput",
    "ValidateResult",
    "FailAction",
    "PluginRegistry",
    "get_registry",
    "PluginManager",
    "get_plugin_manager",
]
