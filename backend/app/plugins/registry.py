"""
DataScrub 插件注册中心
"""

import importlib
import logging
import os
import sys
from typing import Dict, List, Optional

from .base import BasePlugin

logger = logging.getLogger(__name__)


class PluginRegistry:
    def __init__(self):
        self._plugins: Dict[str, BasePlugin] = {}

    def register(self, plugin: BasePlugin) -> None:
        if plugin.name in self._plugins:
            existing = self._plugins[plugin.name]
            if existing.version == plugin.version and type(existing) is type(plugin):
                logger.debug("插件 %s 已注册，跳过重复注册", plugin.name)
                return

        self._plugins[plugin.name] = plugin
        logger.info("插件注册成功: %s v%s", plugin.name, plugin.version)

    def unregister(self, name: str) -> bool:
        if name in self._plugins:
            del self._plugins[name]
            return True
        return False

    def get(self, name: str) -> Optional[BasePlugin]:
        return self._plugins.get(name)

    def list_all(self) -> List[BasePlugin]:
        return list(self._plugins.values())

    def list_names(self) -> List[str]:
        return list(self._plugins.keys())

    def exists(self, name: str) -> bool:
        return name in self._plugins

    def count(self) -> int:
        return len(self._plugins)

    def clear(self) -> None:
        self._plugins.clear()

    def auto_discover(self, plugin_dir: str) -> int:
        if not os.path.isdir(plugin_dir):
            logger.warning("插件目录不存在: %s", plugin_dir)
            return 0

        count = 0
        for filename in sorted(os.listdir(plugin_dir)):
            if not filename.endswith(".py") or filename.startswith("_"):
                continue

            module_name = filename[:-3]
            full_module_name = f"app.plugins.builtins.{module_name}"
            try:
                if full_module_name in sys.modules:
                    module = importlib.reload(sys.modules[full_module_name])
                else:
                    module = importlib.import_module(full_module_name)

                for attr_name in dir(module):
                    attr = getattr(module, attr_name)
                    if (
                        isinstance(attr, type)
                        and issubclass(attr, BasePlugin)
                        and attr is not BasePlugin
                    ):
                        plugin = attr()
                        if plugin.name not in self._plugins:
                            self.register(plugin)
                            count += 1
            except Exception as exc:
                logger.error("插件模块加载失败: %s: %s", module_name, exc)

        return count


_registry: Optional[PluginRegistry] = None


def get_registry() -> PluginRegistry:
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry
