"""
数据交易所聚合平台 - 纯标准库HTTP服务器
不依赖 asyncio/uvicorn，使用 http.server 模块
适用于受限环境（如沙箱）
"""
import json
import os
import csv
import io
import sqlite3
from http.server import HTTPServer, BaseHTTPRequestHandler
from urllib.parse import urlparse, parse_qs

# 添加当前目录到路径
import sys
sys.path.insert(0, os.path.dirname(__file__))

from database import get_db, init_db
from seed_data import seed

BASE_DIR = os.path.dirname(os.path.dirname(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "frontend")
DB_PATH = os.path.join(os.path.dirname(BASE_DIR), "data", "exchange.db")
# 修正数据库路径 - 与 database.py 保持一致
from database import DB_PATH


class APIHandler(BaseHTTPRequestHandler):
    """HTTP请求处理器"""

    def log_message(self, format, *args):
        """简化日志输出"""
        print(f"[{self.command}] {self.path}")

    def send_json(self, data, status=200):
        """发送JSON响应"""
        body = json.dumps(data, ensure_ascii=False, default=str).encode('utf-8')
        self.send_response(status)
        self.send_header('Content-Type', 'application/json; charset=utf-8')
        self.send_header('Content-Length', str(len(body)))
        self.send_header('Access-Control-Allow-Origin', '*')
        self.end_headers()
        self.wfile.write(body)

    def send_file(self, filepath, content_type='text/html; charset=utf-8'):
        """发送文件"""
        try:
            with open(filepath, 'rb') as f:
                body = f.read()
            self.send_response(200)
            self.send_header('Content-Type', content_type)
            self.send_header('Content-Length', str(len(body)))
            self.end_headers()
            self.wfile.write(body)
        except FileNotFoundError:
            self.send_response(404)
            self.send_header('Content-Type', 'text/plain')
            self.end_headers()
            self.wfile.write(b'404 Not Found')

    def send_csv(self, data, filename):
        """发送CSV下载"""
        body = data.encode('utf-8-sig')
        self.send_response(200)
        self.send_header('Content-Type', 'text/csv; charset=utf-8')
        self.send_header('Content-Disposition', f'attachment; filename={filename}')
        self.send_header('Content-Length', str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def read_body(self):
        """读取请求体"""
        content_length = int(self.headers.get('Content-Length', 0))
        if content_length > 0:
            body = self.rfile.read(content_length)
            return json.loads(body.decode('utf-8'))
        return {}

    def do_OPTIONS(self):
        """处理CORS预检"""
        self.send_response(200)
        self.send_header('Access-Control-Allow-Origin', '*')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type')
        self.end_headers()

    def do_GET(self):
        """处理GET请求"""
        parsed = urlparse(self.path)
        path = parsed.path
        params = parse_qs(parsed.query)

        # 首页
        if path == '/' or path == '/index.html':
            self.send_file(os.path.join(STATIC_DIR, 'index.html'))
            return

        # 静态文件
        if path.startswith('/css/'):
            self.send_file(os.path.join(STATIC_DIR, path[1:]), 'text/css; charset=utf-8')
            return
        if path.startswith('/js/'):
            self.send_file(os.path.join(STATIC_DIR, path[1:]), 'application/javascript; charset=utf-8')
            return

        # API路由
        if path == '/api/stats':
            self.handle_stats()
            return
        if path == '/api/platforms':
            self.handle_platforms()
            return
        if path == '/api/datasets':
            self.handle_datasets(params)
            return
        if path.startswith('/api/datasets/'):
            parts = path.split('/')
            if len(parts) == 4:
                self.handle_dataset_detail(int(parts[3]))
            elif len(parts) == 5 and parts[4] == 'contacts':
                self.handle_dataset_contacts(int(parts[3]))
            return
        if path == '/api/news':
            self.handle_news(params)
            return
        if path == '/api/export/csv':
            self.handle_export_csv(params)
            return

        self.send_json({"error": "Not found"}, 404)

    def do_POST(self):
        """处理POST请求"""
        parsed = urlparse(self.path)
        path = parsed.path

        if path == '/api/news/refresh':
            self.handle_news_refresh()
            return
        if path.startswith('/api/scrape/'):
            platform = path.split('/')[-1]
            params = parse_qs(parsed.query)
            keyword = params.get('keyword', [''])[0]
            self.handle_scrape(platform, keyword)
            return
        if path.startswith('/api/datasets/') and path.endswith('/contacts'):
            dataset_id = int(path.split('/')[3])
            body = self.read_body()
            self.handle_add_contact(dataset_id, body)
            return

        self.send_json({"error": "Not found"}, 404)

    def do_PUT(self):
        """处理PUT请求"""
        parsed = urlparse(self.path)
        path = parsed.path

        if path.startswith('/api/contacts/'):
            contact_id = int(path.split('/')[-1])
            body = self.read_body()
            self.handle_update_contact(contact_id, body)
            return
        if path.startswith('/api/datasets/'):
            parts = path.split('/')
            if len(parts) == 4:
                dataset_id = int(parts[3])
                body = self.read_body()
                self.handle_update_dataset(dataset_id, body)
                return
        if path.startswith('/api/data-sources/'):
            source_id = int(path.split('/')[-1])
            body = self.read_body()
            self.handle_update_source(source_id, body)
            return

        self.send_json({"error": "Not found"}, 404)

    # ==================== API 处理方法 ====================

    def handle_stats(self):
        with get_db() as conn:
            total_datasets = conn.execute("SELECT COUNT(*) as cnt FROM datasets").fetchone()["cnt"]
            total_platforms = conn.execute("SELECT COUNT(*) as cnt FROM platforms").fetchone()["cnt"]
            verified = conn.execute("SELECT COUNT(*) as cnt FROM datasets WHERE verification_status = 'verified'").fetchone()["cnt"]
            unverified = conn.execute("SELECT COUNT(*) as cnt FROM datasets WHERE verification_status = 'unverified'").fetchone()["cnt"]
            unknown_contacts = conn.execute("SELECT COUNT(*) as cnt FROM contacts WHERE verification_status = 'unknown'").fetchone()["cnt"]
            verified_contacts = conn.execute("SELECT COUNT(*) as cnt FROM contacts WHERE verification_status = 'verified'").fetchone()["cnt"]
            total_news = conn.execute("SELECT COUNT(*) as cnt FROM news WHERE is_active = 1").fetchone()["cnt"]

            platform_stats = [dict(r) for r in conn.execute(
                "SELECT platform_code, COUNT(*) as cnt FROM datasets GROUP BY platform_code ORDER BY cnt DESC"
            ).fetchall()]
            category_stats = [dict(r) for r in conn.execute(
                "SELECT category, COUNT(*) as cnt FROM datasets GROUP BY category ORDER BY cnt DESC"
            ).fetchall()]
            provider_stats = [dict(r) for r in conn.execute(
                "SELECT provider, COUNT(*) as cnt FROM datasets GROUP BY provider ORDER BY cnt DESC"
            ).fetchall()]

            self.send_json({
                "total_datasets": total_datasets,
                "total_platforms": total_platforms,
                "verified_datasets": verified,
                "unverified_datasets": unverified,
                "unknown_contacts": unknown_contacts,
                "verified_contacts": verified_contacts,
                "total_news": total_news,
                "platform_stats": platform_stats,
                "category_stats": category_stats,
                "provider_stats": provider_stats,
            })

    def handle_platforms(self):
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM platforms ORDER BY code").fetchall()
            platforms = []
            for r in rows:
                p = dict(r)
                p["dataset_count"] = conn.execute(
                    "SELECT COUNT(*) as cnt FROM datasets WHERE platform_code = ?", (p["code"],)
                ).fetchone()["cnt"]
                platforms.append(p)
            self.send_json(platforms)

    def handle_datasets(self, params):
        page = int(params.get('page', ['1'])[0])
        page_size = int(params.get('page_size', ['20'])[0])
        platform = params.get('platform', [None])[0]
        category = params.get('category', [None])[0]
        provider = params.get('provider', [None])[0]
        keyword = params.get('keyword', [None])[0]
        verification = params.get('verification_status', [None])[0]

        where_parts = ["1=1"]
        sql_params = []
        if platform:
            where_parts.append("platform_code = ?")
            sql_params.append(platform)
        if category:
            where_parts.append("category = ?")
            sql_params.append(category)
        if provider:
            where_parts.append("provider LIKE ?")
            sql_params.append(f"%{provider}%")
        if keyword:
            where_parts.append("(name LIKE ? OR description LIKE ?)")
            sql_params.extend([f"%{keyword}%", f"%{keyword}%"])
        if verification:
            where_parts.append("verification_status = ?")
            sql_params.append(verification)

        where_clause = " AND ".join(where_parts)
        offset = (page - 1) * page_size

        with get_db() as conn:
            total = conn.execute(
                f"SELECT COUNT(*) as cnt FROM datasets WHERE {where_clause}", sql_params
            ).fetchone()["cnt"]

            rows = conn.execute(
                f"""SELECT * FROM datasets WHERE {where_clause}
                    ORDER BY published_date DESC, id DESC
                    LIMIT ? OFFSET ?""",
                sql_params + [page_size, offset]
            ).fetchall()

            datasets = []
            for r in rows:
                ds = dict(r)
                contacts = conn.execute(
                    "SELECT * FROM contacts WHERE dataset_id = ?", (ds["id"],)
                ).fetchall()
                ds["contacts"] = [dict(c) for c in contacts]
                sources = conn.execute(
                    "SELECT * FROM data_sources WHERE dataset_id = ?", (ds["id"],)
                ).fetchall()
                ds["data_sources"] = [dict(s) for s in sources]
                datasets.append(ds)

            self.send_json({
                "total": total,
                "page": page,
                "page_size": page_size,
                "data": datasets,
            })

    def handle_dataset_detail(self, dataset_id):
        with get_db() as conn:
            row = conn.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
            if not row:
                self.send_json({"error": "Not found"}, 404)
                return
            ds = dict(row)
            ds["contacts"] = [dict(c) for c in conn.execute(
                "SELECT * FROM contacts WHERE dataset_id = ?", (dataset_id,)
            ).fetchall()]
            ds["data_sources"] = [dict(s) for s in conn.execute(
                "SELECT * FROM data_sources WHERE dataset_id = ?", (dataset_id,)
            ).fetchall()]
            self.send_json(ds)

    def handle_dataset_contacts(self, dataset_id):
        with get_db() as conn:
            rows = conn.execute("SELECT * FROM contacts WHERE dataset_id = ?", (dataset_id,)).fetchall()
            self.send_json([dict(r) for r in rows])

    def handle_add_contact(self, dataset_id, body):
        with get_db() as conn:
            row = conn.execute("SELECT id, provider FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
            if not row:
                self.send_json({"error": "Not found"}, 404)
                return
            cursor = conn.execute("""
                INSERT INTO contacts (dataset_id, provider, phone, phone_type, verification_status,
                                       verification_note, source, search_clues)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                dataset_id, row["provider"], body.get("phone"), body.get("phone_type", "business"),
                body.get("verification_status", "unverified"), body.get("verification_note"),
                body.get("source"), body.get("search_clues")
            ))
            self.send_json({"success": True, "id": cursor.lastrowid, "message": "联系方式添加成功"})

    def handle_update_contact(self, contact_id, body):
        with get_db() as conn:
            row = conn.execute("SELECT id FROM contacts WHERE id = ?", (contact_id,)).fetchone()
            if not row:
                self.send_json({"error": "Not found"}, 404)
                return
            updates = []
            params = []
            for field in ["phone", "phone_type", "verification_status", "verification_note", "source", "search_clues"]:
                if field in body and body[field] is not None:
                    updates.append(f"{field} = ?")
                    params.append(body[field])
            updates.append("updated_at = datetime('now', 'localtime')")
            if updates:
                conn.execute(f"UPDATE contacts SET {', '.join(updates)} WHERE id = ?", params + [contact_id])
            self.send_json({"success": True, "message": "联系方式更新成功"})

    def handle_update_dataset(self, dataset_id, body):
        with get_db() as conn:
            row = conn.execute("SELECT id FROM datasets WHERE id = ?", (dataset_id,)).fetchone()
            if not row:
                self.send_json({"error": "Not found"}, 404)
                return
            updates = []
            params = []
            for field in ["verification_status", "verification_note", "source_url"]:
                if field in body and body[field] is not None:
                    updates.append(f"{field} = ?")
                    params.append(body[field])
            updates.append("updated_at = datetime('now', 'localtime')")
            if updates:
                conn.execute(f"UPDATE datasets SET {', '.join(updates)} WHERE id = ?", params + [dataset_id])
            self.send_json({"success": True, "message": "更新成功"})

    def handle_update_source(self, source_id, body):
        with get_db() as conn:
            row = conn.execute("SELECT id FROM data_sources WHERE id = ?", (source_id,)).fetchone()
            if not row:
                self.send_json({"error": "Not found"}, 404)
                return
            updates = []
            params = []
            for field in ["source_name", "source_url", "source_type", "access_method", "description", "verification_status"]:
                if field in body and body[field] is not None:
                    updates.append(f"{field} = ?")
                    params.append(body[field])
            if updates:
                conn.execute(f"UPDATE data_sources SET {', '.join(updates)} WHERE id = ?", params + [source_id])
            self.send_json({"success": True, "message": "数据源信息更新成功"})

    def handle_news(self, params):
        limit = int(params.get('limit', ['50'])[0])
        category = params.get('category', [None])[0]
        with get_db() as conn:
            if category:
                rows = conn.execute(
                    "SELECT * FROM news WHERE is_active = 1 AND category = ? ORDER BY published_at DESC LIMIT ?",
                    (category, limit)
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT * FROM news WHERE is_active = 1 ORDER BY published_at DESC LIMIT ?",
                    (limit,)
                ).fetchall()
            self.send_json([dict(r) for r in rows])

    def handle_news_refresh(self):
        # 尝试导入并执行资讯刷新
        try:
            from news_fetcher import fetch_all_news
            result = fetch_all_news()
            self.send_json(result)
        except Exception as e:
            self.send_json({"total_fetched": 0, "saved": 0, "error": str(e)})

    def handle_scrape(self, platform_code, keyword):
        try:
            from scraper import scrape_platform, scrape_all_platforms
            if platform_code == "all":
                results = scrape_all_platforms(keyword)
                self.send_json({"results": results})
            else:
                result = scrape_platform(platform_code, keyword)
                self.send_json(result)
        except Exception as e:
            self.send_json({"success": False, "message": str(e), "count": 0})

    def handle_export_csv(self, params):
        platform = params.get('platform', [None])[0]
        category = params.get('category', [None])[0]

        with get_db() as conn:
            query = "SELECT * FROM datasets WHERE 1=1"
            sql_params = []
            if platform:
                query += " AND platform_code = ?"
                sql_params.append(platform)
            if category:
                query += " AND category = ?"
                sql_params.append(category)
            query += " ORDER BY id"

            rows = conn.execute(query, sql_params).fetchall()

            output = io.StringIO()
            writer = csv.writer(output)
            writer.writerow([
                "ID", "名称", "描述", "提供方", "平台代码", "分类",
                "价格", "数据量", "质量评分", "来源URL", "来源类型",
                "发布日期", "验证状态", "验证备注", "创建时间"
            ])
            for r in rows:
                writer.writerow([
                    r["id"], r["name"], r["description"], r["provider"],
                    r["platform_code"], r["category"], r["price"],
                    r["data_volume"], r["quality_score"], r["source_url"] or "",
                    r["source_type"], r["published_date"], r["verification_status"],
                    r["verification_note"] or "", r["created_at"]
                ])

            from datetime import datetime
            filename = f"datasets_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
            self.send_csv(output.getvalue(), filename)


def main():
    """启动服务器"""
    # 初始化数据库
    init_db()
    seed()

    port = 8000
    server = HTTPServer(('0.0.0.0', port), APIHandler)
    print(f"=" * 50)
    print(f"数据交易所聚合平台")
    print(f"服务器已启动: http://localhost:{port}")
    print(f"API文档: http://localhost:{port}/api/stats")
    print(f"前端页面: http://localhost:{port}/")
    print(f"按 Ctrl+C 停止")
    print(f"=" * 50)

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print("\n服务器已停止")
        server.server_close()


if __name__ == "__main__":
    main()
