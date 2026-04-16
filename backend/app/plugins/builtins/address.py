"""
AddressPlugin - 地址标准化
省/市/区拆分，正则匹配
"""
import re
from typing import Any, Dict, Optional
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult


class AddressPlugin(BasePlugin):
    """地址标准化（省/市/区拆分，正则匹配）"""

    # 直辖市
    MUNICIPALITIES = ["北京", "天津", "上海", "重庆"]

    # 省级行政区（不含"省"字的匹配用）
    PROVINCES = [
        "河北", "山西", "辽宁", "吉林", "黑龙江",
        "江苏", "浙江", "安徽", "福建", "江西", "山东",
        "河南", "湖北", "湖南", "广东", "海南",
        "四川", "贵州", "云南", "陕西", "甘肃", "青海",
        "台湾",
    ]

    # 自治区短名 → 完整名称映射
    AUTONOMOUS_REGIONS = {
        "内蒙古": "内蒙古自治区",
        "广西": "广西壮族自治区",
        "西藏": "西藏自治区",
        "宁夏": "宁夏回族自治区",
        "新疆": "新疆维吾尔自治区",
    }

    # 特别行政区
    SAR = ["香港", "澳门"]

    @property
    def name(self) -> str:
        return "address"

    @property
    def description(self) -> str:
        return "地址标准化（省/市/区拆分，正则匹配）"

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
                    "enum": ["dict", "string"],
                    "description": "输出格式: dict返回省市区分开的字典, string返回标准化字符串",
                    "default": "dict"
                },
                "normalize_whitespace": {
                    "type": "boolean",
                    "description": "是否标准化空白字符",
                    "default": True
                }
            }
        }

    def _normalize_address(self, addr: str) -> str:
        """标准化地址字符串"""
        # 去除首尾空白
        addr = addr.strip()
        # 替换多个空白为单个空格
        addr = re.sub(r'\s+', ' ', addr)
        # 去除常见分隔符
        addr = addr.replace(',', ' ').replace('，', ' ')
        return addr

    def _parse_province(self, addr: str) -> tuple:
        """解析省份，返回 (province, remaining)"""
        # 直辖市
        for m in self.MUNICIPALITIES:
            if addr.startswith(m):
                full_name = m + "市"
                remaining = addr[len(m):]
                # 去除开头的"市"
                if remaining.startswith("市"):
                    remaining = remaining[1:]
                return full_name, remaining

        # 特别行政区
        for s in self.SAR:
            if addr.startswith(s):
                full_name = s + "特别行政区"
                remaining = addr[len(s):]
                for suffix in ["特别行政区"]:
                    if remaining.startswith(suffix):
                        remaining = remaining[len(suffix):]
                        break
                return full_name, remaining

        # 自治区 (短名匹配，必须先于普通省份)
        for short_name, full_name in self.AUTONOMOUS_REGIONS.items():
            if addr.startswith(short_name):
                remaining = addr[len(short_name):]
                # 去除完整后缀 (如 "壮族自治区", "回族自治区" 等)
                for suffix in ["壮族自治区", "回族自治区", "维吾尔自治区", "藏族自治区", "自治区"]:
                    if remaining.startswith(suffix):
                        remaining = remaining[len(suffix):]
                        break
                return full_name, remaining

        # 普通省份
        for p in self.PROVINCES:
            if addr.startswith(p):
                remaining = addr[len(p):]
                # 去除"省"后缀
                if remaining.startswith("省"):
                    remaining = remaining[1:]
                    return p + "省", remaining
                # 没有后缀也返回（不加"省"）
                return p, remaining

        # 带"省"字的省份
        m = re.match(r'^([\u4e00-\u9fa5]+省)', addr)
        if m:
            return m.group(1), addr[len(m.group(1)):]

        # 自治区 (完整名称正则匹配)
        m = re.match(r'^([\u4e00-\u9fa5]+自治区)', addr)
        if m:
            return m.group(1), addr[len(m.group(1)):]

        return None, addr

    def _parse_city(self, addr: str) -> tuple:
        """解析城市，返回 (city, remaining)"""
        # 市级
        m = re.match(r'^([\u4e00-\u9fa5]+?市)', addr)
        if m:
            return m.group(1), addr[len(m.group(1)):]

        # 地区/盟/州
        m = re.match(r'^([\u4e00-\u9fa5]+?(地区|盟|州|自治州))', addr)
        if m:
            return m.group(1), addr[len(m.group(1)):]

        return None, addr

    def _parse_district(self, addr: str) -> tuple:
        """解析区县，返回 (district, remaining)"""
        m = re.match(r'^([\u4e00-\u9fa5]+?(区|县|旗|市|新区|开发区))', addr)
        if m:
            return m.group(1), addr[len(m.group(1)):]

        return None, addr

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验地址是否能解析出省份"""
        if not isinstance(value, str):
            value = str(value)

        normalized = self._normalize_address(value)
        if not normalized:
            return ValidateResult.FAIL

        province, _ = self._parse_province(normalized)
        if province is not None:
            return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """解析地址为省/市/区结构"""
        if not isinstance(value, str):
            value = str(value)

        normalize_ws = config.get_param("normalize_whitespace", True)
        output_format = config.get_param("output_format", "dict")

        if normalize_ws:
            addr = self._normalize_address(value)
        else:
            addr = value.strip()

        province, remaining = self._parse_province(addr)
        city, remaining = self._parse_city(remaining)
        district, detail = self._parse_district(remaining)

        if output_format == "string":
            parts = [p for p in [province, city, district] if p]
            if detail:
                parts.append(detail.strip())
            return "".join(parts) if parts else value

        result = {}
        if province:
            result["province"] = province
        if city:
            result["city"] = city
        if district:
            result["district"] = district
        if detail and detail.strip():
            result["detail"] = detail.strip()

        return result if result else value
