"""
DataScrub 清洗上下文模块
保存整个清洗过程中的中间状态、配置和结果
"""
from typing import Any, Dict, List, Optional

from app.models import FieldMapping, PluginBinding


class PipelineContext:
    """清洗上下文 — 保存整个清洗过程中的中间状态、配置和结果"""

    def __init__(
        self,
        task_id: int,
        raw_data: Optional[List[Dict[str, Any]]] = None,
        headers: Optional[List[str]] = None,
        field_mappings: Optional[List[FieldMapping]] = None,
        plugin_bindings: Optional[Dict[str, List[PluginBinding]]] = None,
        dictionary_configs: Optional[Dict[str, Any]] = None,
        common_fields: Optional[List[Dict[str, Any]]] = None,
        id_strategies: Optional[List[Dict[str, Any]]] = None,
        dedup_config: Optional[Dict[str, Any]] = None,
    ):
        # 任务标识
        self.task_id: int = task_id

        # 缓存的任务 ORM 对象（避免 N+1 查询）
        self.task: Optional[Any] = None

        # 原始数据
        self.raw_data: List[Dict[str, Any]] = raw_data or []

        # 表头列表
        self.headers: List[str] = headers or []

        # 字段映射配置 (Excel 表头 → 数据库字段)
        self.field_mappings: List[FieldMapping] = field_mappings or []

        # 字段→插件绑定映射 (key: excel_header)
        self.plugin_bindings: Dict[str, List[PluginBinding]] = plugin_bindings or {}

        # 字典配置 (key: field_name, value: dict with label→code mapping)
        self.dictionary_configs: Dict[str, Any] = dictionary_configs or {}

        # 通用字段配置
        self.common_fields: List[Dict[str, Any]] = common_fields or []

        # ID 生成策略
        self.id_strategies: List[Dict[str, Any]] = id_strategies or []

        # 去重配置
        self.dedup_config: Dict[str, Any] = dedup_config or {}

        # 当前阶段 (0=未开始, 1~9=各阶段)
        self.current_stage: int = 0

        # 各阶段结果 (key: stage_name, value: StageResult)
        self.stage_results: Dict[str, Any] = {}

        # 中间处理数据 (每阶段的输出传递给下一阶段)
        self.working_data: List[Dict[str, Any]] = []

        # 弃用记录
        self.discarded: List[Dict[str, Any]] = []

        # 字段置空计数 (key: field_name, value: count)
        self.field_nullified: Dict[str, int] = {}

        # 错误信息
        self.errors: List[str] = []

    @property
    def stage_name(self) -> str:
        """获取当前阶段名称"""
        stage_names = {
            0: "未开始",
            1: "数据源接入",
            2: "数据预处理",
            3: "核心字段筛选",
            4: "插件处理链",
            5: "字典转换",
            6: "通用字段补充",
            7: "组件ID生成",
            8: "字段映射",
            9: "去重处理",
            10: "数据导出",
        }
        return stage_names.get(self.current_stage, "未知阶段")

    def add_discarded(
        self,
        row_data: Dict[str, Any],
        reason: str,
        failed_field: str = "",
        stage: str = "",
    ) -> None:
        """添加弃用记录"""
        self.discarded.append({
            "row_data": row_data,
            "reason": reason,
            "failed_field": failed_field,
            "stage": stage,
        })

    def increment_nullified(self, field_name: str, count: int = 1) -> None:
        """增加字段置空计数"""
        self.field_nullified[field_name] = (
            self.field_nullified.get(field_name, 0) + count
        )

    def set_stage_result(self, stage_name: str, result: Any) -> None:
        """设置阶段结果"""
        self.stage_results[stage_name] = result

    def add_error(self, error: str) -> None:
        """添加错误信息"""
        self.errors.append(error)
