"""数据库初始化与工具"""
import sqlite3
import os

DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "data_exchange.db"),
)
SCHEMA_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "storage", "schema.sql")


def init_db(db_path: str = DB_PATH):
    """初始化数据库并插入交易所基础信息"""
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path)
    with open(SCHEMA_PATH, "r", encoding="utf-8") as f:
        conn.executescript(f.read())

    # 插入交易所配置
    from scraper.exchanges import EXCHANGES
    cur = conn.cursor()
    for eid, cfg in EXCHANGES.items():
        cur.execute(
            """INSERT OR REPLACE INTO exchanges
            (exchange_id, name, province, city, website, api_doc_url, status, note)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                eid,
                cfg["name"],
                cfg.get("province", ""),
                cfg.get("city", ""),
                cfg.get("website", ""),
                cfg.get("api_doc_url", ""),
                cfg.get("status", "pending"),
                cfg.get("note", ""),
            ),
        )
    conn.commit()
    conn.close()
    print(f"Database initialized: {db_path}")


if __name__ == "__main__":
    init_db()
