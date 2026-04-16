# DataScrub MVP 实施计划

> **For Hermes:** 使用 subagent-driven-development 模式执行此计划。每个任务由开发 Agent 实现，测试 Agent 编写测试，审核 Agent 审查代码。

**Goal:** 基于 PRD 和架构设计文档，实现 DataScrub MVP（最小可用版本），包含后端 API + 前端界面 + 插件系统。

**Architecture:** FastAPI 后端 + Vue3 前端，SQLite 数据库，插件化清洗引擎。前后端分离，API 通信。

**Tech Stack:** Python 3.11 / FastAPI / SQLAlchemy 2.0 / Pydantic / openpyxl / Vue3 / TypeScript / Element Plus / Vite / Pinia

**Agent 分工：**
- 🔨 **开发 Agent (Dev)**: 实现代码，每个任务一个 delegate_task
- 🧪 **测试 Agent (Test)**: 编写和运行测试，验证功能正确性
- 🔍 **审核 Agent (Review)**: 规范合规审查 + 代码质量审查

---

## 阶段一：后端基础框架（7 个任务）

### Task 1: 初始化后端项目骨架

**Objective:** 创建 FastAPI 项目结构、依赖配置、入口文件

**Files:**
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`
- Create: `backend/requirements.txt`
- Create: `backend/alembic.ini`
- Create: `backend/alembic/env.py`

**实现内容:**

`backend/requirements.txt`:
```
fastapi==0.115.0
uvicorn[standard]==0.30.0
sqlalchemy==2.0.35
alembic==1.13.0
pydantic==2.9.0
python-multipart==0.0.9
openpyxl==3.1.5
pandas==2.2.3
python-dotenv==1.0.1
aiofiles==24.1.0
```

`backend/app/config.py`:
```python
from pydantic_settings import BaseSettings
from pathlib import Path

class Settings(BaseSettings):
    APP_NAME: str = "DataScrub"
    VERSION: str = "1.0.0"
    DEBUG: bool = True
    DATABASE_URL: str = "sqlite:///./data/datascrub.db"
    UPLOAD_DIR: str = "./data/uploads"
    EXPORT_DIR: str = "./data/exports"
    MAX_UPLOAD_SIZE: int = 100 * 1024 * 1024  # 100MB
    BATCH_SIZE: int = 1000
    PLUGIN_DIR: str = "./app/plugins/builtins"
    CUSTOM_PLUGIN_DIR: str = "./plugins/custom"

    class Config:
        env_file = ".env"

settings = Settings()

# 确保目录存在
Path(settings.UPLOAD_DIR).mkdir(parents=True, exist_ok=True)
Path(settings.EXPORT_DIR).mkdir(parents=True, exist_ok=True)
```

`backend/app/main.py`:
```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.config import settings

app = FastAPI(title=settings.APP_NAME, version=settings.VERSION)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.get("/api/health")
async def health_check():
    return {"status": "ok", "version": settings.VERSION}

# 路由注册将在后续任务中添加
```

**Verify:** `cd backend && pip install -r requirements.txt && python -c "from app.main import app; print('OK')"`

---

### Task 2: 数据库模型与迁移

**Objective:** 创建所有 SQLAlchemy 数据模型，初始化数据库迁移

**Files:**
- Create: `backend/app/database.py`
- Create: `backend/app/models/__init__.py`
- Create: `backend/app/models/task.py`
- Create: `backend/app/models/mapping.py`
- Create: `backend/app/models/dictionary.py`
- Create: `backend/app/models/template.py`

**实现内容:**

`backend/app/database.py`:
```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from app.config import settings

engine = create_engine(settings.DATABASE_URL, echo=settings.DEBUG)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

class Base(DeclarativeBase):
    pass

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
```

`backend/app/models/task.py` — CleanTask 模型，含 id/name/source_type/source_config/status/template_id/result_summary/created_at/updated_at

`backend/app/models/mapping.py` — FieldMapping + PluginBinding 模型，按架构文档定义字段

`backend/app/models/dictionary.py` — DataDictionary + DictField 模型

`backend/app/models/template.py` — ConfigTemplate 模型

**Verify:** `cd backend && python -c "from app.database import engine; from app.models import *; print('Models OK')" && alembic revision --autogenerate -m "init"`

---

### Task 3: 插件基类与注册中心

**Objective:** 实现插件系统核心：BasePlugin、PluginConfig、PluginOutput、PluginRegistry

**Files:**
- Create: `backend/app/plugins/__init__.py`
- Create: `backend/app/plugins/base.py`
- Create: `backend/app/plugins/registry.py`

**实现内容:** 按插件开发规范文档完整实现 BasePlugin（含 execute 方法的空值处理/校验/处理逻辑），PluginRegistry（register/unregister/get/list_all/auto_discover）

**Verify:** `cd backend && python -c "from app.plugins.base import BasePlugin; from app.plugins.registry import PluginRegistry; print('Plugin system OK')"`

---

### Task 4: 内置插件（6 个核心插件）

**Objective:** 实现 trim、empty_check、phone_number、identity_card、datetime_format、dict_transform 6 个内置插件

**Files:**
- Create: `backend/app/plugins/builtins/__init__.py`
- Create: `backend/app/plugins/builtins/trim.py`
- Create: `backend/app/plugins/builtins/empty_check.py`
- Create: `backend/app/plugins/builtins/phone_number.py`
- Create: `backend/app/plugins/builtins/identity_card.py`
- Create: `backend/app/plugins/builtins/datetime_format.py`
- Create: `backend/app/plugins/builtins/dict_transform.py`

**实现内容:** 每个插件严格按插件开发规范文档实现，含 params_schema、validate、process。其中 phone_number 和 datetime_format 参照 Demo 代码。

**Verify:** `cd backend && python -c "from app.plugins.builtins import *; from app.plugins.registry import PluginRegistry; r=PluginRegistry(); r.auto_discover(); print(r.list_all())"`

---

### Task 5: 数据源接入模块

**Objective:** 实现 ExcelSource、CSVSource 数据源，支持读取和预览

**Files:**
- Create: `backend/app/services/__init__.py`
- Create: `backend/app/services/datasource/__init__.py`
- Create: `backend/app/services/datasource/base.py`
- Create: `backend/app/services/datasource/excel_source.py`
- Create: `backend/app/services/datasource/csv_source.py`

**实现内容:** DataSource 抽象基类（connect/get_headers/read_rows/close），ExcelSource 使用 openpyxl，CSVSource 使用 pandas，支持分批读取。

**Verify:** 创建一个测试 Excel 文件，用 ExcelSource 读取验证

---

### Task 6: 清洗流水线引擎

**Objective:** 实现 PipelineEngine，串联数据源→插件链→字典转换→通用字段→ID生成→映射

**Files:**
- Create: `backend/app/services/pipeline/__init__.py`
- Create: `backend/app/services/pipeline/engine.py`
- Create: `backend/app/services/pipeline/context.py`
- Create: `backend/app/services/pipeline/result.py`

**实现内容:** 按数据流程文档的 9 阶段实现，包含：
- PipelineContext：清洗上下文（配置、数据源、字典映射）
- PipelineResult：清洗结果（valid_data/discarded_data/field_nullified/stats）
- PipelineEngine.execute()：主流程
- PipelineEngine._process_row()：单行处理
- PipelineEngine._fill_common_fields()：通用字段补充
- PipelineEngine._generate_ids()：ID 生成

**Verify:** `cd backend && python -c "from app.services.pipeline.engine import PipelineEngine; print('Pipeline OK')"`

---

### Task 7: 后端 API 路由（全部接口）

**Objective:** 实现所有 REST API 接口

**Files:**
- Create: `backend/app/api/__init__.py`
- Create: `backend/app/api/task.py`
- Create: `backend/app/api/datasource.py`
- Create: `backend/app/api/mapping.py`
- Create: `backend/app/api/plugin.py`
- Create: `backend/app/api/pipeline.py`
- Create: `backend/app/api/dictionary.py`
- Create: `backend/app/api/export.py`
- Create: `backend/app/api/template.py`
- Create: `backend/app/schemas/__init__.py`
- Create: `backend/app/schemas/task.py`
- Create: `backend/app/schemas/mapping.py`
- Create: `backend/app/schemas/plugin.py`
- Create: `backend/app/schemas/dictionary.py`
- Create: `backend/app/schemas/export.py`

**实现内容:** 按架构文档的 API 设计实现所有 20+ 接口，使用 Pydantic schemas 做请求/响应验证。在 main.py 中注册所有路由。

**Verify:** `cd backend && uvicorn app.main:app --host 0.0.0.0 --port 8000 &` 后访问 http://localhost:8000/docs

---

## 阶段二：后端测试（3 个任务）

### Task 8: 插件系统测试

**Objective:** 为插件基类、注册中心、所有内置插件编写单元测试

**Files:**
- Create: `backend/tests/__init__.py`
- Create: `backend/tests/conftest.py`
- Create: `backend/tests/plugins/test_base.py`
- Create: `backend/tests/plugins/test_registry.py`
- Create: `backend/tests/plugins/test_trim.py`
- Create: `backend/tests/plugins/test_empty_check.py`
- Create: `backend/tests/plugins/test_phone_number.py`
- Create: `backend/tests/plugins/test_identity_card.py`
- Create: `backend/tests/plugins/test_datetime_format.py`
- Create: `backend/tests/plugins/test_dict_transform.py`

**Verify:** `cd backend && pytest tests/plugins/ -v`

---

### Task 9: 流水线引擎测试

**Objective:** 为 PipelineEngine 编写集成测试

**Files:**
- Create: `backend/tests/pipeline/test_engine.py`
- Create: `backend/tests/pipeline/test_context.py`
- Create: `backend/tests/pipeline/test_result.py`

**Verify:** `cd backend && pytest tests/pipeline/ -v`

---

### Task 10: API 接口测试

**Objective:** 为所有 API 接口编写测试

**Files:**
- Create: `backend/tests/api/test_task.py`
- Create: `backend/tests/api/test_datasource.py`
- Create: `backend/tests/api/test_mapping.py`
- Create: `backend/tests/api/test_plugin.py`
- Create: `backend/tests/api/test_pipeline.py`
- Create: `backend/tests/api/test_dictionary.py`
- Create: `backend/tests/api/test_export.py`

**Verify:** `cd backend && pytest tests/api/ -v`

---

## 阶段三：前端开发（5 个任务）

### Task 11: 初始化前端项目

**Objective:** 创建 Vue3 + TypeScript + Element Plus + Vite 项目骨架

**Files:**
- Create: `frontend/` 完整项目结构
- Create: `frontend/src/main.ts`
- Create: `frontend/src/App.vue`
- Create: `frontend/src/router/index.ts`
- Create: `frontend/src/api/request.ts`（Axios 封装）
- Create: `frontend/src/stores/` 基础 store

**Verify:** `cd frontend && npm install && npm run dev`

---

### Task 12: 任务管理 + 数据源页面

**Objective:** 实现任务列表页、数据源接入页（上传文件 + 数据库连接）

**Files:**
- Create: `frontend/src/views/TaskList.vue`
- Create: `frontend/src/views/DataSource.vue`
- Create: `frontend/src/components/FileUpload.vue`
- Create: `frontend/src/api/task.ts`
- Create: `frontend/src/api/datasource.ts`
- Create: `frontend/src/stores/task.ts`

---

### Task 13: 清洗配置页面（核心页面）

**Objective:** 实现字段映射 + 插件绑定 + 参数配置

**Files:**
- Create: `frontend/src/views/CleanConfig.vue`
- Create: `frontend/src/components/FieldMapping.vue`
- Create: `frontend/src/components/PluginConfig.vue`
- Create: `frontend/src/components/PipelineDesigner.vue`
- Create: `frontend/src/components/DataGrid.vue`
- Create: `frontend/src/api/mapping.ts`
- Create: `frontend/src/api/plugin.ts`
- Create: `frontend/src/stores/mapping.ts`

---

### Task 14: 数据字典 + 清洗结果 + 导出页面

**Objective:** 实现数据字典管理、清洗结果展示、导出功能

**Files:**
- Create: `frontend/src/views/Dictionary.vue`
- Create: `frontend/src/views/CleanResult.vue`
- Create: `frontend/src/views/Export.vue`
- Create: `frontend/src/api/dictionary.ts`
- Create: `frontend/src/api/pipeline.ts`
- Create: `frontend/src/api/export.ts`
- Create: `frontend/src/stores/dictionary.ts`

---

### Task 15: 模板管理 + 插件管理 + 整体联调

**Objective:** 实现模板管理、插件管理页面，完成前后端联调

**Files:**
- Create: `frontend/src/views/TemplateManager.vue`
- Create: `frontend/src/views/PluginManager.vue`
- Update: `frontend/src/router/index.ts`（完整路由）

---

## 阶段四：集成与部署（2 个任务）

### Task 16: Docker 化 + 部署配置

**Objective:** 创建 Docker 配置、docker-compose、Nginx 配置

**Files:**
- Create: `backend/Dockerfile`
- Create: `frontend/Dockerfile`
- Create: `frontend/nginx.conf`
- Create: `docker-compose.yml`
- Create: `.env.example`

---

### Task 17: 端到端集成测试

**Objective:** 完整流程测试：上传 Excel → 配置映射 → 执行清洗 → 导出结果

**Files:**
- Create: `backend/tests/e2e/test_full_pipeline.py`

---

## 执行策略

### Agent 分工

| 角色 | Agent | 职责 |
|------|-------|------|
| 🔨 开发 | delegate_task (toolsets=terminal,file) | 实现代码 |
| 🧪 测试 | delegate_task (toolsets=terminal,file) | 编写+运行测试 |
| 🔍 审核 | delegate_task (toolsets=file) | 规范合规 + 代码质量审查 |

### 执行顺序

```
Task 1-7: 开发 Agent 串行实现 → 每个 Task 完成后：
  ├── 测试 Agent 编写测试并运行
  └── 审核 Agent 审查规范合规性 + 代码质量

Task 8-10: 测试 Agent 独立执行（补充测试覆盖）

Task 11-15: 开发 Agent 实现前端 → 每个 Task 完成后：
  ├── 测试 Agent 验证页面可访问
  └── 审核 Agent 审查前端代码

Task 16-17: 开发 Agent → 测试 Agent → 审核 Agent
```

### 并行策略

- Task 1-2 可并行（项目骨架 + 数据库模型互相独立）
- Task 3-4 串行（插件依赖基类）
- Task 5-6 串行（引擎依赖数据源）
- Task 7 依赖 2-6（API 依赖模型和服务）
- Task 8-10 可并行（测试互相独立）
- Task 11 独立（前端骨架）
- Task 12-15 串行（页面间有依赖）
