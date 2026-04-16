# DataScrub 全面代码审核报告

> 审核时间：2026-04-15  
> 项目：DataScrub - 插件化 Excel 数据清洗通用平台  
> 技术栈：FastAPI + SQLAlchemy + SQLite / Vue3 + TypeScript + Element Plus + Pinia

---

## 🔴 Critical（严重 — 必须立即修复）

### C-01: SQL 注入风险 — 自定义查询直接拼接执行
- **文件**: `backend/app/services/datasource/db_source.py` #70, #121-131, #189-190
- **问题**: 用户提供的 `query` 通过 `text(self._query)` 直接传递给 SQLAlchemy 执行，未使用参数化查询。攻击者可通过恶意 SQL（如 `DROP TABLE`、`UNION SELECT` 读取敏感数据）造成严重数据泄露或破坏。
- **修复建议**: 
  1. 禁止用户输入自由 SQL，改为提供安全的查询构建器
  2. 如必须允许自定义 SQL，添加 SQL 语法白名单校验，禁止 DDL/DML 语句（DROP/DELETE/UPDATE/INSERT），只允许 SELECT
  3. 使用 SQLAlchemy Core 表达式而非原始 text()

### C-02: SQL 注入风险 — LIMIT 查询通过 f-string 拼接
- **文件**: `backend/app/services/datasource/db_source.py` #121-131
- **问题**: `f"SELECT * FROM ({self._query}) AS _subquery LIMIT 0"` 和 `f"{self._query} LIMIT 0"` 均为 f-string 拼接，攻击者可注入恶意 SQL。
- **修复建议**: 同 C-01，对用户 SQL 做白名单校验或使用参数化查询。

### C-03: 路径遍历漏洞 — 文件上传使用原始文件名
- **文件**: `backend/app/api/datasource.py` #44
- **问题**: `file_path = os.path.join(save_dir, filename)` 使用用户上传的原始文件名。攻击者可构造 `../../../etc/passwd` 等文件名实现任意文件写入。
- **修复建议**: 
  1. 使用 `uuid4` 生成安全的文件名，仅保留扩展名
  2. 添加路径规范化校验：`os.path.realpath(file_path).startswith(os.path.realpath(save_dir))`

### C-04: CORS 完全开放
- **文件**: `backend/app/main.py` #12-18
- **问题**: `allow_origins=["*"]` + `allow_credentials=True` 组合极其危险，允许任何来源的请求携带凭证，可导致 CSRF 攻击。
- **修复建议**: 
  1. 限制 `allow_origins` 为实际前端域名
  2. 生产环境禁止使用通配符 `*`

### C-05: 数据库密码明文传输与存储
- **文件**: `backend/app/api/datasource.py` #190-202, `frontend/src/pages/DataSource.vue` #53-54
- **问题**: 数据库连接密码通过 HTTP 明文传输，并存储在 `task.source_config` JSON 字段中（`backend/app/models/task.py` #13），任何数据库查询结果都包含明文密码。
- **修复建议**:
  1. 连接字符串/密码加密存储（如 Fernet 对称加密）
  2. API 响应中脱敏 source_config 中的密码字段
  3. 强制 HTTPS

---

## 🟠 High（高 — 尽快修复）

### H-01: PipelineEngine 数据库会话泄漏
- **文件**: `backend/app/services/pipeline/engine.py` #66, #129-130
- **问题**: `self._db = SessionLocal()` 在构造时创建但不在 `finally` 中保证关闭。如果 `_create_context()` 抛出异常，`self._db` 可能为 None 但已经创建了会话（在 `__init__` 之后、`_create_context` 之前）。
- **修复建议**: 使用 `try/finally` 确保会话总是关闭，或使用上下文管理器 `with SessionLocal() as db:`。

### H-02: PipelineEngine 内部重新查询任务 — N+1 查询
- **文件**: `backend/app/services/pipeline/engine.py` #201, #483, #588, #620, #632, #645
- **问题**: `_stage_1_import`、`_stage_6_common_fields`、`_stage_9_export`、`_update_task_status`、`_update_task_progress`、`_save_result_summary` 均重复执行 `self._db.query(CleanTask).filter(...)` 查询同一任务，造成严重 N+1 问题。
- **修复建议**: 在 `_create_context` 中加载任务一次并缓存到 `ctx` 中，后续方法直接使用缓存实例。

### H-03: 后台任务状态更新可能与主请求事务冲突
- **文件**: `backend/app/api/pipeline.py` #41-43, #46-54
- **问题**: `execute_pipeline` 先在请求事务中设置 `task.status = "running"` 并 commit，然后后台任务使用独立 Session。如果后台任务崩溃且未更新状态，任务将永久卡在 "running"。
- **修复建议**: 
  1. 添加超时检测机制，定期检查 "running" 状态是否超时
  2. 在后台任务中添加更完善的异常处理确保状态更新

### H-04: 前后端 API 路径不一致
- **文件**: `frontend/src/api/datasource.ts` #11-15 vs `backend/app/api/datasource.py`
- **问题**: 
  - 前端 `testDbConnection` 调用 `POST /datasource/connect`，但后端路由是 `POST /api/datasource/database/test-connection`
  - 前端 `previewData` 调用 `GET /datasource/preview/${taskId}`，但后端路由是 `POST /api/datasource/preview?task_id=...`
  - HTTP 方法不匹配（GET vs POST）
- **修复建议**: 统一前后端 API 路径和 HTTP 方法。

### H-05: DataSource.vue handleDbConnect 跳过实际连接
- **文件**: `frontend/src/pages/DataSource.vue` #119-122
- **问题**: `handleDbConnect()` 直接显示成功消息并跳转，未调用后端 API 保存数据库配置或验证连接。
- **修复建议**: 调用后端连接测试和保存配置的 API，验证通过后再跳转。

### H-06: PluginConfig.fail_action 类型不安全
- **文件**: `backend/app/plugins/manager.py` #110
- **问题**: `fail_action=binding.get("fail_action", "nullify")` 传入字符串而非 `FailAction` 枚举值。Pydantic 会尝试将字符串转为枚举，但如果传入非法字符串，行为未定义。
- **修复建议**: 使用 `FailAction(binding.get("fail_action", "nullify"))` 显式转换，或在 PluginConfig 中添加验证器。

### H-07: PipelineEngine 阶段 4 使用字符串匹配判断 discard
- **文件**: `backend/app/services/pipeline/engine.py` #395
- **问题**: `if output.message and "(discard)" in output.message` 通过字符串包含判断失败动作，非常脆弱。如果消息格式变化，逻辑将失效。
- **修复建议**: 在 `PluginOutput` 中添加 `should_discard: bool` 字段，而非依赖消息文本。

### H-08: ExportService 未处理大数据量内存问题
- **文件**: `backend/app/services/export.py` #88-93
- **问题**: `export_data` 一次性写入所有行到内存中的 Workbook，大数据量（如 10 万行）会导致内存溢出。
- **修复建议**: 使用 openpyxl 的 `write_only=True` 模式，或分批写入。

### H-09: 文件上传后路径信息泄露
- **文件**: `backend/app/api/datasource.py` #95-103
- **问题**: 上传接口返回 `file_path`（服务器绝对路径），泄露服务器目录结构。
- **修复建议**: 返回文件 ID 或相对路径，不暴露服务器绝对路径。

---

## 🟡 Medium（中等 — 计划修复）

### M-01: TaskCreate schema 缺少输入验证
- **文件**: `backend/app/schemas/task.py` #6-10
- **问题**: `name` 字段无长度限制和格式校验；`source_type` 使用 `str` 类型而非枚举，与后端 `task.py` #27 的手动校验不一致。
- **修复建议**: 使用 `Literal["excel", "csv", "database"]` 定义 `source_type`；添加 `Field(min_length=1, max_length=200)` 限制 name 长度。

### M-02: TaskStatusUpdate 缺少状态枚举约束
- **文件**: `backend/app/schemas/task.py` #27-29
- **问题**: `status` 使用 `Optional[str]`，无枚举约束，任何字符串都可传入。
- **修复建议**: 使用 `Literal["draft", "running", "completed", "failed"]` 约束。

### M-03: 前端 Store 大量 `as any` 类型断言
- **文件**: `frontend/src/stores/task.ts` #13, #22, #29
- **问题**: `as any` 绕过 TypeScript 类型检查，掩盖潜在的类型不匹配问题。
- **修复建议**: 正确定义 API 返回类型，利用 axios 泛型 `request.get<TaskResponse[]>('/tasks')` 获取类型推断。

### M-04: 前端 API 模块重复定义类型
- **文件**: `frontend/src/api/task.ts` #3-19 vs `frontend/src/types/index.ts`
- **问题**: `TaskCreate` 和 `TaskResponse` 在 `api/task.ts` 和 `types/index.ts` 中分别定义，存在不一致风险（如 `source_config` 在 `api/task.ts` 中为 `Record<string, any>`，在 `types/index.ts` 中未定义）。
- **修复建议**: 统一在 `types/index.ts` 中定义所有类型，API 模块仅引用。

### M-05: PipelineEngine._stage_2_preprocess 全量数据遍历
- **文件**: `backend/app/services/pipeline/engine.py` #253
- **问题**: 对所有行逐一检查空行和重复表头，大数据量时性能差。
- **修复建议**: 使用批量处理或向量化操作；限制最大处理行数（配置中 MAX_ROWS=50000 但未在 pipeline 中强制执行）。

### M-06: _generate_id 使用 random 而非 secrets
- **文件**: `backend/app/services/pipeline/engine.py` #774-777
- **问题**: SNOWFLAKE ID 使用 `random.randint`，非加密安全，可能产生可预测 ID。
- **修复建议**: 使用 `secrets.randbelow(1000)` 替代 `random.randint(0, 999)`。

### M-07: PipelineEngine.execute() 不返回 detail 给前台
- **文件**: `backend/app/api/pipeline.py` #46-54
- **问题**: 异步执行模式下，`run_pipeline` 的结果被丢弃，前端只能通过轮询状态获取简单状态，无详细进度信息。
- **修复建议**: 添加 WebSocket 或 SSE 推送机制，实时通知前端执行进度。

### M-08: 模板页面功能未实现
- **文件**: `frontend/src/pages/TemplateManager.vue` #81-83
- **问题**: `handleApply` 仅显示"功能待实现"消息，模板应用逻辑缺失。
- **修复建议**: 实现模板应用逻辑，将模板配置加载到清洗任务中。

### M-09: 数据库 datetime.utcnow 已弃用
- **文件**: `backend/app/models/task.py` #17-18
- **问题**: `datetime.utcnow` 在 Python 3.12 中已弃用，应使用 `datetime.now(timezone.utc)`。
- **修复建议**: 改为 `default=lambda: datetime.now(timezone.utc)`。

### M-10: 前端缺少错误边界和全局错误处理
- **文件**: `frontend/src/main.ts`
- **问题**: 未配置 Vue 全局错误处理器（`app.config.errorHandler`），组件渲染错误会导致白屏。
- **修复建议**: 添加 `app.config.errorHandler` 和 `onErrorCaptured` 钩子。

### M-11: 前端请求无认证/鉴权机制
- **文件**: `frontend/src/api/request.ts`, `backend/app/main.py`
- **问题**: 无 JWT/Session 认证，任何人可访问所有 API。
- **修复建议**: 添加认证中间件，请求拦截器附加 Token。

### M-12: db_source.py test_connection 不关闭 engine（异常路径）
- **文件**: `backend/app/services/datasource/db_source.py` #145-169
- **问题**: `test_connection` 方法在成功时调用 `engine.dispose()`，但如果 `conn.execute` 成功而后续代码抛异常，engine 不会被释放。
- **修复建议**: 使用 `try/finally` 确保 `engine.dispose()` 总是执行。

### M-13: 删除任务未级联删除关联文件
- **文件**: `backend/app/api/task.py` #135-144
- **问题**: 删除任务仅删除数据库记录，上传的文件和导出文件未被清理，造成磁盘空间泄漏。
- **修复建议**: 删除任务时同步清理关联的上传文件和导出文件。

### M-14: datasource API 上传文件预览失败不报错
- **文件**: `backend/app/api/datasource.py` #79-81
- **问题**: 文件解析预览失败时仅 `logger.warning`，返回空预览数据，用户无法知道文件是否损坏。
- **修复建议**: 至少在响应中添加 `preview_error` 字段告知前端。

---

## 🟢 Low（低 — 优化建议）

### L-01: 前端 steps 组件重复代码
- **文件**: `frontend/src/pages/DataSource.vue` #3-9, `DataPreview.vue` #3-9, `CleanConfig.vue` #3-9, `CleanResult.vue` #3-9
- **问题**: 四个页面重复相同的 `el-steps` 代码。
- **修复建议**: 抽取为 `TaskSteps.vue` 组件，接收 `active` prop。

### L-02: PluginRegistry 单例非线程安全
- **文件**: `backend/app/plugins/registry.py` #141-149
- **问题**: 全局单例 `_registry` 在多线程环境中可能出现竞态条件。
- **修复建议**: 使用 `threading.Lock` 保护单例创建。

### L-03: TaskCreate 与 TaskUpdate 使用同一 Schema
- **文件**: `backend/app/schemas/task.py` #6-10, `backend/app/api/task.py` #80
- **问题**: `update_task` 使用 `TaskCreate` 作为请求体，但更新时某些字段（如 `source_type`）可能不应被修改。
- **修复建议**: 创建独立的 `TaskUpdate` schema。

### L-04: 前端缺少路由守卫
- **文件**: `frontend/src/router/index.ts`
- **问题**: 无路由守卫，用户可直接访问任何页面而无验证。
- **修复建议**: 添加 `beforeEach` 路由守卫验证任务是否存在。

### L-05: 导出 Excel 使用硬编码中文字体
- **文件**: `backend/app/services/export.py` #26
- **问题**: `_HEADER_FONT` 使用 `"Microsoft YaHei"` 字体，Linux 服务器可能无此字体。
- **修复建议**: 使用通用字体或根据系统平台选择字体。

### L-06: 前端 TemplateManager 使用 request 而非 API 模块
- **文件**: `frontend/src/pages/TemplateManager.vue` #47, #66, #74, #87
- **问题**: 直接使用 `request.get('/templates')` 而非封装的 API 函数，与其他页面风格不一致。
- **修复建议**: 在 `api/` 下创建 `template.ts` 封装模板 API。

### L-07: PipelineEngine._read_file 与 DataSource 服务重复
- **文件**: `backend/app/services/pipeline/engine.py` #783-831
- **问题**: `_read_file` 方法与 `ExcelSource`/`CsvSource` 功能重复，违反 DRY 原则。
- **修复建议**: 删除 `_read_file`，统一使用 `create_datasource` 抽象层。

### L-08: 前端数据预览页缺少错误处理
- **文件**: `frontend/src/pages/DataPreview.vue` #53-62
- **问题**: `loadPreview` 的 `catch` 块缺失，错误仅通过拦截器显示，无页面级错误提示。
- **修复建议**: 添加 `catch` 块显示友好错误信息。

### L-09: 后端缺少请求日志中间件
- **文件**: `backend/app/main.py`
- **问题**: 无请求日志记录，排查问题困难。
- **修复建议**: 添加 `LoggingMiddleware` 或使用 FastAPI 内置日志。

### L-10: 前端 v-model 绑定 el-form-item 但缺少 el-form 包裹
- **文件**: `frontend/src/pages/CleanConfig.vue` #40-42
- **问题**: 使用 `el-form-item` 但未包裹在 `el-form` 中，表单验证不可用。
- **修复建议**: 使用 `el-form` 包裹并添加表单验证规则。

---

## 📊 问题统计

| 严重程度 | 数量 | 关键领域 |
|---------|------|---------|
| Critical | 5 | SQL注入、路径遍历、CORS、密码明文 |
| High | 9 | 会话泄漏、N+1查询、API不一致、内存溢出 |
| Medium | 14 | 输入验证、类型安全、功能缺失、资源泄漏 |
| Low | 10 | 代码风格、DRY、优化建议 |
| **总计** | **38** | |

---

## 🎯 优先修复建议

1. **立即修复 Critical 问题**：C-01~C-05 涉及安全漏洞，必须在上线前修复
2. **尽快修复 High 问题**：H-01~H-09 涉及数据一致性和稳定性
3. **API 对齐**：H-04 和 H-05 是前后端协作的基础，应优先解决
4. **类型安全加固**：M-01~M-04 贯穿前后端，影响代码可维护性
5. **性能优化**：H-02 和 H-08 在数据量增长后会成为瓶颈
