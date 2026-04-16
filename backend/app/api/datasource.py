"""
DataScrub 数据源 API
文件上传、数据预览、数据库连接测试
"""
import os
import logging
import shutil
import uuid
from typing import Any, Dict, List, Optional

from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Query
from sqlalchemy.orm import Session

from ..database import get_db
from ..models import CleanTask
from ..config import UPLOAD_DIR, MAX_UPLOAD_SIZE, PREVIEW_ROWS
from ..services.datasource import create_datasource
from ..services.datasource.db_source import DbSource
from ..utils.crypto import encrypt_config, decrypt_config, mask_config

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/datasource", tags=["数据源"])


# ------------------------------------------------------------------
# 上传文件（Excel / CSV）
# ------------------------------------------------------------------

@router.post("/upload")
def upload_file(
    file: UploadFile = File(...),
    task_id: Optional[int] = Query(None, description="关联任务ID"),
    db: Session = Depends(get_db),
):
    """上传 Excel/CSV 文件，返回文件信息和预览数据"""
    # 检查文件扩展名
    filename = file.filename or "unknown"
    ext = os.path.splitext(filename)[1].lower()
    if ext not in (".xlsx", ".xlsm", ".csv", ".txt", ".tsv"):
        raise HTTPException(status_code=400, detail=f"不支持的文件格式: {ext}")

    # 保存文件 — 使用 UUID 生成安全文件名，防止路径遍历
    save_dir = os.path.join(str(UPLOAD_DIR), f"task_{task_id or 'temp'}")
    os.makedirs(save_dir, exist_ok=True)
    safe_filename = f"{uuid.uuid4().hex}{ext}"
    file_path = os.path.join(save_dir, safe_filename)

    # 路径规范化校验：确保文件路径在 save_dir 内
    real_save_dir = os.path.realpath(save_dir)
    real_file_path = os.path.realpath(file_path)
    if not real_file_path.startswith(real_save_dir + os.sep) and real_file_path != real_save_dir:
        raise HTTPException(status_code=400, detail="文件路径不合法")

    # 流式写入，同时检查文件大小
    total_size = 0
    with open(file_path, "wb") as f:
        while chunk := file.file.read(65536):
            total_size += len(chunk)
            if total_size > MAX_UPLOAD_SIZE:
                # 超限，删除已写入的文件
                f.close()
                os.remove(file_path)
                raise HTTPException(
                    status_code=400,
                    detail=f"文件大小超过限制 ({MAX_UPLOAD_SIZE // 1024 // 1024}MB)",
                )
            f.write(chunk)

    # 确定数据源类型
    source_type = "excel" if ext in (".xlsx", ".xlsm") else "csv"

    # 读取预览数据
    preview_data = []
    headers = []
    try:
        ds = create_datasource(source_type)
        ds.connect({"file_path": file_path})
        headers = ds.get_headers()
        # 读取前 N 行预览
        rows = []
        for batch in ds.read_rows(batch_size=PREVIEW_ROWS):
            rows.extend(batch)
            if len(rows) >= PREVIEW_ROWS:
                break
        preview_data = rows[:PREVIEW_ROWS]
        ds.close()
    except Exception as e:
        logger.warning(f"文件预览失败: {e}")
        # 不阻断上传，但预览数据为空

    # 关联到任务（如果提供了 task_id）
    if task_id:
        task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
        if task:
            task.source_type = source_type
            # 加密敏感字段后保存
            config_to_save = {
                **(task.source_config or {}),
                "file_path": file_path,
                "file_id": safe_filename,
                "original_filename": filename,
            }
            task.source_config = encrypt_config(config_to_save)
            db.commit()

    return {
        "filename": filename,
        "file_id": safe_filename,
        "source_type": source_type,
        "file_size": total_size,
        "headers": headers,
        "preview": preview_data,
        "preview_count": len(preview_data),
        # H-09: 不再返回 file_path 服务器绝对路径
    }


# ------------------------------------------------------------------
# 数据预览（根据 source_config 重新读取）
# ------------------------------------------------------------------

@router.post("/preview")
def preview_data(
    task_id: int = Query(..., description="任务ID"),
    rows: int = Query(100, ge=1, le=1000, description="预览行数"),
    db: Session = Depends(get_db),
):
    """根据任务的数据源配置读取预览数据"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not task.source_config:
        raise HTTPException(status_code=400, detail="任务未配置数据源")

    source_type = task.source_type
    # 解密 source_config 中的敏感字段
    source_config = decrypt_config(task.source_config)

    ds_type_map = {"excel": "excel", "csv": "csv", "database": "database"}
    ds_type = ds_type_map.get(source_type)
    if not ds_type:
        raise HTTPException(status_code=400, detail=f"不支持的数据源类型: {source_type}")

    try:
        ds = create_datasource(ds_type)
        ds.connect(source_config)
        headers = ds.get_headers()
        preview_rows = []
        for batch in ds.read_rows(batch_size=rows):
            preview_rows.extend(batch)
            if len(preview_rows) >= rows:
                break
        ds.close()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"数据源读取失败: {e}")

    return {
        "task_id": task_id,
        "source_type": source_type,
        "headers": headers,
        "rows": preview_rows[:rows],
        "total_preview": len(preview_rows[:rows]),
    }


# ------------------------------------------------------------------
# 获取表头列表
# ------------------------------------------------------------------

@router.post("/headers")
def get_headers(
    task_id: int = Query(..., description="任务ID"),
    db: Session = Depends(get_db),
):
    """获取数据源的表头列表"""
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")
    if not task.source_config:
        raise HTTPException(status_code=400, detail="任务未配置数据源")

    ds_type_map = {"excel": "excel", "csv": "csv", "database": "database"}
    ds_type = ds_type_map.get(task.source_type)
    if not ds_type:
        raise HTTPException(status_code=400, detail=f"不支持的数据源类型: {task.source_type}")

    # 解密 source_config 中的敏感字段
    source_config = decrypt_config(task.source_config)

    try:
        ds = create_datasource(ds_type)
        ds.connect(source_config)
        headers = ds.get_headers()
        ds.close()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"获取表头失败: {e}")

    return {"task_id": task_id, "headers": headers}


# ------------------------------------------------------------------
# 数据库连接测试
# ------------------------------------------------------------------

@router.post("/database/test-connection")
def test_database_connection(body: Dict[str, Any]):
    """测试数据库连接

    请求体:
        connection_string: SQLAlchemy 连接字符串
    """
    connection_string = body.get("connection_string")
    if not connection_string:
        raise HTTPException(status_code=400, detail="缺少 connection_string")

    db_source = DbSource()
    result = db_source.test_connection(connection_string)
    return result


# ------------------------------------------------------------------
# 保存数据库连接配置
# ------------------------------------------------------------------

@router.post("/database/save-config")
def save_database_config(
    body: Dict[str, Any],
    task_id: int = Query(..., description="任务ID"),
    db: Session = Depends(get_db),
):
    """保存数据库连接配置到任务

    请求体:
        connection_string: SQLAlchemy 连接字符串
        query: 可选的 SQL 查询
        table_name: 可选的表名
    """
    task = db.query(CleanTask).filter(CleanTask.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="任务不存在")

    connection_string = body.get("connection_string")
    if not connection_string:
        raise HTTPException(status_code=400, detail="缺少 connection_string")

    # 加密敏感字段后保存
    config_to_save = {
        **(task.source_config or {}),
        "connection_string": connection_string,
        "query": body.get("query", ""),
        "table_name": body.get("table_name", ""),
    }
    task.source_type = "database"
    task.source_config = encrypt_config(config_to_save)
    db.commit()

    # 返回脱敏后的配置
    return {
        "task_id": task_id,
        "source_type": "database",
        "source_config": mask_config(config_to_save),
    }


# ------------------------------------------------------------------
# 获取数据库表列表
# ------------------------------------------------------------------

@router.post("/database/tables")
def list_database_tables(body: Dict[str, Any]):
    """获取数据库中的表列表

    请求体:
        connection_string: SQLAlchemy 连接字符串
        schema: 可选的数据库 schema
    """
    connection_string = body.get("connection_string")
    if not connection_string:
        raise HTTPException(status_code=400, detail="缺少 connection_string")

    db_source = DbSource()
    test_result = db_source.test_connection(connection_string)
    if not test_result["success"]:
        raise HTTPException(status_code=400, detail=f"数据库连接失败: {test_result['message']}")

    try:
        db_source.connect({
            "connection_string": connection_string,
            "table_name": "__test__",  # 临时值，会被忽略
            "query": "SELECT 1",
        })
        tables = db_source.get_table_names(schema=body.get("schema"))
        db_source.close()
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"获取表列表失败: {e}")

    return {"tables": tables, "dialect": test_result.get("dialect")}
