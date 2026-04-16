"""
RegexPlugin - 自定义正则表达式校验
用户传入 pattern 进行校验
"""
import re
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class RegexPlugin(BasePlugin):
    """自定义正则表达式校验（用户传入 pattern）"""

    @property
    def name(self) -> str:
        return "regex"

    @property
    def description(self) -> str:
        return "自定义正则表达式校验（用户传入 pattern）"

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
                "pattern": {
                    "type": "string",
                    "description": "正则表达式模式"
                },
                "flags": {
                    "type": "array",
                    "items": {"type": "string", "enum": ["IGNORECASE", "MULTILINE", "DOTALL"]},
                    "description": "正则标志列表",
                    "default": []
                },
                "extract_group": {
                    "type": "integer",
                    "description": "提取匹配的第几个分组，-1表示返回整个匹配，默认-1",
                    "default": -1
                },
                "replacement": {
                    "type": "string",
                    "description": "替换匹配内容的替换文本（可选，设置后process执行替换）"
                }
            },
            "required": ["pattern"]
        }

    def _compile_pattern(self, config: PluginConfig) -> Optional[re.Pattern]:
        """编译正则表达式"""
        pattern_str = config.get_param("pattern")
        if not pattern_str:
            return None

        flag_list = config.get_param("flags", [])
        flags = 0
        flag_map = {
            "IGNORECASE": re.IGNORECASE,
            "MULTILINE": re.MULTILINE,
            "DOTALL": re.DOTALL,
        }
        for f in flag_list:
            if f in flag_map:
                flags |= flag_map[f]

        try:
            return re.compile(pattern_str, flags)
        except re.error:
            return None

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验值是否匹配正则表达式"""
        pattern = self._compile_pattern(config)
        if pattern is None:
            return ValidateResult.FAIL

        if not isinstance(value, str):
            value = str(value)

        if pattern.search(value):
            return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """提取匹配内容或执行替换"""
        pattern = self._compile_pattern(config)
        if pattern is None:
            return value

        if not isinstance(value, str):
            value = str(value)

        replacement = config.get_param("replacement")

        if replacement is not None:
            # 替换模式
            return pattern.sub(replacement, value)

        # 提取模式
        match = pattern.search(value)
        if match:
            extract_group = config.get_param("extract_group", -1)
            if extract_group >= 0:
                try:
                    group_val = match.group(extract_group)
                    return group_val if group_val is not None else match.group(0)
                except IndexError:
                    return match.group(0)
            return match.group(0)

        return value
