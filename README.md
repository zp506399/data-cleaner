# DataScrub - Excel 数据清洗通用平台

<div align="center">

**插件化数据清洗通用平台**

面向专业技术人员的 Web 端数据清洗工具，通过插件化架构实现 Excel/CSV 数据的自动化校验、清洗、标准化与导出。

[![FastAPI](https://img.shields.io/badge/FastAPI-0.115-green.svg)](https://fastapi.tiangolo.com/)
[![Vue 3](https://img.shields.io/badge/Vue-3.4-brightgreen.svg)](https://vuejs.org/)
[![Python](https://img.shields.io/badge/Python-3.11-blue.svg)](https://www.python.org/)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.4-blue.svg)](https://www.typescriptlang.org/)

</div>

---

## 功能特性

### 核心功能

- **多数据源支持**：Excel (.xlsx/.xls)、CSV 文件导入，支持数据库直连（MySQL、PostgreSQL）
- **插件化清洗引擎**：可插拔的校验与处理插件，自由组合排序
- **核心字段筛选**：核心字段校验不通过自动弃用整条记录
- **字段映射**：Excel 表头与目标数据库字段的灵活映射
- **数据字典管理**：独立维护字典，支持手动录入和 Excel 导入
- **通用字段补充**：自动补充 created_by、created_time 等字段
- **多种 ID 生成策略**：UUID、雪花 ID 等
- **清洗报告导出**：完整的统计信息与异常数据明细

### 内置清洗插件

| 插件名称 | 功能说明 |
|----------|----------|
| `identity_card` | 身份证号格式校验与标准化（支持 15/18 位） |
| `credit_code` | 统一社会信用代码校验与标准化 |
| `certificate_no` | 证件编号格式校验 |
| `phone_number` | 手机号格式校验与标准化 |
| `datetime` | 日期时间格式校验与标准化 |
| `address` | 地址格式校验与省市区拆分 |
| `dict_transform` | 数据字典转换（显示值 ↔ 编码值） |
| `regex` | 自定义正则校验与替换 |
| `trim` | 去除首尾空白 |
| `empty_check` | 空值检查与处理 |

---

## 技术架构

```
┌──────────────────────────────────────────────────────────┐
│                      前端 (Vue 3)                        │
│  ┌─────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐ │
│  │任务管理  │ │清洗配置   │ │数据字典   │ │插件管理      │ │
│  └─────────┘ └──────────┘ └──────────┘ └──────────────┘ │
└────────────────────────┬─────────────────────────────────┘
                         │ HTTP REST API
┌────────────────────────┴─────────────────────────────────┐
│                     后端 (Python FastAPI)                  │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────────┐  │
│  │数据源接入 │ │清洗引擎   │ │字典服务   │ │插件管理    │  │
│  └──────────┘ └──────────┘ └──────────┘ └────────────┘  │
└────────────────────────┬─────────────────────────────────┘
                         │
┌────────────────────────┴─────────────────────────────────┐
│                    存储层                                  │
│  ┌──────────┐  ┌──────────┐  ┌──────────────────────┐   │
│  │ SQLite   │  │文件存储   │  │ 插件目录             │   │
│  └──────────┘  └──────────┘  └──────────────────────┘   │
└──────────────────────────────────────────────────────────┘
```

### 技术栈

| 层级 | 技术 |
|------|------|
| 前端框架 | Vue 3 + TypeScript + Vite |
| UI 组件库 | Element Plus |
| 状态管理 | Pinia |
| 后端框架 | FastAPI (Python) |
| ORM | SQLAlchemy 2.0 |
| 数据库 | SQLite（默认）/ MySQL（可选） |
| 文件处理 | openpyxl / pandas |

---

## 项目结构

```
excel-data-cleaner/
├── backend/                      # 后端服务
│   ├── app/
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 配置管理
│   │   ├── api/                 # API 路由
│   │   │   ├── task.py          # 任务管理
│   │   │   ├── datasource.py    # 数据源接入
│   │   │   ├── dictionary.py    # 数据字典
│   │   │   ├── mapping.py       # 字段映射
│   │   │   ├── plugin.py        # 插件管理
│   │   │   ├── pipeline.py      # 清洗流水线
│   │   │   └── export.py        # 数据导出
│   │   ├── services/            # 业务逻辑层
│   │   │   ├── datasource/      # 数据源服务
│   │   │   ├── pipeline/        # 清洗引擎
│   │   │   └── dictionary.py    # 字典服务
│   │   ├── plugins/             # 插件系统
│   │   │   ├── base.py          # 插件基类
│   │   │   ├── registry.py      # 插件注册中心
│   │   │   └── builtins/        # 内置插件
│   │   ├── models/              # 数据模型
│   │   ├── schemas/             # Pydantic 模型
│   │   └── utils/               # 工具类
│   ├── tests/                   # 测试用例
│   └── requirements.txt         # Python 依赖
│
├── frontend/                    # 前端应用
│   ├── src/
│   │   ├── main.ts
│   │   ├── App.vue
│   │   ├── router/              # 路由配置
│   │   ├── stores/              # Pinia 状态管理
│   │   ├── api/                 # API 请求封装
│   │   ├── pages/               # 页面组件
│   │   │   ├── TaskList.vue     # 任务列表
│   │   │   ├── DataSource.vue   # 数据源接入
│   │   │   ├── DataPreview.vue  # 数据预览
│   │   │   ├── CleanConfig.vue  # 清洗配置
│   │   │   ├── CleanResult.vue  # 清洗结果
│   │   │   ├── Dictionary.vue   # 数据字典
│   │   │   ├── PluginManager.vue# 插件管理
│   │   │   ├── TemplateManager.vue # 模板管理
│   │   │   └── Export.vue       # 导出
│   │   ├── components/          # 公共组件
│   │   └── layouts/             # 布局组件
│   └── package.json
│
└── docs/                        # 文档
    ├── PRD.md                   # 产品需求文档
    ├── architecture.md          # 架构设计文档
    └── config-spec.md           # 配置规范文档
```

---

## 快速开始

### 环境要求

- Python 3.11+
- Node.js 18+
- npm 或 yarn

### 后端启动

```bash
# 进入后端目录
cd backend

# 创建虚拟环境（推荐）
python -m venv venv
source venv/bin/activate  # Linux/Mac
# venv\Scripts\activate   # Windows

# 安装依赖
pip install -r requirements.txt

# 启动服务
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

后端服务启动后：
- API 地址：http://localhost:8000
- API 文档：http://localhost:8000/docs
- 健康检查：http://localhost:8000/api/health

### 前端启动

```bash
# 进入前端目录
cd frontend

# 安装依赖
npm install

# 启动开发服务器
npm run dev
```

前端服务启动后访问：http://localhost:5173

---

## 使用指南

### 基本流程

```
1. 创建清洗任务
   │
   ├─ 2. 接入数据源（上传 Excel/CSV）
   │
   ├─ 3. 配置清洗流水线
   │   ├─ 选择字段映射
   │   ├─ 标记核心字段
   │   ├─ 为字段绑定处理插件
   │   └─ 配置通用字段
   │
   ├─ 4. 执行清洗
   │
   └─ 5. 导出数据
       ├─ 导出清洗后 Excel
       └─ 导出清洗报告
```

### 核心概念

| 术语 | 定义 |
|------|------|
| **核心字段** | 必须通过校验的关键字段，不通过则弃用整条记录 |
| **非核心字段** | 校验不通过时置空字段值，保留整条记录 |
| **清洗流水线** | 由多个插件按序组成的数据处理链 |
| **插件** | 封装了校验与处理逻辑的可插拔组件 |
| **数据字典** | 字段的有效值映射表（显示值 ↔ 编码值） |
| **字段映射** | Excel 表头与目标数据库字段的对应关系 |

---

## API 接口

### 核心接口列表

| 模块 | 方法 | 路径 | 说明 |
|------|------|------|------|
| 任务 | POST | `/api/tasks` | 创建清洗任务 |
| 任务 | GET | `/api/tasks` | 获取任务列表 |
| 任务 | GET | `/api/tasks/{id}` | 获取任务详情 |
| 数据源 | POST | `/api/datasource/upload` | 上传文件 |
| 数据源 | GET | `/api/datasource/preview/{task_id}` | 预览数据 |
| 映射 | POST | `/api/mappings` | 保存字段映射 |
| 插件 | GET | `/api/plugins` | 获取插件列表 |
| 流水线 | POST | `/api/pipeline/execute` | 执行清洗 |
| 字典 | POST | `/api/dictionaries` | 创建字典 |
| 导出 | GET | `/api/export/excel/{task_id}` | 导出 Excel |

完整 API 文档请访问：http://localhost:8000/docs

---

## 插件开发

### 插件基类

```python
from app.plugins.base import BasePlugin, PluginConfig, ValidateResult

class MyPlugin(BasePlugin):
    @property
    def name(self) -> str:
        return "my_plugin"

    @property
    def description(self) -> str:
        return "自定义插件描述"

    @property
    def version(self) -> str:
        return "1.0.0"

    def validate(self, value: Any, config: PluginConfig) -> ValidateResult:
        # 实现校验逻辑
        if self._is_valid(value):
            return ValidateResult.PASS
        return ValidateResult.FAIL

    def process(self, value: Any, config: PluginConfig) -> Any:
        # 实现处理逻辑
        return self._transform(value)
```

### 插件注册

将插件文件放入 `backend/app/plugins/builtins/` 目录，系统会自动加载注册。

---

## 配置说明

### 环境变量

| 变量名 | 默认值 | 说明 |
|--------|--------|------|
| `DATABASE_URL` | `sqlite:///data/datascrub.db` | 数据库连接串 |
| `UPLOAD_DIR` | `data/uploads` | 上传文件目录 |
| `EXPORT_DIR` | `data/exports` | 导出文件目录 |
| `CORS_ORIGINS` | `http://localhost:5173` | CORS 允许域名 |
| `ENCRYPTION_KEY` | - | 数据库密码加密密钥 |

### 性能限制

| 指标 | 限制 |
|------|------|
| 单文件大小 | 50MB |
| 单次处理记录数 | 50,000 条 |
| 预览记录数 | 100 条 |

---

## 部署

### Docker 部署

```bash
# 构建镜像
docker build -t datascrub ./backend
docker build -t datascrub-frontend ./frontend

# 运行容器
docker run -d -p 8000:8000 -v ./data:/app/data datascrub
docker run -d -p 80:80 datascrub-frontend
```

### Docker Compose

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
```

---

## 开发路线

### v1.0 (MVP) - 当前版本

- [x] Excel/CSV 文件导入
- [x] 数据字典管理
- [x] 核心字段筛选
- [x] 内置插件（身份证、手机号、日期、字典转换等）
- [x] 字段映射
- [x] Excel 导出 + 清洗报告

### v1.5 (计划中)

- [ ] 数据库直连导入
- [ ] 地址标准化插件增强
- [ ] 配置模板管理
- [ ] 配置导入/导出

### v2.0 (计划中)

- [ ] 自定义插件上传
- [ ] 插件开发 SDK
- [ ] 批量任务处理

---

## 许可证

MIT License

---

## 贡献指南

欢迎提交 Issue 和 Pull Request！

1. Fork 本仓库
2. 创建特性分支 (`git checkout -b feature/AmazingFeature`)
3. 提交更改 (`git commit -m 'Add some AmazingFeature'`)
4. 推送到分支 (`git push origin feature/AmazingFeature`)
5. 创建 Pull Request
