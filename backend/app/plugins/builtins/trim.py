"""
TrimPlugin - 去除字符串首尾空白
"""
from typing import Any
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class TrimPlugin(BasePlugin):
    """去除字符串首尾空白字符"""

    @property
    def name(self) -> str:
        return "trim"

    @property
    def description(self) -> str:
        return "去除字符串首尾空白字符"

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
                "chars": {
                    "type": "string",
                    "description": "指定要去除的字符集，默认为空白字符",
                    "default": None
                }
            }
        }

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """非字符串类型也可处理，始终 PASS"""
        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """去除首尾空白"""
        if not isinstance(value, str):
            # 非字符串转为字符串后 trim
            value = str(value)
        chars = config.get_param("chars")
        if chars:
            return value.strip(chars)
        return value.strip()
