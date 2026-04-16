"""
DataScrub 测试配置 - 共享 fixtures
"""
import os
import sys
import tempfile
from typing import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, Session

# 确保项目路径在 sys.path 中
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from app.database import Base, get_db
from app.models import CleanTask, FieldMapping, PluginBinding, DataDictionary, ConfigTemplate
from app.main import app


# 使用临时数据库进行测试
TEST_DB_PATH = os.path.join(tempfile.gettempdir(), "datascrub_test.db")
TEST_DATABASE_URL = f"sqlite:///{TEST_DB_PATH}"

test_engine = create_engine(TEST_DATABASE_URL, connect_args={"check_same_thread": False})
TestSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db() -> Generator[Session, None, None]:
    """测试用数据库会话"""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.close()


# 覆盖 FastAPI 的 get_db 依赖
app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def setup_database():
    """创建测试数据库表"""
    Base.metadata.create_all(bind=test_engine)
    yield
    Base.metadata.drop_all(bind=test_engine)
    # 清理测试数据库文件
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    """每个测试用例的数据库会话，自动回滚"""
    db = TestSessionLocal()
    try:
        yield db
    finally:
        db.rollback()
        db.close()


@pytest.fixture()
def client() -> TestClient:
    """FastAPI 测试客户端"""
    return TestClient(app)


@pytest.fixture()
def sample_task(db_session: Session) -> CleanTask:
    """创建示例任务"""
    task = CleanTask(
        name="测试清洗任务",
        source_type="csv",
        source_config={"file_path": "/tmp/test.csv"},
        status="draft",
    )
    db_session.add(task)
    db_session.commit()
    db_session.refresh(task)
    return task


@pytest.fixture()
def sample_csv_file() -> str:
    """创建示例 CSV 文件"""
    csv_content = "姓名,手机号,身份证号,地址\n"
    csv_content += "张三,13800138001,110101199001011234,广东省广州市天河区\n"
    csv_content += "李四,13900139002,310101199201021234,北京市朝阳区\n"
    csv_content += "王五,13700137003,440101199301031234,上海市浦东新区\n"
    csv_content += "赵六,13600136004,500101199401041234,重庆市渝中区\n"

    file_path = os.path.join(tempfile.gettempdir(), "test_sample.csv")
    with open(file_path, "w", encoding="utf-8", newline="") as f:
        f.write(csv_content)
    return file_path


@pytest.fixture()
def sample_excel_file() -> str:
    """创建示例 Excel 文件"""
    from openpyxl import Workbook

    wb = Workbook()
    ws = wb.active
    ws.title = "测试数据"
    ws.append(["姓名", "手机号", "身份证号", "地址", "统一社会信用代码"])
    ws.append(["张三", "13800138001", "110101199001011234", "广东省广州市天河区", "911100006000000000"])
    ws.append(["李四", "13900139002", "310101199201021234", "北京市朝阳区", "913100006000000000"])
    ws.append(["王五", "13700137003", "440101199301031234", "上海市浦东新区", "914401006000000000"])

    file_path = os.path.join(tempfile.gettempdir(), "test_sample.xlsx")
    wb.save(file_path)
    wb.close()
    return file_path


@pytest.fixture()
def clean_test_data():
    """清理测试产生的临时文件"""
    yield
    # 清理 uploads 目录下的测试文件
    upload_dir = os.path.join(tempfile.gettempdir(), "datascrub_test_uploads")
    if os.path.exists(upload_dir):
        import shutil
        shutil.rmtree(upload_dir, ignore_errors=True)
