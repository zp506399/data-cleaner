"""
DataScrub 清洗流水线执行引擎
10 阶段串行执行: 导入→预处理→去重→核心筛选→插件链→字典转换→通用字段→ID生成→字段映射→导出
"""
import logging
import uuid
import secrets
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

from app.database import SessionLocal
from app.models import CleanTask, FieldMapping, PluginBinding
from app.plugins.base import ValidateResult, FailAction, PluginConfig
from app.plugins.manager import get_plugin_manager

from .context import PipelineContext
from .result import PipelineResult, DiscardedRecord, StageResult

logger = logging.getLogger(__name__)

# 分批处理大小
BATCH_SIZE = 1000

# 阶段名称映射
STAGE_NAMES = {
    1: "数据源接入",
    2: "数据预处理",
    3: "去重处理",
    4: "核心字段筛选",
    5: "插件处理链",
    6: "字典转换",
    7: "通用字段补充",
    8: "组件ID生成",
    9: "字段映射",
    10: "数据导出",
}


class PipelineEngine:
    """清洗流水线执行引擎"""

    def __init__(self, task_id: int):
        """
        初始化引擎

        Args:
            task_id: 清洗任务ID
        """
        self.task_id = task_id
        self.plugin_manager = get_plugin_manager()
        self.plugin_manager.initialize()
        self._db = None

    # ------------------------------------------------------------------
    # 公共入口
    # ------------------------------------------------------------------

    def execute(self) -> PipelineResult:
        """
        执行清洗流水线

        Returns:
            PipelineResult: 清洗结果
        """
        ctx = None
        try:
            # 创建数据库会话
            self._db = SessionLocal()

            # 加载任务配置，创建上下文
            ctx = self._create_context()

            # 更新任务状态: draft → running
            self._update_task_status("running")

            # 10 阶段串行执行
            stages = [
                self._stage_1_import,
                self._stage_2_preprocess,
                self._stage_3_dedup,
                self._stage_4_core_filter,
                self._stage_5_plugin_chain,
                self._stage_6_dict_transform,
                self._stage_7_common_fields,
                self._stage_8_id_generate,
                self._stage_9_field_mapping,
                self._stage_10_export,
            ]

            for idx, stage_fn in enumerate(stages, start=1):
                ctx.current_stage = idx
                logger.info(
                    f"[Task {self.task_id}] 阶段 {idx}/{len(stages)}: {STAGE_NAMES[idx]}"
                )
                stage_fn(ctx)

                # 每阶段后更新任务进度
                self._update_task_progress(ctx)

            # 更新任务状态: running → completed
            self._update_task_status("completed")

            # 构建并保存结果
            result = self._build_result(ctx)
            self._save_result_summary(result)

            logger.info(
                f"[Task {self.task_id}] 清洗完成: "
                f"总计 {result.total}, 有效 {result.valid_count}, "
                f"弃用 {result.discarded_count}"
            )
            return result

        except Exception as e:
            logger.exception(f"[Task {self.task_id}] 清洗失败: {e}")
            if ctx:
                ctx.add_error(str(e))
            self._update_task_status("failed")
            # 即使失败也返回已处理的部分
            if ctx:
                return self._build_result(ctx)
            return PipelineResult(
                valid_data=[],
                discarded_data=[],
                total=0,
                valid_count=0,
                discarded_count=0,
                stage_results={},
            )

        finally:
            if self._db:
                self._db.close()

    # ------------------------------------------------------------------
    # 上下文创建
    # ------------------------------------------------------------------

    def _create_context(self) -> PipelineContext:
        """从数据库加载任务配置，创建清洗上下文"""
        task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()
        if task is None:
            raise ValueError(f"任务不存在: {self.task_id}")

        # 解密 source_config
        from app.utils.crypto import decrypt_config
        if task.source_config:
            task.source_config = decrypt_config(task.source_config)

        task_clean_config = {}
        if isinstance(task.source_config, dict):
            task_clean_config = task.source_config.get("clean_config", {}) or {}

        # 加载字段映射
        field_mappings: List[FieldMapping] = (
            self._db.query(FieldMapping)
            .filter(FieldMapping.task_id == self.task_id)
            .order_by(FieldMapping.sort_order)
            .all()
        )

        # 缓存 task 到 context（避免 N+1 重复查询）

        # 构建字段→插件绑定映射
        plugin_bindings: Dict[str, List[PluginBinding]] = {}
        for fm in field_mappings:
            bindings = (
                self._db.query(PluginBinding)
                .filter(PluginBinding.mapping_id == fm.id)
                .order_by(PluginBinding.sort_order)
                .all()
            )
            if bindings:
                plugin_bindings[fm.excel_header] = bindings

        # 模板应用后会把配置快照写入任务；执行阶段只读取任务自身配置。
        dictionary_configs: Dict[str, Any] = {}
        common_fields = []
        id_strategies = []
        dedup_config = {}

        task_common_fields = task_clean_config.get("common_fields")
        if isinstance(task_common_fields, list):
            common_fields = task_common_fields

        task_id_strategies = task_clean_config.get("id_strategies")
        if isinstance(task_id_strategies, list):
            id_strategies = task_id_strategies

        task_dedup_config = task_clean_config.get("dedup_config")
        if isinstance(task_dedup_config, dict):
            dedup_config = task_dedup_config

        ctx = PipelineContext(
            task_id=self.task_id,
            field_mappings=field_mappings,
            plugin_bindings=plugin_bindings,
            dictionary_configs=dictionary_configs,
            common_fields=common_fields,
            id_strategies=id_strategies,
            dedup_config=dedup_config,
        )
        ctx.task = task  # 缓存 task 对象，避免 N+1 重复查询
        return ctx

    # ------------------------------------------------------------------
    # 阶段 1: 数据源接入
    # ------------------------------------------------------------------

    def _stage_1_import(self, ctx: PipelineContext) -> None:
        """数据源接入 — 读取原始数据到上下文"""
        input_count = len(ctx.raw_data)
        task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()

        if task and task.source_config:
            source_type = task.source_type
            source_config = task.source_config

            # 使用 DataSource 抽象层统一接入
            from app.services.datasource import create_datasource

            # 映射 task source_type 到 datasource 类型
            ds_type_map = {"excel": "excel", "csv": "csv", "database": "database"}
            ds_type = ds_type_map.get(source_type)

            if ds_type:
                try:
                    ds = create_datasource(ds_type)
                    ds.connect(source_config)
                    result = ds.read_all()
                    ctx.raw_data = result.rows
                    ctx.headers = result.headers
                    input_count = len(result.rows)
                    ds.close()
                except Exception as e:
                    logger.error(f"数据源读取失败: {e}")
                    raise

        # 初始化工作数据为原始数据
        ctx.working_data = list(ctx.raw_data)

        # M-05: 强制限制最大处理行数，防止内存溢出
        from app.config import MAX_ROWS
        if len(ctx.working_data) > MAX_ROWS:
            logger.warning(
                f"数据量 {len(ctx.working_data)} 超过限制 {MAX_ROWS}，仅处理前 {MAX_ROWS} 行"
            )
            ctx.working_data = ctx.working_data[:MAX_ROWS]

        ctx.set_stage_result("数据源接入", StageResult(
            stage_name="数据源接入",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={"source_type": task.source_type if task else "unknown"},
        ))

    # ------------------------------------------------------------------
    # 阶段 2: 数据预处理
    # ------------------------------------------------------------------

    def _stage_2_preprocess(self, ctx: PipelineContext) -> None:
        """数据预处理 — 去空行、去重复表头、去除不可见字符、类型推断、统一空值"""
        input_count = len(ctx.working_data)
        cleaned: List[Dict[str, Any]] = []
        discarded_count = 0
        empty_rows = 0
        dup_header_rows = 0

        # 获取表头 (用于判断重复表头行)
        header_set = set(ctx.headers) if ctx.headers else set()

        for row in ctx.working_data:
            # 去空行: 所有值都为 None 或空字符串
            if all(self._is_empty(v) for v in row.values()):
                empty_rows += 1
                discarded_count += 1
                ctx.add_discarded(row, "空行", stage="数据预处理")
                continue

            # 去重复表头行: 行内容与表头完全匹配
            if header_set and self._is_duplicate_header(row, header_set):
                dup_header_rows += 1
                discarded_count += 1
                ctx.add_discarded(row, "重复表头行", stage="数据预处理")
                continue

            # 统一空值: 将各种空白形式统一为 None
            cleaned_row = {}
            for key, value in row.items():
                if self._is_empty(value):
                    cleaned_row[key] = None
                else:
                    # 去除不可见字符
                    if isinstance(value, str):
                        value = self._remove_invisible_chars(value)
                    # 类型推断: 尝试转换数值类型
                    cleaned_row[key] = self._infer_type(value)

            cleaned.append(cleaned_row)

        ctx.working_data = cleaned

        ctx.set_stage_result("数据预处理", StageResult(
            stage_name="数据预处理",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=discarded_count,
            details={
                "empty_rows": empty_rows,
                "duplicate_header_rows": dup_header_rows,
            },
        ))

    # ------------------------------------------------------------------
    # 阶段 3: 去重处理
    # ------------------------------------------------------------------

    def _stage_3_dedup(self, ctx: PipelineContext) -> None:
        """去重处理 — 根据指定字段组合去重"""
        input_count = len(ctx.working_data)

        dedup_config = ctx.dedup_config
        if not dedup_config or not dedup_config.get("enabled"):
            ctx.set_stage_result("去重处理", StageResult(
                stage_name="去重处理",
                input_count=input_count,
                output_count=len(ctx.working_data),
                discarded_count=0,
                details={"enabled": False},
            ))
            return

        key_fields = dedup_config.get("key_fields", [])
        strategy = dedup_config.get("strategy", "keep_first")
        null_key_action = dedup_config.get("null_key_action", "keep")

        seen_keys: Dict[tuple, int] = {}
        unique_rows: List[Dict[str, Any]] = []
        duplicate_count = 0

        for row in ctx.working_data:
            key = tuple(row.get(f) for f in key_fields) if key_fields else tuple(row.values())

            key_is_empty = all(v is None or (isinstance(v, str) and v.strip() == "") for v in key)

            if key_is_empty:
                if null_key_action == "discard":
                    duplicate_count += 1
                    ctx.add_discarded(row, "去重键为空", stage="去重处理")
                else:
                    unique_rows.append(row)
                continue

            if key in seen_keys:
                duplicate_count += 1
                if strategy == "keep_last":
                    old_idx = seen_keys[key]
                    unique_rows[old_idx] = row
            else:
                seen_keys[key] = len(unique_rows)
                unique_rows.append(row)

        ctx.working_data = unique_rows

        ctx.set_stage_result("去重处理", StageResult(
            stage_name="去重处理",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=duplicate_count,
            details={
                "enabled": True,
                "key_fields": key_fields if key_fields else ["all"],
                "strategy": strategy,
                "null_key_action": null_key_action,
            },
        ))

    # ------------------------------------------------------------------
    # 阶段 4: 核心字段筛选
    # ------------------------------------------------------------------

    def _stage_4_core_filter(self, ctx: PipelineContext) -> None:
        """核心字段筛选 — 检查 is_core=True 字段，值 None 或格式不符则弃用"""
        input_count = len(ctx.working_data)
        discarded_count = 0

        # 找出所有核心字段
        core_fields = [fm for fm in ctx.field_mappings if fm.is_core]

        if not core_fields:
            # 没有核心字段配置，跳过
            ctx.set_stage_result("核心字段筛选", StageResult(
                stage_name="核心字段筛选",
                input_count=input_count,
                output_count=len(ctx.working_data),
                discarded_count=0,
                details={"core_fields": []},
            ))
            return

        core_headers = [fm.excel_header for fm in core_fields]

        valid_rows: List[Dict[str, Any]] = []
        for row in ctx.working_data:
            discard = False
            failed_field = ""

            for header in core_headers:
                value = row.get(header)
                if value is None:
                    discard = True
                    failed_field = header
                    break

            if discard:
                discarded_count += 1
                ctx.add_discarded(
                    row,
                    reason=f"核心字段 [{failed_field}] 值为空",
                    failed_field=failed_field,
                    stage="核心字段筛选",
                )
            else:
                valid_rows.append(row)

        ctx.working_data = valid_rows

        ctx.set_stage_result("核心字段筛选", StageResult(
            stage_name="核心字段筛选",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=discarded_count,
            details={"core_fields": core_headers},
        ))

    # ------------------------------------------------------------------
    # 阶段 5: 插件处理链
    # ------------------------------------------------------------------

    def _stage_5_plugin_chain(self, ctx: PipelineContext) -> None:
        """插件处理链 — 按字段逐一执行绑定插件 (validate → process)"""
        input_count = len(ctx.working_data)
        discarded_count = 0
        nullified_count = 0

        # 分批处理
        valid_rows: List[Dict[str, Any]] = []

        for batch_start in range(0, len(ctx.working_data), BATCH_SIZE):
            batch = ctx.working_data[batch_start: batch_start + BATCH_SIZE]

            for row in batch:
                row_discarded = False

                # 遍历每个字段的插件绑定
                for field_name, bindings in ctx.plugin_bindings.items():
                    if field_name not in row:
                        continue

                    value = row[field_name]

                    # 构建插件绑定配置列表
                    binding_configs = []
                    for binding in bindings:
                        binding_configs.append({
                            "plugin_name": binding.plugin_name,
                            "is_required": binding.is_required,
                            "fail_action": binding.fail_action,
                            "plugin_params": binding.plugin_params or {},
                        })

                    # 通过插件管理器执行
                    output = self.plugin_manager.execute_plugins_for_field(
                        binding_configs, value
                    )

                    if output.result == ValidateResult.FAIL:
                        # 使用 should_discard 字段判断是否弃用整行（替代字符串匹配）
                        if output.should_discard:
                            row_discarded = True
                            ctx.add_discarded(
                                row,
                                reason=output.message or "插件校验失败(discard)",
                                failed_field=field_name,
                                stage="插件处理链",
                            )
                            break
                        else:
                            # nullify: 置空该字段
                            row[field_name] = None
                            nullified_count += 1
                            ctx.increment_nullified(field_name)
                    else:
                        # 更新字段值
                        row[field_name] = output.value

                if not row_discarded:
                    valid_rows.append(row)

        ctx.working_data = valid_rows

        ctx.set_stage_result("插件处理链", StageResult(
            stage_name="插件处理链",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=input_count - len(ctx.working_data),
            details={
                "nullified_count": nullified_count,
                "plugin_fields": list(ctx.plugin_bindings.keys()),
            },
        ))

    # ------------------------------------------------------------------
    # 阶段 6: 字典转换
    # ------------------------------------------------------------------

    def _stage_6_dict_transform(self, ctx: PipelineContext) -> None:
        """字典转换 — dict_transform 插件翻译显示值 → 编码值"""
        input_count = len(ctx.working_data)
        transformed_count = 0

        if not ctx.dictionary_configs:
            ctx.set_stage_result("字典转换", StageResult(
                stage_name="字典转换",
                input_count=input_count,
                output_count=len(ctx.working_data),
                discarded_count=0,
                details={"transformed_count": 0},
            ))
            return

        for row in ctx.working_data:
            for field_name, dict_config in ctx.dictionary_configs.items():
                if field_name not in row:
                    continue

                value = row[field_name]
                if value is None:
                    continue

                # 字典映射: label → code
                values_map = dict_config.get("values", {})
                if isinstance(values_map, list):
                    # 列表形式: [{label, code}]
                    values_map = {item["label"]: item["code"] for item in values_map}

                if str(value) in values_map:
                    row[field_name] = values_map[str(value)]
                    transformed_count += 1

        ctx.set_stage_result("字典转换", StageResult(
            stage_name="字典转换",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={"transformed_count": transformed_count},
        ))

    # ------------------------------------------------------------------
    # 阶段 7: 通用字段补充
    # ------------------------------------------------------------------

    def _stage_7_common_fields(self, ctx: PipelineContext) -> None:
        """通用字段补充 — created_by, created_time, data_source 等"""
        input_count = len(ctx.working_data)
        # 使用友好的时间格式：2026-04-16 16:21:07
        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S")
        task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()
        batch_id = f"batch_{self._generate_id('UUID_NO_DASH')}"

        for row in ctx.working_data:
            for field_conf in ctx.common_fields:
                field_name = field_conf.get("field_name", "")
                field_value = field_conf.get("value", "")
                value_type = field_conf.get("value_type", "text")

                if not field_name:
                    continue

                # 支持占位符替换
                if value_type == "timestamp" or field_value == "$TIMESTAMP":
                    row[field_name] = now
                elif value_type == "task_id" or field_value == "$TASK_ID":
                    row[field_name] = self.task_id
                elif value_type == "data_source" or field_value == "$DATA_SOURCE":
                    row[field_name] = task.source_type if task else ""
                elif value_type == "task_name" or field_value == "$TASK_NAME":
                    row[field_name] = task.name if task else ""
                elif value_type == "batch_id" or field_value == "$BATCH_ID":
                    row[field_name] = batch_id
                elif value_type == "row_uuid" or field_value in {"$ROW_UUID", "$UUID"}:
                    row[field_name] = self._generate_id("UUID_NO_DASH")
                else:
                    row[field_name] = field_value

        ctx.set_stage_result("通用字段补充", StageResult(
            stage_name="通用字段补充",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={"fields_added": [f.get("field_name", "") for f in ctx.common_fields]},
        ))

    # ------------------------------------------------------------------
    # 阶段 8: 组件ID生成
    # ------------------------------------------------------------------

    def _stage_8_id_generate(self, ctx: PipelineContext) -> None:
        """组件ID生成 — UUID/UUID_NO_DASH/SNOWFLAKE/CUSTOM"""
        input_count = len(ctx.working_data)

        for row in ctx.working_data:
            for strategy in ctx.id_strategies:
                field_name = strategy.get("field_name", "id")
                id_type = strategy.get("type", "UUID")
                prefix = strategy.get("prefix", "")

                generated_id = self._generate_id(id_type, prefix)
                row[field_name] = generated_id

        ctx.set_stage_result("组件ID生成", StageResult(
            stage_name="组件ID生成",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={"strategies": ctx.id_strategies},
        ))

    # ------------------------------------------------------------------
    # 阶段 9: 字段映射
    # ------------------------------------------------------------------

    def _stage_9_field_mapping(self, ctx: PipelineContext) -> None:
        """字段映射 — Excel 表头 → 数据库字段名"""
        input_count = len(ctx.working_data)

        # 构建映射表: excel_header → db_field
        mapping_dict: Dict[str, str] = {}
        for fm in ctx.field_mappings:
            mapping_dict[fm.excel_header] = fm.db_field

        if not mapping_dict:
            ctx.set_stage_result("字段映射", StageResult(
                stage_name="字段映射",
                input_count=input_count,
                output_count=len(ctx.working_data),
                discarded_count=0,
                details={"mapped_fields": 0},
            ))
            return

        mapped_rows: List[Dict[str, Any]] = []
        for row in ctx.working_data:
            mapped_row: Dict[str, Any] = {}
            for key, value in row.items():
                new_key = mapping_dict.get(key, key)
                mapped_row[new_key] = value
            mapped_rows.append(mapped_row)

        ctx.working_data = mapped_rows

        ctx.set_stage_result("字段映射", StageResult(
            stage_name="字段映射",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={"mapped_fields": len(mapping_dict)},
        ))

    # ------------------------------------------------------------------
    # 阶段 10: 数据导出
    # ------------------------------------------------------------------

    def _stage_10_export(self, ctx: PipelineContext) -> None:
        """数据导出 — 导出 Excel/CSV"""
        input_count = len(ctx.working_data)
        output_file = ""

        task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()

        if task and task.source_config:
            export_format = task.source_config.get("export_format", "csv")
        else:
            export_format = "csv"

        if ctx.working_data:
            try:
                output_file = self._export_data(ctx.working_data, export_format)
            except Exception as e:
                logger.error(f"数据导出失败: {e}")
                ctx.add_error(f"导出失败: {e}")

        ctx.set_stage_result("数据导出", StageResult(
            stage_name="数据导出",
            input_count=input_count,
            output_count=len(ctx.working_data),
            discarded_count=0,
            details={
                "export_format": export_format,
                "output_file": output_file,
            },
        ))

    # ------------------------------------------------------------------
    # 辅助方法
    # ------------------------------------------------------------------

    def _update_task_status(self, status: str) -> None:
        """更新任务状态"""
        try:
            task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()
            if task:
                task.status = status
                task.updated_at = datetime.now(timezone.utc)
                self._db.commit()
        except Exception as e:
            logger.error(f"更新任务状态失败: {e}")
            self._db.rollback()

    def _update_task_progress(self, ctx: PipelineContext) -> None:
        """更新任务进度"""
        try:
            task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()
            if task:
                task.source_config = task.source_config or {}
                task.source_config["progress"] = ctx.current_stage
                task.source_config["current_stage"] = ctx.stage_name
                self._db.commit()
        except Exception as e:
            logger.error(f"更新任务进度失败: {e}")
            self._db.rollback()

    def _save_result_summary(self, result: PipelineResult) -> None:
        """保存结果摘要到任务记录"""
        try:
            task = self._db.query(CleanTask).filter(CleanTask.id == self.task_id).first()
            if task:
                export_stage = result.stage_results.get("数据导出", {})
                export_file = ""
                if isinstance(export_stage, dict):
                    export_file = export_stage.get("details", {}).get("output_file", "")

                # 序列化 discarded_data，处理 datetime 等不可 JSON 序列化的对象
                discarded_data = self._serialize_for_json(result.discarded_data)

                task.result_summary = {
                    "total": result.total,
                    "valid_count": result.valid_count,
                    "discarded_count": result.discarded_count,
                    "field_nullified": result.field_nullified,
                    "discarded_data": discarded_data,
                    "export_file": export_file,
                    "stage_results": {
                        k: v.model_dump() if hasattr(v, "model_dump") else v
                        for k, v in result.stage_results.items()
                    },
                }
                self._db.commit()
        except Exception as e:
            logger.error(f"保存结果摘要失败: {e}")
            self._db.rollback()

    def _serialize_for_json(self, obj: Any) -> Any:
        """
        递归序列化对象，处理 datetime 等不可 JSON 序列化的类型
        """
        if obj is None:
            return None
        if isinstance(obj, datetime):
            return obj.isoformat()
        if isinstance(obj, dict):
            return {k: self._serialize_for_json(v) for k, v in obj.items()}
        if isinstance(obj, (list, tuple)):
            return [self._serialize_for_json(item) for item in obj]
        return obj

    def _build_result(self, ctx: PipelineContext) -> PipelineResult:
        """从上下文构建最终结果"""
        discarded_data = [
            {
                "row_data": d["row_data"],
                "reason": d["reason"],
                "failed_field": d.get("failed_field", ""),
                "stage": d.get("stage", ""),
            }
            for d in ctx.discarded
        ]

        # 序列化 stage_results
        stage_results = {}
        for k, v in ctx.stage_results.items():
            if hasattr(v, "model_dump"):
                stage_results[k] = v.model_dump()
            else:
                stage_results[k] = v

        return PipelineResult(
            valid_data=ctx.working_data,
            discarded_data=discarded_data,
            field_nullified=dict(ctx.field_nullified),
            total=len(ctx.raw_data),
            valid_count=len(ctx.working_data),
            discarded_count=len(ctx.discarded),
            stage_results=stage_results,
        )

    @staticmethod
    def _remove_invisible_chars(value: str) -> str:
        """
        去除字符串中的不可见字符

        包括:
        - 控制字符 (\\u0000-\\u001F, \\u007F-\\u009F)
        - 零宽字符 (\\u200B-\\u200D, \\uFEFF)
        - 不换行空格 (\\u00A0) 转为普通空格
        - 其他 Unicode 格式字符
        """
        import re

        # 先将不换行空格转为普通空格
        value = value.replace("\u00A0", " ")

        # 移除控制字符和其他不可见字符
        # \u0000-\u001F: C0 控制字符
        # \u007F: DEL
        # \u0080-\u009F: C1 控制字符
        # \u200B-\u200D: 零宽空格、零宽非连接符、零宽连接符
        # \uFEFF: BOM / 零宽非断空格
        # \u2028-\u2029: 行分隔符、段落分隔符
        # \u200E-\u200F: 左右标记
        invisible_pattern = re.compile(
            r'[\u0000-\u001F\u007F-\u009F\u200B-\u200D\uFEFF\u2028-\u2029\u200E-\u200F]'
        )
        value = invisible_pattern.sub('', value)

        # 去除首尾空白
        value = value.strip()

        return value

    @staticmethod
    def _is_empty(value: Any) -> bool:
        """判断值是否为空"""
        if value is None:
            return True
        if isinstance(value, str) and value.strip() == "":
            return True
        if isinstance(value, (float,)) and str(value).lower() == "nan":
            return True
        return False

    @staticmethod
    def _is_duplicate_header(row: Dict[str, Any], header_set: set) -> bool:
        """判断行是否为重复表头行"""
        # 使用有序列表比较，避免集合比较误判
        # 当行值列表与表头列表完全一致时才判定为重复表头
        row_values = [str(v).strip() for v in row.values() if v is not None]
        header_values = sorted(header_set)
        return sorted(row_values) == header_values and len(row_values) == len(header_set)

    @staticmethod
    def _infer_type(value: Any) -> Any:
        """类型推断 — 尝试将字符串转为数值

        规则:
          - 带前导零的整数部分保持字符串 (如 "007", "01.5")
          - 合法的零开头浮点数正常转换 (如 "0.5", "0.123")
          - 超长数字字符串保持原样 (如身份证号 "110101199001011234")
        """
        if not isinstance(value, str):
            return value

        stripped = value.strip()

        # 尝试整数
        try:
            int_val = int(stripped)
            # 排除带前导零的非零数字 (如 "007" 应保持为字符串)
            if stripped == str(int_val):
                # 超长数字字符串（>=16位）保持原样，避免身份证号等被转为 int
                if len(stripped) >= 16:
                    return value
                return int_val
        except (ValueError, OverflowError):
            pass

        # 尝试浮点数
        try:
            float_val = float(stripped)
            if not (float("inf") == float_val or float_val != float_val):
                # 检查整数部分是否有前导零：
                # "0.5" → 整数部分 "0"，合法
                # "01.5" → 整数部分 "01"，非法（前导零）
                # "007" → 整数部分 "007"，非法
                dot_pos = stripped.find(".")
                int_part = stripped[:dot_pos] if dot_pos != -1 else stripped
                # 去除符号前缀
                check_part = int_part.lstrip("+-")
                # 整数部分为 "0" 是合法的；前导零且非纯零则保持字符串
                if check_part == "0":
                    return float_val
                if check_part.startswith("0") and len(check_part) > 1:
                    # 如 "007" → 保持字符串, "01.5" → 保持字符串
                    return value
                # 超长数字字符串（>=16位）保持原样
                if len(check_part) >= 16:
                    return value
                return float_val
        except (ValueError, OverflowError):
            pass

        return value

    @staticmethod
    def _generate_id(id_type: str, prefix: str = "") -> str:
        """根据策略生成ID"""
        if id_type == "UUID":
            return f"{prefix}{uuid.uuid4()}"
        elif id_type == "UUID_NO_DASH":
            return f"{prefix}{uuid.uuid4().hex}"
        elif id_type == "SNOWFLAKE":
            # 简化版雪花ID: 时间戳 + 随机数（使用 secrets 保证安全性）
            ts = int(datetime.now(timezone.utc).timestamp() * 1000)
            rand = secrets.randbelow(1000)
            return f"{prefix}{ts}{rand:03d}"
        elif id_type == "CUSTOM":
            return f"{prefix}{uuid.uuid4().hex[:8]}"
        else:
            return f"{prefix}{uuid.uuid4()}"

    def _read_file(
        self,
        source_type: str,
        file_path: str,
        source_config: Dict[str, Any],
    ) -> tuple:
        """读取 Excel/CSV 文件，返回 (data, headers)"""
        import os

        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")

        if source_type == "csv":
            import csv

            data = []
            headers = []
            with open(file_path, "r", encoding="utf-8-sig") as f:
                reader = csv.DictReader(f)
                headers = reader.fieldnames or []
                for row in reader:
                    data.append(dict(row))
            return data, headers

        else:  # excel
            try:
                import openpyxl
            except ImportError:
                raise ImportError("需要安装 openpyxl: pip install openpyxl")

            wb = openpyxl.load_workbook(file_path, read_only=True, data_only=True)
            sheet_name = source_config.get("sheet_name")
            ws = wb[sheet_name] if sheet_name else wb.active

            rows = list(ws.iter_rows(values_only=True))
            if not rows:
                return [], []

            headers = [str(h) if h is not None else f"column_{i}" for i, h in enumerate(rows[0])]
            data = []
            for row_values in rows[1:]:
                row_dict = {}
                for i, val in enumerate(row_values):
                    if i < len(headers):
                        row_dict[headers[i]] = val
                data.append(row_dict)

            wb.close()
            return data, headers

    def _export_data(
        self,
        data: List[Dict[str, Any]],
        export_format: str,
    ) -> str:
        """导出数据到文件，返回文件路径"""
        import os
        from app.config import EXPORT_DIR

        os.makedirs(EXPORT_DIR, exist_ok=True)

        timestamp = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")
        base_name = f"task_{self.task_id}_{timestamp}"

        if export_format == "csv":
            import csv

            file_path = os.path.join(EXPORT_DIR, f"{base_name}.csv")
            if data:
                fieldnames = list(data[0].keys())
                with open(file_path, "w", newline="", encoding="utf-8-sig") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(data)
            return file_path

        else:  # excel
            try:
                import openpyxl
            except ImportError:
                raise ImportError("需要安装 openpyxl: pip install openpyxl")

            file_path = os.path.join(EXPORT_DIR, f"{base_name}.xlsx")
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.title = "清洗结果"

            if data:
                headers = list(data[0].keys())
                ws.append(headers)
                for row in data:
                    ws.append([row.get(h) for h in headers])

            wb.save(file_path)
            wb.close()
            return file_path
