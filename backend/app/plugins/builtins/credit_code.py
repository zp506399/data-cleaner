"""
CreditCodePlugin - 统一社会信用代码校验
18位统一社会信用代码，校验位验证
"""
from typing import Any, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class CreditCodePlugin(BasePlugin):
    """统一社会信用代码校验（18位，校验位验证）"""

    # 统一社会信用代码字符集（不含I、O、Z、S、V）
    CHAR_MAP = {
        '0': 0, '1': 1, '2': 2, '3': 3, '4': 4, '5': 5, '6': 6, '7': 7, '8': 8, '9': 9,
        'A': 10, 'B': 11, 'C': 12, 'D': 13, 'E': 14, 'F': 15, 'G': 16, 'H': 17,
        'J': 18, 'K': 19, 'L': 20, 'M': 21, 'N': 22, 'P': 23, 'Q': 24, 'R': 25,
        'T': 26, 'U': 27, 'W': 28, 'X': 29, 'Y': 30
    }
    # 校验码字符（按余数 0-30 对应）
    CHECK_CHARS = "0123456789ABCDEFGHJKLMNPQRTUWXY"

    # 权重因子
    WEIGHTS = [1, 3, 9, 27, 19, 26, 16, 17, 20, 29, 25, 13, 8, 24, 10, 30, 28]

    # 有效的登记管理部门代码
    VALID_DEPT_CODES = {
        '11', '12', '13', '19',  # 机构编制
        '21', '29',              # 外交
        '31', '32', '33', '34', '35', '39',  # 司法行政
        '41', '49',              # 文化
        '51', '52', '53', '59',  # 民政
        '61', '62', '69',        # 旅游
        '71', '72', '79',        # 宗教
        '81', '82', '89',        # 工会
        '91', '92', '93',        # 工商
        'A1', 'A9',              # 中央军委
        'N1', 'N2', 'N9',        # 农业
        'Y1', 'Y9',              # 其他
    }

    @property
    def name(self) -> str:
        return "credit_code"

    @property
    def description(self) -> str:
        return "统一社会信用代码校验（18位，校验位验证）"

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
                "strict": {
                    "type": "boolean",
                    "description": "是否严格校验登记管理部门代码",
                    "default": False
                }
            }
        }

    def _validate_check_digit(self, code: str) -> bool:
        """验证统一社会信用代码的校验位"""
        total = 0
        for i in range(17):
            ch = code[i]
            if ch not in self.CHAR_MAP:
                return False
            total += self.CHAR_MAP[ch] * self.WEIGHTS[i]

        remainder = 31 - (total % 31)
        if remainder == 31:
            remainder = 0

        expected = self.CHECK_CHARS[remainder]
        return code[17] == expected

    def _normalize(self, value: str) -> str:
        """去除空白和分隔符，转大写"""
        return value.strip().upper().replace(" ", "").replace("-", "")

    def _is_valid_chars(self, code: str) -> bool:
        """检查代码中的字符是否都在有效字符集中"""
        for ch in code[:17]:
            if ch not in self.CHAR_MAP:
                return False
        return code[17] in self.CHECK_CHARS

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验统一社会信用代码"""
        if not isinstance(value, str):
            value = str(value)

        normalized = self._normalize(value)

        # 长度校验
        if len(normalized) != 18:
            return ValidateResult.FAIL

        # 字符合法性校验
        if not self._is_valid_chars(normalized):
            return ValidateResult.FAIL

        # 校验位验证
        if not self._validate_check_digit(normalized):
            return ValidateResult.FAIL

        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化统一社会信用代码"""
        if not isinstance(value, str):
            value = str(value)

        return self._normalize(value)
