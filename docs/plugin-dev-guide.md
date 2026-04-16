# DataScrub - 插件开发规范文档

## 1. 插件系统概述

DataScrub 采用插件化架构，每个数据处理步骤封装为独立插件。插件具备两个核心能力：

- **校验（Validate）**：检查数据是否符合规则
- **处理（Process）**：对数据进行转换/标准化

插件可自由组合、排序，绑定到具体字段上，形成清洗流水线。

---

## 2. 插件生命周期

```
注册(Register) → 发现(Discover) → 绑定(Bind) → 执行(Execute) → 卸载(Unregister)
```

| 阶段 | 说明 |
|------|------|
| 注册 | 插件类注册到 PluginRegistry |
| 发现 | 系统启动时自动扫描插件目录 |
| 绑定 | 用户在清洗配置中将插件绑定到字段 |
| 执行 | 清洗流水线运行时调用插件的 validate + process |
| 卸载 | 从注册中心移除插件 |

---

## 3. 插件开发规范

### 3.1 插件目录结构

```
plugins/
├── builtins/                      # 内置插件
│   ├── __init__.py
│   ├── identity_card.py
│   ├── phone_number.py
│   └── ...
└── custom/                        # 自定义插件目录
    ├── __init__.py
    └── my_plugin.py
```

### 3.2 插件命名规范

- 使用小写字母 + 下划线：`my_plugin`
- 命名应体现功能：`phone_number`、`datetime_format`
- 避免与内置插件重名
- 类名使用大驼峰：`PhoneNumberPlugin`

### 3.3 插件元数据

每个插件必须提供以下元数据：

| 属性 | 类型 | 必填 | 说明 |
|------|------|------|------|
| name | str | ✅ | 插件唯一标识名 |
| description | str | ✅ | 插件功能描述 |
| version | str | ✅ | 版本号（语义化版本） |
| author | str | ❌ | 作者 |
| params_schema | dict | ❌ | 插件参数的 JSON Schema |

---

## 4. 插件基类详解

### 4.1 BasePlugin 定义

```python
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional, Tuple
from enum import Enum
from pydantic import BaseModel


class ValidateResult(Enum):
    """校验结果枚举"""
    PASS = "pass"       # 校验通过
    FAIL = "fail"       # 校验失败
    SKIP = "skip"       # 跳过校验


class FailAction(Enum):
    """校验失败动作"""
    NULLIFY = "nullify"   # 置空该字段
    DISCARD = "discard"   # 弃用整条记录


class PluginConfig(BaseModel):
    """插件运行配置"""
    is_required: bool = False           # 是否必填（筛选项）
    fail_action: FailAction = FailAction.NULLIFY  # 失败动作
    params: Dict[str, Any] = {}         # 插件自定义参数

    def get_param(self, key: str, default: Any = None) -> Any:
        """获取插件参数"""
        return self.params.get(key, default)


class PluginOutput(BaseModel):
    """插件执行输出"""
    value: Any                          # 处理后的值
    result: ValidateResult              # 校验结果
    message: Optional[str] = None       # 错误/提示信息
    original_value: Any = None          # 原始值（用于日志）


class BasePlugin(ABC):
    """插件抽象基类 — 所有插件必须继承此类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """插件唯一标识名"""
        pass

    @property
    @abstractmethod
    def description(self) -> str:
        """插件功能描述"""
        pass

    @property
    @abstractmethod
    def version(self) -> str:
        """插件版本号"""
        pass

    @property
    def author(self) -> str:
        """插件作者（可选）"""
        return ""

    @property
    def params_schema(self) -> dict:
        """
        插件参数的 JSON Schema（可选）
        用于前端动态渲染配置表单
        """
        return {}

    @abstractmethod
    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """
        校验数据
        
        Args:
            value: 待校验的值
            config: 插件运行配置
            
        Returns:
            ValidateResult: PASS / FAIL / SKIP
        """
        pass

    @abstractmethod
    def process(self, value: Any, config: PluginConfig) -> Any:
        """
        处理数据（仅在校验通过后执行）
        
        Args:
            value: 待处理的值
            config: 插件运行配置
            
        Returns:
            处理后的值
        """
        pass

    def execute(self, value: Any, config: PluginConfig) -> PluginOutput:
        """
        执行插件（校验 + 处理）
        ⚠️ 不建议重写此方法，除非有特殊需求
        
        Args:
            value: 原始值
            config: 插件运行配置
            
        Returns:
            PluginOutput: 包含处理后的值、校验结果、信息
        """
        original = value

        # 空值跳过
        if value is None:
            if config.is_required:
                return PluginOutput(
                    value=None,
                    result=ValidateResult.FAIL,
                    message=f"必填字段值为空: {self.name}",
                    original_value=original
                )
            return PluginOutput(
                value=None,
                result=ValidateResult.SKIP,
                message="空值跳过处理",
                original_value=original
            )

        # 执行校验
        result = self.validate(value, config)

        if result == ValidateResult.PASS:
            processed = self.process(value, config)
            return PluginOutput(
                value=processed,
                result=ValidateResult.PASS,
                original_value=original
            )
        elif result == ValidateResult.FAIL:
            action = config.fail_action.value
            return PluginOutput(
                value=None,
                result=ValidateResult.FAIL,
                message=f"校验失败({action}): {self.name}",
                original_value=original
            )
        else:  # SKIP
            return PluginOutput(
                value=value,
                result=ValidateResult.SKIP,
                original_value=original
            )
```

---

## 5. 插件开发 Demo

### 5.1 Demo 1：手机号标准化插件

```python
"""
手机号标准化插件 Demo
功能：校验并标准化中国大陆手机号
"""
import re
from typing import Any
from datascrub.plugins.base import (
    BasePlugin, PluginConfig, ValidateResult
)


class PhoneNumberPlugin(BasePlugin):
    """中国大陆手机号校验与标准化"""

    @property
    def name(self) -> str:
        return "phone_number"

    @property
    def description(self) -> str:
        return "校验并标准化中国大陆手机号码（11位）"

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
                    "default": False,
                    "title": "允许座机号",
                    "description": "是否允许座机号码格式"
                },
                "country_code": {
                    "type": "string",
                    "default": "+86",
                    "title": "国际区号",
                    "description": "手机号国际区号"
                }
            }
        }

    # 中国大陆手机号正则
    PHONE_PATTERN = re.compile(r'^1[3-9]\d{9}$')

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验手机号格式"""
        if not isinstance(value, str):
            return ValidateResult.FAIL

        # 去除空白和常见分隔符
        cleaned = re.sub(r'[\s\-()]', '', value)

        # 去除国际区号
        if cleaned.startswith('+86'):
            cleaned = cleaned[3:]
        elif cleaned.startswith('86') and len(cleaned) == 13:
            cleaned = cleaned[2:]

        # 检查座机号（如果允许）
        if config.get_param("allow_landline", False):
            if re.match(r'^0\d{2,3}\d{7,8}$', cleaned):
                return ValidateResult.PASS

        # 检查手机号
        if self.PHONE_PATTERN.match(cleaned):
            return ValidateResult.PASS

        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化手机号"""
        if not isinstance(value, str):
            return value

        cleaned = re.sub(r'[\s\-()]', '', value)

        # 去除国际区号
        if cleaned.startswith('+86'):
            cleaned = cleaned[3:]
        elif cleaned.startswith('86') and len(cleaned) == 13:
            cleaned = cleaned[2:]

        # 返回纯数字手机号
        return cleaned


# 插件注册示例
# plugin = PhoneNumberPlugin()
# registry.register(plugin)
```

### 5.2 Demo 2：日期时间标准化插件

```python
"""
日期时间标准化插件 Demo
功能：校验并标准化各种日期时间格式
"""
import re
from datetime import datetime
from typing import Any, Optional
from datascrub.plugins.base import (
    BasePlugin, PluginConfig, ValidateResult
)


class DatetimePlugin(BasePlugin):
    """日期时间校验与标准化"""

    @property
    def name(self) -> str:
        return "datetime_format"

    @property
    def description(self) -> str:
        return "校验并标准化日期时间格式"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def params_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "output_format": {
                    "type": "string",
                    "default": "%Y-%m-%d %H:%M:%S",
                    "title": "输出格式",
                    "description": "标准化后的日期时间格式"
                },
                "input_formats": {
                    "type": "array",
                    "items": {"type": "string"},
                    "default": [
                        "%Y-%m-%d %H:%M:%S",
                        "%Y-%m-%d",
                        "%Y/%m/%d",
                        "%Y年%m月%d日",
                        "%d/%m/%Y",
                        "%m/%d/%Y",
                        "%Y%m%d"
                    ],
                    "title": "输入格式列表",
                    "description": "支持的输入日期格式列表"
                }
            }
        }

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验是否为有效日期"""
        if not isinstance(value, str):
            # 尝试处理数字类型（如 Excel 日期序列号）
            if isinstance(value, (int, float)):
                return ValidateResult.PASS
            return ValidateResult.FAIL

        parsed = self._parse_datetime(value, config)
        return ValidateResult.PASS if parsed else ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """标准化日期时间格式"""
        output_format = config.get_param("output_format", "%Y-%m-%d %H:%M:%S")
        parsed = self._parse_datetime(value, config)

        if parsed:
            return parsed.strftime(output_format)
        return None

    def _parse_datetime(
        self, value: Any, config: PluginConfig
    ) -> Optional[datetime]:
        """尝试解析日期时间"""
        if isinstance(value, (int, float)):
            # Excel 日期序列号处理
            try:
                from datetime import timedelta
                base_date = datetime(1899, 12, 30)
                return base_date + timedelta(days=int(value))
            except Exception:
                return None

        if not isinstance(value, str):
            return None

        value = value.strip()
        input_formats = config.get_param("input_formats", [])

        for fmt in input_formats:
            try:
                return datetime.strptime(value, fmt)
            except ValueError:
                continue

        # 尝试常见正则匹配
        patterns = [
            (r'(\d{4})[年\-/](\d{1,2})[月\-/](\d{1,2})日?', "%Y-%m-%d"),
        ]
        for pattern, _ in patterns:
            match = re.match(pattern, value)
            if match:
                try:
                    return datetime(
                        int(match.group(1)),
                        int(match.group(2)),
                        int(match.group(3))
                    )
                except ValueError:
                    continue

        return None
```

### 5.3 Demo 3：字典转换插件

```python
"""
字典转换插件 Demo
功能：根据数据字典将显示值转换为编码值
"""
from typing import Any, Optional, Dict
from datascrub.plugins.base import (
    BasePlugin, PluginConfig, ValidateResult
)


class DictTransformPlugin(BasePlugin):
    """数据字典转换"""

    @property
    def name(self) -> str:
        return "dict_transform"

    @property
    def description(self) -> str:
        return "根据数据字典将显示值转换为编码值"

    @property
    def version(self) -> str:
        return "1.0.0"

    @property
    def params_schema(self) -> dict:
        return {
            "type": "object",
            "properties": {
                "dictionary_id": {
                    "type": "integer",
                    "title": "字典ID",
                    "description": "关联的数据字典ID"
                },
                "match_mode": {
                    "type": "string",
                    "enum": ["exact", "case_insensitive", "trim", "contains"],
                    "default": "exact",
                    "title": "匹配模式",
                    "description": "字典匹配方式"
                },
                "default_value": {
                    "type": "string",
                    "title": "默认值",
                    "description": "未匹配时的默认返回值（为空则置None）"
                }
            },
            "required": ["dictionary_id"]
        }

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验值是否在字典中"""
        if value is None:
            return ValidateResult.SKIP

        dict_map = self._get_dictionary_map(config)
        if dict_map is None:
            return ValidateResult.SKIP  # 字典未找到，跳过

        matched = self._match_value(str(value), dict_map, config)
        return ValidateResult.PASS if matched is not None else ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        """将显示值转换为编码值"""
        if value is None:
            return None

        dict_map = self._get_dictionary_map(config)
        if dict_map is None:
            return value

        matched = self._match_value(str(value), dict_map, config)
        if matched is not None:
            return matched

        # 返回默认值或 None
        return config.get_param("default_value", None)

    def _get_dictionary_map(
        self, config: PluginConfig
    ) -> Optional[Dict[str, str]]:
        """
        从服务获取字典映射
        显示值 → 编码值
        例: {"男": "1", "女": "2"}
        """
        dict_id = config.get_param("dictionary_id")
        if dict_id is None:
            return None

        # TODO: 调用字典服务获取映射
        # from datascrub.services.dictionary import DictionaryService
        # service = DictionaryService()
        # return service.get_mapping(dict_id)
        return None

    def _match_value(
        self, value: str, dict_map: Dict[str, str], config: PluginConfig
    ) -> Optional[str]:
        """根据匹配模式查找字典"""
        mode = config.get_param("match_mode", "exact")

        if mode == "exact":
            return dict_map.get(value)

        elif mode == "case_insensitive":
            lower_map = {k.lower(): v for k, v in dict_map.items()}
            return lower_map.get(value.lower())

        elif mode == "trim":
            trim_map = {k.strip(): v for k, v in dict_map.items()}
            return trim_map.get(value.strip())

        elif mode == "contains":
            for key, val in dict_map.items():
                if key in value or value in key:
                    return val

        return None
```

---

## 6. 插件参数 Schema 规范

### 6.1 JSON Schema 格式

插件的 `params_schema` 使用 JSON Schema 描述，前端根据此 Schema 动态渲染配置表单。

```json
{
    "type": "object",
    "properties": {
        "param_name": {
            "type": "string | number | boolean | array | object",
            "title": "参数显示名",
            "description": "参数说明",
            "default": "默认值",
            "enum": ["选项1", "选项2"]  // 可选，下拉选择
        }
    },
    "required": ["必填参数名"]
}
```

### 6.2 支持的表单类型映射

| JSON Schema type | 前端组件 |
|------------------|----------|
| string | 输入框 |
| string + enum | 下拉选择 |
| number | 数字输入框 |
| boolean | 开关 |
| array | 多选/列表 |
| object | 嵌套表单 |

---

## 7. 插件注册与发现

### 7.1 自动发现机制

系统启动时，自动扫描 `plugins/custom/` 目录，加载符合规范的插件：

```python
# 插件自动发现逻辑
import importlib
import os
from datascrub.plugins.registry import PluginRegistry

def auto_discover_plugins(plugin_dir: str, registry: PluginRegistry):
    """自动发现并注册插件"""
    for filename in os.listdir(plugin_dir):
        if filename.endswith('.py') and not filename.startswith('_'):
            module_name = filename[:-3]
            module = importlib.import_module(f"plugins.custom.{module_name}")
            
            for attr_name in dir(module):
                attr = getattr(module, attr_name)
                if (
                    isinstance(attr, type)
                    and issubclass(attr, BasePlugin)
                    and attr is not BasePlugin
                ):
                    plugin = attr()
                    registry.register(plugin)
```

### 7.2 手动注册

```python
from datascrub.plugins.registry import PluginRegistry
from my_plugin import MyCustomPlugin

registry = PluginRegistry()
registry.register(MyCustomPlugin())
```

---

## 8. 插件测试规范

### 8.1 测试模板

```python
"""
插件测试模板
每个插件都应包含以下测试
"""
import pytest
from datascrub.plugins.base import PluginConfig, ValidateResult, FailAction


class TestMyPlugin:

    @pytest.fixture
    def plugin(self):
        from my_plugin import MyCustomPlugin
        return MyCustomPlugin()

    @pytest.fixture
    def default_config(self):
        return PluginConfig(
            is_required=False,
            fail_action=FailAction.NULLIFY,
            params={}
        )

    # === 校验测试 ===

    def test_validate_pass(self, plugin, default_config):
        """测试校验通过的场景"""
        result = plugin.validate("有效值", default_config)
        assert result == ValidateResult.PASS

    def test_validate_fail(self, plugin, default_config):
        """测试校验失败的场景"""
        result = plugin.validate("无效值", default_config)
        assert result == ValidateResult.FAIL

    def test_validate_none_optional(self, plugin, default_config):
        """测试空值（非必填）"""
        result = plugin.validate(None, default_config)
        assert result == ValidateResult.SKIP

    def test_validate_none_required(self, plugin):
        """测试空值（必填）"""
        config = PluginConfig(is_required=True, fail_action=FailAction.DISCARD)
        result = plugin.validate(None, config)
        assert result == ValidateResult.FAIL

    # === 处理测试 ===

    def test_process_normal(self, plugin, default_config):
        """测试正常处理"""
        result = plugin.process("原始值", default_config)
        assert result == "期望结果"

    def test_process_with_params(self, plugin):
        """测试带自定义参数的处理"""
        config = PluginConfig(params={"key": "value"})
        result = plugin.process("原始值", config)
        assert result == "期望结果"

    # === 完整执行测试 ===

    def test_execute_pass(self, plugin, default_config):
        """测试完整执行（校验+处理）"""
        output = plugin.execute("有效值", default_config)
        assert output.result == ValidateResult.PASS
        assert output.value == "期望结果"

    def test_execute_fail_nullify(self, plugin):
        """测试校验失败-置空"""
        config = PluginConfig(
            is_required=False,
            fail_action=FailAction.NULLIFY
        )
        output = plugin.execute("无效值", config)
        assert output.result == ValidateResult.FAIL
        assert output.value is None

    def test_execute_fail_discard(self, plugin):
        """测试校验失败-弃用"""
        config = PluginConfig(
            is_required=True,
            fail_action=FailAction.DISCARD
        )
        output = plugin.execute("无效值", config)
        assert output.result == ValidateResult.FAIL
        assert output.value is None
```

---

## 9. 插件开发 Checklist

开发新插件时，请逐项确认：

- [ ] 继承 `BasePlugin` 基类
- [ ] 实现 `name`、`description`、`version` 属性
- [ ] 实现 `validate()` 方法
- [ ] 实现 `process()` 方法
- [ ] 定义 `params_schema`（如有自定义参数）
- [ ] 空值处理：`None` 值不导致异常
- [ ] 类型安全：处理非字符串输入
- [ ] 编写单元测试（至少覆盖 pass/fail/empty 场景）
- [ ] 插件命名不与内置插件冲突
- [ ] 无副作用：不修改输入数据
- [ ] 日志友好：校验失败时提供可读的错误信息
