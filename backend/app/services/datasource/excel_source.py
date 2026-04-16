"""
DataScrub Excel 数据源
基于 openpyxl 实现, 支持多 Sheet 选择和表头行识别
"""
import os
from typing import Any, Dict, Generator, List, Optional

from openpyxl import load_workbook
from openpyxl.worksheet.worksheet import Worksheet

from .base import (
    DataSource,
    DataSourceError,
    FileFormatError,
    FileSizeExceededError,
)
from app.config import MAX_UPLOAD_SIZE, PREVIEW_ROWS


class ExcelSource(DataSource):
    """
    Excel 数据源 (.xlsx / .xlsm)

    配置项:
        file_path (str): Excel 文件路径
        sheet_name (str, 可选): 工作表名, 默认第一个 Sheet
        header_row (int, 可选): 表头所在行号 (0-indexed), 默认 0
    """

    def __init__(self):
        super().__init__()
        self._workbook = None
        self._worksheet: Optional[Worksheet] = None
        self._headers: List[str] = []
        self._header_row: int = 0
        self._file_path: Optional[str] = None

    def connect(self, config: Dict[str, Any]) -> None:
        """
        打开 Excel 文件

        Args:
            config: 必须包含 file_path, 可选 sheet_name, header_row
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
        if ext not in (".xlsx", ".xlsm"):
            raise FileFormatError(f"不支持的文件格式: {ext}, 仅支持 .xlsx 和 .xlsm")

        try:
            self._workbook = load_workbook(
                filename=file_path,
                read_only=True,
                data_only=True,
            )
        except Exception as e:
            raise FileFormatError(f"无法打开 Excel 文件: {e}")

        self._file_path = file_path
        self._header_row = config.get("header_row", 0)

        # 选择 Sheet
        sheet_name = config.get("sheet_name")
        if sheet_name:
            if sheet_name not in self._workbook.sheetnames:
                self.close()
                raise FileFormatError(
                    f"工作表 '{sheet_name}' 不存在, "
                    f"可用: {self._workbook.sheetnames}"
                )
            self._worksheet = self._workbook[sheet_name]
        else:
            self._worksheet = self._workbook.active

        # 解析表头
        self._parse_headers()
        self._connected = True

    def _parse_headers(self) -> None:
        """解析表头行"""
        if not self._worksheet:
            raise DataSourceError("工作表未选择")

        rows = self._worksheet.iter_rows(
            min_row=self._header_row + 1,
            max_row=self._header_row + 1,
            values_only=True,
        )

        try:
            header_row = next(rows)
        except StopIteration:
            raise FileFormatError("Excel 文件为空或表头行不存在")

        # 将 None 替换为空字符串, 并统一转为字符串
        self._headers = [
            str(cell) if cell is not None else f"column_{i}"
            for i, cell in enumerate(header_row)
        ]

        # 去除表头中空白列 (连续 None 之后的列可能无意义)
        # 保留所有列, 但空表头用 column_N 替代

    def get_headers(self) -> List[str]:
        """获取表头列表"""
        if not self._connected:
            raise DataSourceError("数据源未连接")
        return self._headers.copy()

    def read_rows(self, batch_size: int = 1000) -> Generator[List[Dict[str, Any]], None, None]:
        """
        流式读取 Excel 数据行

        从表头行的下一行开始读取, 跳过全空行。
        """
        if not self._connected or not self._worksheet:
            raise DataSourceError("数据源未连接")

        data_start_row = self._header_row + 2  # 表头下一行 (1-indexed)
        batch: List[Dict[str, Any]] = []

        for row in self._worksheet.iter_rows(
            min_row=data_start_row,
            values_only=True,
        ):
            # 跳过全空行
            if all(cell is None for cell in row):
                continue

            row_dict = {}
            for i, header in enumerate(self._headers):
                value = row[i] if i < len(row) else None
                row_dict[header] = value

            batch.append(row_dict)

            if len(batch) >= batch_size:
                yield batch
                batch = []

        if batch:
            yield batch

    def get_sheet_names(self) -> List[str]:
        """获取所有工作表名"""
        if not self._workbook:
            raise DataSourceError("工作簿未打开")
        return self._workbook.sheetnames.copy()

    def close(self) -> None:
        """关闭 Excel 文件"""
        if self._workbook:
            try:
                self._workbook.close()
            except Exception:
                pass
            self._workbook = None
        self._worksheet = None
        self._headers = []
        self._connected = False
