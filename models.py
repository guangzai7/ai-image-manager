"""
百度AI图片管理系统 — 数据库模块
SQLite 建表 + 图片/识别结果 CRUD
"""
import sqlite3
from datetime import datetime
from config import config


def get_db():
    """获取数据库连接"""
    conn = sqlite3.connect(config.DATABASE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    return conn


def init_db():
    """初始化数据库表结构"""
    conn = get_db()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS images (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            stored_name TEXT NOT NULL,
            file_path TEXT NOT NULL,
            file_size INTEGER DEFAULT 0,
            upload_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            description TEXT DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS analysis_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            image_id INTEGER NOT NULL,
            api_type TEXT NOT NULL DEFAULT 'advanced_general',
            raw_response TEXT DEFAULT '',
            top_category TEXT DEFAULT '',
            top_score REAL DEFAULT 0.0,
            result_count INTEGER DEFAULT 0,
            analyzed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (image_id) REFERENCES images(id) ON DELETE CASCADE
        );
    """)
    conn.commit()
    conn.close()


# ── 图片 CRUD ──

def add_image(filename, stored_name, file_path, file_size=0, description=""):
    """插入图片记录，返回新ID"""
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO images (filename, stored_name, file_path, file_size, description) VALUES (?, ?, ?, ?, ?)",
        (filename, stored_name, file_path, file_size, description),
    )
    conn.commit()
    img_id = cur.lastrowid
    conn.close()
    return img_id


def get_all_images(page=1, per_page=20, search=""):
    """分页获取图片列表，支持文件名搜索"""
    conn = get_db()
    offset = (page - 1) * per_page
    if search:
        rows = conn.execute(
            "SELECT * FROM images WHERE filename LIKE ? ORDER BY upload_time DESC LIMIT ? OFFSET ?",
            (f"%{search}%", per_page, offset),
        )
        total = conn.execute(
            "SELECT COUNT(*) FROM images WHERE filename LIKE ?", (f"%{search}%",)
        ).fetchone()[0]
    else:
        rows = conn.execute(
            "SELECT * FROM images ORDER BY upload_time DESC LIMIT ? OFFSET ?",
            (per_page, offset),
        )
        total = conn.execute("SELECT COUNT(*) FROM images").fetchone()[0]
    result = [dict(r) for r in rows]
    conn.close()
    return result, total


def get_image(image_id):
    """获取单张图片"""
    conn = get_db()
    row = conn.execute("SELECT * FROM images WHERE id = ?", (image_id,)).fetchone()
    conn.close()
    return dict(row) if row else None


def delete_image(image_id):
    """删除图片及关联识别结果（CASCADE）"""
    conn = get_db()
    conn.execute("DELETE FROM images WHERE id = ?", (image_id,))
    conn.commit()
    conn.close()


def update_image_description(image_id, description):
    """更新图片备注"""
    conn = get_db()
    conn.execute("UPDATE images SET description = ? WHERE id = ?", (description, image_id))
    conn.commit()
    conn.close()


# ── 识别结果 CRUD ──

def add_analysis_result(image_id, api_type, raw_response, top_category="", top_score=0.0, result_count=0):
    """保存识别结果"""
    conn = get_db()
    cur = conn.execute(
        "INSERT INTO analysis_results (image_id, api_type, raw_response, top_category, top_score, result_count) VALUES (?, ?, ?, ?, ?, ?)",
        (image_id, api_type, raw_response, top_category, top_score, result_count),
    )
    conn.commit()
    rid = cur.lastrowid
    conn.close()
    return rid


def get_analysis_results(image_id):
    """获取某张图片的所有识别记录"""
    conn = get_db()
    rows = conn.execute(
        "SELECT * FROM analysis_results WHERE image_id = ? ORDER BY analyzed_at DESC",
        (image_id,),
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def get_latest_analysis(image_id):
    """获取最新一次识别结果"""
    conn = get_db()
    row = conn.execute(
        "SELECT * FROM analysis_results WHERE image_id = ? ORDER BY analyzed_at DESC LIMIT 1",
        (image_id,),
    ).fetchone()
    conn.close()
    return dict(row) if row else None
