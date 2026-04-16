"""
DataScrub 服务层测试
测试数据源接入、清洗流水线、插件系统、导出服务等核心业务逻辑
"""
import os
import tempfile

import pytest

from app.plugins.base import BasePlugin, PluginConfig, PluginOutput, ValidateResult, FailAction
from app.plugins.registry import PluginRegistry, get_registry
from app.plugins.manager import PluginManager, get_plugin_manager
from app.services.datasource import create_datasource
from app.services.datasource.base import DataSource, DataSourceResult, DataSourceError
from app.services.datasource.csv_source import CsvSource
from app.services.datasource.excel_source import ExcelSource
from app.services.datasource.db_source import DbSource
from app.services.pipeline.engine import PipelineEngine
from app.services.pipeline.context import PipelineContext
from app.services.pipeline.result import PipelineResult, StageResult, DiscardedRecord
from app.services.export import ExportService


# ============================================================
# DataSource 工厂方法测试
# ============================================================

class TestDataSourceFactory:
    """数据源工厂方法测试"""

    def test_create_excel_source(self):
        """创建 Excel 数据源"""
        ds = create_datasource("excel")
        assert isinstance(ds, ExcelSource)

    def test_create_csv_source(self):
        """创建 CSV 数据源"""
        ds = create_datasource("csv")
        assert isinstance(ds, CsvSource)

    def test_create_db_source(self):
        """创建数据库数据源"""
        ds = create_datasource("database")
        assert isinstance(ds, DbSource)

    def test_create_unsupported_source(self):
        """不支持的类型应抛出 ValueError"""
        with pytest.raises(ValueError, match="不支持的数据源类型"):
            create_datasource("json")


# ============================================================
# CSV 数据源测试
# ============================================================

class TestCsvSource:
    """CSV 数据源测试"""

    @pytest.fixture()
    def csv_file(self):
        """创建测试 CSV 文件"""
        content = "姓名,手机号,地址\n"
        content += "张三,13800138001,广东省广州市\n"
        content += "李四,13900139002,北京市\n"
        content += "王五,13700137003,上海市\n"

        file_path = os.path.join(tempfile.gettempdir(), "test_csv_source.csv")
        with open(file_path, "w", encoding="utf-8", newline="") as f:
            f.write(content)
        yield file_path
        if os.path.exists(file_path):
            os.remove(file_path)

    def test_csv_connect_and_read(self, csv_file: str):
        """CSV 连接和读取"""
        ds = CsvSource()
        ds.connect({"file_path": csv_file})

        headers = ds.get_headers()
        assert headers == ["姓名", "手机号", "地址"]

        all_rows = []
        for batch in ds.read_rows():
            all_rows.extend(batch)

        assert len(all_rows) == 3
        assert all_rows[0]["姓名"] == "张三"
        assert all_rows[0]["手机号"] == "13800138001"
        ds.close()

    def test_csv_read_all(self, csv_file: str):
        """CSV read_all 方法"""
        ds = CsvSource()
        ds.connect({"file_path": csv_file})
        result = ds.read_all()
        assert isinstance(result, DataSourceResult)
        assert result.total_count == 3
        assert len(result.headers) == 3
        ds.close()

    def test_csv_not_connected(self):
        """未连接时操作应报错"""
        ds = CsvSource()
        with pytest.raises(Exception):
            ds.get_headers()
        with pytest.raises(Exception):
            next(ds.read_rows())  # 生成器需要消费才会触发异常

    def test_csv_file_not_found(self):
        """文件不存在应报错"""
        ds = CsvSource()
        with pytest.raises(Exception):
            ds.connect({"file_path": "/tmp/nonexistent_file_12345.csv"})

    def test_csv_missing_file_path(self):
        """缺少 file_path 配置应报错"""
        ds = CsvSource()
        with pytest.raises(DataSourceError, match="缺少必要配置项"):
            ds.connect({})

    def test_csv_reentrant_read(self, csv_file: str):
        """CSV read_rows 可重入"""
        ds = CsvSource()
        ds.connect({"file_path": csv_file})

        # 两次读取都应成功
        rows1 = []
        for batch in ds.read_rows():
            rows1.extend(batch)

        rows2 = []
        for batch in ds.read_rows():
            rows2.extend(batch)

        assert len(rows1) == len(rows2) == 3
        ds.close()


# ============================================================
# Excel 数据源测试
# ============================================================

class TestExcelSource:
    """Excel 数据源测试"""

    @pytest.fixture()
    def excel_file(self):
        """创建测试 Excel 文件"""
        from openpyxl import Workbook
        wb = Workbook()
        ws = wb.active
        ws.append(["姓名", "手机号", "地址"])
        ws.append(["张三", "13800138001", "广东省广州市"])
        ws.append(["李四", "13900139002", "北京市"])

        file_path = os.path.join(tempfile.gettempdir(), "test_excel_source.xlsx")
        wb.save(file_path)
        wb.close()
        yield file_path
        if os.path.exists(file_path):
            os.remove(file_path)

    def test_excel_connect_and_read(self, excel_file: str):
        """Excel 连接和读取"""
        ds = ExcelSource()
        ds.connect({"file_path": excel_file})

        headers = ds.get_headers()
        assert "姓名" in headers
        assert "手机号" in headers

        all_rows = []
        for batch in ds.read_rows():
            all_rows.extend(batch)

        assert len(all_rows) == 2
        ds.close()

    def test_excel_read_all(self, excel_file: str):
        """Excel read_all"""
        ds = ExcelSource()
        ds.connect({"file_path": excel_file})
        result = ds.read_all()
        assert result.total_count == 2
        ds.close()

    def test_excel_file_not_found(self):
        """文件不存在"""
        ds = ExcelSource()
        with pytest.raises(Exception):
            ds.connect({"file_path": "/tmp/nonexistent_12345.xlsx"})

    def test_excel_not_connected_error(self):
        """未连接操作"""
        ds = ExcelSource()
        with pytest.raises(DataSourceError, match="数据源未连接"):
            ds.get_headers()


# ============================================================
# DbSource 测试
# ============================================================

class TestDbSource:
    """数据库数据源测试"""

    def test_sql_injection_prevention(self):
        """SQL 注入防护"""
        ds = DbSource()
        with pytest.raises(DataSourceError, match="表名格式不合法"):
            ds.connect({
                "connection_string": "sqlite:///test.db",
                "table_name": "users; DROP TABLE users--",
            })

    def test_missing_connection_string(self):
        """缺少连接字符串"""
        ds = DbSource()
        with pytest.raises(DataSourceError, match="缺少必要配置项"):
            ds.connect({"table_name": "users"})

    def test_missing_query_and_table(self):
        """缺少 query 和 table_name"""
        ds = DbSource()
        with pytest.raises(DataSourceError, match="必须提供 query 或 table_name"):
            ds.connect({"connection_string": "sqlite:///test.db"})

    def test_test_connection_sqlite(self):
        """SQLite 连接测试"""
        db_path = os.path.join(tempfile.gettempdir(), "test_sqlite.db")
        conn_str = f"sqlite:///{db_path}"

        try:
            ds = DbSource()
            result = ds.test_connection(conn_str)
            assert result["success"] is True
            assert result["dialect"] == "sqlite"
        finally:
            if os.path.exists(db_path):
                os.remove(db_path)

    def test_test_connection_invalid(self):
        """无效连接字符串"""
        ds = DbSource()
        result = ds.test_connection("invalid+connection://string")
        assert result["success"] is False


# ============================================================
# 插件注册中心测试
# ============================================================

class TestPluginRegistry:
    """插件注册中心测试"""

    def test_register_plugin(self):
        """注册插件"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        plugin = TrimPlugin()
        registry.register(plugin)
        assert registry.exists("trim")
        assert registry.count() == 1

    def test_register_duplicate_skip(self):
        """重复注册同版本插件应跳过"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        registry.register(TrimPlugin())
        registry.register(TrimPlugin())  # 同版本同类型，跳过
        assert registry.count() == 1

    def test_unregister_plugin(self):
        """卸载插件"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        registry.register(TrimPlugin())
        assert registry.unregister("trim") is True
        assert registry.count() == 0

    def test_unregister_nonexistent(self):
        """卸载不存在的插件"""
        registry = PluginRegistry()
        assert registry.unregister("nonexistent") is False

    def test_get_plugin(self):
        """获取插件"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        plugin = TrimPlugin()
        registry.register(plugin)
        retrieved = registry.get("trim")
        assert retrieved is not None
        assert retrieved.name == "trim"

    def test_get_nonexistent_plugin(self):
        """获取不存在的插件"""
        registry = PluginRegistry()
        assert registry.get("nonexistent") is None

    def test_list_all(self):
        """列出所有插件"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        from app.plugins.builtins.empty_check import EmptyCheckPlugin
        registry.register(TrimPlugin())
        registry.register(EmptyCheckPlugin())
        assert len(registry.list_all()) == 2

    def test_list_names(self):
        """列出所有插件名"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        registry.register(TrimPlugin())
        assert "trim" in registry.list_names()

    def test_clear(self):
        """清空注册中心"""
        registry = PluginRegistry()
        from app.plugins.builtins.trim import TrimPlugin
        registry.register(TrimPlugin())
        registry.clear()
        assert registry.count() == 0

    def test_auto_discover(self):
        """自动发现内置插件"""
        registry = PluginRegistry()
        from app.config import PLUGIN_DIR
        count = registry.auto_discover(str(PLUGIN_DIR))
        assert count == 10  # 10个内置插件
        assert registry.count() == 10

    def test_auto_discover_invalid_dir(self):
        """无效目录应返回 0"""
        registry = PluginRegistry()
        count = registry.auto_discover("/tmp/nonexistent_dir_12345")
        assert count == 0


# ============================================================
# 插件管理器测试
# ============================================================

class TestPluginManager:
    """插件管理器测试"""

    @pytest.fixture()
    def manager(self):
        """创建测试用插件管理器"""
        mgr = PluginManager()
        # 手动注册所有内置插件
        from app.plugins.builtins import (
            TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
            PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
            RegexPlugin, CertificateNoPlugin,
        )
        for cls in [TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
                     PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
                     RegexPlugin, CertificateNoPlugin]:
            if not mgr.registry.exists(cls().name):
                mgr.registry.register(cls())
        return mgr

    def test_list_plugins(self, manager: PluginManager):
        """列出插件信息"""
        plugins = manager.list_plugins()
        assert len(plugins) == 10
        assert all("name" in p and "description" in p for p in plugins)

    def test_get_plugin(self, manager: PluginManager):
        """获取插件实例"""
        plugin = manager.get_plugin("trim")
        assert plugin is not None
        assert plugin.name == "trim"

    def test_execute_plugin(self, manager: PluginManager):
        """执行单个插件"""
        config = PluginConfig()
        output = manager.execute_plugin("trim", "  hello  ", config)
        assert output.value == "hello"
        assert output.result == ValidateResult.PASS

    def test_execute_plugin_not_found(self, manager: PluginManager):
        """执行不存在的插件"""
        with pytest.raises(ValueError, match="插件不存在"):
            manager.execute_plugin("nonexistent", "test", PluginConfig())

    def test_execute_plugins_for_field_single(self, manager: PluginManager):
        """单插件字段执行"""
        bindings = [{
            "plugin_name": "trim",
            "is_required": False,
            "fail_action": "nullify",
            "plugin_params": {},
        }]
        output = manager.execute_plugins_for_field(bindings, "  hello  ")
        assert output.value == "hello"

    def test_execute_plugins_for_field_chain(self, manager: PluginManager):
        """多插件链式执行"""
        bindings = [
            {
                "plugin_name": "trim",
                "is_required": False,
                "fail_action": "nullify",
                "plugin_params": {},
            },
            {
                "plugin_name": "empty_check",
                "is_required": False,
                "fail_action": "nullify",
                "plugin_params": {},
            },
        ]
        output = manager.execute_plugins_for_field(bindings, "  hello  ")
        assert output.result == ValidateResult.PASS

    def test_execute_plugins_for_field_fail_nullify(self, manager: PluginManager):
        """校验失败 - nullify 动作"""
        bindings = [{
            "plugin_name": "empty_check",
            "is_required": True,
            "fail_action": "nullify",
            "plugin_params": {},
        }]
        output = manager.execute_plugins_for_field(bindings, "")
        assert output.result == ValidateResult.FAIL

    def test_execute_plugins_for_field_fail_discard(self, manager: PluginManager):
        """校验失败 - discard 动作"""
        bindings = [{
            "plugin_name": "empty_check",
            "is_required": True,
            "fail_action": "discard",
            "plugin_params": {},
        }]
        output = manager.execute_plugins_for_field(bindings, "")
        assert output.result == ValidateResult.FAIL
        assert "discard" in (output.message or "")

    def test_validate_plugin_params_valid(self, manager: PluginManager):
        """验证插件参数 - 有效"""
        errors = manager.validate_plugin_params("regex", {"pattern": "\\d+"})
        assert errors == []

    def test_validate_plugin_params_missing_required(self, manager: PluginManager):
        """验证插件参数 - 缺少必填"""
        errors = manager.validate_plugin_params("regex", {})
        assert len(errors) > 0
        assert any("缺少必填参数" in e for e in errors)

    def test_validate_plugin_params_type_mismatch(self, manager: PluginManager):
        """验证插件参数 - 类型不匹配"""
        errors = manager.validate_plugin_params("regex", {"pattern": 123})
        assert len(errors) > 0

    def test_validate_plugin_params_nonexistent(self, manager: PluginManager):
        """验证插件参数 - 插件不存在"""
        errors = manager.validate_plugin_params("nonexistent", {})
        assert len(errors) > 0

    def test_execute_plugins_empty_bindings(self, manager: PluginManager):
        """空插件绑定列表"""
        output = manager.execute_plugins_for_field([], "test")
        assert output.result == ValidateResult.SKIP

    def test_execute_plugins_unknown_plugin(self, manager: PluginManager):
        """绑定中包含未知插件应跳过"""
        bindings = [{
            "plugin_name": "nonexistent_plugin",
            "is_required": False,
            "fail_action": "nullify",
            "plugin_params": {},
        }]
        output = manager.execute_plugins_for_field(bindings, "test")
        # 未知插件被跳过，无有效绑定 → SKIP
        assert output.result == ValidateResult.SKIP


# ============================================================
# BasePlugin 核心 execute 逻辑测试
# ============================================================

class TestBasePluginExecute:
    """BasePlugin.execute 核心逻辑测试"""

    @pytest.fixture()
    def trim_plugin(self):
        from app.plugins.builtins.trim import TrimPlugin
        return TrimPlugin()

    def test_execute_pass(self, trim_plugin):
        """校验通过 → 执行 process"""
        config = PluginConfig()
        output = trim_plugin.execute("  hello  ", config)
        assert output.result == ValidateResult.PASS
        assert output.value == "hello"
        assert output.original_value == "  hello  "

    def test_execute_none_optional(self, trim_plugin):
        """None 值 + 非必填 → SKIP"""
        config = PluginConfig(is_required=False)
        output = trim_plugin.execute(None, config)
        assert output.result == ValidateResult.SKIP
        assert output.value is None

    def test_execute_none_required(self, trim_plugin):
        """None 值 + 必填 → FAIL"""
        config = PluginConfig(is_required=True)
        output = trim_plugin.execute(None, config)
        assert output.result == ValidateResult.FAIL


# ============================================================
# Pipeline Context 测试
# ============================================================

class TestPipelineContext:
    """清洗上下文测试"""

    def test_context_init(self):
        """上下文初始化"""
        ctx = PipelineContext(task_id=1)
        assert ctx.task_id == 1
        assert ctx.raw_data == []
        assert ctx.working_data == []
        assert ctx.current_stage == 0

    def test_add_discarded(self):
        """添加弃用记录"""
        ctx = PipelineContext(task_id=1)
        ctx.add_discarded({"name": "test"}, reason="测试弃用", failed_field="name", stage="测试")
        assert len(ctx.discarded) == 1
        assert ctx.discarded[0]["reason"] == "测试弃用"

    def test_increment_nullified(self):
        """增加置空计数"""
        ctx = PipelineContext(task_id=1)
        ctx.increment_nullified("姓名")
        ctx.increment_nullified("姓名")
        ctx.increment_nullified("手机号")
        assert ctx.field_nullified["姓名"] == 2
        assert ctx.field_nullified["手机号"] == 1

    def test_stage_name(self):
        """阶段名称"""
        ctx = PipelineContext(task_id=1)
        assert ctx.stage_name == "未开始"
        ctx.current_stage = 1
        assert ctx.stage_name == "数据源接入"
        ctx.current_stage = 4
        assert ctx.stage_name == "插件处理链"

    def test_set_stage_result(self):
        """设置阶段结果"""
        ctx = PipelineContext(task_id=1)
        result = StageResult(stage_name="测试", input_count=10, output_count=8)
        ctx.set_stage_result("测试", result)
        assert "测试" in ctx.stage_results

    def test_add_error(self):
        """添加错误"""
        ctx = PipelineContext(task_id=1)
        ctx.add_error("出错了")
        assert len(ctx.errors) == 1
        assert ctx.errors[0] == "出错了"


# ============================================================
# Pipeline Result 测试
# ============================================================

class TestPipelineResult:
    """清洗结果测试"""

    def test_valid_rate(self):
        """有效率计算"""
        result = PipelineResult(valid_data=[], discarded_data=[], total=100, valid_count=80, discarded_count=20)
        assert result.valid_rate == 80.0

    def test_valid_rate_zero_total(self):
        """总数为 0 时有效率"""
        result = PipelineResult(valid_data=[], discarded_data=[], total=0, valid_count=0, discarded_count=0)
        assert result.valid_rate == 0.0

    def test_discarded_rate(self):
        """弃用率计算"""
        result = PipelineResult(valid_data=[], discarded_data=[], total=100, valid_count=80, discarded_count=20)
        assert result.discarded_rate == 20.0


# ============================================================
# PipelineEngine 辅助方法测试
# ============================================================

class TestPipelineEngineHelpers:
    """PipelineEngine 静态/辅助方法测试"""

    def test_is_empty_none(self):
        assert PipelineEngine._is_empty(None) is True

    def test_is_empty_empty_string(self):
        assert PipelineEngine._is_empty("") is True
        assert PipelineEngine._is_empty("   ") is True

    def test_is_empty_non_empty(self):
        assert PipelineEngine._is_empty("hello") is False
        assert PipelineEngine._is_empty(0) is False
        assert PipelineEngine._is_empty(False) is False

    def test_is_empty_nan(self):
        assert PipelineEngine._is_empty(float("nan")) is True

    def test_infer_type_int(self):
        """整数转换"""
        assert PipelineEngine._infer_type("42") == 42
        assert isinstance(PipelineEngine._infer_type("42"), int)

    def test_infer_type_float(self):
        """浮点转换"""
        assert PipelineEngine._infer_type("3.14") == 3.14
        assert isinstance(PipelineEngine._infer_type("3.14"), float)

    def test_infer_type_leading_zero_preserved(self):
        """前导零保持字符串"""
        assert PipelineEngine._infer_type("007") == "007"
        assert PipelineEngine._infer_type("01.5") == "01.5"

    def test_infer_type_zero(self):
        """零转换"""
        assert PipelineEngine._infer_type("0") == 0
        assert PipelineEngine._infer_type("0.0") == 0.0

    def test_infer_type_long_number_preserved(self):
        """超长数字保持字符串 (身份证号等)"""
        assert PipelineEngine._infer_type("110101199001011234") == "110101199001011234"

    def test_infer_type_non_number(self):
        """非数字字符串保持原样"""
        assert PipelineEngine._infer_type("hello") == "hello"

    def test_infer_type_non_string(self):
        """非字符串类型保持原样"""
        assert PipelineEngine._infer_type(42) == 42
        assert PipelineEngine._infer_type(None) is None

    def test_generate_id_uuid(self):
        """UUID 生成"""
        id1 = PipelineEngine._generate_id("UUID")
        assert len(id1) > 0
        assert "-" in id1

    def test_generate_id_uuid_no_dash(self):
        """UUID 无横线生成"""
        id1 = PipelineEngine._generate_id("UUID_NO_DASH")
        assert "-" not in id1

    def test_generate_id_with_prefix(self):
        """带前缀的 ID 生成"""
        id1 = PipelineEngine._generate_id("UUID", prefix="USR_")
        assert id1.startswith("USR_")

    def test_generate_id_snowflake(self):
        """雪花 ID"""
        id1 = PipelineEngine._generate_id("SNOWFLAKE")
        assert len(id1) > 0

    def test_generate_id_custom(self):
        """自定义 ID"""
        id1 = PipelineEngine._generate_id("CUSTOM")
        assert len(id1) > 0

    def test_is_duplicate_header(self):
        """重复表头行判断"""
        header_set = {"姓名", "手机号", "地址"}
        row = {"col1": "姓名", "col2": "手机号", "col3": "地址"}
        assert PipelineEngine._is_duplicate_header(row, header_set) is True

    def test_is_not_duplicate_header(self):
        """非重复表头行"""
        header_set = {"姓名", "手机号", "地址"}
        row = {"col1": "张三", "col2": "13800138001", "col3": "北京"}
        assert PipelineEngine._is_duplicate_header(row, header_set) is False


# ============================================================
# Export Service 测试
# ============================================================

class TestExportService:
    """导出服务测试"""

    @pytest.fixture()
    def export_service(self):
        """创建导出服务"""
        export_dir = os.path.join(tempfile.gettempdir(), "datascrub_test_export")
        return ExportService(export_dir=export_dir)

    def test_export_data(self, export_service: ExportService):
        """导出数据到 Excel"""
        headers = ["姓名", "手机号"]
        rows = [
            {"姓名": "张三", "手机号": "13800138001"},
            {"姓名": "李四", "手机号": "13900139002"},
        ]
        file_path = export_service.export_data(task_id=1, headers=headers, rows=rows)
        assert os.path.exists(file_path)
        assert file_path.endswith(".xlsx")
        # 清理
        os.remove(file_path)

    def test_export_data_with_filename(self, export_service: ExportService):
        """自定义文件名导出"""
        headers = ["姓名"]
        rows = [{"姓名": "测试"}]
        file_path = export_service.export_data(
            task_id=1, headers=headers, rows=rows, filename="custom_export.xlsx"
        )
        assert os.path.exists(file_path)
        assert "custom_export" in file_path
        os.remove(file_path)

    def test_export_report(self, export_service: ExportService):
        """导出清洗报告"""
        field_stats = [
            {"field": "姓名", "total": 100, "pass": 95, "fail": 5, "skip": 0, "nullify": 5, "discard": 0},
        ]
        file_path = export_service.export_report(
            task_id=1,
            task_name="测试报告",
            total_rows=100,
            success_rows=95,
            fail_rows=5,
            skip_rows=0,
            field_stats=field_stats,
        )
        assert os.path.exists(file_path)
        assert file_path.endswith(".xlsx")
        os.remove(file_path)

    def test_export_report_with_errors(self, export_service: ExportService):
        """导出包含异常明细的报告"""
        field_stats = [
            {"field": "手机号", "total": 50, "pass": 45, "fail": 5, "skip": 0, "nullify": 5, "discard": 0},
        ]
        error_details = [
            {"row": 3, "field": "手机号", "original_value": "123", "plugin": "phone_number", "message": "格式错误"},
        ]
        file_path = export_service.export_report(
            task_id=2,
            task_name="异常报告",
            total_rows=50,
            success_rows=45,
            fail_rows=5,
            skip_rows=0,
            field_stats=field_stats,
            error_details=error_details,
        )
        assert os.path.exists(file_path)
        os.remove(file_path)

    def test_export_empty_data(self, export_service: ExportService):
        """导出空数据"""
        headers = ["姓名", "手机号"]
        rows = []
        file_path = export_service.export_data(task_id=3, headers=headers, rows=rows)
        assert os.path.exists(file_path)
        os.remove(file_path)
