"""
DataScrub 插件基类模块
定义插件抽象基类、配置模型、执行输出和校验结果枚举
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, Optional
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
    should_discard: bool = False        # 是否弃用整条记录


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

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """
        校验数据

        Args:
            value: 待校验的值
            config: 插件运行配置

        Returns:
            ValidateResult: PASS / FAIL / SKIP
        """
        return ValidateResult.PASS

    def process(self, value: Any, config: PluginConfig) -> Any:
        """
        处理数据（仅在校验通过后执行）

        Args:
            value: 待处理的值
            config: 插件运行配置

        Returns:
            处理后的值
        """
        return value

    def execute(self, value: Any, config: PluginConfig) -> PluginOutput:
        """
        执行插件（校验 + 处理）
        不建议重写此方法，除非有特殊需求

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
            should_discard = config.fail_action == FailAction.DISCARD
            return PluginOutput(
                value=None,
                result=ValidateResult.FAIL,
                message=f"校验失败({action}): {self.name}",
                original_value=original,
                should_discard=should_discard,
            )
        else:  # SKIP
            return PluginOutput(
                value=value,
                result=ValidateResult.SKIP,
                original_value=original
            )
