import sqlite3
import sys

DB_PATH = r'E:/1work/data-exchange-platform/storage/data_exchange.db'
SQL_PATH = r'E:/1work/data-exchange-platform/storage/schema_demand_matching.sql'

conn = sqlite3.connect(DB_PATH)
cur = conn.cursor()

# Read and execute schema
with open(SQL_PATH, 'r', encoding='utf-8') as f:
    cur.executescript(f.read())

conn.commit()

# Verify tables created
cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name IN ('buyer_demands','demand_matches','crawl_patterns')")
tables = [r[0] for r in cur.fetchall()]
print('Tables created:', tables)

conn.close()
