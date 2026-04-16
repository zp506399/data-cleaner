"""
DataScrub 数据库直连数据源
基于 SQLAlchemy 实现, 支持多种数据库 (MySQL/PostgreSQL/SQLite 等)
"""
import re
from typing import Any, Dict, Generator, List, Optional

from sqlalchemy import create_engine, text, inspect
from sqlalchemy.engine import Engine, Connection
from sqlalchemy.exc import SQLAlchemyError

from .base import (
    DataSource,
    DataSourceError,
    DatabaseConnectionError,
    DatabaseQueryError,
)
from app.config import MAX_ROWS

# SQL 白名单：禁止的 DDL/DML 关键字模式（不区分大小写）
_FORBIDDEN_SQL_PATTERNS = re.compile(
    r'\b(DROP|DELETE|UPDATE|INSERT|ALTER|CREATE|TRUNCATE|GRANT|REVOKE|EXEC|EXECUTE)\b',
    re.IGNORECASE,
)


def _validate_query(query: str) -> None:
    """
    SQL 白名单校验：仅允许 SELECT 语句，禁止 DDL/DML 操作。

    Args:
        query: 待校验的 SQL 查询语句

    Raises:
        DataSourceError: 如果查询包含禁止的关键字或不以 SELECT 开头
    """
    stripped = query.strip()

    # 查询必须以 SELECT 开头
    if not stripped.upper().startswith("SELECT"):
        raise DataSourceError(
            "仅允许 SELECT 查询语句，不允许 DDL/DML 操作"
        )

    # 检查是否包含禁止的关键字
    match = _FORBIDDEN_SQL_PATTERNS.search(stripped)
    if match:
        raise DataSourceError(
            f"SQL 查询包含禁止的关键字: {match.group(1)}，仅允许 SELECT 语句"
        )


class DbSource(DataSource):
    """
    数据库直连数据源

    配置项:
        connection_string (str): SQLAlchemy 连接字符串
            如: mysql+pymysql://user:pass@host:3306/db
                postgresql+psycopg2://user:pass@host:5432/db
                sqlite:///path/to/db.sqlite
        query (str, 可选): 自定义 SQL 查询语句
        table_name (str, 可选): 表名 (当不提供 query 时使用)
        schema (str, 可选): 数据库 schema, 默认 None

    注意: query 和 table_name 至少提供一个
    """

    def __init__(self):
        super().__init__()
        self._engine: Optional[Engine] = None
        self._connection: Optional[Connection] = None
        self._headers: List[str] = []
        self._query: Optional[str] = None
        self._connection_string: Optional[str] = None

    def connect(self, config: Dict[str, Any]) -> None:
        """
        测试数据库连接并获取字段列表

        Args:
            config: 必须包含 connection_string, 可选 query / table_name
        """
        connection_string = config.get("connection_string")
        if not connection_string:
            raise DataSourceError("缺少必要配置项: connection_string")

        query = config.get("query")
        table_name = config.get("table_name")

        if not query and not table_name:
            raise DataSourceError("必须提供 query 或 table_name 之一")

        # 验证 table_name 格式，防止 SQL 注入
        if table_name and not query:
            import re
            if not re.match(r'^[a-zA-Z_][a-zA-Z0-9_.]*$', table_name):
                raise DataSourceError(
                    f"表名格式不合法: {table_name}，仅允许字母、数字、下划线和点号"
                )

        self._connection_string = connection_string
        self._query = query or f"SELECT * FROM {table_name}"

        # SQL 白名单校验：禁止 DDL/DML 语句
        _validate_query(self._query)

        # 创建引擎并测试连接
        try:
            connect_args = {}
            # SQLite 不支持 connect_timeout
            if not connection_string.startswith("sqlite"):
                connect_args["connect_timeout"] = 10

            self._engine = create_engine(
                connection_string,
                pool_pre_ping=True,
                pool_size=5,
                max_overflow=10,
                connect_args=connect_args,
            )
            # 测试连接
            with self._engine.connect() as conn:
                conn.execute(text("SELECT 1"))
        except SQLAlchemyError as e:
            self.close()
            raise DatabaseConnectionError(f"数据库连接失败: {e}")
        except Exception as e:
            self.close()
            raise DatabaseConnectionError(f"数据库连接异常: {e}")

        # 获取字段列表
        self._resolve_headers(config)
        self._connected = True

    def _resolve_headers(self, config: Dict[str, Any]) -> None:
        """
        获取字段列表

        优先使用自定义 query 的字段, 其次使用 table_name 的字段。
        对于自定义 query, 使用 LIMIT 0 的方式获取字段。
        """
        table_name = config.get("table_name")
        schema = config.get("schema")

        if table_name and not config.get("query"):
            # 从表结构获取字段
            try:
                insp = inspect(self._engine)
                columns = insp.get_columns(table_name, schema=schema)
                self._headers = [col["name"] for col in columns]
            except SQLAlchemyError as e:
                raise DatabaseQueryError(f"获取表字段失败: {e}")
        else:
            # 使用 LIMIT 0 查询获取字段
            try:
                limit_query = f"SELECT * FROM ({self._query}) AS _subquery LIMIT 0"
                with self._engine.connect() as conn:
                    result = conn.execute(text(limit_query))
                    self._headers = list(result.keys())
            except SQLAlchemyError:
                # 某些数据库不支持子查询, 尝试直接添加 LIMIT
                try:
                    limit_query = f"{self._query} LIMIT 0"
                    with self._engine.connect() as conn:
                        result = conn.execute(text(limit_query))
                        self._headers = list(result.keys())
                except SQLAlchemyError as e:
                    raise DatabaseQueryError(f"获取查询字段失败: {e}")

    def test_connection(self, connection_string: str) -> Dict[str, Any]:
        """
        测试数据库连接 (静态方法, 不需要先 connect)

        Args:
            connection_string: SQLAlchemy 连接字符串

        Returns:
            Dict: {"success": bool, "message": str, "dialect": str}
        """
        engine = None
        try:
            connect_args = {}
            if not connection_string.startswith("sqlite"):
                connect_args["connect_timeout"] = 10

            engine = create_engine(
                connection_string,
                pool_pre_ping=True,
                connect_args=connect_args,
            )
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            dialect = engine.dialect.name
            return {
                "success": True,
                "message": "连接成功",
                "dialect": dialect,
            }
        except Exception as e:
            return {
                "success": False,
                "message": str(e),
                "dialect": None,
            }
        finally:
            # M-12: 确保 engine 总是被释放
            if engine:
                engine.dispose()

    def get_headers(self) -> List[str]:
        """获取字段列表"""
        if not self._connected:
            raise DataSourceError("数据源未连接")
        return self._headers.copy()

    def read_rows(self, batch_size: int = 1000) -> Generator[List[Dict[str, Any]], None, None]:
        """
        流式读取数据库查询结果

        使用服务器端游标 (streaming) 避免一次性加载所有数据到内存。
        """
        if not self._connected or not self._engine:
            raise DataSourceError("数据源未连接")

        try:
            # 使用 streaming 模式执行查询
            with self._engine.connect() as conn:
                result = conn.execution_options(stream_results=True).execute(
                    text(self._query)
                )

                batch: List[Dict[str, Any]] = []
                for row in result:
                    row_dict = {}
                    for i, header in enumerate(self._headers):
                        value = row[i] if i < len(row) else None
                        row_dict[header] = value

                    batch.append(row_dict)

                    if len(batch) >= batch_size:
                        yield batch
                        batch = []

                if batch:
                    yield batch

        except SQLAlchemyError as e:
            raise DatabaseQueryError(f"SQL 查询执行失败: {e}")

    def get_table_names(self, schema: Optional[str] = None) -> List[str]:
        """
        获取数据库中所有表名

        Args:
            schema: 数据库 schema, 默认 None
        """
        if not self._engine:
            raise DataSourceError("数据源未连接")
        try:
            insp = inspect(self._engine)
            return insp.get_table_names(schema=schema)
        except SQLAlchemyError as e:
            raise DatabaseQueryError(f"获取表列表失败: {e}")

    def close(self) -> None:
        """关闭数据库连接, 释放资源"""
        if self._connection:
            try:
                self._connection.close()
            except Exception:
                pass
            self._connection = None

        if self._engine:
            try:
                self._engine.dispose()
            except Exception:
                pass
            self._engine = None

        self._headers = []
        self._connected = False
