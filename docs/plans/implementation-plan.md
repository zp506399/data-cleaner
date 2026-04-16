# DataScrub 实施计划

> **For Hermes:** Use subagent-driven-development skill to implement this plan task-by-task.

**Goal:** 构建一个插件化 Excel 数据清洗通用平台（Web 应用），支持数据导入、插件化清洗、数据字典、字段映射和导出。

**Architecture:** 前后端分离架构。后端 FastAPI + SQLAlchemy + SQLite，前端 Vue3 + TypeScript + Element Plus。插件系统采用抽象基类 + 注册中心模式，清洗流水线按 9 阶段串行执行。

**Tech Stack:** Python 3.11 / FastAPI / SQLAlchemy 2.0 / openpyxl / pydantic / Vue 3 / TypeScript / Element Plus / Pinia / Vite

---

## Phase 1: 后端基础框架

### Task 1: 初始化后端项目结构

**Objective:** 创建后端项目骨架，安装依赖，验证 FastAPI 可启动

**Files:**
- Create: `backend/app/__init__.py`
- Create: `backend/app/main.py`
- Create: `backend/app/config.py`
- Create: `backend/requirements.txt`
- Create: `backend/app/database.py`

**Step 1: 创建项目目录结构**

```bash
mkdir -p /workspace/excel-data-cleaner/backend/app/{models,schemas,api,services/datasource,services/pipeline,plugins/builtins,utils}
touch /workspace/excel-data-cleaner/backend/app/__init__.py
touch /workspace/excel-data-cleaner/backend/app/models/__init__.py
touch /workspace/excel-data-cleaner/backend/app/schemas/__init__.py
touch /workspace/excel-data-cleaner/backend/app/api/__init__.py
touch /workspace/excel-data-cleaner/backend/app/services/__init__.py
touch /workspace/excel-data-cleaner/backend/app/services/datasource/__init__.py
touch /workspace/excel-data-cleaner/backend/app/services/pipeline/__init__.py
touch /workspace/excel-data-cleaner/backend/app/plugins/__init__.py
touch /workspace/excel-data-cleaner/backend/app/plugins/builtins/__init__.py
touch /workspace/excel-data-cleaner/backend/app/utils/__init__.py
```

**Step 2: 创建 requirements.txt**

```
fastapi==0.115.0
uvicorn[standard]==0.30.0
sqlalchemy==2.0.35
alembic==1.13.0
pydantic==2.9.0
openpyxl==3.1.5
pandas==2.2.3
python-multipart==0.0.9
aiofiles==24.1.0
pymysql==1.1.1
psycopg2-binary==2.9.9
chardet==5.2.0
```

**Step 3: 创建 config.py**

```python
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent

DATABASE_URL = os.getenv("DATABASE_URL", f"sqlite:///{BASE_DIR}/data/datascrub.db")

UPLOAD_DIR = Path(os.getenv("UPLOAD_DIR", BASE_DIR / "data" / "uploads"))
EXPORT_DIR = Path(os.getenv("EXPORT_DIR", BASE_DIR / "data" / "exports"))
PLUGIN_DIR = Path(os.getenv("PLUGIN_DIR", BASE_DIR / "app" / "plugins" / "builtins"))

MAX_UPLOAD_SIZE = 50 * 1024 * 1024  # 50MB
MAX_ROWS = 50000
PREVIEW_ROWS = 100
```

**Step 4: 创建 database.py**

```python
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, DeclarativeBase
from .config import DATABASE_URL

engine = create_engine(DATABASE_URL, connect_args={"check_same_thread": False})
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

**Step 5: 创建 main.py**

```python
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import UPLOAD_DIR, EXPORT_DIR
import os

app = FastAPI(title="DataScrub", version="1.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}
```

**Step 6: 安装依赖并验证启动**

```bash
cd /workspace/excel-data-cleaner/backend
pip install -r requirements.txt
python -c "from app.main import app; print('FastAPI app created successfully')"
```

---

### Task 2: 创建数据库模型

**Objective:** 定义所有 SQLAlchemy ORM 模型

**Files:**
- Create: `backend/app/models/task.py`
- Create: `backend/app/models/dictionary.py`
- Create: `backend/app/models/mapping.py`
- Create: `backend/app/models/plugin.py`
- Create: `backend/app/models/template.py`

**Step 1: 创建 task.py 模型**

```python
from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from sqlalchemy.orm import relationship
from ..database import Base
from datetime import datetime


class CleanTask(Base):
    __tablename__ = "clean_task"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    source_type = Column(String(20), nullable=False)  # excel / csv / database
    source_config = Column(JSON, default={})
    status = Column(String(20), default="draft")  # draft/running/completed/failed
    template_id = Column(Integer, nullable=True)
    result_summary = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    field_mappings = relationship("FieldMapping", back_populates="task", cascade="all, delete-orphan")
```

**Step 2: 创建 mapping.py 模型**

```python
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, JSON
from sqlalchemy.orm import relationship
from ..database import Base


class FieldMapping(Base):
    __tablename__ = "field_mapping"

    id = Column(Integer, primary_key=True, autoincrement=True)
    task_id = Column(Integer, ForeignKey("clean_task.id"), nullable=False)
    excel_header = Column(String(200), nullable=False)
    db_field = Column(String(200), nullable=False)
    is_core = Column(Boolean, default=False)
    sort_order = Column(Integer, default=0)

    task = relationship("CleanTask", back_populates="field_mappings")
    plugin_bindings = relationship("PluginBinding", back_populates="field_mapping", cascade="all, delete-orphan")


class PluginBinding(Base):
    __tablename__ = "plugin_binding"

    id = Column(Integer, primary_key=True, autoincrement=True)
    mapping_id = Column(Integer, ForeignKey("field_mapping.id"), nullable=False)
    plugin_name = Column(String(100), nullable=False)
    is_required = Column(Boolean, default=False)
    fail_action = Column(String(20), default="nullify")  # nullify / discard
    plugin_params = Column(JSON, default={})
    sort_order = Column(Integer, default=0)

    field_mapping = relationship("FieldMapping", back_populates="plugin_bindings")
```

**Step 3: 创建 dictionary.py 模型**

```python
from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from ..database import Base
from datetime import datetime


class DataDictionary(Base):
    __tablename__ = "data_dictionary"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    group_name = Column(String(100), default="default")
    source = Column(String(20), default="manual")  # manual / excel / database
    source_config = Column(JSON, nullable=True)
    version = Column(String(20), default="1.0.0")
    fields = Column(JSON, default=[])  # [{field_name, field_code, field_type, description, values:[{label, code}]}]
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

**Step 4: 创建 template.py 模型**

```python
from sqlalchemy import Column, Integer, String, JSON, DateTime, Text
from ..database import Base
from datetime import datetime


class ConfigTemplate(Base):
    __tablename__ = "config_template"

    id = Column(Integer, primary_key=True, autoincrement=True)
    name = Column(String(200), nullable=False)
    description = Column(Text, default="")
    config = Column(JSON, default={})
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
```

**Step 5: 更新 models/__init__.py 并创建表**

```python
from .task import CleanTask
from .mapping import FieldMapping, PluginBinding
from .dictionary import DataDictionary
from .template import ConfigTemplate

__all__ = ["CleanTask", "FieldMapping", "PluginBinding", "DataDictionary", "ConfigTemplate"]
```

**Step 6: 在 main.py 中添加建表逻辑并验证**

```python
# 在 main.py 顶部添加
from .database import engine, Base
from .models import *  # noqa

# 在 app 创建后添加
@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)
```

验证：
```bash
cd /workspace/excel-data-cleaner/backend
python -c "from app.database import engine, Base; from app.models import *; Base.metadata.create_all(bind=engine); print('Tables created successfully')"
```

---

### Task 3: 创建 Pydantic Schemas

**Objective:** 定义所有 API 请求/响应的 Pydantic 模型

**Files:**
- Create: `backend/app/schemas/task.py`
- Create: `backend/app/schemas/dictionary.py`
- Create: `backend/app/schemas/mapping.py`
- Create: `backend/app/schemas/plugin.py`
- Create: `backend/app/schemas/export.py`

完整 schema 定义包含：TaskCreate/TaskResponse, DictionaryCreate/DictionaryResponse, MappingCreate/MappingResponse, PluginBindingSchema, ExportResponse 等。

---

## Phase 2: 后端核心模块

### Task 4: 插件基类与注册中心

**Objective:** 实现 BasePlugin 抽象基类、PluginConfig、PluginRegistry

**Files:**
- Create: `backend/app/plugins/base.py`
- Create: `backend/app/plugins/registry.py`
- Create: `backend/app/plugins/manager.py`

按插件开发规范文档中的设计实现。

---

### Task 5: 数据源接入模块

**Objective:** 实现 DataSource 抽象基类及 Excel/CSV/Database 三种数据源

**Files:**
- Create: `backend/app/services/datasource/base.py`
- Create: `backend/app/services/datasource/excel_source.py`
- Create: `backend/app/services/datasource/csv_source.py`
- Create: `backend/app/services/datasource/db_source.py`

---

### Task 6: 清洗流水线引擎

**Objective:** 实现 PipelineEngine，包含 9 阶段处理逻辑

**Files:**
- Create: `backend/app/services/pipeline/engine.py`
- Create: `backend/app/services/pipeline/context.py`
- Create: `backend/app/services/pipeline/result.py`

---

### Task 7: 内置插件开发

**Objective:** 实现 10 个内置插件

**Files:**
- Create: `backend/app/plugins/builtins/trim.py`
- Create: `backend/app/plugins/builtins/empty_check.py`
- Create: `backend/app/plugins/builtins/identity_card.py`
- Create: `backend/app/plugins/builtins/credit_code.py`
- Create: `backend/app/plugins/builtins/phone_number.py`
- Create: `backend/app/plugins/builtins/datetime.py`
- Create: `backend/app/plugins/builtins/dict_transform.py`
- Create: `backend/app/plugins/builtins/address.py`
- Create: `backend/app/plugins/builtins/regex.py`
- Create: `backend/app/plugins/builtins/certificate_no.py`

---

### Task 8: 辅助服务

**Objective:** 实现 ID 生成服务、数据字典服务、导出服务

**Files:**
- Create: `backend/app/utils/id_strategies.py`
- Create: `backend/app/services/dictionary.py`
- Create: `backend/app/services/export.py`

---

## Phase 3: 后端 API 接口

### Task 9: 任务与数据源 API

**Objective:** 实现任务 CRUD 和数据源接入 API

**Files:**
- Create: `backend/app/api/task.py`
- Create: `backend/app/api/datasource.py`

---

### Task 10: 映射/字典/插件/流水线/导出 API

**Objective:** 实现剩余所有 API 接口

**Files:**
- Create: `backend/app/api/mapping.py`
- Create: `backend/app/api/dictionary.py`
- Create: `backend/app/api/plugin.py`
- Create: `backend/app/api/pipeline.py`
- Create: `backend/app/api/export.py`
- Modify: `backend/app/main.py` (注册路由)

---

## Phase 4: 前端

### Task 11: 前端项目搭建

**Objective:** 初始化 Vue3 + TypeScript + Element Plus 项目

**Files:**
- Create: 前端项目骨架（vue create / 手动创建）

---

### Task 12: 前端页面开发

**Objective:** 开发 9 个核心页面

按 PRD 页面清单逐一实现：任务列表、数据源接入、数据预览、清洗配置、数据字典、插件管理、清洗结果、导出、模板管理。

---

## Phase 5: 集成测试与代码审核

### Task 13: 后端单元测试

**Objective:** 编写后端核心模块的单元测试

---

### Task 14: 集成测试

**Objective:** 端到端集成测试

---

### Task 15: 代码审核

**Objective:** 全量代码质量审核
