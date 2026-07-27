"""
数据库管理模块
使用 SQLite 存储数据集信息、联系方式和资讯
"""
import sqlite3
import json
import os
from datetime import datetime
from contextlib import contextmanager

DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "data", "exchange.db")


@contextmanager
def get_db():
    """获取数据库连接的上下文管理器"""
    os.makedirs(os.path.dirname(DB_PATH), exist_ok=True)
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA foreign_keys=ON")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def init_db():
    """初始化数据库表结构"""
    with get_db() as conn:
        # 平台表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS platforms (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                code TEXT UNIQUE NOT NULL,
                name TEXT NOT NULL,
                url TEXT,
                phone TEXT,
                phone2 TEXT,
                phone3 TEXT,
                email TEXT,
                address TEXT,
                description TEXT,
                established TEXT,
                type TEXT,
                source TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 数据集表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS datasets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                description TEXT,
                provider TEXT,
                platform_id INTEGER NOT NULL,
                platform_code TEXT NOT NULL,
                category TEXT,
                price TEXT,
                data_volume TEXT,
                quality_score TEXT,
                source_url TEXT,
                source_type TEXT DEFAULT '来源',
                published_date TEXT,
                raw_metadata TEXT,
                verification_status TEXT DEFAULT 'unverified',
                verification_note TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (platform_id) REFERENCES platforms(id)
            )
        """)

        # 联系方式表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id INTEGER NOT NULL,
                provider TEXT,
                phone TEXT,
                phone_type TEXT DEFAULT 'business',
                verification_status TEXT DEFAULT 'unverified',
                verification_note TEXT,
                source TEXT,
                search_clues TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
            )
        """)

        # 资讯表（全球数据集资讯栏）
        conn.execute("""
            CREATE TABLE IF NOT EXISTS news (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                summary TEXT,
                content TEXT,
                source_name TEXT NOT NULL,
                source_url TEXT,
                category TEXT,
                region TEXT,
                published_at TEXT,
                fetched_at TEXT DEFAULT (datetime('now', 'localtime')),
                is_active INTEGER DEFAULT 1
            )
        """)

        # 数据源定位表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS data_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                dataset_id INTEGER NOT NULL,
                source_name TEXT,
                source_url TEXT,
                source_type TEXT,
                access_method TEXT,
                description TEXT,
                verification_status TEXT DEFAULT 'unverified',
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE CASCADE
            )
        """)

        # 数据需求表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS data_demands (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                title TEXT NOT NULL,
                description TEXT,
                data_type TEXT,
                region TEXT,
                budget TEXT,
                contact_name TEXT,
                contact_phone TEXT,
                contact_email TEXT,
                status TEXT DEFAULT 'open',
                matched_platforms TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 平台评分表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS platform_ratings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_code TEXT NOT NULL,
                dataset_id INTEGER,
                user_name TEXT,
                rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
                comment TEXT,
                data_quality_score INTEGER,
                service_score INTEGER,
                price_score INTEGER,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                FOREIGN KEY (dataset_id) REFERENCES datasets(id) ON DELETE SET NULL
            )
        """)

        # API密钥管理表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS api_keys (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_code TEXT NOT NULL,
                api_key TEXT,
                api_secret TEXT,
                access_token TEXT,
                token_expires TEXT,
                status TEXT DEFAULT 'active',
                description TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime')),
                updated_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 定时抓取调度表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS scrape_schedule (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                platform_code TEXT NOT NULL,
                enabled INTEGER DEFAULT 1,
                frequency TEXT DEFAULT 'daily',
                last_run TEXT,
                next_run TEXT,
                last_status TEXT,
                last_result TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 资讯源配置表
        conn.execute("""
            CREATE TABLE IF NOT EXISTS news_sources (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                url TEXT NOT NULL,
                source_type TEXT DEFAULT 'rss',
                category TEXT,
                region TEXT,
                enabled INTEGER DEFAULT 1,
                last_fetch TEXT,
                created_at TEXT DEFAULT (datetime('now', 'localtime'))
            )
        """)

        # 创建索引
        conn.execute("CREATE INDEX IF NOT EXISTS idx_datasets_platform ON datasets(platform_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_datasets_category ON datasets(category)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_datasets_provider ON datasets(provider)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_contacts_dataset ON contacts(dataset_id)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_news_active ON news(is_active, published_at)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_demands_status ON data_demands(status)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_ratings_platform ON platform_ratings(platform_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_apikeys_platform ON api_keys(platform_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_schedule_platform ON scrape_schedule(platform_code)")

        # 尝试给datasets添加region列（如果不存在）
        try:
            conn.execute("ALTER TABLE datasets ADD COLUMN region TEXT")
        except sqlite3.OperationalError:
            pass  # 列已存在


def get_platform_id(conn, code):
    """根据平台代码获取平台ID，不存在则创建"""
    row = conn.execute("SELECT id FROM platforms WHERE code = ?", (code,)).fetchone()
    if row:
        return row["id"]
    cursor = conn.execute(
        "INSERT INTO platforms (code, name) VALUES (?, ?)",
        (code, code)
    )
    return cursor.lastrowid
