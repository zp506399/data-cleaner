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

# CORS 允许的域名列表（逗号分隔，从环境变量 CORS_ORIGINS 读取）
_default_origins = "http://localhost:5173,http://localhost:3000"
CORS_ORIGINS = [o.strip() for o in os.getenv("CORS_ORIGINS", _default_origins).split(",") if o.strip()]
