"""
PhoneNumberPlugin - 中国手机号校验标准化
11位中国手机号，去除区号/分隔符
"""
import re
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class PhoneNumberPlugin(BasePlugin):
    """中国手机号校验与标准化（11位，去除区号/分隔符）"""

    # 中国手机号正则（11位，1开头，第二位3-9）
    PHONE_PATTERN = re.compile(r'^1[3-9]\d{9}$')

    @property
    def name(self) -> str:
        return "phone_number"

    @property
    def description(self) -> str:
        return "中国手机号校验与标准化（11位，去除区号/分隔符）"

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
                "allow_landline": {
                    "type": "boolean",
                    "description": "是否允许座机号码",
                    "default": False
                },
                "add_country_code": {
                    "type": "boolean",
                    "description": "是否添加国际区号前缀(+86)",
                    "default": False
                }
            }
        }

    def _normalize(self, value: str) -> str:
        """去除所有非数字字符"""
        return re.sub(r'[^\d]', '', value)

    def _extract_mobile(self, digits: str) -> Optional[str]:
        """从数字串中提取11位手机号"""
        # 如果恰好11位且符合格式
        if len(digits) == 11 and self.PHONE_PATTERN.match(digits):
            return digits

        # 去除国际区号 86
        if digits.startswith('86') and len(digits) == 13:
            mobile = digits[2:]
            if self.PHONE_PATTERN.match(mobile):
                return mobile

        # 去除 +86 的 0086
        if digits.startswith('0086') and len(digits) == 15:
            mobile = digits[4:]
            if self.PHONE_PATTERN.match(mobile):
                return mobile

        # 11位以上数字中查找手机号
        if len(digits) > 11:
            # 尝试从末尾取11位
            mobile = digits[-11:]
            if self.PHONE_PATTERN.match(mobile):
                return mobile

        return None

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验手机号格式"""
        if not isinstance(value, str):
            value = str(value)

        digits = self._normalize(value)
        mobile = self._extract_mobile(digits)

        if mobile is not None:
            return ValidateResult.PASS

        allow_landline = config.get_param("allow_landline", False)
        if allow_landline:
            # 座机号：区号(3-4位) + 号码(7-8位)，总共10-12位
            if re.match(r'^0\d{2,3}\d{7,8}$', digits):
                return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化手机号"""
        if not isinstance(value, str):
            value = str(value)

        digits = self._normalize(value)
        mobile = self._extract_mobile(digits)

        add_country_code = config.get_param("add_country_code", False)

        if mobile is not None:
            if add_country_code:
                return f"+86{mobile}"
            return mobile

        # 座机号或其他情况，返回清理后的数字
        return digits
