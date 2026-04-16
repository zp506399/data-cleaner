"""
DataScrub 插件管理器
负责插件的初始化、生命周期管理和运行时操作
"""
import logging
from typing import Any, Dict, List, Optional

from .base import BasePlugin, PluginConfig, PluginOutput, ValidateResult, FailAction
from .registry import get_registry

logger = logging.getLogger(__name__)


class PluginManager:
    """插件管理器 — 统一管理插件生命周期和运行时操作"""

    def __init__(self):
        self.registry = get_registry()

    def initialize(self, plugin_dir: Optional[str] = None) -> None:
        """
        初始化插件系统

        Args:
            plugin_dir: 内置插件目录，为空则使用默认路径
        """
        from ..config import PLUGIN_DIR

        dir_path = plugin_dir or str(PLUGIN_DIR)
        logger.info(f"初始化插件系统，扫描目录: {dir_path}")

        count = self.registry.auto_discover(dir_path)
        logger.info(f"插件系统初始化完成，共加载 {self.registry.count()} 个插件")

    def get_plugin(self, name: str) -> Optional[BasePlugin]:
        """获取插件实例"""
        return self.registry.get(name)

    def list_plugins(self) -> List[Dict[str, Any]]:
        """
        列出所有插件信息

        Returns:
            插件信息列表
        """
        plugins = []
        for plugin in self.registry.list_all():
            plugins.append({
                "name": plugin.name,
                "description": plugin.description,
                "version": plugin.version,
                "author": plugin.author,
                "params_schema": plugin.params_schema,
            })
        return plugins

    def execute_plugin(
        self,
        plugin_name: str,
        value: Any,
        config: PluginConfig,
    ) -> PluginOutput:
        """
        执行指定插件

        Args:
            plugin_name: 插件名
            value: 输入值
            config: 插件配置

        Returns:
            PluginOutput: 插件执行输出

        Raises:
            ValueError: 插件不存在
        """
        plugin = self.registry.get(plugin_name)
        if plugin is None:
            raise ValueError(f"插件不存在: {plugin_name}")

        return plugin.execute(value, config)

    def execute_plugins_for_field(
        self,
        plugin_bindings: List[Dict[str, Any]],
        value: Any,
    ) -> PluginOutput:
        """
        对字段值依次执行绑定的多个插件

        Args:
            plugin_bindings: 插件绑定列表，每项包含:
                - plugin_name: 插件名
                - is_required: 是否必填
                - fail_action: 失败动作
                - plugin_params: 插件参数
            value: 输入值

        Returns:
            最后一个插件的输出结果
        """
        current_value = value
        final_output = None
        should_discard = False

        for binding in plugin_bindings:
            plugin_name = binding.get("plugin_name", "")
            # 显式转换 fail_action 为枚举类型，确保类型安全
            raw_fail_action = binding.get("fail_action", "nullify")
            fail_action = FailAction(raw_fail_action) if isinstance(raw_fail_action, str) else raw_fail_action
            config = PluginConfig(
                is_required=binding.get("is_required", False),
                fail_action=fail_action,
                params=binding.get("plugin_params", {}),
            )

            plugin = self.registry.get(plugin_name)
            if plugin is None:
                logger.warning(f"插件未找到: {plugin_name}，跳过")
                continue

            output = plugin.execute(current_value, config)
            final_output = output

            # 处理校验失败
            if output.result == ValidateResult.FAIL:
                if config.fail_action.value == "discard":
                    should_discard = True
                    break
                else:
                    # nullify：置空但继续后续插件
                    current_value = None
                    continue

            # 更新当前值
            current_value = output.value

        # 如果所有绑定都未执行，返回原始值的 SKIP 结果
        if final_output is None:
            return PluginOutput(
                value=value,
                result=ValidateResult.SKIP,
                message="无有效插件绑定",
                original_value=value,
            )

        # 标记整条记录是否需要弃用
        if should_discard:
            final_output = PluginOutput(
                value=None,
                result=ValidateResult.FAIL,
                message="校验失败(discard): 记录被弃用",
                original_value=value,
                should_discard=True,  # 必须设置此字段，否则 engine.py 无法识别丢弃动作
            )

        return final_output

    def validate_plugin_params(
        self,
        plugin_name: str,
        params: Dict[str, Any],
    ) -> List[str]:
        """
        验证插件参数是否符合 Schema

        Args:
            plugin_name: 插件名
            params: 待验证的参数

        Returns:
            错误信息列表，空列表表示验证通过
        """
        plugin = self.registry.get(plugin_name)
        if plugin is None:
            return [f"插件不存在: {plugin_name}"]

        schema = plugin.params_schema
        if not schema:
            return []

        errors = []

        # 检查必填参数
        required = schema.get("required", [])
        for key in required:
            if key not in params:
                errors.append(f"缺少必填参数: {key}")

        # 检查参数类型
        properties = schema.get("properties", {})
        for key, value in params.items():
            if key not in properties:
                errors.append(f"未知参数: {key}")
                continue

            prop_schema = properties[key]
            expected_type = prop_schema.get("type")

            if expected_type == "string" and not isinstance(value, str):
                errors.append(f"参数 {key} 应为字符串类型")
            elif expected_type == "number" and not isinstance(value, (int, float)):
                errors.append(f"参数 {key} 应为数字类型")
            elif expected_type == "boolean" and not isinstance(value, bool):
                errors.append(f"参数 {key} 应为布尔类型")
            elif expected_type == "array" and not isinstance(value, list):
                errors.append(f"参数 {key} 应为数组类型")
            elif expected_type == "integer" and not isinstance(value, int):
                errors.append(f"参数 {key} 应为整数类型")

            # 检查枚举值
            enum_values = prop_schema.get("enum")
            if enum_values and value not in enum_values:
                errors.append(f"参数 {key} 的值 {value} 不在允许范围 {enum_values} 中")

        return errors


# 全局管理器单例
_manager: Optional[PluginManager] = None


def get_plugin_manager() -> PluginManager:
    """获取全局插件管理器单例"""
    global _manager
    if _manager is None:
        _manager = PluginManager()
    return _manager
