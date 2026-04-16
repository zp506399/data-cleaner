"""
DataScrub 清洗结果模块
定义流水线的输出数据结构: PipelineResult, DiscardedRecord, StageResult
"""
from typing import Any, Dict, List, Optional

from pydantic import BaseModel


class DiscardedRecord(BaseModel):
    """弃用记录"""
    row_data: Dict[str, Any]       # 原始行数据
    reason: str                     # 弃用原因
    failed_field: str = ""          # 失败字段名
    stage: str = ""                 # 弃用发生的阶段


class StageResult(BaseModel):
    """阶段结果"""
    stage_name: str                 # 阶段名称
    input_count: int = 0            # 输入记录数
    output_count: int = 0           # 输出记录数
    discarded_count: int = 0        # 弃用记录数
    details: Dict[str, Any] = {}    # 阶段详情 (可扩展)


class PipelineResult(BaseModel):
    """清洗流水线最终结果"""
    valid_data: List[Dict[str, Any]]            # 有效数据
    discarded_data: List[Dict[str, Any]]        # 弃用数据
    field_nullified: Dict[str, int] = {}        # 字段置空统计
    total: int = 0                              # 原始记录总数
    valid_count: int = 0                        # 有效记录数
    discarded_count: int = 0                    # 弃用记录数
    stage_results: Dict[str, Any] = {}          # 各阶段结果

    @property
    def valid_rate(self) -> float:
        """有效率"""
        if self.total == 0:
            return 0.0
        return round(self.valid_count / self.total * 100, 2)

    @property
    def discarded_rate(self) -> float:
        """弃用率"""
        if self.total == 0:
            return 0.0
        return round(self.discarded_count / self.total * 100, 2)
