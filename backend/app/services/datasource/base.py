"""
DataScrub 数据源抽象基类
定义统一的数据源接口, 所有数据源 (Excel/CSV/Database) 必须实现此接口
"""
from abc import ABC, abstractmethod
from typing import Any, Dict, Generator, List, Optional
from dataclasses import dataclass, field


@dataclass
class DataSourceResult:
    """数据源读取结果"""
    headers: List[str] = field(default_factory=list)
    rows: List[Dict[str, Any]] = field(default_factory=list)
    total_count: int = 0
    preview_rows: List[Dict[str, Any]] = field(default_factory=list)


class DataSourceError(Exception):
    """数据源异常基类"""

    def __init__(self, message: str, code: str = "DATASOURCE_ERROR"):
        self.message = message
        self.code = code
        super().__init__(self.message)


class FileFormatError(DataSourceError):
    """文件格式不正确"""

    def __init__(self, message: str):
        super().__init__(message, code="FILE_FORMAT_ERROR")


class FileSizeExceededError(DataSourceError):
    """文件超过大小限制"""

    def __init__(self, message: str):
        super().__init__(message, code="FILE_SIZE_EXCEEDED")


class EncodingError(DataSourceError):
    """编码检测/解码失败"""

    def __init__(self, message: str):
        super().__init__(message, code="ENCODING_ERROR")


class DatabaseConnectionError(DataSourceError):
    """数据库连接失败"""

    def __init__(self, message: str):
        super().__init__(message, code="DB_CONNECTION_ERROR")


class DatabaseQueryError(DataSourceError):
    """SQL 查询错误"""

    def __init__(self, message: str):
        super().__init__(message, code="DB_QUERY_ERROR")


class DataSource(ABC):
    """
    数据源抽象基类

    统一数据源接入接口, 支持流式读取大批量数据。
    输出统一为 List[Dict[str, Any]], 每个 Dict 代表一行数据,
    key 为表头名, value 为单元格值。
    """

    def __init__(self):
        self._connected: bool = False

    @abstractmethod
    def connect(self, config: Dict[str, Any]) -> None:
        """
        连接/打开数据源

        Args:
            config: 数据源配置, 不同数据源需要不同配置项
                - Excel: {"file_path": str, "sheet_name": str (可选), "header_row": int (默认0)}
                - CSV: {"file_path": str, "encoding": str (可选, 自动检测), "delimiter": str (可选, 自动检测)}
                - Database: {"connection_string": str, "query": str (可选), "table_name": str (可选)}

        Raises:
            DataSourceError: 连接失败时抛出
        """
        pass

    @abstractmethod
    def get_headers(self) -> List[str]:
        """
        获取表头列表

        Returns:
            List[str]: 表头名称列表

        Raises:
            DataSourceError: 未连接或读取失败
        """
        pass

    @abstractmethod
    def read_rows(self, batch_size: int = 1000) -> Generator[List[Dict[str, Any]], None, None]:
        """
        流式读取数据行 (生成器)

        Args:
            batch_size: 每批返回的行数, 默认 1000

        Yields:
            List[Dict[str, Any]]: 一批数据行, 每个 Dict 代表一行

        Raises:
            DataSourceError: 读取失败
        """
        pass

    def read_all(self, max_rows: int = 50000) -> DataSourceResult:
        """
        读取全部数据并返回结构化结果

        Args:
            max_rows: 最大读取行数, 超过则截断

        Returns:
            DataSourceResult: 包含 headers, rows, total_count, preview_rows
        """
        if not self._connected:
            raise DataSourceError("数据源未连接, 请先调用 connect()")

        headers = self.get_headers()
        all_rows: List[Dict[str, Any]] = []

        for batch in self.read_rows():
            all_rows.extend(batch)
            if len(all_rows) >= max_rows:
                all_rows = all_rows[:max_rows]
                break

        return DataSourceResult(
            headers=headers,
            rows=all_rows,
            total_count=len(all_rows),
            preview_rows=all_rows[:100]
        )

    @abstractmethod
    def close(self) -> None:
        """
        关闭数据源, 释放资源
        """
        pass

    @property
    def is_connected(self) -> bool:
        """是否已连接"""
        return self._connected

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()
        return False
