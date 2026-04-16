"""
DataScrub 数据源模块
提供统一的数据源抽象基类和 Excel/CSV/Database 三种实现
"""
from .base import (
    DataSource,
    DataSourceResult,
    DataSourceError,
    FileFormatError,
    FileSizeExceededError,
    EncodingError,
    DatabaseConnectionError,
    DatabaseQueryError,
)
from .excel_source import ExcelSource
from .csv_source import CsvSource
from .db_source import DbSource

__all__ = [
    "DataSource",
    "DataSourceResult",
    "DataSourceError",
    "FileFormatError",
    "FileSizeExceededError",
    "EncodingError",
    "DatabaseConnectionError",
    "DatabaseQueryError",
    "ExcelSource",
    "CsvSource",
    "DbSource",
]


def create_datasource(source_type: str) -> DataSource:
    """
    工厂方法: 根据数据源类型创建对应的数据源实例

    Args:
        source_type: 数据源类型 (excel / csv / database)

    Returns:
        DataSource: 数据源实例

    Raises:
        ValueError: 不支持的数据源类型
    """
    source_map = {
        "excel": ExcelSource,
        "csv": CsvSource,
        "database": DbSource,
    }

    source_class = source_map.get(source_type)
    if not source_class:
        raise ValueError(
            f"不支持的数据源类型: {source_type}, "
            f"支持: {list(source_map.keys())}"
        )

    return source_class()
