"""
CertificateNoPlugin - 通用证件编号校验
非空 + 长度/格式可选校验
"""
import re
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class CertificateNoPlugin(BasePlugin):
    """通用证件编号校验（非空 + 长度/格式可选）"""

    @property
    def name(self) -> str:
        return "certificate_no"

    @property
    def description(self) -> str:
        return "通用证件编号校验（非空 + 长度/格式可选）"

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
                "min_length": {
                    "type": "integer",
                    "description": "最小长度",
                    "default": 1
                },
                "max_length": {
                    "type": "integer",
                    "description": "最大长度，0表示不限",
                    "default": 0
                },
                "exact_length": {
                    "type": "integer",
                    "description": "精确长度，0表示不限",
                    "default": 0
                },
                "pattern": {
                    "type": "string",
                    "description": "自定义正则表达式（可选）"
                },
                "allowed_chars": {
                    "type": "string",
                    "enum": ["any", "alphanumeric", "numeric", "alpha", "uppercase_alphanumeric"],
                    "description": "允许的字符类型",
                    "default": "any"
                },
                "trim": {
                    "type": "boolean",
                    "description": "是否去除首尾空白",
                    "default": True
                }
            }
        }

    def _check_chars(self, value: str, allowed: str) -> bool:
        """检查字符类型"""
        if allowed == "any":
            return True
        elif allowed == "alphanumeric":
            return value.isalnum()
        elif allowed == "numeric":
            return value.isdigit()
        elif allowed == "alpha":
            return value.isalpha()
        elif allowed == "uppercase_alphanumeric":
            return value.isalnum() and value.upper() == value
        return True

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验证件编号"""
        if not isinstance(value, str):
            value = str(value)

        # 去空白选项
        trim = config.get_param("trim", True)
        if trim:
            value = value.strip()

        # 非空校验
        if not value:
            return ValidateResult.FAIL

        # 精确长度校验
        exact_length = config.get_param("exact_length", 0)
        if exact_length > 0 and len(value) != exact_length:
            return ValidateResult.FAIL

        # 长度范围校验
        min_length = config.get_param("min_length", 1)
        max_length = config.get_param("max_length", 0)
        if len(value) < min_length:
            return ValidateResult.FAIL
        if max_length > 0 and len(value) > max_length:
            return ValidateResult.FAIL

        # 字符类型校验
        allowed_chars = config.get_param("allowed_chars", "any")
        if not self._check_chars(value, allowed_chars):
            return ValidateResult.FAIL

        # 自定义正则校验
        pattern_str = config.get_param("pattern")
        if pattern_str:
            try:
                if not re.match(pattern_str, value):
                    return ValidateResult.FAIL
            except re.error:
                return ValidateResult.FAIL

        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化证件编号"""
        if not isinstance(value, str):
            value = str(value)

        trim = config.get_param("trim", True)
        if trim:
            value = value.strip()

        # 去除内部多余空白
        value = re.sub(r'\s+', ' ', value)

        return value
