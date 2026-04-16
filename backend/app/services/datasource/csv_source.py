"""
DataScrub CSV 数据源
基于 chardet + pandas 实现, 支持自动编码检测和分隔符识别
"""
import os
from typing import Any, Dict, Generator, List, Optional

import chardet
import pandas as pd

from .base import (
    DataSource,
    DataSourceError,
    FileFormatError,
    FileSizeExceededError,
    EncodingError,
)
from app.config import MAX_UPLOAD_SIZE


class CsvSource(DataSource):
    """
    CSV 数据源

    配置项:
        file_path (str): CSV 文件路径
        encoding (str, 可选): 文件编码, 不指定则自动检测
        delimiter (str, 可选): 分隔符, 不指定则自动检测
        header_row (int, 可选): 表头行号 (0-indexed), 默认 0
    """

    # 常见分隔符列表 (按优先级排序)
    _DELIMITERS = [",", "\t", ";", "|", " "]

    def __init__(self):
        super().__init__()
        self._file_path: Optional[str] = None
        self._encoding: Optional[str] = None
        self._delimiter: Optional[str] = None
        self._header_row: int = 0
        self._headers: List[str] = []
        self._dataframe: Optional[pd.DataFrame] = None
        self._row_index: int = 0

    def connect(self, config: Dict[str, Any]) -> None:
        """
        打开 CSV 文件, 自动检测编码和分隔符

        Args:
            config: 必须包含 file_path, 可选 encoding, delimiter, header_row
        """
        file_path = config.get("file_path")
        if not file_path:
            raise DataSourceError("缺少必要配置项: file_path")

        if not os.path.exists(file_path):
            raise FileFormatError(f"文件不存在: {file_path}")

        # 检查文件大小
        file_size = os.path.getsize(file_path)
        if file_size > MAX_UPLOAD_SIZE:
            raise FileSizeExceededError(
                f"文件大小 {file_size / 1024 / 1024:.1f}MB 超过限制 "
                f"{MAX_UPLOAD_SIZE / 1024 / 1024:.0f}MB"
            )

        # 检查文件扩展名
        ext = os.path.splitext(file_path)[1].lower()
        if ext not in (".csv", ".txt", ".tsv"):
            raise FileFormatError(f"不支持的文件格式: {ext}, 仅支持 .csv, .txt, .tsv")

        self._file_path = file_path
        self._header_row = config.get("header_row", 0)

        # 检测编码
        if config.get("encoding"):
            self._encoding = config["encoding"]
        else:
            self._encoding = self._detect_encoding(file_path)

        # 检测分隔符
        if config.get("delimiter"):
            self._delimiter = config["delimiter"]
        else:
            self._delimiter = self._detect_delimiter(file_path, self._encoding)

        # 使用 pandas 读取 CSV
        try:
            self._dataframe = pd.read_csv(
                file_path,
                encoding=self._encoding,
                sep=self._delimiter,
                header=self._header_row,
                dtype=str,           # 以字符串读取, 避免自动类型推断
                keep_default_na=True,
                na_values=["", "NULL", "null", "NaN", "nan"],
                skipinitialspace=True,
            )
        except UnicodeDecodeError as e:
            raise EncodingError(f"CSV 编码解码失败 (encoding={self._encoding}): {e}")
        except pd.errors.ParserError as e:
            raise FileFormatError(f"CSV 解析失败: {e}")
        except Exception as e:
            raise DataSourceError(f"读取 CSV 文件失败: {e}")

        # 提取表头
        self._headers = [str(col) for col in self._dataframe.columns.tolist()]
        self._row_index = 0
        self._connected = True

    @staticmethod
    def _detect_encoding(file_path: str) -> str:
        """
        使用 chardet 自动检测文件编码

        读取前 64KB 用于检测, 兼顾准确性和性能。
        """
        try:
            with open(file_path, "rb") as f:
                raw_data = f.read(65536)  # 64KB

            if not raw_data:
                return "utf-8"

            result = chardet.detect(raw_data)
            encoding = result.get("encoding", "utf-8")
            confidence = result.get("confidence", 0)

            # 置信度低于 0.7 时使用 utf-8 作为后备
            if confidence < 0.7:
                encoding = "utf-8"

            # 常见编码别名统一
            encoding_map = {
                "GB2312": "gbk",
                "gb2312": "gbk",
                "ASCII": "utf-8",
                "ascii": "utf-8",
                "ISO-8859-1": "latin-1",
            }
            encoding = encoding_map.get(encoding, encoding)

            return encoding
        except Exception as e:
            raise EncodingError(f"编码检测失败: {e}")

    @staticmethod
    def _detect_delimiter(file_path: str, encoding: str) -> str:
        """
        使用 csv.Sniffer 自动检测分隔符

        若自动检测失败, 依次尝试常见分隔符。
        """
        import csv
        try:
            with open(file_path, "r", encoding=encoding, errors="replace") as f:
                sample = f.read(8192)  # 8KB

            if not sample.strip():
                return ","

            try:
                dialect = csv.Sniffer().sniff(sample)
                delimiter = dialect.delimiter
                # 验证检测到的分隔符是否合理
                if delimiter in CsvSource._DELIMITERS:
                    return delimiter
            except csv.Error:
                pass

            # 后备: 逐个尝试常见分隔符, 统计出现频率
            best_delimiter = ","
            best_count = 0
            first_line = sample.split("\n")[0] if "\n" in sample else sample

            for delim in CsvSource._DELIMITERS:
                count = first_line.count(delim)
                if count > best_count:
                    best_count = count
                    best_delimiter = delim

            return best_delimiter

        except Exception:
            return ","

    def get_headers(self) -> List[str]:
        """获取表头列表"""
        if not self._connected:
            raise DataSourceError("数据源未连接")
        return self._headers.copy()

    def read_rows(self, batch_size: int = 1000) -> Generator[List[Dict[str, Any]], None, None]:
        """
        流式读取 CSV 数据行

        将 pandas DataFrame 分批转换为 List[Dict] 格式。
        使用局部变量确保生成器可重入。
        """
        if not self._connected or self._dataframe is None:
            raise DataSourceError("数据源未连接")

        total_rows = len(self._dataframe)
        start = 0

        while start < total_rows:
            end = min(start + batch_size, total_rows)
            batch_df = self._dataframe.iloc[start:end]

            batch = []
            for _, row in batch_df.iterrows():
                row_dict = {}
                for header in self._headers:
                    value = row.get(header)
                    # pandas NaN 转为 None
                    if pd.isna(value):
                        value = None
                    row_dict[header] = value
                batch.append(row_dict)

            yield batch
            start = end

    def close(self) -> None:
        """关闭 CSV 数据源, 释放资源"""
        self._dataframe = None
        self._headers = []
        self._row_index = 0
        self._connected = False
