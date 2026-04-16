# DataScrub - 技术架构设计文档

## 1. 架构总览

### 1.1 整体架构

```
┌──────────────────────────────────────────────────────────┐
│                      前端 (Vue 3)                        │
│  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │任务管理  │ │清洗配置   │ │数据字典   │ │插件管理      │ │
│  └─────────┘ └──────────┘ └──────────┘ └──────────────┘ │
└────────────────────────┬─────────────────────────────────┘
                         │ HTTP / WebSocket
┌────────────────────────┴─────────────────────────────────┐
│                     后端 (Python FastAPI)                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────────┐  │
│  │数据源接入 │ │清洗引擎   │ │字典服务   │ │插件管理    │  │
│  └──────────┘ └──────────┘ └──────────┘ └────────────┘  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐                 │
│  │映射服务   │ │导出服务   │ │ID生成服务 │                 │
│  └──────────┘ └──────────┘ └──────────┘                 │
└────────────────────────┬─────────────────────────────────┘
                         │
┌────────────────────────┴─────────────────────────────────┐
│                    存储层                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐   │
│  │ SQLite   │  │文件存储   │  │ 临时数据(Redis可选)  │   │
│  └──────────┘  └──────────┘  └──────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

### 1.2 技术选型

| 层级 | 技术 | 说明 |
|------|------|------|
| 前端框架 | Vue 3 + TypeScript | 组合式 API，类型安全 |
| UI 组件库 | Element Plus | 成熟的企业级组件库 |
| 状态管理 | Pinia | Vue 3 官方推荐 |
| 构建工具 | Vite | 快速开发体验 |
| 后端框架 | FastAPI (Python) | 异步高性能，自动生成 API 文档 |
| ORM | SQLAlchemy 2.0 | 异步 ORM，支持多数据库 |
| 数据库 | SQLite（默认）/ MySQL（可选） | 轻量部署，按需切换 |
| 文件处理 | openpyxl / pandas | Excel/CSV 读写 |
| 任务队列 | Celery + Redis（可选） | 大数据量异步处理 |
| 数据库连接 | SQLAlchemy / pymysql / psycopg2 | 数据库直连数据源 |

---

## 2. 后端架构

### 2.1 项目结构

```
backend/
├── app/
│   ├── main.py                    # FastAPI 入口
│   ├── config.py                  # 配置管理
│   ├── models/                    # 数据模型
│   │   ├── task.py                # 清洗任务模型
│   │   ├── dictionary.py          # 数据字典模型
│   │   ├── mapping.py             # 字段映射模型
│   │   ├── plugin.py              # 插件配置模型
│   │   └── template.py            # 配置模板模型
│   ├── schemas/                   # Pydantic 请求/响应模型
│   │   ├── task.py
│   │   ├── dictionary.py
│   │   ├── mapping.py
│   │   ├── plugin.py
│   │   └── export.py
│   ├── api/                       # API 路由
│   │   ├── task.py                # 任务相关接口
│   │   ├── datasource.py          # 数据源接入接口
│   │   ├── dictionary.py          # 数据字典接口
│   │   ├── mapping.py             # 字段映射接口
│   │   ├── plugin.py              # 插件管理接口
│   │   ├── pipeline.py            # 清洗流水线接口
│   │   └── export.py              # 导出接口
│   ├── services/                  # 业务逻辑层
│   │   ├── datasource/            # 数据源服务
│   │   │   ├── base.py            # 数据源抽象基类
│   │   │   ├── excel_source.py    # Excel 数据源
│   │   │   ├── csv_source.py      # CSV 数据源
│   │   │   └── db_source.py       # 数据库直连数据源
│   │   ├── pipeline/              # 清洗流水线引擎
│   │   │   ├── engine.py          # 流水线执行引擎
│   │   │   ├── context.py         # 清洗上下文
│   │   │   └── result.py          # 清洗结果
│   │   ├── dictionary.py          # 数据字典服务
│   │   ├── mapping.py             # 字段映射服务
│   │   ├── id_generator.py        # ID 生成服务
│   │   └── export.py              # 导出服务
│   ├── plugins/                   # 插件系统
│   │   ├── base.py                # 插件基类
│   │   ├── registry.py            # 插件注册中心
│   │   ├── manager.py             # 插件管理器
│   │   └── builtins/              # 内置插件
│   │       ├── __init__.py
│   │       ├── identity_card.py   # 身份证号
│   │       ├── credit_code.py     # 社会信用代码
│   │       ├── phone_number.py    # 手机号
│   │       ├── datetime.py        # 日期时间
│   │       ├── address.py         # 地址
│   │       ├── dict_transform.py  # 字典转换
│   │       ├── regex.py           # 正则
│   │       ├── trim.py            # 去空白
│   │       └── empty_check.py     # 空值检查
│   └── utils/                     # 工具类
│       ├── db_connector.py        # 数据库连接工具
│       ├── file_handler.py        # 文件处理工具
│       └── id_strategies.py       # ID 生成策略
├── alembic/                       # 数据库迁移
├── tests/                         # 测试
├── requirements.txt
└── Dockerfile
```

### 2.2 核心模块设计

#### 2.2.1 数据源抽象

```python
from abc import ABC, abstractmethod
from typing import Generator, List, Dict, Any

class DataSource(ABC):
    """数据源抽象基类"""

    @abstractmethod
    def connect(self, config: Dict[str, Any]) -> None:
        """建立连接"""

    @abstractmethod
    def get_headers(self) -> List[str]:
        """获取表头"""

    @abstractmethod
    def read_rows(self, batch_size: int = 1000) -> Generator[List[Dict], None, None]:
        """批量读取数据行"""

    @abstractmethod
    def close(self) -> None:
        """关闭连接"""
```

#### 2.2.2 插件基类

```python
from abc import ABC, abstractmethod
from typing import Dict, Any, Optional, Tuple
from enum import Enum

class ValidateResult(Enum):
    PASS = "pass"
    FAIL = "fail"
    SKIP = "skip"

class PluginConfig:
    """插件配置"""
    is_required: bool = False          # 是否必填（筛选项）
    fail_action: str = "nullify"       # 校验失败动作: "nullify" | "discard"
    params: Dict[str, Any] = {}        # 插件自定义参数

class BasePlugin(ABC):
    """插件抽象基类"""

    @property
    @abstractmethod
    def name(self) -> str:
        """插件名称"""

    @property
    @abstractmethod
    def description(self) -> str:
        """插件描述"""

    @property
    @abstractmethod
    def version(self) -> str:
        """插件版本"""

    @abstractmethod
    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        """校验数据"""

    @abstractmethod
    def process(self, value: Any, config: PluginConfig) -> Any:
        """处理数据"""

    def execute(self, value: Any, config: PluginConfig) -> Tuple[Any, ValidateResult, Optional[str]]:
        """
        执行插件（校验 + 处理）
        返回: (处理后的值, 校验结果, 错误信息)
        """
        result = self.validate(value, config)
        if result == ValidateResult.PASS:
            return self.process(value, config), result, None
        elif result == ValidateResult.FAIL:
            if config.fail_action == "discard":
                return None, result, f"核心字段校验失败: {self.name}"
            else:
                return None, result, f"非核心字段置空: {self.name}"
        return value, result, None
```

#### 2.2.3 清洗流水线引擎

```python
class PipelineEngine:
    """清洗流水线执行引擎"""

    def __init__(self, config: PipelineConfig):
        self.config = config
        self.plugin_registry = PluginRegistry()

    def execute(self, data: List[Dict]) -> PipelineResult:
        """
        执行清洗流水线
        1. 核心字段筛选
        2. 插件处理链
        3. 字典转换
        4. 通用字段补充
        5. ID 生成
        6. 字段映射
        """
        valid_rows = []
        discarded_rows = []
        field_nullified = defaultdict(int)

        for row in data:
            row_result = self._process_row(row)
            if row_result.discarded:
                discarded_rows.append(row_result)
            else:
                valid_rows.append(row_result.data)
                for field in row_result.nullified_fields:
                    field_nullified[field] += 1

        # 补充通用字段
        for row in valid_rows:
            self._fill_common_fields(row)

        # 生成组件 ID
        for row in valid_rows:
            self._generate_ids(row)

        # 字段映射
        mapped_data = self._apply_mapping(valid_rows)

        return PipelineResult(
            valid_data=mapped_data,
            discarded_data=discarded_rows,
            field_nullified=dict(field_nullified),
            total=len(data),
            valid_count=len(valid_rows),
            discarded_count=len(discarded_rows)
        )
```

#### 2.2.4 插件注册中心

```python
class PluginRegistry:
    """插件注册中心"""

    _plugins: Dict[str, BasePlugin] = {}

    def register(self, plugin: BasePlugin) -> None:
        """注册插件"""
        self._plugins[plugin.name] = plugin

    def unregister(self, name: str) -> None:
        """注销插件"""
        self._plugins.pop(name, None)

    def get(self, name: str) -> Optional[BasePlugin]:
        """获取插件"""
        return self._plugins.get(name)

    def list_all(self) -> List[PluginInfo]:
        """列出所有插件"""
        return [PluginInfo(name=p.name, desc=p.description, version=p.version)
                for p in self._plugins.values()]

    def auto_discover(self, plugin_dir: str) -> None:
        """自动发现并加载插件目录下的插件"""
```

---

## 3. 前端架构

### 3.1 项目结构

```
frontend/
├── src/
│   ├── main.ts
│   ├── App.vue
│   ├── router/                    # 路由
│   │   └── index.ts
│   ├── stores/                    # Pinia 状态管理
│   │   ├── task.ts
│   │   ├── dictionary.ts
│   │   ├── plugin.ts
│   │   └── mapping.ts
│   ├── api/                       # API 请求封装
│   │   ├── task.ts
│   │   ├── datasource.ts
│   │   ├── dictionary.ts
│   │   ├── plugin.ts
│   │   ├── pipeline.ts
│   │   └── export.ts
│   ├── views/                     # 页面
│   │   ├── TaskList.vue           # 任务列表
│   │   ├── DataSource.vue         # 数据源接入
│   │   ├── DataPreview.vue        # 数据预览
│   │   ├── CleanConfig.vue        # 清洗配置
│   │   ├── Dictionary.vue         # 数据字典
│   │   ├── PluginManager.vue      # 插件管理
│   │   ├── CleanResult.vue        # 清洗结果
│   │   ├── Export.vue             # 导出
│   │   └── TemplateManager.vue    # 模板管理
│   ├── components/                # 公共组件
│   │   ├── FileUpload.vue         # 文件上传
│   │   ├── FieldMapping.vue       # 字段映射组件
│   │   ├── PluginConfig.vue       # 插件配置组件
│   │   ├── DataGrid.vue           # 数据表格组件
│   │   └── PipelineDesigner.vue   # 流水线设计器
│   └── utils/                     # 工具类
├── package.json
└── vite.config.ts
```

### 3.2 关键交互设计

#### 清洗配置页面（核心页面）
- 左侧：字段列表（拖拽排序，标记核心/非核心）
- 中间：字段与插件绑定（拖拽插件到字段上）
- 右侧：插件参数配置面板
- 底部：流水线预览（插件执行顺序）

---

## 4. 数据库设计

### 4.1 ER 图

```
┌─────────────┐     ┌──────────────┐     ┌────────────────┐
│ clean_task   │     │ field_mapping │     │ plugin_binding  │
├─────────────┤     ├──────────────┤     ├────────────────┤
│ id           │────→│ id           │←────│ id             │
│ name         │     │ task_id      │     │ mapping_id     │
│ source_type  │     │ excel_header │     │ plugin_name    │
│ source_config│     │ db_field     │     │ is_required    │
│ status       │     │ is_core      │     │ fail_action    │
│ template_id  │     │ sort_order   │     │ plugin_params  │
│ created_at   │     └──────────────┘     │ sort_order     │
└─────────────┘                           └────────────────┘

┌──────────────────┐     ┌─────────────────────┐
│ data_dictionary   │     │ dict_field           │
├──────────────────┤     ├─────────────────────┤
│ id               │────→│ id                   │
│ name             │     │ dictionary_id        │
│ group_name       │     │ field_name           │
│ source_type      │     │ field_code           │
│ source_config    │     │ valid_values (JSON)  │
│ version          │     │ field_type           │
│ created_at       │     │ description          │
└──────────────────┘     └─────────────────────┘

┌──────────────────┐
│ config_template   │
├──────────────────┤
│ id               │
│ name             │
│ description      │
│ config (JSON)    │
│ created_at       │
│ updated_at       │
└──────────────────┘
```

### 4.2 核心表结构

#### clean_task（清洗任务）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 主键 |
| name | VARCHAR(200) | 任务名称 |
| source_type | VARCHAR(20) | 数据源类型: excel/csv/database |
| source_config | JSON | 数据源配置 |
| status | VARCHAR(20) | 状态: draft/running/completed/failed |
| template_id | INTEGER FK | 关联配置模板（可选） |
| result_summary | JSON | 清洗结果摘要 |
| created_at | DATETIME | 创建时间 |
| updated_at | DATETIME | 更新时间 |

#### field_mapping（字段映射）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 主键 |
| task_id | INTEGER FK | 关联任务 |
| excel_header | VARCHAR(200) | Excel 表头名 |
| db_field | VARCHAR(200) | 目标数据库字段名 |
| is_core | BOOLEAN | 是否核心字段 |
| sort_order | INTEGER | 排序 |

#### plugin_binding（插件绑定）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | INTEGER PK | 主键 |
| mapping_id | INTEGER FK | 关联字段映射 |
| plugin_name | VARCHAR(100) | 插件名称 |
| is_required | BOOLEAN | 是否必填（筛选项） |
| fail_action | VARCHAR(20) | 校验失败动作: nullify/discard |
| plugin_params | JSON | 插件自定义参数 |
| sort_order | INTEGER | 执行顺序 |

---

## 5. API 设计

### 5.1 核心接口

| 模块 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 任务 | POST | /api/tasks | 创建清洗任务 |
| 任务 | GET | /api/tasks | 获取任务列表 |
| 任务 | GET | /api/tasks/{id} | 获取任务详情 |
| 任务 | DELETE | /api/tasks/{id} | 删除任务 |
| 数据源 | POST | /api/datasource/upload | 上传文件 |
| 数据源 | POST | /api/datasource/connect | 测试数据库连接 |
| 数据源 | GET | /api/datasource/preview/{task_id} | 预览数据 |
| 映射 | POST | /api/mappings | 保存字段映射 |
| 映射 | GET | /api/mappings/{task_id} | 获取映射配置 |
| 映射 | POST | /api/mappings/auto-suggest | 自动推荐映射 |
| 插件 | GET | /api/plugins | 获取插件列表 |
| 插件 | POST | /api/plugins/upload | 上传自定义插件 |
| 插件 | GET | /api/plugins/{name}/config | 获取插件配置说明 |
| 流水线 | POST | /api/pipeline/execute | 执行清洗 |
| 流水线 | GET | /api/pipeline/status/{task_id} | 获取执行状态 |
| 字典 | POST | /api/dictionaries | 创建字典 |
| 字典 | GET | /api/dictionaries | 获取字典列表 |
| 字典 | POST | /api/dictionaries/import/excel | Excel 导入字典 |
| 字典 | POST | /api/dictionaries/import/database | 数据库导入字典 |
| 导出 | GET | /api/export/excel/{task_id} | 导出 Excel |
| 导出 | GET | /api/export/report/{task_id} | 导出清洗报告 |
| 模板 | POST | /api/templates | 保存配置模板 |
| 模板 | GET | /api/templates | 获取模板列表 |

---

## 6. 部署架构

### 6.1 单机部署（默认）

```
┌──────────────────────────────────┐
│           Docker Container       │
│  ┌────────────┐  ┌───────────┐  │
│  │  Frontend   │  │  Backend  │  │
│  │  (Nginx)    │  │ (FastAPI) │  │
│  └────────────┘  └───────────┘  │
│  ┌────────────┐  ┌───────────┐  │
│  │   SQLite   │  │  文件存储  │  │
│  └────────────┘  └───────────┘  │
└──────────────────────────────────┘
```

### 6.2 生产部署（可选）

```
┌──────────┐    ┌──────────────────────┐    ┌──────────┐
│  Nginx   │───→│  FastAPI (多实例)     │───→│  MySQL   │
│ (反向代理)│    │  + Celery Workers    │    │          │
└──────────┘    └──────────────────────┘    └──────────┘
                      │
                ┌─────┘
                │
          ┌──────────┐
          │  Redis   │
          │ (任务队列)│
          └──────────┘
```

### 6.3 Docker Compose 配置

```yaml
version: '3.8'
services:
  frontend:
    build: ./frontend
    ports:
      - "80:80"
    depends_on:
      - backend

  backend:
    build: ./backend
    ports:
      - "8000:8000"
    volumes:
      - ./data:/app/data
      - ./plugins:/app/plugins
    environment:
      - DATABASE_URL=sqlite:///data/datascrub.db
      - UPLOAD_DIR=/app/data/uploads

  # 可选：生产环境
  # redis:
  #   image: redis:7-alpine
  # mysql:
  #   image: mysql:8
```
