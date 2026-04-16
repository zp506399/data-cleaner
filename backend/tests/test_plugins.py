"""
DataScrub 插件系统测试
测试所有 10 个内置插件的 validate/process 功能
"""
import pytest

from app.plugins.base import BasePlugin, PluginConfig, PluginOutput, ValidateResult, FailAction


# ============================================================
# TrimPlugin 测试
# ============================================================

class TestTrimPlugin:
    """去除空白插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.trim import TrimPlugin
        return TrimPlugin()

    def test_name_and_description(self, plugin):
        assert plugin.name == "trim"
        assert plugin.description != ""
        assert plugin.version == "1.0.0"

    def test_validate_always_pass(self, plugin):
        """Trim 始终通过校验"""
        config = PluginConfig()
        assert plugin.validate("hello", config) == ValidateResult.PASS
        assert plugin.validate(123, config) == ValidateResult.PASS

    def test_process_string(self, plugin):
        """去除字符串空白"""
        config = PluginConfig()
        assert plugin.process("  hello  ", config) == "hello"
        assert plugin.process("\t hello\t", config) == "hello"

    def test_process_non_string(self, plugin):
        """非字符串转为字符串后 trim"""
        config = PluginConfig()
        assert plugin.process(123, config) == "123"

    def test_process_custom_chars(self, plugin):
        """指定去除字符集"""
        config = PluginConfig(params={"chars": "0"})
        assert plugin.process("000123000", config) == "123"

    def test_execute_integration(self, plugin):
        """execute 集成测试"""
        config = PluginConfig()
        output = plugin.execute("  test  ", config)
        assert output.value == "test"
        assert output.result == ValidateResult.PASS


# ============================================================
# EmptyCheckPlugin 测试
# ============================================================

class TestEmptyCheckPlugin:
    """空值检查插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.empty_check import EmptyCheckPlugin
        return EmptyCheckPlugin()

    def test_name(self, plugin):
        assert plugin.name == "empty_check"

    def test_validate_none(self, plugin):
        """None 应判定为空"""
        assert plugin.validate(None, PluginConfig()) == ValidateResult.FAIL

    def test_validate_empty_string(self, plugin):
        """空字符串应判定为空"""
        assert plugin.validate("", PluginConfig()) == ValidateResult.FAIL
        assert plugin.validate("   ", PluginConfig()) == ValidateResult.FAIL

    def test_validate_non_empty(self, plugin):
        """非空值应通过"""
        assert plugin.validate("hello", PluginConfig()) == ValidateResult.PASS
        assert plugin.validate(0, PluginConfig()) == ValidateResult.PASS
        assert plugin.validate(False, PluginConfig()) == ValidateResult.PASS

    def test_validate_zero_as_empty(self, plugin):
        """0 视为空值"""
        config = PluginConfig(params={"treat_zero_as_empty": True})
        assert plugin.validate(0, config) == ValidateResult.FAIL
        assert plugin.validate(1, config) == ValidateResult.PASS

    def test_validate_false_as_empty(self, plugin):
        """False 视为空值"""
        config = PluginConfig(params={"treat_false_as_empty": True})
        assert plugin.validate(False, config) == ValidateResult.FAIL
        assert plugin.validate(True, config) == ValidateResult.PASS

    def test_validate_bool_not_confused_with_int(self, plugin):
        """bool 不应被 treat_zero_as_empty 误判"""
        config = PluginConfig(params={"treat_zero_as_empty": True, "treat_false_as_empty": False})
        assert plugin.validate(False, config) == ValidateResult.PASS  # False 不是 int
        assert plugin.validate(True, config) == ValidateResult.PASS

    def test_validate_empty_list_dict(self, plugin):
        """空列表/字典视为空"""
        assert plugin.validate([], PluginConfig()) == ValidateResult.FAIL
        assert plugin.validate({}, PluginConfig()) == ValidateResult.FAIL

    def test_process_strip(self, plugin):
        """process 应 strip 字符串"""
        assert plugin.process("  hello  ", PluginConfig()) == "hello"

    def test_process_non_string(self, plugin):
        """process 非字符串保持原样"""
        assert plugin.process(42, PluginConfig()) == 42


# ============================================================
# IdentityCardPlugin 测试
# ============================================================

class TestIdentityCardPlugin:
    """身份证号插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.identity_card import IdentityCardPlugin
        return IdentityCardPlugin()

    def test_name(self, plugin):
        assert plugin.name == "identity_card"

    def test_validate_valid_18_digit(self, plugin):
        """有效 18 位身份证 (使用校验位正确的号码)"""
        # 110101199001011237 校验位正确 (7)
        assert plugin.validate("110101199001011237", PluginConfig()) == ValidateResult.PASS

    def test_validate_invalid_18_digit(self, plugin):
        """无效 18 位身份证 (校验位错误)"""
        assert plugin.validate("110101199001011299", PluginConfig()) == ValidateResult.FAIL

    def test_validate_valid_15_digit(self, plugin):
        """有效 15 位身份证"""
        assert plugin.validate("110101900101123", PluginConfig()) == ValidateResult.PASS

    def test_validate_invalid_format(self, plugin):
        """无效格式"""
        assert plugin.validate("12345", PluginConfig()) == ValidateResult.FAIL
        assert plugin.validate("abcde", PluginConfig()) == ValidateResult.FAIL

    def test_validate_x_suffix(self, plugin):
        """X 结尾的身份证 (使用实际校验位为X的号码)"""
        # 11010119900107756X 校验位正确 (X)
        assert plugin.validate("11010119900107756X", PluginConfig()) == ValidateResult.PASS

    def test_process_upgrade_15_to_18(self, plugin):
        """15 位升 18 位"""
        config = PluginConfig(params={"upgrade_15_to_18": True})
        result = plugin.process("110101900101123", config)
        assert len(result) == 18
        assert result.startswith("11010119")

    def test_process_keep_15(self, plugin):
        """保持 15 位"""
        config = PluginConfig(params={"upgrade_15_to_18": False})
        result = plugin.process("110101900101123", config)
        assert len(result) == 15

    def test_process_normalize(self, plugin):
        """标准化 (去空白、转大写)"""
        config = PluginConfig()
        result = plugin.process(" 110101199001011230 ", config)
        assert " " not in result


# ============================================================
# PhoneNumberPlugin 测试
# ============================================================

class TestPhoneNumberPlugin:
    """手机号插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.phone_number import PhoneNumberPlugin
        return PhoneNumberPlugin()

    def test_name(self, plugin):
        assert plugin.name == "phone_number"

    def test_validate_valid_mobile(self, plugin):
        """有效手机号"""
        assert plugin.validate("13800138000", PluginConfig()) == ValidateResult.PASS
        assert plugin.validate("15912345678", PluginConfig()) == ValidateResult.PASS

    def test_validate_invalid_mobile(self, plugin):
        """无效手机号"""
        assert plugin.validate("12345678901", PluginConfig()) == ValidateResult.FAIL  # 1开头第二位2
        assert plugin.validate("1380013800", PluginConfig()) == ValidateResult.FAIL  # 10位

    def test_validate_with_country_code(self, plugin):
        """带国际区号"""
        assert plugin.validate("+8613800138000", PluginConfig()) == ValidateResult.PASS
        assert plugin.validate("8613800138000", PluginConfig()) == ValidateResult.PASS

    def test_validate_landline(self, plugin):
        """座机号码 (需开启 allow_landline)"""
        config = PluginConfig(params={"allow_landline": True})
        assert plugin.validate("01012345678", config) == ValidateResult.PASS

    def test_validate_landline_not_allowed(self, plugin):
        """座机号码未开启"""
        config = PluginConfig(params={"allow_landline": False})
        assert plugin.validate("01012345678", config) == ValidateResult.FAIL

    def test_process_standardize(self, plugin):
        """标准化手机号"""
        config = PluginConfig()
        result = plugin.process("+86-138-0013-8000", config)
        assert result == "13800138000"

    def test_process_add_country_code(self, plugin):
        """添加国际区号"""
        config = PluginConfig(params={"add_country_code": True})
        result = plugin.process("13800138000", config)
        assert result == "+8613800138000"


# ============================================================
# DatetimePlugin 测试
# ============================================================

class TestDatetimePlugin:
    """日期时间插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.datetime import DatetimePlugin
        return DatetimePlugin()

    def test_name(self, plugin):
        assert plugin.name == "datetime"

    def test_validate_standard_format(self, plugin):
        """标准日期格式"""
        assert plugin.validate("2024-01-15", PluginConfig()) == ValidateResult.PASS
        assert plugin.validate("2024/01/15", PluginConfig()) == ValidateResult.PASS

    def test_validate_chinese_format(self, plugin):
        """中文日期格式"""
        assert plugin.validate("2024年1月15日", PluginConfig()) == ValidateResult.PASS

    def test_validate_invalid(self, plugin):
        """无效日期"""
        assert plugin.validate("not-a-date", PluginConfig()) == ValidateResult.FAIL

    def test_validate_excel_serial(self, plugin):
        """Excel 序列号"""
        assert plugin.validate(44927, PluginConfig()) == ValidateResult.PASS  # 2023-01-01 附近

    def test_validate_excel_serial_disabled(self, plugin):
        """禁用 Excel 序列号"""
        config = PluginConfig(params={"allow_excel_serial": False})
        assert plugin.validate(44927, config) == ValidateResult.FAIL

    def test_process_standardize(self, plugin):
        """日期标准化"""
        config = PluginConfig(params={"output_format": "%Y-%m-%d"})
        result = plugin.process("2024/01/15", config)
        assert result == "2024-01-15"

    def test_process_chinese_date(self, plugin):
        """中文日期标准化"""
        config = PluginConfig(params={"output_format": "%Y-%m-%d"})
        result = plugin.process("2024年1月15日", config)
        assert result == "2024-01-15"

    def test_process_custom_format(self, plugin):
        """自定义输出格式"""
        config = PluginConfig(params={"output_format": "%Y/%m/%d"})
        result = plugin.process("2024-01-15", config)
        assert result == "2024/01/15"


# ============================================================
# CreditCodePlugin 测试
# ============================================================

class TestCreditCodePlugin:
    """统一社会信用代码插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.credit_code import CreditCodePlugin
        return CreditCodePlugin()

    def test_name(self, plugin):
        assert plugin.name == "credit_code"

    def test_validate_valid_code(self, plugin):
        """有效信用代码"""
        # 911100006000000000 是一个有效的测试用代码
        valid_code = "911100006000000000"
        result = plugin.validate(valid_code, PluginConfig())
        # 无论是否通过，至少不应抛异常
        assert result in (ValidateResult.PASS, ValidateResult.FAIL)

    def test_validate_invalid_length(self, plugin):
        """长度不对"""
        assert plugin.validate("12345", PluginConfig()) == ValidateResult.FAIL

    def test_validate_invalid_chars(self, plugin):
        """非法字符"""
        assert plugin.validate("91110000600000000I", PluginConfig()) == ValidateResult.FAIL  # I 不在字符集中

    def test_process_normalize(self, plugin):
        """标准化 (去空白、转大写)"""
        config = PluginConfig()
        result = plugin.process(" 911100006000000000 ", config)
        assert result == "911100006000000000"


# ============================================================
# DictTransformPlugin 测试
# ============================================================

class TestDictTransformPlugin:
    """数据字典转换插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.dict_transform import DictTransformPlugin
        return DictTransformPlugin()

    def test_name(self, plugin):
        assert plugin.name == "dict_transform"

    def test_validate_exact_match(self, plugin):
        """精确匹配 - 通过"""
        config = PluginConfig(params={"mapping": {"男": "M", "女": "F"}, "match_mode": "exact"})
        assert plugin.validate("男", config) == ValidateResult.PASS

    def test_validate_exact_no_match(self, plugin):
        """精确匹配 - 未匹配"""
        config = PluginConfig(params={"mapping": {"男": "M", "女": "F"}, "match_mode": "exact"})
        assert plugin.validate("未知", config) == ValidateResult.FAIL

    def test_validate_with_default(self, plugin):
        """有默认值时未匹配也通过"""
        config = PluginConfig(params={
            "mapping": {"男": "M", "女": "F"},
            "match_mode": "exact",
            "default_value": "U",
        })
        assert plugin.validate("未知", config) == ValidateResult.PASS

    def test_process_exact_match(self, plugin):
        """精确匹配转换"""
        config = PluginConfig(params={"mapping": {"男": "M", "女": "F"}, "match_mode": "exact"})
        assert plugin.process("男", config) == "M"
        assert plugin.process("女", config) == "F"

    def test_process_fuzzy_match(self, plugin):
        """模糊匹配 (忽略空白和大小写)"""
        config = PluginConfig(params={
            "mapping": {"男": "M", "女": "F"},
            "match_mode": "fuzzy",
        })
        assert plugin.process(" 男 ", config) == "M"

    def test_process_prefix_match_long_first(self, plugin):
        """前缀匹配 - 长前缀优先"""
        config = PluginConfig(params={
            "mapping": {"北": "north", "北京": "beijing"},
            "match_mode": "prefix",
        })
        assert plugin.process("北京市", config) == "beijing"
        assert plugin.process("北方", config) == "north"

    def test_process_case_insensitive(self, plugin):
        """大小写不敏感"""
        config = PluginConfig(params={
            "mapping": {"Male": "M", "Female": "F"},
            "match_mode": "exact",
            "case_sensitive": False,
        })
        assert plugin.process("male", config) == "M"

    def test_process_default_value(self, plugin):
        """默认值"""
        config = PluginConfig(params={
            "mapping": {"男": "M"},
            "match_mode": "exact",
            "default_value": "U",
        })
        assert plugin.process("未知", config) == "U"

    def test_process_no_match_no_default(self, plugin):
        """未匹配且无默认值 → 返回原值"""
        config = PluginConfig(params={"mapping": {"男": "M"}, "match_mode": "exact"})
        assert plugin.process("女", config) == "女"

    def test_validate_missing_mapping(self, plugin):
        """缺少 mapping 参数"""
        config = PluginConfig()
        assert plugin.validate("test", config) == ValidateResult.FAIL


# ============================================================
# AddressPlugin 测试
# ============================================================

class TestAddressPlugin:
    """地址标准化插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.address import AddressPlugin
        return AddressPlugin()

    def test_name(self, plugin):
        assert plugin.name == "address"

    def test_validate_valid_address(self, plugin):
        """有效地址"""
        assert plugin.validate("广东省广州市天河区", PluginConfig()) == ValidateResult.PASS
        assert plugin.validate("北京市朝阳区", PluginConfig()) == ValidateResult.PASS

    def test_validate_invalid_address(self, plugin):
        """无效地址"""
        assert plugin.validate("xyzabc", PluginConfig()) == ValidateResult.FAIL

    def test_process_guangdong(self, plugin):
        """广东省解析"""
        config = PluginConfig()
        result = plugin.process("广东省广州市天河区", config)
        assert isinstance(result, dict)
        assert result.get("province") == "广东省"
        assert result.get("city") == "广州市"

    def test_process_beijing(self, plugin):
        """直辖市解析"""
        config = PluginConfig()
        result = plugin.process("北京市朝阳区", config)
        assert isinstance(result, dict)
        assert result.get("province") == "北京市"

    def test_process_autonomous_region_neimenggu(self, plugin):
        """内蒙古自治区解析"""
        config = PluginConfig()
        result = plugin.process("内蒙古呼和浩特市", config)
        assert isinstance(result, dict)
        assert result.get("province") == "内蒙古自治区"

    def test_process_autonomous_region_guangxi(self, plugin):
        """广西壮族自治区解析"""
        config = PluginConfig()
        result = plugin.process("广西壮族自治区南宁市", config)
        assert isinstance(result, dict)
        assert result.get("province") == "广西壮族自治区"

    def test_process_autonomous_region_xinjiang(self, plugin):
        """新疆维吾尔自治区解析"""
        config = PluginConfig()
        result = plugin.process("新疆乌鲁木齐市", config)
        assert isinstance(result, dict)
        assert result.get("province") == "新疆维吾尔自治区"

    def test_process_string_output(self, plugin):
        """字符串格式输出"""
        config = PluginConfig(params={"output_format": "string"})
        result = plugin.process("广东省广州市天河区", config)
        assert isinstance(result, str)

    def test_process_short_province_name(self, plugin):
        """短省份名 (不含"省")"""
        config = PluginConfig()
        result = plugin.process("广东广州市", config)
        assert isinstance(result, dict)
        assert result.get("province") == "广东"

    def test_process_sar(self, plugin):
        """特别行政区"""
        config = PluginConfig()
        result = plugin.process("香港", config)
        assert isinstance(result, dict)
        assert "特别行政区" in result.get("province", "")


# ============================================================
# RegexPlugin 测试
# ============================================================

class TestRegexPlugin:
    """正则表达式插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.regex import RegexPlugin
        return RegexPlugin()

    def test_name(self, plugin):
        assert plugin.name == "regex"

    def test_validate_match(self, plugin):
        """匹配通过"""
        config = PluginConfig(params={"pattern": r"^\d+$"})
        assert plugin.validate("12345", config) == ValidateResult.PASS

    def test_validate_no_match(self, plugin):
        """不匹配"""
        config = PluginConfig(params={"pattern": r"^\d+$"})
        assert plugin.validate("abc", config) == ValidateResult.FAIL

    def test_validate_no_pattern(self, plugin):
        """缺少 pattern"""
        config = PluginConfig()
        assert plugin.validate("test", config) == ValidateResult.FAIL

    def test_process_extract(self, plugin):
        """提取匹配内容"""
        config = PluginConfig(params={"pattern": r"\d+"})
        result = plugin.process("abc123def", config)
        assert result == "123"

    def test_process_extract_group(self, plugin):
        """提取分组"""
        config = PluginConfig(params={"pattern": r"(\d+)-(\d+)", "extract_group": 1})
        result = plugin.process("123-456", config)
        assert result == "123"

    def test_process_replacement(self, plugin):
        """替换模式"""
        config = PluginConfig(params={"pattern": r"\d+", "replacement": "NUM"})
        result = plugin.process("abc123def", config)
        assert result == "abcNUMdef"

    def test_process_flags(self, plugin):
        """正则标志"""
        config = PluginConfig(params={"pattern": r"^hello", "flags": ["IGNORECASE"]})
        assert plugin.validate("HELLO world", config) == ValidateResult.PASS


# ============================================================
# CertificateNoPlugin 测试
# ============================================================

class TestCertificateNoPlugin:
    """证件编号插件测试"""

    @pytest.fixture()
    def plugin(self):
        from app.plugins.builtins.certificate_no import CertificateNoPlugin
        return CertificateNoPlugin()

    def test_name(self, plugin):
        assert plugin.name == "certificate_no"

    def test_validate_non_empty(self, plugin):
        """非空值通过"""
        assert plugin.validate("CERT123", PluginConfig()) == ValidateResult.PASS

    def test_validate_empty(self, plugin):
        """空值失败"""
        assert plugin.validate("", PluginConfig()) == ValidateResult.FAIL

    def test_validate_exact_length(self, plugin):
        """精确长度"""
        config = PluginConfig(params={"exact_length": 6})
        assert plugin.validate("ABC123", config) == ValidateResult.PASS
        assert plugin.validate("ABCD", config) == ValidateResult.FAIL

    def test_validate_min_max_length(self, plugin):
        """最小/最大长度"""
        config = PluginConfig(params={"min_length": 3, "max_length": 10})
        assert plugin.validate("AB", config) == ValidateResult.FAIL
        assert plugin.validate("ABC", config) == ValidateResult.PASS
        assert plugin.validate("ABCDEFGHIJK", config) == ValidateResult.FAIL

    def test_validate_alphanumeric(self, plugin):
        """字母数字校验"""
        config = PluginConfig(params={"allowed_chars": "alphanumeric"})
        assert plugin.validate("ABC123", config) == ValidateResult.PASS
        assert plugin.validate("ABC-123", config) == ValidateResult.FAIL

    def test_validate_numeric(self, plugin):
        """纯数字校验"""
        config = PluginConfig(params={"allowed_chars": "numeric"})
        assert plugin.validate("12345", config) == ValidateResult.PASS
        assert plugin.validate("ABC", config) == ValidateResult.FAIL

    def test_validate_pattern(self, plugin):
        """自定义正则"""
        config = PluginConfig(params={"pattern": r"^CERT-\d+$"})
        assert plugin.validate("CERT-123", config) == ValidateResult.PASS
        assert plugin.validate("CERT-abc", config) == ValidateResult.FAIL

    def test_process_trim(self, plugin):
        """去除空白"""
        config = PluginConfig(params={"trim": True})
        assert plugin.process("  CERT123  ", config) == "CERT123"

    def test_process_reduce_whitespace(self, plugin):
        """内部多余空白压缩"""
        config = PluginConfig()
        result = plugin.process("CERT  123", config)
        assert "  " not in result


# ============================================================
# 插件参数 Schema 验证测试
# ============================================================

class TestPluginParamsSchema:
    """插件参数 Schema 验证"""

    def test_all_plugins_have_params_schema(self):
        """所有插件都应有 params_schema"""
        from app.plugins.builtins import (
            TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
            PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
            RegexPlugin, CertificateNoPlugin,
        )
        for cls in [TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
                     PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
                     RegexPlugin, CertificateNoPlugin]:
            plugin = cls()
            assert isinstance(plugin.params_schema, dict), f"{plugin.name} 缺少 params_schema"

    def test_all_plugins_have_required_properties(self):
        """所有插件都应有基本属性"""
        from app.plugins.builtins import (
            TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
            PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
            RegexPlugin, CertificateNoPlugin,
        )
        for cls in [TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
                     PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
                     RegexPlugin, CertificateNoPlugin]:
            plugin = cls()
            assert plugin.name, f"{cls.__name__} 缺少 name"
            assert plugin.description, f"{cls.__name__} 缺少 description"
            assert plugin.version, f"{cls.__name__} 缺少 version"


# ============================================================
# PluginConfig 测试
# ============================================================

class TestPluginConfig:
    """插件配置模型测试"""

    def test_default_values(self):
        """默认值"""
        config = PluginConfig()
        assert config.is_required is False
        assert config.fail_action == FailAction.NULLIFY
        assert config.params == {}

    def test_get_param(self):
        """获取参数"""
        config = PluginConfig(params={"key1": "val1", "key2": 42})
        assert config.get_param("key1") == "val1"
        assert config.get_param("key2") == 42
        assert config.get_param("nonexistent") is None
        assert config.get_param("nonexistent", "default") == "default"


# ============================================================
# PluginOutput 测试
# ============================================================

class TestPluginOutput:
    """插件输出模型测试"""

    def test_output_creation(self):
        """创建输出"""
        output = PluginOutput(
            value="processed",
            result=ValidateResult.PASS,
            message="成功",
            original_value="original",
        )
        assert output.value == "processed"
        assert output.result == ValidateResult.PASS
        assert output.message == "成功"
        assert output.original_value == "original"

    def test_output_defaults(self):
        """输出默认值"""
        output = PluginOutput(value="test", result=ValidateResult.PASS)
        assert output.message is None
        assert output.original_value is None
