"""
DictTransformPlugin - 数据字典转换
显示值→编码值，支持多种匹配模式
"""
from typing import Any, Dict, List, Optional, Union
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class DictTransformPlugin(BasePlugin):
    """数据字典转换（显示值→编码值，支持多种匹配模式）"""

    @property
    def name(self) -> str:
        return "dict_transform"

    @property
    def description(self) -> str:
        return "数据字典转换（显示值→编码值，支持精确/模糊/前缀匹配）"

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
                "mapping": {
                    "type": "object",
                    "description": "映射字典 {显示值: 编码值}",
                },
                "match_mode": {
                    "type": "string",
                    "enum": ["exact", "fuzzy", "prefix"],
                    "description": "匹配模式: exact精确, fuzzy模糊(忽略空白/大小写), prefix前缀",
                    "default": "exact"
                },
                "default_value": {
                    "description": "未匹配时的默认返回值",
                },
                "case_sensitive": {
                    "type": "boolean",
                    "description": "是否区分大小写(仅exact模式)",
                    "default": True
                }
            },
            "required": ["mapping"]
        }

    def _build_normalized_map(self, mapping: Dict[str, Any]) -> Dict[str, Any]:
        """构建标准化后的映射字典（小写+去空白）"""
        result = {}
        for key, val in mapping.items():
            normalized_key = key.strip().lower().replace(" ", "")
            result[normalized_key] = val
        return result

    def _match_exact(self, value: str, mapping: Dict[str, Any],
                      case_sensitive: bool = True) -> Optional[Any]:
        """精确匹配"""
        if case_sensitive:
            return mapping.get(value)
        lower_map = {k.lower(): v for k, v in mapping.items()}
        return lower_map.get(value.lower())

    def _match_fuzzy(self, value: str, mapping: Dict[str, Any]) -> Optional[Any]:
        """模糊匹配（忽略空白和大小写）"""
        normalized_map = self._build_normalized_map(mapping)
        normalized_value = value.strip().lower().replace(" ", "")
        return normalized_map.get(normalized_value)

    def _match_prefix(self, value: str, mapping: Dict[str, Any]) -> Optional[Any]:
        """前缀匹配（值的起始部分匹配键）— 按 key 长度降序匹配，避免短前缀优先"""
        for key, val in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
            if value.startswith(key):
                return val
        # 也尝试标准化后匹配
        normalized_value = value.strip().lower()
        for key, val in sorted(mapping.items(), key=lambda x: len(x[0]), reverse=True):
            if normalized_value.startswith(key.strip().lower()):
                return val
        return None

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验值是否能在字典中匹配到"""
        mapping = config.get_param("mapping")
        if not mapping:
            return ValidateResult.FAIL

        if not isinstance(value, str):
            value = str(value)

        match_mode = config.get_param("match_mode", "exact")
        case_sensitive = config.get_param("case_sensitive", True)

        matched = None
        if match_mode == "exact":
            matched = self._match_exact(value, mapping, case_sensitive)
        elif match_mode == "fuzzy":
            matched = self._match_fuzzy(value, mapping)
        elif match_mode == "prefix":
            matched = self._match_prefix(value, mapping)

        if matched is not None:
            return ValidateResult.PASS

        # 有默认值时也通过
        if config.get_param("default_value") is not None:
            return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """将显示值转换为编码值"""
        mapping = config.get_param("mapping")
        if not mapping:
            return value

        if not isinstance(value, str):
            value = str(value)

        match_mode = config.get_param("match_mode", "exact")
        case_sensitive = config.get_param("case_sensitive", True)
        default_value = config.get_param("default_value")

        matched = None
        if match_mode == "exact":
            matched = self._match_exact(value, mapping, case_sensitive)
        elif match_mode == "fuzzy":
            matched = self._match_fuzzy(value, mapping)
        elif match_mode == "prefix":
            matched = self._match_prefix(value, mapping)

        if matched is not None:
            return matched

        if default_value is not None:
            return default_value

        return value
