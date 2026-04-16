"""
DatetimePlugin - 日期时间标准化
支持多种输入格式，包括 Excel 序列号
"""
import re
from datetime import datetime as dt
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class DatetimePlugin(BasePlugin):
    """日期时间标准化（支持多种输入格式，Excel序列号）"""

    # Excel 日期起点（1900-01-01 对应序列号1，但 Excel 有闰年bug，1900-02-29）
    EXCEL_EPOCH = dt(1899, 12, 30)

    # 常见日期格式列表
    DATE_FORMATS = [
        "%Y-%m-%d",
        "%Y/%m/%d",
        "%Y.%m.%d",
        "%Y年%m月%d日",
        "%d/%m/%Y",
        "%m/%d/%Y",
        "%d-%m-%Y",
        "%m-%d-%Y",
        "%Y%m%d",
        "%Y-%m-%d %H:%M:%S",
        "%Y/%m/%d %H:%M:%S",
        "%Y.%m.%d %H:%M:%S",
        "%Y-%m-%dT%H:%M:%S",
        "%Y-%m-%dT%H:%M:%SZ",
        "%Y-%m-%d %H:%M",
        "%Y/%m/%d %H:%M",
        "%d/%m/%Y %H:%M:%S",
        "%m/%d/%Y %H:%M:%S",
    ]

    @property
    def name(self) -> str:
        return "datetime"

    @property
    def description(self) -> str:
        return "日期时间标准化（支持多种输入格式，Excel序列号）"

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
                "output_format": {
                    "type": "string",
                    "description": "输出日期格式，默认 YYYY-MM-DD",
                    "default": "%Y-%m-%d"
                },
                "allow_excel_serial": {
                    "type": "boolean",
                    "description": "是否允许Excel序列号输入",
                    "default": True
                }
            }
        }

    def _parse_string(self, value: str) -> Optional[dt]:
        """尝试用多种格式解析日期字符串"""
        # 去除首尾空白
        value = value.strip()

        for fmt in self.DATE_FORMATS:
            try:
                return dt.strptime(value, fmt)
            except ValueError:
                continue

        # 尝试匹配 YYYY年M月D日（不带前导零）
        m = re.match(r'(\d{4})年(\d{1,2})月(\d{1,2})日', value)
        if m:
            try:
                return dt(int(m.group(1)), int(m.group(2)), int(m.group(3)))
            except ValueError:
                pass

        return None

    def _parse_excel_serial(self, value: Any) -> Optional[dt]:
        """解析 Excel 日期序列号"""
        try:
            serial = float(value)
            # Excel 序列号范围：1 ~ 2958465 (9999-12-31)
            if serial < 1 or serial > 2958465:
                return None
            from datetime import timedelta
            return self.EXCEL_EPOCH + timedelta(days=serial)
        except (ValueError, TypeError, OverflowError):
            return None

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验日期格式是否可解析"""
        if isinstance(value, (int, float)):
            allow_excel = config.get_param("allow_excel_serial", True)
            if allow_excel and self._parse_excel_serial(value) is not None:
                return ValidateResult.PASS
            return ValidateResult.FAIL

        if isinstance(value, str):
            if self._parse_string(value) is not None:
                return ValidateResult.PASS
            # 尝试作为 Excel 序列号字符串
            allow_excel = config.get_param("allow_excel_serial", True)
            if allow_excel and self._parse_excel_serial(value) is not None:
                return ValidateResult.PASS
            return ValidateResult.FAIL

        if isinstance(value, dt):
            return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """将日期标准化为指定格式字符串"""
        output_format = config.get_param("output_format", "%Y-%m-%d")

        parsed = None

        if isinstance(value, dt):
            parsed = value
        elif isinstance(value, (int, float)):
            allow_excel = config.get_param("allow_excel_serial", True)
            if allow_excel:
                parsed = self._parse_excel_serial(value)
        elif isinstance(value, str):
            parsed = self._parse_string(value)
            if parsed is None:
                allow_excel = config.get_param("allow_excel_serial", True)
                if allow_excel:
                    parsed = self._parse_excel_serial(value)

        if parsed is not None:
            return parsed.strftime(output_format)

        return value
