"""
IdentityCardPlugin - 中国身份证号校验与标准化
支持15位和18位身份证号，18位校验位验证
"""
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class IdentityCardPlugin(BasePlugin):
    """中国身份证号校验与标准化（15位/18位）"""

    # 18位身份证校验码权重
    WEIGHTS = [7, 9, 10, 5, 8, 4, 2, 1, 6, 3, 7, 9, 10, 5, 8, 4, 2]
    # 校验码对照表
    CHECK_CODES = "10X98765432"

    @property
    def name(self) -> str:
        return "identity_card"

    @property
    def description(self) -> str:
        return "中国身份证号校验与标准化（15位/18位，校验位验证）"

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
                "upgrade_15_to_18": {
                    "type": "boolean",
                    "description": "是否将15位身份证号升级为18位",
                    "default": True
                },
                "strict": {
                    "type": "boolean",
                    "description": "是否严格校验（含省份码和出生日期校验）",
                    "default": False
                }
            }
        }

    def _upgrade_15_to_18(self, id15: str) -> str:
        """将15位身份证号升级为18位"""
        # 15位: 6位地区码 + 6位出生日期(YYMMDD) + 3位顺序码
        # 18位: 6位地区码 + 8位出生日期(19YYMMDD) + 3位顺序码 + 1位校验码
        body = id15[:6] + "19" + id15[6:]
        # 计算校验码
        total = sum(int(body[i]) * self.WEIGHTS[i] for i in range(17))
        check_code = self.CHECK_CODES[total % 11]
        return body + check_code

    def _validate_check_digit(self, id18: str) -> bool:
        """验证18位身份证号的校验位"""
        total = sum(int(id18[i]) * self.WEIGHTS[i] for i in range(17))
        expected = self.CHECK_CODES[total % 11]
        return id18[17].upper() == expected

    def _normalize(self, value: str) -> str:
        """去除空白和分隔符"""
        return value.strip().upper().replace(" ", "").replace("-", "")

    def _parse(self, value: str) -> Optional[str]:
        """解析并返回标准化后的身份证号，无效返回 None"""
        normalized = self._normalize(value)

        if len(normalized) == 15 and normalized.isdigit():
            return normalized
        if len(normalized) == 18 and normalized[:17].isdigit() and normalized[17] in "0123456789Xx":
            return normalized
        return None

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验身份证号格式和校验位"""
        if not isinstance(value, str):
            # 尝试转为字符串
            value = str(value)

        parsed = self._parse(value)
        if parsed is None:
            return ValidateResult.FAIL

        # 18位校验位验证
        if len(parsed) == 18:
            if not self._validate_check_digit(parsed):
                return ValidateResult.FAIL

        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化身份证号"""
        if not isinstance(value, str):
            value = str(value)

        parsed = self._parse(value)
        if parsed is None:
            return value

        upgrade = config.get_param("upgrade_15_to_18", True)

        if len(parsed) == 15 and upgrade:
            return self._upgrade_15_to_18(parsed)
        return parsed
