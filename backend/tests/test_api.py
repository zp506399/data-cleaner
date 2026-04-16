"""
DataScrub API 端点测试
测试所有 REST API 端点的请求/响应
"""
import os
import tempfile

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.models import CleanTask, DataDictionary, FieldMapping, PluginBinding


# ============================================================
# Health Check
# ============================================================

class TestHealthCheck:
    """健康检查 API 测试"""

    def test_health_check(self, client: TestClient):
        """GET /api/health 应返回 ok"""
        resp = client.get("/api/health")
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "ok"
        assert data["version"] == "1.0.0"


# ============================================================
# Task API
# ============================================================

class TestTaskAPI:
    """任务管理 API 测试"""

    def test_create_task(self, client: TestClient):
        """POST /api/tasks 创建任务"""
        resp = client.post("/api/tasks", json={
            "name": "测试任务1",
            "source_type": "excel",
            "source_config": {"file_path": "/tmp/test.xlsx"},
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "测试任务1"
        assert data["source_type"] == "excel"
        assert data["status"] == "draft"
        assert "id" in data
        assert "created_at" in data

    def test_create_task_csv(self, client: TestClient):
        """POST /api/tasks 创建CSV任务"""
        resp = client.post("/api/tasks", json={
            "name": "CSV测试任务",
            "source_type": "csv",
            "source_config": {},
        })
        assert resp.status_code == 201
        assert resp.json()["source_type"] == "csv"

    def test_create_task_database(self, client: TestClient):
        """POST /api/tasks 创建数据库任务"""
        resp = client.post("/api/tasks", json={
            "name": "数据库测试任务",
            "source_type": "database",
            "source_config": {},
        })
        assert resp.status_code == 201
        assert resp.json()["source_type"] == "database"

    def test_create_task_invalid_source_type(self, client: TestClient):
        """POST /api/tasks 不支持的数据源类型应返回 422（Pydantic 校验）"""
        resp = client.post("/api/tasks", json={
            "name": "测试任务",
            "source_type": "json",
            "source_config": {},
        })
        assert resp.status_code == 422

    def test_list_tasks(self, client: TestClient):
        """GET /api/tasks 获取任务列表"""
        # 先创建几个任务
        for i in range(3):
            client.post("/api/tasks", json={
                "name": f"列表测试任务{i}",
                "source_type": "csv",
                "source_config": {},
            })

        resp = client.get("/api/tasks")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 3

    def test_list_tasks_with_status_filter(self, client: TestClient):
        """GET /api/tasks?status=draft 按状态筛选"""
        resp = client.get("/api/tasks", params={"status": "draft"})
        assert resp.status_code == 200
        data = resp.json()
        assert all(t["status"] == "draft" for t in data)

    def test_list_tasks_pagination(self, client: TestClient):
        """GET /api/tasks 分页查询"""
        resp = client.get("/api/tasks", params={"page": 1, "page_size": 2})
        assert resp.status_code == 200
        data = resp.json()
        assert len(data) <= 2

    def test_get_task(self, client: TestClient):
        """GET /api/tasks/{id} 获取任务详情"""
        create_resp = client.post("/api/tasks", json={
            "name": "详情测试",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = create_resp.json()["id"]

        resp = client.get(f"/api/tasks/{task_id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "详情测试"

    def test_get_task_not_found(self, client: TestClient):
        """GET /api/tasks/99999 不存在的任务应返回 404"""
        resp = client.get("/api/tasks/99999")
        assert resp.status_code == 404

    def test_update_task(self, client: TestClient):
        """PUT /api/tasks/{id} 更新任务"""
        create_resp = client.post("/api/tasks", json={
            "name": "更新前",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = create_resp.json()["id"]

        resp = client.put(f"/api/tasks/{task_id}", json={
            "name": "更新后",
            "source_type": "excel",
            "source_config": {"file_path": "/tmp/new.xlsx"},
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "更新后"
        assert resp.json()["source_type"] == "excel"

    def test_update_running_task_forbidden(self, client: TestClient, db_session: Session):
        """PUT /api/tasks/{id} 运行中任务不可修改"""
        task = CleanTask(name="运行中任务", source_type="csv", source_config={}, status="running")
        db_session.add(task)
        db_session.commit()

        resp = client.put(f"/api/tasks/{task.id}", json={
            "name": "尝试修改",
            "source_type": "csv",
            "source_config": {},
        })
        assert resp.status_code == 400

    def test_update_task_status(self, client: TestClient):
        """PATCH /api/tasks/{id}/status 更新任务状态"""
        create_resp = client.post("/api/tasks", json={
            "name": "状态测试",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = create_resp.json()["id"]

        # draft → running
        resp = client.patch(f"/api/tasks/{task_id}/status", json={"status": "running"})
        assert resp.status_code == 200
        assert resp.json()["status"] == "running"

    def test_update_task_status_invalid_transition(self, client: TestClient):
        """PATCH /api/tasks/{id}/status 非法状态变更"""
        create_resp = client.post("/api/tasks", json={
            "name": "状态变更测试",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = create_resp.json()["id"]

        # draft → completed 不允许
        resp = client.patch(f"/api/tasks/{task_id}/status", json={"status": "completed"})
        assert resp.status_code == 400

    def test_delete_task(self, client: TestClient):
        """DELETE /api/tasks/{id} 删除任务"""
        create_resp = client.post("/api/tasks", json={
            "name": "删除测试",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = create_resp.json()["id"]

        resp = client.delete(f"/api/tasks/{task_id}")
        assert resp.status_code == 204

        # 确认已删除
        get_resp = client.get(f"/api/tasks/{task_id}")
        assert get_resp.status_code == 404

    def test_delete_running_task_forbidden(self, client: TestClient, db_session: Session):
        """DELETE /api/tasks/{id} 运行中任务不可删除"""
        task = CleanTask(name="运行中任务2", source_type="csv", source_config={}, status="running")
        db_session.add(task)
        db_session.commit()

        resp = client.delete(f"/api/tasks/{task.id}")
        assert resp.status_code == 400

    def test_delete_task_not_found(self, client: TestClient):
        """DELETE /api/tasks/99999 不存在的任务"""
        resp = client.delete("/api/tasks/99999")
        assert resp.status_code == 404


# ============================================================
# Datasource API
# ============================================================

class TestDatasourceAPI:
    """数据源 API 测试"""

    def test_upload_csv_file(self, client: TestClient, sample_csv_file: str):
        """POST /api/datasource/upload 上传 CSV 文件"""
        with open(sample_csv_file, "rb") as f:
            resp = client.post(
                "/api/datasource/upload",
                files={"file": ("test_sample.csv", f, "text/csv")},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["filename"] == "test_sample.csv"
        assert data["source_type"] == "csv"
        assert "headers" in data
        assert len(data["headers"]) > 0

    def test_upload_unsupported_file(self, client: TestClient):
        """POST /api/datasource/upload 不支持的文件格式"""
        with tempfile.NamedTemporaryFile(suffix=".pdf", delete=False) as f:
            f.write(b"%PDF test")
            temp_path = f.name

        try:
            with open(temp_path, "rb") as f:
                resp = client.post(
                    "/api/datasource/upload",
                    files={"file": ("test.pdf", f, "application/pdf")},
                )
            assert resp.status_code == 400
        finally:
            os.remove(temp_path)

    def test_upload_with_task_id(self, client: TestClient, sample_csv_file: str):
        """POST /api/datasource/upload?task_id=N 上传并关联任务"""
        task_resp = client.post("/api/tasks", json={
            "name": "上传关联测试",
            "source_type": "csv",
            "source_config": {},
        })
        task_id = task_resp.json()["id"]

        with open(sample_csv_file, "rb") as f:
            resp = client.post(
                "/api/datasource/upload",
                files={"file": ("test_sample.csv", f, "text/csv")},
                params={"task_id": task_id},
            )
        assert resp.status_code == 200

    def test_upload_excel_file(self, client: TestClient, sample_excel_file: str):
        """POST /api/datasource/upload 上传 Excel 文件"""
        with open(sample_excel_file, "rb") as f:
            resp = client.post(
                "/api/datasource/upload",
                files={"file": ("test_sample.xlsx", f, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")},
            )
        assert resp.status_code == 200
        data = resp.json()
        assert data["source_type"] == "excel"

    def test_database_test_connection_missing_params(self, client: TestClient):
        """POST /api/datasource/database/test-connection 缺少参数"""
        resp = client.post("/api/datasource/database/test-connection", json={})
        # 应该返回 400 或 422
        assert resp.status_code in (400, 422)


# ============================================================
# Mapping API
# ============================================================

class TestMappingAPI:
    """字段映射 API 测试"""

    def _create_task(self, client: TestClient) -> int:
        """辅助：创建任务并返回 ID"""
        resp = client.post("/api/tasks", json={
            "name": "映射测试任务",
            "source_type": "csv",
            "source_config": {},
        })
        return resp.json()["id"]

    def test_create_mapping(self, client: TestClient):
        """POST /api/mappings 创建字段映射"""
        task_id = self._create_task(client)

        resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "姓名",
            "db_field": "name",
            "is_core": True,
            "sort_order": 0,
            "plugins": [
                {
                    "plugin_name": "trim",
                    "is_required": True,
                    "fail_action": "nullify",
                    "plugin_params": {},
                    "sort_order": 0,
                }
            ],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["excel_header"] == "姓名"
        assert data["db_field"] == "name"
        assert data["is_core"] is True
        assert len(data["plugin_bindings"]) == 1

    def test_batch_create_mappings(self, client: TestClient):
        """POST /api/mappings/batch 批量创建字段映射"""
        task_id = self._create_task(client)

        resp = client.post(
            "/api/mappings/batch",
            params={"task_id": task_id},
            json=[
                {
                    "task_id": task_id,
                    "excel_header": "姓名",
                    "db_field": "name",
                    "is_core": True,
                    "sort_order": 0,
                    "plugins": [],
                },
                {
                    "task_id": task_id,
                    "excel_header": "手机号",
                    "db_field": "phone",
                    "is_core": False,
                    "sort_order": 1,
                    "plugins": [
                        {
                            "plugin_name": "phone_number",
                            "is_required": True,
                            "fail_action": "nullify",
                            "plugin_params": {},
                            "sort_order": 0,
                        }
                    ],
                },
            ],
        )
        assert resp.status_code == 201
        data = resp.json()
        assert data["created_count"] == 2

    def test_list_mappings(self, client: TestClient):
        """GET /api/mappings/task/{task_id} 获取任务的字段映射"""
        task_id = self._create_task(client)

        # 先创建映射
        client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "地址",
            "db_field": "address",
            "is_core": False,
            "sort_order": 0,
            "plugins": [],
        })

        resp = client.get(f"/api/mappings/task/{task_id}")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)
        assert len(data) >= 1

    def test_list_mappings_task_not_found(self, client: TestClient):
        """GET /api/mappings/task/99999 任务不存在"""
        resp = client.get("/api/mappings/task/99999")
        assert resp.status_code == 404

    def test_get_mapping_not_found(self, client: TestClient):
        """GET /api/mappings/99999 不存在的映射"""
        resp = client.get("/api/mappings/99999")
        assert resp.status_code == 404

    def test_update_mapping(self, client: TestClient):
        """PUT /api/mappings/{id} 更新字段映射"""
        task_id = self._create_task(client)

        create_resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "旧字段",
            "db_field": "old_field",
            "is_core": False,
            "sort_order": 0,
            "plugins": [],
        })
        mapping_id = create_resp.json()["id"]

        resp = client.put(f"/api/mappings/{mapping_id}", json={
            "task_id": task_id,
            "excel_header": "新字段",
            "db_field": "new_field",
            "is_core": True,
            "sort_order": 1,
            "plugins": [],
        })
        assert resp.status_code == 200
        assert resp.json()["excel_header"] == "新字段"

    def test_delete_mapping(self, client: TestClient):
        """DELETE /api/mappings/{id} 删除字段映射"""
        task_id = self._create_task(client)

        create_resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "删除测试",
            "db_field": "del_field",
            "is_core": False,
            "sort_order": 0,
            "plugins": [],
        })
        mapping_id = create_resp.json()["id"]

        resp = client.delete(f"/api/mappings/{mapping_id}")
        assert resp.status_code == 204

    def test_add_plugin_binding(self, client: TestClient):
        """POST /api/mappings/{id}/bindings 添加插件绑定"""
        task_id = self._create_task(client)

        create_resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "绑定测试",
            "db_field": "bind_field",
            "is_core": False,
            "sort_order": 0,
            "plugins": [],
        })
        mapping_id = create_resp.json()["id"]

        resp = client.post(f"/api/mappings/{mapping_id}/bindings", json={
            "plugin_name": "trim",
            "is_required": False,
            "fail_action": "nullify",
            "plugin_params": {},
            "sort_order": 0,
        })
        assert resp.status_code == 201
        assert resp.json()["plugin_name"] == "trim"

    def test_update_plugin_binding(self, client: TestClient):
        """PUT /api/mappings/bindings/{id} 更新插件绑定"""
        task_id = self._create_task(client)

        create_resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "更新绑定",
            "db_field": "upd_bind",
            "is_core": False,
            "sort_order": 0,
            "plugins": [{
                "plugin_name": "trim",
                "is_required": False,
                "fail_action": "nullify",
                "plugin_params": {},
                "sort_order": 0,
            }],
        })
        binding_id = create_resp.json()["plugin_bindings"][0]["id"]

        resp = client.put(f"/api/mappings/bindings/{binding_id}", json={
            "plugin_name": "empty_check",
            "is_required": True,
            "fail_action": "discard",
            "plugin_params": {"treat_zero_as_empty": True},
            "sort_order": 1,
        })
        assert resp.status_code == 200
        assert resp.json()["plugin_name"] == "empty_check"

    def test_delete_plugin_binding(self, client: TestClient):
        """DELETE /api/mappings/bindings/{id} 删除插件绑定"""
        task_id = self._create_task(client)

        create_resp = client.post("/api/mappings", json={
            "task_id": task_id,
            "excel_header": "删除绑定",
            "db_field": "del_bind",
            "is_core": False,
            "sort_order": 0,
            "plugins": [{
                "plugin_name": "trim",
                "is_required": False,
                "fail_action": "nullify",
                "plugin_params": {},
                "sort_order": 0,
            }],
        })
        binding_id = create_resp.json()["plugin_bindings"][0]["id"]

        resp = client.delete(f"/api/mappings/bindings/{binding_id}")
        assert resp.status_code == 204


# ============================================================
# Dictionary API
# ============================================================

class TestDictionaryAPI:
    """数据字典 API 测试"""

    def test_create_dictionary(self, client: TestClient):
        """POST /api/dictionaries 创建字典"""
        resp = client.post("/api/dictionaries", json={
            "name": "性别字典",
            "group_name": "基础",
            "source": "manual",
            "version": "1.0.0",
            "fields": [
                {
                    "field_name": "性别",
                    "field_code": "gender",
                    "field_type": "string",
                    "description": "性别",
                    "values": [
                        {"label": "男", "code": "M"},
                        {"label": "女", "code": "F"},
                    ],
                }
            ],
        })
        assert resp.status_code == 201
        data = resp.json()
        assert data["name"] == "性别字典"
        assert len(data["fields"]) == 1

    def test_list_dictionaries(self, client: TestClient):
        """GET /api/dictionaries 获取字典列表"""
        client.post("/api/dictionaries", json={
            "name": "列表测试字典",
            "group_name": "测试组",
            "fields": [],
        })

        resp = client.get("/api/dictionaries")
        assert resp.status_code == 200
        data = resp.json()
        assert isinstance(data, list)

    def test_list_dictionaries_with_group_filter(self, client: TestClient):
        """GET /api/dictionaries?group_name=xx 按分组筛选"""
        resp = client.get("/api/dictionaries", params={"group_name": "测试组"})
        assert resp.status_code == 200

    def test_get_dictionary(self, client: TestClient):
        """GET /api/dictionaries/{id} 获取字典详情"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "详情字典",
            "group_name": "default",
            "fields": [],
        })
        dict_id = create_resp.json()["id"]

        resp = client.get(f"/api/dictionaries/{dict_id}")
        assert resp.status_code == 200
        assert resp.json()["name"] == "详情字典"

    def test_get_dictionary_not_found(self, client: TestClient):
        """GET /api/dictionaries/99999 不存在的字典"""
        resp = client.get("/api/dictionaries/99999")
        assert resp.status_code == 404

    def test_update_dictionary(self, client: TestClient):
        """PUT /api/dictionaries/{id} 更新字典"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "更新前",
            "group_name": "default",
            "fields": [],
        })
        dict_id = create_resp.json()["id"]

        resp = client.put(f"/api/dictionaries/{dict_id}", json={
            "name": "更新后",
            "group_name": "新分组",
            "source": "manual",
            "version": "2.0.0",
            "fields": [{"field_name": "测试", "field_code": "test", "values": []}],
        })
        assert resp.status_code == 200
        assert resp.json()["name"] == "更新后"

    def test_delete_dictionary(self, client: TestClient):
        """DELETE /api/dictionaries/{id} 删除字典"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "删除字典",
            "group_name": "default",
            "fields": [],
        })
        dict_id = create_resp.json()["id"]

        resp = client.delete(f"/api/dictionaries/{dict_id}")
        assert resp.status_code == 204

    def test_get_dictionary_fields(self, client: TestClient):
        """GET /api/dictionaries/{id}/fields 获取字典字段"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "字段测试字典",
            "group_name": "default",
            "fields": [
                {"field_name": "性别", "field_code": "gender", "values": [
                    {"label": "男", "code": "M"},
                ]},
            ],
        })
        dict_id = create_resp.json()["id"]

        resp = client.get(f"/api/dictionaries/{dict_id}/fields")
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["fields"]) == 1

    def test_get_field_values(self, client: TestClient):
        """GET /api/dictionaries/{id}/fields/{code}/values 获取字段值映射"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "值映射测试",
            "group_name": "default",
            "fields": [
                {
                    "field_name": "性别",
                    "field_code": "gender",
                    "values": [
                        {"label": "男", "code": "M"},
                        {"label": "女", "code": "F"},
                    ],
                },
            ],
        })
        dict_id = create_resp.json()["id"]

        resp = client.get(f"/api/dictionaries/{dict_id}/fields/gender/values")
        assert resp.status_code == 200
        data = resp.json()
        assert data["mapping"]["男"] == "M"
        assert data["mapping"]["女"] == "F"

    def test_get_field_values_not_found(self, client: TestClient):
        """GET /api/dictionaries/{id}/fields/nonexistent/values 不存在的字段"""
        create_resp = client.post("/api/dictionaries", json={
            "name": "值映射不存在测试",
            "group_name": "default",
            "fields": [],
        })
        dict_id = create_resp.json()["id"]

        resp = client.get(f"/api/dictionaries/{dict_id}/fields/nonexistent/values")
        assert resp.status_code == 404

    def test_list_groups(self, client: TestClient):
        """GET /api/dictionaries/meta/groups 获取分组列表"""
        resp = client.get("/api/dictionaries/meta/groups")
        assert resp.status_code == 200


# ============================================================
# Plugin API
# ============================================================

class TestPluginAPI:
    """插件管理 API 测试"""

    def test_list_plugins(self, client: TestClient):
        """GET /api/plugins 获取插件列表"""
        resp = client.get("/api/plugins")
        assert resp.status_code == 200
        data = resp.json()
        assert "plugins" in data
        assert len(data["plugins"]) == 10  # 10个内置插件

    def test_get_plugin(self, client: TestClient):
        """GET /api/plugins/{name} 获取单个插件信息"""
        resp = client.get("/api/plugins/trim")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "trim"
        assert data["description"] != ""

    def test_get_plugin_not_found(self, client: TestClient):
        """GET /api/plugins/nonexistent 不存在的插件"""
        resp = client.get("/api/plugins/nonexistent_plugin")
        assert resp.status_code == 404

    def test_validate_plugin_params(self, client: TestClient):
        """POST /api/plugins/{name}/validate-params 验证插件参数"""
        resp = client.post("/api/plugins/regex/validate-params", json={
            "pattern": "\\d+",
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is True

    def test_validate_plugin_params_missing_required(self, client: TestClient):
        """POST /api/plugins/{name}/validate-params 缺少必填参数"""
        resp = client.post("/api/plugins/regex/validate-params", json={})
        assert resp.status_code == 200
        data = resp.json()
        assert data["valid"] is False
        assert len(data["errors"]) > 0

    def test_try_run_plugin(self, client: TestClient):
        """POST /api/plugins/{name}/try-run 插件试运行"""
        resp = client.post("/api/plugins/trim/try-run", json={
            "value": "  hello  ",
            "params": {},
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["output_value"] == "hello"
        assert data["result"] == "pass"

    def test_try_run_phone_number_plugin(self, client: TestClient):
        """POST /api/plugins/phone_number/try-run 手机号插件试运行"""
        resp = client.post("/api/plugins/phone_number/try-run", json={
            "value": "13800138000",
            "params": {},
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["result"] == "pass"
        assert data["output_value"] == "13800138000"

    def test_try_run_empty_check_plugin(self, client: TestClient):
        """POST /api/plugins/empty_check/try-run 空值检查插件试运行"""
        resp = client.post("/api/plugins/empty_check/try-run", json={
            "value": "",
            "params": {},
        })
        assert resp.status_code == 200
        data = resp.json()
        assert data["result"] == "fail"

    def test_try_run_plugin_not_found(self, client: TestClient):
        """POST /api/plugins/nonexistent/try-run 不存在的插件"""
        resp = client.post("/api/plugins/nonexistent/try-run", json={
            "value": "test",
            "params": {},
        })
        assert resp.status_code == 404


# ============================================================
# Pipeline API
# ============================================================

class TestPipelineAPI:
    """清洗流水线 API 测试"""

    def test_execute_pipeline_task_not_found(self, client: TestClient):
        """POST /api/pipeline/execute 任务不存在"""
        resp = client.post("/api/pipeline/execute", json={"task_id": 99999})
        assert resp.status_code == 404

    def test_get_pipeline_status_not_found(self, client: TestClient):
        """GET /api/pipeline/status/99999 任务不存在"""
        resp = client.get("/api/pipeline/status/99999")
        assert resp.status_code == 404

    def test_get_pipeline_result_not_found(self, client: TestClient):
        """GET /api/pipeline/result/99999 任务不存在"""
        resp = client.get("/api/pipeline/result/99999")
        assert resp.status_code == 404


# ============================================================
# Export API
# ============================================================

class TestExportAPI:
    """导出 API 测试"""

    def test_export_data_task_not_found(self, client: TestClient):
        """POST /api/export/data/99999 任务不存在"""
        resp = client.post("/api/export/data/99999")
        assert resp.status_code == 404

    def test_export_report_task_not_found(self, client: TestClient):
        """POST /api/export/report/99999 任务不存在"""
        resp = client.post("/api/export/report/99999")
        assert resp.status_code == 404

    def test_download_file_not_found(self, client: TestClient):
        """GET /api/export/download 文件不存在"""
        resp = client.get("/api/export/download", params={"file_path": "/tmp/nonexistent_test_file_12345.xlsx"})
        assert resp.status_code == 404
