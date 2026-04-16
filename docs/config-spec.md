# DataScrub - 字段映射与配置规范文档

## 1. 概述

字段映射与配置是 DataScrub 平台的核心数据结构，定义了从原始数据到目标数据的完整转换规则。本文档规范了配置的存储格式、字段映射规则、模板管理机制，以及前后端交互的数据契约。

---

## 2. 字段映射规范

### 2.1 映射关系定义

每条映射关系描述一个 Excel 表头字段到目标数据库字段的转换规则：

```json
{
    "excel_header": "身份证号",
    "db_field": "id_card",
    "is_core": true,
    "sort_order": 1,
    "plugins": [
        {
            "plugin_name": "trim",
            "is_required": true,
            "fail_action": "discard",
            "plugin_params": {},
            "sort_order": 1
        },
        {
            "plugin_name": "identity_card",
            "is_required": true,
            "fail_action": "discard",
            "plugin_params": {
                "check_checksum": true
            },
            "sort_order": 2
        }
    ]
}
```

### 2.2 字段说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| excel_header | string | ✅ | Excel 中的表头名称 |
| db_field | string | ✅ | 目标数据库字段名 |
| is_core | boolean | ✅ | 是否为核心字段（核心字段校验不通过则弃用整条记录） |
| sort_order | integer | ✅ | 映射排列顺序 |
| plugins | array | ❌ | 绑定的插件列表 |

### 2.3 插件绑定说明

| 字段 | 类型 | 必填 | 说明 |
|------|------|------|------|
| plugin_name | string | ✅ | 插件唯一标识名 |
| is_required | boolean | ✅ | 是否必填（筛选项） |
| fail_action | string | ✅ | 校验失败动作: `nullify` / `discard` |
| plugin_params | object | ❌ | 插件自定义参数 |
| sort_order | integer | ✅ | 插件执行顺序 |

### 2.4 is_core 与 is_required 的关系

```
is_core（字段级别）     is_required（插件级别）
    │                       │
    ├─ is_core=true         ├─ is_required=true
    │  该字段为核心字段      │  该插件校验不通过 → discard
    │  核心字段为空时        │  （无论 is_core 值如何）
    │  弃用整条记录         │
    │                       ├─ is_required=false
    ├─ is_core=false        │  该插件校验不通过 → nullify
    │  该字段为非核心字段    │  （将该字段置空）
    │  非核心字段为空时
    │  保留记录，字段置空
```

> **优先级**：`is_required=true` 的插件，其 `fail_action` 强制为 `discard`，不受 `is_core` 影响。

---

## 3. 完整配置规范

### 3.1 清洗任务配置结构

一个完整的清洗任务配置包含以下部分：

```json
{
    "task_name": "人员信息批量导入-2026Q2",
    "datasource": {
        "type": "excel",
        "config": {
            "file_id": "upload_abc123",
            "sheet_name": "人员列表",
            "header_row": 1
        }
    },
    "field_mappings": [
        {
            "excel_header": "姓名",
            "db_field": "name",
            "is_core": true,
            "sort_order": 1,
            "plugins": [
                {
                    "plugin_name": "trim",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {},
                    "sort_order": 1
                },
                {
                    "plugin_name": "empty_check",
                    "is_required": true,
                    "fail_action": "discard",
                    "plugin_params": {},
                    "sort_order": 2
                }
            ]
        },
        {
            "excel_header": "身份证号",
            "db_field": "id_card",
            "is_core": true,
            "sort_order": 2,
            "plugins": [
                {
                    "plugin_name": "trim",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {},
                    "sort_order": 1
                },
                {
                    "plugin_name": "identity_card",
                    "is_required": true,
                    "fail_action": "discard",
                    "plugin_params": {
                        "check_checksum": true
                    },
                    "sort_order": 2
                }
            ]
        },
        {
            "excel_header": "手机号码",
            "db_field": "phone",
            "is_core": false,
            "sort_order": 3,
            "plugins": [
                {
                    "plugin_name": "trim",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {},
                    "sort_order": 1
                },
                {
                    "plugin_name": "phone_number",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {
                        "allow_landline": false
                    },
                    "sort_order": 2
                }
            ]
        },
        {
            "excel_header": "学历",
            "db_field": "education",
            "is_core": false,
            "sort_order": 4,
            "plugins": [
                {
                    "plugin_name": "dict_transform",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {
                        "dictionary_id": 5,
                        "match_mode": "exact"
                    },
                    "sort_order": 1
                }
            ]
        },
        {
            "excel_header": "入职日期",
            "db_field": "entry_date",
            "is_core": false,
            "sort_order": 5,
            "plugins": [
                {
                    "plugin_name": "datetime_format",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {
                        "output_format": "%Y-%m-%d",
                        "input_formats": [
                            "%Y-%m-%d",
                            "%Y/%m/%d",
                            "%Y年%m月%d日"
                        ]
                    },
                    "sort_order": 1
                }
            ]
        },
        {
            "excel_header": "联系地址",
            "db_field": "address",
            "is_core": false,
            "sort_order": 6,
            "plugins": [
                {
                    "plugin_name": "address",
                    "is_required": false,
                    "fail_action": "nullify",
                    "plugin_params": {
                        "split_level": "district"
                    },
                    "sort_order": 1
                }
            ]
        }
    ],
    "common_fields": [
        {
            "field_name": "created_by",
            "value_type": "static",
            "value": "datascrub_system"
        },
        {
            "field_name": "created_time",
            "value_type": "dynamic",
            "expression": "now()"
        },
        {
            "field_name": "data_source",
            "value_type": "dynamic",
            "expression": "source_name"
        }
    ],
    "id_strategies": [
        {
            "target_field": "id",
            "strategy": "uuid_no_dash",
            "is_required": true
        },
        {
            "target_field": "main_id",
            "strategy": "snowflake",
            "is_required": false
        }
    ]
}
```

### 3.2 配置字段说明

#### datasource（数据源配置）

| 字段 | 说明 |
|------|------|
| type | 数据源类型: `excel` / `csv` / `database` |
| config.file_id | 上传文件 ID |
| config.sheet_name | Excel Sheet 名称 |
| config.header_row | 表头所在行号（从 1 开始） |
| config.connection_id | 数据库连接 ID（database 类型） |
| config.query | SQL 查询语句（database 类型） |
| config.table_name | 表名（database 类型） |

#### common_fields（通用字段配置）

| 字段 | 说明 |
|------|------|
| field_name | 目标数据库字段名 |
| value_type | 值类型: `static`（固定值）/ `dynamic`（动态生成） |
| value | 固定值（value_type=static 时） |
| expression | 动态表达式（value_type=dynamic 时） |

**动态表达式支持：**

| 表达式 | 说明 | 示例输出 |
|--------|------|----------|
| `now()` | 当前时间戳 | `2026-04-15 00:30:00` |
| `source_name` | 数据源名称 | `人员信息表.xlsx` |
| `task_id` | 当前任务 ID | `42` |
| `today()` | 当前日期 | `2026-04-15` |
| `uuid()` | 生成 UUID | `550e8400-...` |

#### id_strategies（ID 生成策略）

| 字段 | 说明 |
|------|------|
| target_field | 目标数据库字段名 |
| strategy | 生成策略: `uuid` / `uuid_no_dash` / `snowflake` / `custom` |
| is_required | 是否必填（false 时可不生成） |
| prefix | ID 前缀（可选，custom 策略） |
| expression | 自定义表达式（可选，custom 策略） |

---

## 4. 配置模板规范

### 4.1 模板结构

```json
{
    "template_name": "人员信息导入模板",
    "description": "用于人员信息批量导入的标准清洗配置",
    "config": {
        "field_mappings": [...],
        "common_fields": [...],
        "id_strategies": [...]
    },
    "metadata": {
        "created_by": "admin",
        "created_at": "2026-04-15T00:30:00Z",
        "updated_at": "2026-04-15T00:30:00Z",
        "usage_count": 0,
        "tags": ["人员", "导入", "身份证"]
    }
}
```

### 4.2 模板使用流程

```
1. 用户完成一次清洗配置
2. 点击「保存为模板」
3. 填写模板名称、描述、标签
4. 系统保存模板
5. 下次创建任务时，可选择「从模板创建」
6. 系统加载模板配置，用户可微调后执行
```

### 4.3 模板导入/导出

- 导出格式：JSON
- 导出内容：完整的 field_mappings + common_fields + id_strategies
- 不包含：数据源配置（每次使用时需重新配置）

---

## 5. 数据字典配置规范

### 5.1 字典结构

```json
{
    "dictionary_name": "学历代码",
    "group_name": "人员信息",
    "version": "1.0.0",
    "source": "manual",
    "fields": [
        {
            "field_name": "education",
            "field_code": "education_code",
            "field_type": "string",
            "description": "学历级别",
            "values": [
                {"label": "小学", "code": "1"},
                {"label": "初中", "code": "2"},
                {"label": "高中", "code": "3"},
                {"label": "本科", "code": "4"},
                {"label": "硕士", "code": "5"},
                {"label": "博士", "code": "6"}
            ]
        }
    ]
}
```

### 5.2 字典字段说明

| 字段 | 说明 |
|------|------|
| dictionary_name | 字典名称 |
| group_name | 分组名称 |
| version | 版本号 |
| source | 来源: `manual` / `excel` / `database` |
| fields | 字段列表 |
| fields[].field_name | 字段显示名 |
| fields[].field_code | 字段编码 |
| fields[].field_type | 字段类型 |
| fields[].description | 字段描述 |
| fields[].values | 有效值列表 |
| fields[].values[].label | 显示值 |
| fields[].values[].code | 编码值 |

### 5.3 字典导入格式（Excel）

Excel 导入字典时，需按以下格式填写：

| 字段名 | 字段编码 | 字段类型 | 显示值 | 编码值 |
|--------|----------|----------|--------|--------|
| 学历 | education | string | 小学 | 1 |
| 学历 | education | string | 初中 | 2 |
| 学历 | education | string | 本科 | 4 |
| 民族 | ethnicity | string | 汉族 | 01 |
| 民族 | ethnicity | string | 蒙古族 | 02 |

---

## 6. 清洗结果数据结构

### 6.1 结果摘要

```json
{
    "task_id": 42,
    "status": "completed",
    "summary": {
        "total_rows": 10000,
        "valid_rows": 9523,
        "discarded_rows": 477,
        "discarded_rate": "4.77%",
        "field_nullified": {
            "phone": 230,
            "education": 156,
            "address": 89
        },
        "plugin_stats": {
            "identity_card": {"pass": 9800, "fail": 200},
            "phone_number": {"pass": 9300, "fail": 700},
            "dict_transform": {"pass": 9100, "fail": 900}
        }
    },
    "discarded_details": [
        {
            "row_index": 15,
            "excel_header": "身份证号",
            "original_value": "1234567890",
            "plugin_name": "identity_card",
            "reason": "身份证号格式不符"
        }
    ],
    "export_files": {
        "data_file": "/exports/task_42_data.xlsx",
        "report_file": "/exports/task_42_report.xlsx"
    }
}
```

---

## 7. API 数据契约

### 7.1 创建清洗任务

**POST /api/tasks**

```json
// Request
{
    "name": "人员信息批量导入",
    "datasource": {
        "type": "excel",
        "config": {...}
    },
    "template_id": null,
    "field_mappings": [...],
    "common_fields": [...],
    "id_strategies": [...]
}

// Response
{
    "id": 42,
    "name": "人员信息批量导入",
    "status": "draft",
    "created_at": "2026-04-15T00:30:00Z"
}
```

### 7.2 执行清洗

**POST /api/pipeline/execute**

```json
// Request
{
    "task_id": 42
}

// Response
{
    "task_id": 42,
    "status": "running",
    "estimated_time": "30s"
}
```

### 7.3 获取清洗状态

**GET /api/pipeline/status/{task_id}**

```json
// Response
{
    "task_id": 42,
    "status": "completed",
    "progress": 100,
    "current_stage": "export",
    "summary": {...}
}
```

### 7.4 保存配置模板

**POST /api/templates**

```json
// Request
{
    "name": "人员信息导入模板",
    "description": "标准人员信息清洗配置",
    "tags": ["人员", "导入"],
    "config": {
        "field_mappings": [...],
        "common_fields": [...],
        "id_strategies": [...]
    }
}

// Response
{
    "id": 1,
    "name": "人员信息导入模板",
    "created_at": "2026-04-15T00:30:00Z"
}
```

---

## 8. 配置校验规则

### 8.1 配置完整性校验

| 校验项 | 规则 | 错误级别 |
|--------|------|----------|
| field_mappings 非空 | 至少有一条映射 | ERROR |
| excel_header 唯一 | 同一任务内不重复 | ERROR |
| db_field 唯一 | 同一任务内不重复 | ERROR |
| plugin_name 有效 | 插件已注册 | ERROR |
| sort_order 连续 | 映射和插件的排序号连续 | WARNING |
| is_core 一致 | is_core=true 的字段至少绑定一个 is_required=true 的插件 | WARNING |
| common_fields 非重 | field_name 不重复 | ERROR |
| id_strategies 非重 | target_field 不重复 | ERROR |

### 8.2 运行前预检

执行清洗前，系统自动进行预检：

1. 数据源是否可访问
2. 映射字段是否在源数据中存在
3. 绑定插件是否全部已注册
4. 数据字典是否已配置（dict_transform 插件依赖）
5. 数据量是否超限

---

## 9. 版本兼容

### 9.1 配置版本号

配置结构带版本号，便于后续升级兼容：

```json
{
    "config_version": "1.0",
    "field_mappings": [...]
}
```

### 9.2 版本升级策略

| 版本变更 | 策略 |
|----------|------|
| 小版本（1.0 → 1.1） | 向后兼容，新增可选字段 |
| 大版本（1.x → 2.0） | 提供迁移脚本，提示用户升级 |
