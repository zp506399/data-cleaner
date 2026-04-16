"""
DataScrub 插件注册中心
管理插件的注册、发现、查询和卸载
"""
import importlib
import logging
import os
from typing import Dict, List, Optional, Type

from .base import BasePlugin

logger = logging.getLogger(__name__)


class PluginRegistry:
    """插件注册中心 — 管理所有插件的注册与发现"""

    def __init__(self):
        self._plugins: Dict[str, BasePlugin] = {}

    def register(self, plugin: BasePlugin) -> None:
        """
        注册插件

        Args:
            plugin: 插件实例

        Raises:
            ValueError: 插件名已存在
        """
        if plugin.name in self._plugins:
            existing = self._plugins[plugin.name]
            if existing.version == plugin.version and type(existing) is type(plugin):
                logger.debug(f"插件 {plugin.name} 已注册，跳过重复注册")
                return
            logger.warning(
                f"插件 {plugin.name} 已存在(v{existing.version})，"
                f"将被覆盖为 v{plugin.version}"
            )
        self._plugins[plugin.name] = plugin
        logger.info(f"插件注册成功: {plugin.name} v{plugin.version}")

    def unregister(self, name: str) -> bool:
        """
        卸载插件

        Args:
            name: 插件名

        Returns:
            是否成功卸载
        """
        if name in self._plugins:
            del self._plugins[name]
            logger.info(f"插件已卸载: {name}")
            return True
        logger.warning(f"插件未找到: {name}")
        return False

    def get(self, name: str) -> Optional[BasePlugin]:
        """
        获取插件

        Args:
            name: 插件名

        Returns:
            插件实例，不存在则返回 None
        """
        return self._plugins.get(name)

    def list_all(self) -> List[BasePlugin]:
        """获取所有已注册插件"""
        return list(self._plugins.values())

    def list_names(self) -> List[str]:
        """获取所有已注册插件名"""
        return list(self._plugins.keys())

    def exists(self, name: str) -> bool:
        """检查插件是否已注册"""
        return name in self._plugins

    def count(self) -> int:
        """已注册插件数量"""
        return len(self._plugins)

    def clear(self) -> None:
        """清空所有已注册插件"""
        self._plugins.clear()
        logger.info("所有插件已清空")

    def auto_discover(self, plugin_dir: str) -> int:
        """
        自动扫描目录，发现并注册插件

        Args:
            plugin_dir: 插件目录路径

        Returns:
            新注册的插件数量
        """
        if not os.path.isdir(plugin_dir):
            logger.warning(f"插件目录不存在: {plugin_dir}")
            return 0

        count = 0
        for filename in sorted(os.listdir(plugin_dir)):
            if filename.endswith('.py') and not filename.startswith('_'):
                module_name = filename[:-3]
                try:
                    # 动态导入模块
                    module = importlib.import_module(
                        f"app.plugins.builtins.{module_name}"
                    )
                    # 扫描模块中的插件类
                    for attr_name in dir(module):
                        attr = getattr(module, attr_name)
                        if (
                            isinstance(attr, type)
                            and issubclass(attr, BasePlugin)
                            and attr is not BasePlugin
                        ):
                            try:
                                plugin = attr()
                                if plugin.name not in self._plugins:
                                    self.register(plugin)
                                    count += 1
                            except Exception as e:
                                logger.error(
                                    f"插件实例化失败: {module_name}.{attr_name}: {e}"
                                )
                except Exception as e:
                    logger.error(f"插件模块加载失败: {module_name}: {e}")

        logger.info(f"自动发现完成，新注册 {count} 个插件")
        return count


# 全局注册中心单例
_registry: Optional[PluginRegistry] = None


def get_registry() -> PluginRegistry:
    """获取全局插件注册中心单例"""
    global _registry
    if _registry is None:
        _registry = PluginRegistry()
    return _registry
