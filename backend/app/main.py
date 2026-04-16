from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .config import UPLOAD_DIR, EXPORT_DIR, CORS_ORIGINS
from .database import engine, Base
from .models import *  # noqa
from .api import task, datasource, mapping, dictionary, plugin, pipeline, export, template
import os

app = FastAPI(title="DataScrub", version="1.0.0")

# CORS — 使用具体域名列表，不使用通配符 "*"
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# 确保数据目录存在
os.makedirs(UPLOAD_DIR, exist_ok=True)
os.makedirs(EXPORT_DIR, exist_ok=True)


# 启动时建表
@app.on_event("startup")
def startup():
    Base.metadata.create_all(bind=engine)


# 注册 API 路由
app.include_router(task.router)
app.include_router(datasource.router)
app.include_router(mapping.router)
app.include_router(dictionary.router)
app.include_router(plugin.router)
app.include_router(pipeline.router)
app.include_router(export.router)
app.include_router(template.router)


@app.get("/api/health")
def health_check():
    return {"status": "ok", "version": "1.0.0"}
