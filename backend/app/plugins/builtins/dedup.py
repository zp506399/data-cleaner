"""
DedupPlugin - 数据去重插件
根据指定字段组合去重，支持多种去重策略

注意：此插件为跨行操作插件，实际去重逻辑在流水线引擎的独立阶段执行
本插件主要用于配置参数定义和前端展示
"""
from typing import Any
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class DedupPlugin(BasePlugin):
    """数据去重 — 根据指定字段组合去重，支持多种去重策略"""

    @property
    def name(self) -> str:
        return "dedup"

    @property
    def description(self) -> str:
        return "数据去重 — 根据指定字段组合去重，支持保留第一条/最后一条策略"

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
                "key_fields": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "用于去重的字段列表，空数组表示使用全部字段",
                    "default": []
                },
                "strategy": {
                    "type": "string",
                    "enum": ["keep_first", "keep_last"],
                    "description": "去重策略：保留第一条 / 保留最后一条",
                    "default": "keep_first"
                },
                "null_key_action": {
                    "type": "string",
                    "enum": ["keep", "discard"],
                    "description": "去重键为空时的处理方式：保留 / 丢弃",
                    "default": "keep"
                }
            }
        }

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """去重插件为跨行操作，单值校验始终通过"""
        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """去重插件为跨行操作，单值处理直接返回"""
        return value
