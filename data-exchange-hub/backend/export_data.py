"""导出数据库数据到前端JSON文件"""
import json
import sqlite3
import os

DB_PATH = os.path.join(os.path.dirname(__file__), "..", "data", "exchange.db")
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "..", "frontend", "data.json")

from database import init_db
from seed_data import seed

init_db()
seed()

conn = sqlite3.connect(DB_PATH)
conn.row_factory = sqlite3.Row

data = {
    "datasets": [dict(r) for r in conn.execute("SELECT * FROM datasets ORDER BY id").fetchall()],
    "platforms": [dict(r) for r in conn.execute("SELECT * FROM platforms ORDER BY code").fetchall()],
    "contacts": [dict(r) for r in conn.execute("SELECT * FROM contacts ORDER BY id").fetchall()],
    "data_sources": [dict(r) for r in conn.execute("SELECT * FROM data_sources ORDER BY id").fetchall()],
    "news": [dict(r) for r in conn.execute("SELECT * FROM news WHERE is_active = 1 ORDER BY published_at DESC").fetchall()],
}

conn.close()

with open(OUTPUT_PATH, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=2)

print(f"Exported: {len(data['datasets'])} datasets, {len(data['platforms'])} platforms, {len(data['contacts'])} contacts, {len(data['data_sources'])} sources")
