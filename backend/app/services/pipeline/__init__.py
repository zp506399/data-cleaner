"""
DataScrub 清洗流水线模块
提供清洗上下文、结果模型和执行引擎
"""
from .context import PipelineContext
from .result import PipelineResult, DiscardedRecord, StageResult
from .engine import PipelineEngine

__all__ = [
    "PipelineContext",
    "PipelineResult",
    "DiscardedRecord",
    "StageResult",
    "PipelineEngine",
]
