"""
EmptyCheckPlugin - 检查值是否为空/空字符串/仅空白
"""
from typing import Any
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class EmptyCheckPlugin(BasePlugin):
    """检查值是否为空、空字符串或仅包含空白字符"""

    @property
    def name(self) -> str:
        return "empty_check"

    @property
    def description(self) -> str:
        return "检查值是否为空、空字符串或仅包含空白字符"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def author(self) -> str:
        return "DataScrub"

    @property
    def params_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "treat_zero_as_empty": {
                    "type": "boolean",
                    "description": "是否将0视为空值",
                    "default": False
                },
                "treat_false_as_empty": {
                    "type": "boolean",
                    "description": "是否将False视为空值",
                    "default": False
                }
            }
        }

    def _is_empty(self, value: Any, config: PluginConfig) -> bool:
        """判断值是否为空"""
        if value is None:
            return True
        if isinstance(value, str):
            return value.strip() == ""
        if isinstance(value, bool):
            if config.get_param("treat_false_as_empty", False) and not value:
                return True
            return False
        if isinstance(value, (list, dict)):
            return len(value) == 0
        if isinstance(value, (int, float)):
            if config.get_param("treat_zero_as_empty", False) and value == 0:
                return True
            return False
        return False

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验值是否为空"""
        if self._is_empty(value, config):
            return ValidateResult.FAIL
        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """非空值原样返回（trim 后可选）"""
        if isinstance(value, str):
            return value.strip()
        return value
