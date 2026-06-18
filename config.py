"""
百度AI图片管理系统 — 配置模块
从环境变量/.env读取配置
"""
import os
from dotenv import load_dotenv

load_dotenv()


class Config:
    # Flask
    SECRET_KEY = os.getenv("FLASK_SECRET_KEY", "dev-secret-key")

    # 百度AI开放平台
    BAIDU_APP_ID = os.getenv("BAIDU_APP_ID", "")
    BAIDU_API_KEY = os.getenv("BAIDU_API_KEY", "")
    BAIDU_SECRET_KEY = os.getenv("BAIDU_SECRET_KEY", "")

    # 上传配置
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.abspath(__file__)), "static", "uploads")
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max upload
    ALLOWED_EXTENSIONS = {"png", "jpg", "jpeg", "gif", "webp", "bmp"}

    # 数据库
    DATABASE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images.db")


config = Config()
