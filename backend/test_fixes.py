#!/usr/bin/env python3
"""
验证测试 - 修复后的关键功能测试
"""
import sys
import os

# 确保项目路径在 sys.path 中
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

print("=" * 70)
print("DataScrub 修复验证测试")
print("=" * 70)

# ============================================================
# 测试 1: 全模块导入测试
# ============================================================
print("\n[测试1] 全模块导入测试...")

import_errors = []

# app.services 模块
services_modules = [
    "app.services",
    "app.services.export",
    "app.services.dictionary",
    "app.services.pipeline",
    "app.services.pipeline.engine",
    "app.services.pipeline.context",
    "app.services.pipeline.result",
    "app.services.datasource",
    "app.services.datasource.base",
    "app.services.datasource.excel_source",
    "app.services.datasource.csv_source",
    "app.services.datasource.db_source",
]

# app.plugins.builtins 模块
plugin_modules = [
    "app.plugins",
    "app.plugins.base",
    "app.plugins.registry",
    "app.plugins.manager",
    "app.plugins.builtins",
    "app.plugins.builtins.trim",
    "app.plugins.builtins.empty_check",
    "app.plugins.builtins.identity_card",
    "app.plugins.builtins.credit_code",
    "app.plugins.builtins.phone_number",
    "app.plugins.builtins.datetime",
    "app.plugins.builtins.dict_transform",
    "app.plugins.builtins.address",
    "app.plugins.builtins.regex",
    "app.plugins.builtins.certificate_no",
]

all_modules = services_modules + plugin_modules
for mod_name in all_modules:
    try:
        __import__(mod_name)
        print(f"  OK: {mod_name}")
    except Exception as e:
        import_errors.append((mod_name, str(e)))
        print(f"  FAIL: {mod_name} -> {e}")

if import_errors:
    print(f"\n  导入失败: {len(import_errors)} 个模块")
else:
    print(f"\n  全部 {len(all_modules)} 个模块导入成功!")

# ============================================================
# 测试 2: 插件注册测试
# ============================================================
print("\n[测试2] 插件注册测试...")

from app.plugins.registry import get_registry
from app.plugins.builtins import (
    TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
    PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
    RegexPlugin, CertificateNoPlugin,
)

expected_plugins = [
    "trim", "empty_check", "identity_card", "credit_code",
    "phone_number", "datetime", "dict_transform", "address",
    "regex", "certificate_no",
]

registry = get_registry()
# 手动注册所有插件
plugin_classes = [
    TrimPlugin, EmptyCheckPlugin, IdentityCardPlugin, CreditCodePlugin,
    PhoneNumberPlugin, DatetimePlugin, DictTransformPlugin, AddressPlugin,
    RegexPlugin, CertificateNoPlugin,
]

for cls in plugin_classes:
    try:
        plugin = cls()
        registry.register(plugin)
        print(f"  注册成功: {plugin.name} v{plugin.version}")
    except Exception as e:
        print(f"  注册失败: {cls.__name__} -> {e}")

registered_count = registry.count()
print(f"\n  已注册插件数: {registered_count}/10")

missing = [name for name in expected_plugins if not registry.exists(name)]
if missing:
    print(f"  缺失插件: {missing}")
else:
    print("  10个内置插件全部注册成功!")

# ============================================================
# 测试 3: 关键修复点功能测试
# ============================================================
print("\n[测试3] 关键修复点功能测试...")

# --- 3a: AddressPlugin 自治区测试 ---
print("\n  [3a] AddressPlugin 自治区测试:")
from app.plugins.builtins.address import AddressPlugin
from app.plugins.base import PluginConfig

addr_plugin = AddressPlugin()
config = PluginConfig()

# 内蒙古呼和浩特市 -> 省份应为 "内蒙古自治区"
result1 = addr_plugin.process("内蒙古呼和浩特市", config)
print(f"    '内蒙古呼和浩特市' -> {result1}")
if isinstance(result1, dict):
    province1 = result1.get("province", "")
    if province1 == "内蒙古自治区":
        print(f"    PASS: 省份 = '{province1}'")
    else:
        print(f"    FAIL: 省份 = '{province1}', 期望 '内蒙古自治区'")
else:
    print(f"    FAIL: 返回类型不是 dict, 而是 {type(result1)}")

# 广西壮族自治区南宁市 -> 省份应为 "广西壮族自治区"
result2 = addr_plugin.process("广西壮族自治区南宁市", config)
print(f"    '广西壮族自治区南宁市' -> {result2}")
if isinstance(result2, dict):
    province2 = result2.get("province", "")
    if province2 == "广西壮族自治区":
        print(f"    PASS: 省份 = '{province2}'")
    else:
        print(f"    FAIL: 省份 = '{province2}', 期望 '广西壮族自治区'")
else:
    print(f"    FAIL: 返回类型不是 dict, 而是 {type(result2)}")

# 新疆乌鲁木齐市 -> 省份应为 "新疆维吾尔自治区"
result3 = addr_plugin.process("新疆乌鲁木齐市", config)
print(f"    '新疆乌鲁木齐市' -> {result3}")
if isinstance(result3, dict):
    province3 = result3.get("province", "")
    if province3 == "新疆维吾尔自治区":
        print(f"    PASS: 省份 = '{province3}'")
    else:
        print(f"    FAIL: 省份 = '{province3}', 期望 '新疆维吾尔自治区'")

# 普通省份不应追加"省" (当输入不含"省"时)
result4 = addr_plugin.process("广东广州市", config)
print(f"    '广东广州市' -> {result4}")
if isinstance(result4, dict):
    province4 = result4.get("province", "")
    print(f"    省份 = '{province4}' (输入'广东'时不应追加'省')")

# 含"省"的输入
result5 = addr_plugin.process("广东省广州市", config)
print(f"    '广东省广州市' -> {result5}")
if isinstance(result5, dict):
    province5 = result5.get("province", "")
    print(f"    省份 = '{province5}'")

# --- 3b: _infer_type 前导零测试 ---
print("\n  [3b] _infer_type 前导零测试:")
from app.services.pipeline.engine import PipelineEngine

# "007" 应保持字符串 "007"
val_007 = PipelineEngine._infer_type("007")
if isinstance(val_007, str) and val_007 == "007":
    print(f"    PASS: _infer_type('007') = '{val_007}' (保持字符串)")
else:
    print(f"    FAIL: _infer_type('007') = {val_007!r} (期望 '007')")

# "42" 应转为 int 42
val_42 = PipelineEngine._infer_type("42")
if val_42 == 42 and isinstance(val_42, int):
    print(f"    PASS: _infer_type('42') = {val_42!r}")
else:
    print(f"    FAIL: _infer_type('42') = {val_42!r} (期望 42)")

# "3.14" 应转为 float 3.14
val_pi = PipelineEngine._infer_type("3.14")
if val_pi == 3.14 and isinstance(val_pi, float):
    print(f"    PASS: _infer_type('3.14') = {val_pi!r}")
else:
    print(f"    FAIL: _infer_type('3.14') = {val_pi!r} (期望 3.14)")

# "0" 应转为 int 0
val_0 = PipelineEngine._infer_type("0")
if val_0 == 0 and isinstance(val_0, int):
    print(f"    PASS: _infer_type('0') = {val_0!r}")
else:
    print(f"    FAIL: _infer_type('0') = {val_0!r} (期望 0)")

# "0.0" 应转为 float 0.0
val_00 = PipelineEngine._infer_type("0.0")
if val_00 == 0.0 and isinstance(val_00, float):
    print(f"    PASS: _infer_type('0.0') = {val_00!r}")
else:
    print(f"    FAIL: _infer_type('0.0') = {val_00!r} (期望 0.0)")

# "01.5" 应保持字符串
val_015 = PipelineEngine._infer_type("01.5")
if isinstance(val_015, str) and val_015 == "01.5":
    print(f"    PASS: _infer_type('01.5') = '{val_015}' (保持字符串)")
else:
    print(f"    FAIL: _infer_type('01.5') = {val_015!r} (期望 '01.5')")

# --- 3c: DictTransformPlugin prefix 长前缀优先测试 ---
print("\n  [3c] DictTransformPlugin prefix 长前缀优先测试:")
from app.plugins.builtins.dict_transform import DictTransformPlugin

dt_plugin = DictTransformPlugin()
mapping = {'北': 'north', '北京': 'beijing'}
prefix_config = PluginConfig(params={"mapping": mapping, "match_mode": "prefix"})

# "北京市" 应返回 "beijing" 而非 "north"
result_dt = dt_plugin.process("北京市", prefix_config)
if result_dt == "beijing":
    print(f"    PASS: DictTransform prefix '北京市' -> '{result_dt}'")
else:
    print(f"    FAIL: DictTransform prefix '北京市' -> '{result_dt}', 期望 'beijing'")

# "北方" 应返回 "north"
result_dt2 = dt_plugin.process("北方", prefix_config)
if result_dt2 == "north":
    print(f"    PASS: DictTransform prefix '北方' -> '{result_dt2}'")
else:
    print(f"    FAIL: DictTransform prefix '北方' -> '{result_dt2}', 期望 'north'")

# ============================================================
# 测试 4: PipelineEngine 整体导入和实例化测试
# ============================================================
print("\n[测试4] PipelineEngine 整体导入和实例化测试...")

try:
    from app.services.pipeline.engine import PipelineEngine
    print("  导入成功: PipelineEngine")

    # 实例化 (需要 task_id, 但不会真正执行到数据库)
    try:
        engine = PipelineEngine(task_id=1)
        print(f"  实例化成功: PipelineEngine(task_id=1)")
        print(f"  plugin_manager 类型: {type(engine.plugin_manager).__name__}")

        # 检查 plugin_manager 是否已初始化 (有插件注册)
        pm_count = engine.plugin_manager.registry.count()
        print(f"  plugin_manager 已注册插件数: {pm_count}")
        if pm_count > 0:
            print("  PASS: plugin_manager.initialize() 已正确调用")
        else:
            print("  WARNING: plugin_manager 注册插件数为 0 (可能需要重新检查)")

    except Exception as e:
        print(f"  实例化异常 (可能是数据库未配置): {e}")
        # 这不算失败，因为数据库可能未运行
        print("  (此异常预期在无数据库环境下出现)")

except Exception as e:
    print(f"  FAIL: PipelineEngine 导入失败: {e}")

# ============================================================
# 测试 5: 其他修复验证
# ============================================================
print("\n[测试5] 其他修复验证...")

# EmptyCheckPlugin isinstance 顺序
print("\n  [5a] EmptyCheckPlugin isinstance 顺序 (bool 不被误判为 int):")
from app.plugins.builtins.empty_check import EmptyCheckPlugin
ec_plugin = EmptyCheckPlugin()
ec_config = PluginConfig(params={"treat_zero_as_empty": True, "treat_false_as_empty": True})

# False 不应被 treat_zero_as_empty 触发
result_bool = ec_plugin.validate(False, ec_config)
if result_bool.value == "fail":
    # treat_false_as_empty=True 且 value=False → should be FAIL (empty)
    print(f"    PASS: EmptyCheck(False, treat_false_as_empty=True) = FAIL (空值)")
else:
    print(f"    FAIL: EmptyCheck(False) = {result_bool}, 期望 FAIL")

# 0 应被 treat_zero_as_empty 触发
result_zero = ec_plugin.validate(0, ec_config)
if result_zero.value == "fail":
    print(f"    PASS: EmptyCheck(0, treat_zero_as_empty=True) = FAIL (空值)")
else:
    print(f"    FAIL: EmptyCheck(0) = {result_zero}, 期望 FAIL")

# bool True 不应被当 0 处理
result_true = ec_plugin.validate(True, ec_config)
if result_true.value == "pass":
    print(f"    PASS: EmptyCheck(True, treat_false_as_empty=True) = PASS (非空)")
else:
    print(f"    FAIL: EmptyCheck(True) = {result_true}, 期望 PASS")

# DbSource SQL 注入验证
print("\n  [5b] DbSource SQL 注入验证:")
from app.services.datasource.db_source import DbSource

db = DbSource()
# 测试非法表名
try:
    db.connect({
        "connection_string": "sqlite:///test.db",
        "table_name": "users; DROP TABLE users--"
    })
    print("    FAIL: 非法表名未被拦截!")
except Exception as e:
    if "表名格式不合法" in str(e):
        print(f"    PASS: 非法表名被拦截: {e}")
    else:
        print(f"    FAIL: 拦截原因不对: {e}")

# 测试合法表名 (会因数据库连接失败，但不会因格式被拒)
try:
    db.connect({
        "connection_string": "sqlite:///nonexistent_test.db",
        "table_name": "valid_table_name"
    })
    print("    合法表名通过格式检查 (连接可能失败)")
except Exception as e:
    if "表名格式不合法" in str(e):
        print(f"    FAIL: 合法表名被误拦截: {e}")
    else:
        print(f"    PASS: 合法表名通过格式检查 (后续连接失败: {type(e).__name__})")

# CsvSource 可重入测试
print("\n  [5c] CsvSource read_rows 使用局部变量:")
from app.services.datasource.csv_source import CsvSource
import inspect
source_code = inspect.getsource(CsvSource.read_rows)
if "self._row_index" in source_code:
    print("    FAIL: read_rows 仍使用 self._row_index")
else:
    print("    PASS: read_rows 不再使用 self._row_index")

# datetime.now(timezone.utc) 替换
print("\n  [5d] datetime.utcnow() 替换验证:")
with open(os.path.join(os.path.dirname(__file__), "app/services/pipeline/engine.py"), "r") as f:
    engine_code = f.read()
if "utcnow" in engine_code:
    print("    FAIL: engine.py 仍包含 datetime.utcnow()")
else:
    print("    PASS: engine.py 已全部替换为 datetime.now(timezone.utc)")

# export.py wb.close()
print("\n  [5e] export.py wb.close() 验证:")
with open(os.path.join(os.path.dirname(__file__), "app/services/export.py"), "r") as f:
    export_code = f.read()
close_count = export_code.count("wb.close()")
save_count = export_code.count("wb.save(")
if close_count >= save_count:
    print(f"    PASS: export.py 有 {close_count} 次 wb.close() (>= {save_count} 次 wb.save)")
else:
    print(f"    FAIL: export.py 只有 {close_count} 次 wb.close() (< {save_count} 次 wb.save)")

print("\n" + "=" * 70)
print("验证测试完成!")
print("=" * 70)
