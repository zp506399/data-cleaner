"""
DataScrub 导出服务
提供 Excel 数据导出和清洗报告生成功能
"""
import os
from datetime import datetime
from typing import Any, Dict, List, Optional

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.utils import get_column_letter

from app.config import EXPORT_DIR


class ExportService:
    """
    导出服务

    功能:
    1. 将清洗后的数据导出为 Excel 文件
    2. 生成清洗报告 Excel 文件 (含统计信息和异常明细)
    """

    # 样式定义
    _HEADER_FONT = Font(name="Microsoft YaHei", bold=True, size=11, color="FFFFFF")
    _HEADER_FILL = PatternFill(start_color="4472C4", end_color="4472C4", fill_type="solid")
    _HEADER_ALIGNMENT = Alignment(horizontal="center", vertical="center", wrap_text=True)

    _TITLE_FONT = Font(name="Microsoft YaHei", bold=True, size=14)
    _SUBTITLE_FONT = Font(name="Microsoft YaHei", bold=True, size=11)

    _STAT_LABEL_FILL = PatternFill(start_color="D6E4F0", end_color="D6E4F0", fill_type="solid")
    _STAT_VALUE_FILL = PatternFill(start_color="FFFFFF", end_color="FFFFFF", fill_type="solid")

    _ERROR_FILL = PatternFill(start_color="FFC7CE", end_color="FFC7CE", fill_type="solid")
    _WARNING_FILL = PatternFill(start_color="FFEB9C", end_color="FFEB9C", fill_type="solid")
    _SUCCESS_FILL = PatternFill(start_color="C6EFCE", end_color="C6EFCE", fill_type="solid")

    _THIN_BORDER = Border(
        left=Side(style="thin"),
        right=Side(style="thin"),
        top=Side(style="thin"),
        bottom=Side(style="thin"),
    )

    def __init__(self, export_dir: Optional[str] = None):
        """
        Args:
            export_dir: 导出目录, 默认使用配置中的 EXPORT_DIR
        """
        self._export_dir = export_dir or str(EXPORT_DIR)
        os.makedirs(self._export_dir, exist_ok=True)

    def export_data(
        self,
        task_id: int,
        headers: List[str],
        rows: List[Dict[str, Any]],
        filename: Optional[str] = None,
    ) -> str:
        """
        将清洗后的数据导出为 Excel 文件

        Args:
            task_id: 任务 ID
            headers: 表头列表
            rows: 数据行列表
            filename: 文件名 (不含路径), 不指定则自动生成

        Returns:
            str: 导出文件的完整路径
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"task_{task_id}_cleaned_{timestamp}.xlsx"

        filepath = os.path.join(self._export_dir, filename)

        # H-08: 使用 write_only 模式，大数据量时节省内存
        wb = Workbook(write_only=True)
        ws = wb.create_sheet(title="清洗数据")

        # 写入表头（write_only 模式下直接 append）
        ws.append(headers)

        # 写入数据（逐行 append，不持有全部对象引用）
        for row_data in rows:
            row_values = [row_data.get(header) for header in headers]
            ws.append(row_values)

        wb.save(filepath)
        return filepath

    def export_report(
        self,
        task_id: int,
        task_name: str,
        total_rows: int,
        success_rows: int,
        fail_rows: int,
        skip_rows: int,
        field_stats: List[Dict[str, Any]],
        error_details: Optional[List[Dict[str, Any]]] = None,
        filename: Optional[str] = None,
    ) -> str:
        """
        生成清洗报告 Excel 文件

        报告包含:
        - Sheet 1: 概览 (总行数、成功/失败/跳过、通过率等)
        - Sheet 2: 字段统计 (每个字段的校验通过率、处理结果分布)
        - Sheet 3: 异常明细 (具体哪些行哪些字段出错)

        Args:
            task_id: 任务 ID
            task_name: 任务名称
            total_rows: 总行数
            success_rows: 成功行数
            fail_rows: 失败行数
            skip_rows: 跳过行数
            field_stats: 字段统计列表
                [{"field": str, "total": int, "pass": int, "fail": int, "skip": int, "nullify": int, "discard": int}, ...]
            error_details: 异常明细列表
                [{"row": int, "field": str, "original_value": Any, "plugin": str, "message": str}, ...]
            filename: 文件名, 不指定则自动生成

        Returns:
            str: 报告文件的完整路径
        """
        if not filename:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"task_{task_id}_report_{timestamp}.xlsx"

        filepath = os.path.join(self._export_dir, filename)

        wb = Workbook()

        # Sheet 1: 概览
        self._write_overview_sheet(
            wb,
            task_id=task_id,
            task_name=task_name,
            total_rows=total_rows,
            success_rows=success_rows,
            fail_rows=fail_rows,
            skip_rows=skip_rows,
        )

        # Sheet 2: 字段统计
        self._write_field_stats_sheet(wb, field_stats)

        # Sheet 3: 异常明细
        self._write_error_details_sheet(wb, error_details or [])

        wb.save(filepath)
        wb.close()
        return filepath

    def _write_header_row(self, ws, headers: List[str], row: int = 1) -> None:
        """写入带样式的表头行"""
        for col_idx, header in enumerate(headers, start=1):
            cell = ws.cell(row=row, column=col_idx, value=header)
            cell.font = self._HEADER_FONT
            cell.fill = self._HEADER_FILL
            cell.alignment = self._HEADER_ALIGNMENT
            cell.border = self._THIN_BORDER

    def _write_overview_sheet(
        self,
        wb: Workbook,
        task_id: int,
        task_name: str,
        total_rows: int,
        success_rows: int,
        fail_rows: int,
        skip_rows: int,
    ) -> None:
        """写入概览 Sheet"""
        ws = wb.active
        ws.title = "概览"

        # 标题
        ws.merge_cells("A1:D1")
        title_cell = ws["A1"]
        title_cell.value = f"清洗报告 - {task_name}"
        title_cell.font = self._TITLE_FONT
        title_cell.alignment = Alignment(horizontal="center")

        # 基本信息区
        info_data = [
            ("任务 ID", task_id),
            ("任务名称", task_name),
            ("生成时间", datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
        ]

        for i, (label, value) in enumerate(info_data, start=3):
            ws.cell(row=i, column=1, value=label).font = Font(bold=True)
            ws.cell(row=i, column=2, value=value)

        # 统计区
        stat_start_row = 7
        ws.cell(row=stat_start_row, column=1, value="统计项").font = self._SUBTITLE_FONT
        ws.cell(row=stat_start_row, column=2, value="数量").font = self._SUBTITLE_FONT
        ws.cell(row=stat_start_row, column=3, value="占比").font = self._SUBTITLE_FONT

        pass_rate = f"{success_rows / total_rows * 100:.1f}%" if total_rows > 0 else "0.0%"

        stats = [
            ("总行数", total_rows, "100%"),
            ("成功行数", success_rows, pass_rate),
            ("失败行数", fail_rows, f"{fail_rows / total_rows * 100:.1f}%" if total_rows > 0 else "0.0%"),
            ("跳过行数", skip_rows, f"{skip_rows / total_rows * 100:.1f}%" if total_rows > 0 else "0.0%"),
            ("通过率", "", pass_rate),
        ]

        for i, (label, count, rate) in enumerate(stats, start=stat_start_row + 1):
            ws.cell(row=i, column=1, value=label).fill = self._STAT_LABEL_FILL
            ws.cell(row=i, column=2, value=count).fill = self._STAT_VALUE_FILL
            ws.cell(row=i, column=3, value=rate).fill = self._STAT_VALUE_FILL

            for col in range(1, 4):
                ws.cell(row=i, column=col).border = self._THIN_BORDER

        # 列宽
        ws.column_dimensions["A"].width = 15
        ws.column_dimensions["B"].width = 20
        ws.column_dimensions["C"].width = 15
        ws.column_dimensions["D"].width = 15

    def _write_field_stats_sheet(
        self,
        wb: Workbook,
        field_stats: List[Dict[str, Any]],
    ) -> None:
        """写入字段统计 Sheet"""
        ws = wb.create_sheet("字段统计")

        headers = ["字段名", "总数", "通过", "失败", "跳过", "置空", "丢弃", "通过率"]
        self._write_header_row(ws, headers, row=1)

        for row_idx, stat in enumerate(field_stats, start=2):
            total = stat.get("total", 0)
            pass_count = stat.get("pass", 0)
            fail_count = stat.get("fail", 0)
            skip_count = stat.get("skip", 0)
            nullify_count = stat.get("nullify", 0)
            discard_count = stat.get("discard", 0)
            rate = f"{pass_count / total * 100:.1f}%" if total > 0 else "0.0%"

            values = [
                stat.get("field", ""),
                total,
                pass_count,
                fail_count,
                skip_count,
                nullify_count,
                discard_count,
                rate,
            ]

            for col_idx, value in enumerate(values, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.border = self._THIN_BORDER

                # 通过率着色
                if col_idx == 8 and total > 0:
                    ratio = pass_count / total
                    if ratio >= 0.9:
                        cell.fill = self._SUCCESS_FILL
                    elif ratio >= 0.7:
                        cell.fill = self._WARNING_FILL
                    else:
                        cell.fill = self._ERROR_FILL

        self._auto_adjust_column_width(ws, headers)

    def _write_error_details_sheet(
        self,
        wb: Workbook,
        error_details: List[Dict[str, Any]],
    ) -> None:
        """写入异常明细 Sheet"""
        ws = wb.create_sheet("异常明细")

        headers = ["行号", "字段", "原始值", "插件", "错误信息"]
        self._write_header_row(ws, headers, row=1)

        for row_idx, detail in enumerate(error_details, start=2):
            values = [
                detail.get("row", ""),
                detail.get("field", ""),
                str(detail.get("original_value", "")),
                detail.get("plugin", ""),
                detail.get("message", ""),
            ]

            for col_idx, value in enumerate(values, start=1):
                cell = ws.cell(row=row_idx, column=col_idx, value=value)
                cell.border = self._THIN_BORDER

        self._auto_adjust_column_width(ws, headers)

    @staticmethod
    def _auto_adjust_column_width(ws, headers: List[str], min_width: int = 10, max_width: int = 50) -> None:
        """根据内容自动调整列宽"""
        for col_idx, header in enumerate(headers, start=1):
            col_letter = get_column_letter(col_idx)
            # 取表头宽度和内容最大宽度的较大值
            header_width = len(str(header)) * 2 + 2  # 中文字符宽度约为英文2倍

            max_content_width = 0
            for row in ws.iter_rows(min_row=2, min_col=col_idx, max_col=col_idx, values_only=True):
                for cell_value in row:
                    if cell_value is not None:
                        content_width = len(str(cell_value)) * 1.2 + 2
                        max_content_width = max(max_content_width, content_width)

            width = max(header_width, max_content_width, min_width)
            width = min(width, max_width)
            ws.column_dimensions[col_letter].width = width
