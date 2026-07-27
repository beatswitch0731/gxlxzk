"""
数据交易所自动化验证与更新调度器
功能：定时爬取、数据验证、质量监控、告警通知
"""
import os
import sqlite3
import json
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
import threading
import time

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DATA_ROOT = os.environ.get("DATA_EXCHANGE_HOME", PROJECT_ROOT)
LOG_DIR = os.path.join(APP_DATA_ROOT, "logs")
os.makedirs(LOG_DIR, exist_ok=True)

# 配置日志
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(os.path.join(LOG_DIR, "scheduler.log")),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger('DataExchangeScheduler')

DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(APP_DATA_ROOT, "storage", "data_exchange.db"),
)

class DataExchangeScheduler:
    """数据交易所定时调度器"""
    
    def __init__(self):
        self.jobs = []
        self.running = False
        self.thread = None
        
    def get_db(self):
        conn = sqlite3.connect(DB_PATH)
        conn.row_factory = sqlite3.Row
        return conn
    
    def list_exchanges(self, status: Optional[str] = None) -> List[Dict]:
        """获取交易所列表"""
        with self.get_db() as conn:
            sql = "SELECT * FROM exchanges"
            params = []
            if status:
                sql += " WHERE status = ?"
                params.append(status)
            sql += " ORDER BY province, city"
            rows = conn.execute(sql, params).fetchall()
            return [dict(r) for r in rows]
    
    def get_exchange_stats(self, exchange_id: str) -> Dict:
        """获取交易所统计数据"""
        with self.get_db() as conn:
            # 数据集数量
            dataset_count = conn.execute(
                "SELECT COUNT(*) FROM datasets WHERE exchange_id = ?", 
                (exchange_id,)
            ).fetchone()[0]
            
            # 最新采集时间
            latest = conn.execute(
                "SELECT MAX(captured_at) FROM datasets WHERE exchange_id = ?",
                (exchange_id,)
            ).fetchone()[0]
            
            # 价格分布
            price_types = conn.execute(
                "SELECT price_type, COUNT(*) as cnt FROM datasets WHERE exchange_id = ? GROUP BY price_type",
                (exchange_id,)
            ).fetchall()
            
            # 质量评分
            quality = conn.execute(
                """SELECT AVG(overall_score) as avg_score, COUNT(*) as scanned 
                   FROM dataset_quality q 
                   JOIN datasets d ON q.dataset_id = d.id 
                   WHERE d.exchange_id = ?""",
                (exchange_id,)
            ).fetchone()
            
            return {
                "exchange_id": exchange_id,
                "dataset_count": dataset_count,
                "latest_capture": latest,
                "price_distribution": {r["price_type"]: r["cnt"] for r in price_types},
                "quality_avg": quality["avg_score"] if quality else None,
                "quality_scanned": quality["scanned"] if quality else 0,
            }
    
    def check_freshness(self, exchange_id: str, max_days: int = 7) -> Dict:
        """检查数据新鲜度"""
        with self.get_db() as conn:
            row = conn.execute(
                "SELECT MAX(captured_at) as latest FROM datasets WHERE exchange_id = ?",
                (exchange_id,)
            ).fetchone()
            
            if not row or not row["latest"]:
                return {"fresh": False, "days_old": None, "status": "never_crawled"}
            
            latest = datetime.fromisoformat(row["latest"].replace('Z', '+00:00'))
            now = datetime.now(latest.tzinfo) if latest.tzinfo else datetime.now()
            days_old = (now - latest).days
            
            return {
                "fresh": days_old <= max_days,
                "days_old": days_old,
                "status": "fresh" if days_old <= max_days else "stale",
                "latest": row["latest"]
            }
    
    def generate_health_report(self) -> Dict:
        """生成全平台健康报告"""
        exchanges = self.list_exchanges()
        report = {
            "generated_at": datetime.now().isoformat(),
            "total_exchanges": len(exchanges),
            "summary": {
                "active": 0,
                "pending": 0,
                "blocked": 0,
                "never_crawled": 0,
                "stale": 0,
                "fresh": 0,
            },
            "exchanges": []
        }
        
        for ex in exchanges:
            stats = self.get_exchange_stats(ex["exchange_id"])
            freshness = self.check_freshness(ex["exchange_id"])
            
            status = ex.get("status", "pending")
            report["summary"][status] = report["summary"].get(status, 0) + 1
            
            if freshness["status"] == "never_crawled":
                report["summary"]["never_crawled"] += 1
            elif freshness["status"] == "stale":
                report["summary"]["stale"] += 1
            else:
                report["summary"]["fresh"] += 1
            
            report["exchanges"].append({
                **ex,
                **stats,
                **freshness
            })
        
        return report
    
    def run_crawl_job(self, exchange_id: str, job_type: str = "full") -> Dict:
        """执行爬取任务"""
        logger.info(f"Starting crawl job: {exchange_id} ({job_type})")
        
        try:
            from scraper import get_scraper
            scraper = get_scraper(exchange_id, DB_PATH)
            
            if job_type == "list":
                items = scraper.list_products()
            elif job_type == "detail":
                # 需要产品ID列表
                items = []
            else:  # full
                items = scraper.list_products()
                # 然后抓取详情
            
            saved = scraper.save(items)
            
            # 记录日志
            with self.get_db() as conn:
                conn.execute(
                    """INSERT INTO crawl_logs (exchange_id, job_type, status, items_count, finished_at)
                       VALUES (?, ?, ?, ?, datetime('now'))""",
                    (exchange_id, job_type, "success", len(items))
                )
                conn.commit()
            
            logger.info(f"Crawl completed: {exchange_id}, saved {saved} items")
            return {"success": True, "items": len(items), "saved": saved}
            
        except Exception as e:
            logger.error(f"Crawl failed: {exchange_id} - {str(e)}")
            
            with self.get_db() as conn:
                conn.execute(
                    """INSERT INTO crawl_logs (exchange_id, job_type, status, error_msg, finished_at)
                       VALUES (?, ?, ?, ?, datetime('now'))""",
                    (exchange_id, job_type, "failed", str(e))
                )
                conn.commit()
            
            return {"success": False, "error": str(e)}
    
    def run_quality_scan(self, exchange_id: Optional[str] = None) -> Dict:
        """执行质量扫描"""
        from storage.quality_engine import QualityEngine
        
        engine = QualityEngine(DB_PATH)
        
        if exchange_id:
            results = engine.scan_all_datasets(exchange_id)
        else:
            results = engine.scan_all_datasets()
        
        return {
            "scanned": len(results),
            "avg_score": sum(r["overall_score"] for r in results) / len(results) if results else 0
        }
    
    def start(self, interval_minutes: int = 60):
        """启动定时调度"""
        self.running = True
        
        def loop():
            while self.running:
                try:
                    logger.info("Running scheduled tasks...")
                    
                    # 1. 生成健康报告
                    report = self.generate_health_report()
                    logger.info(f"Health report: {json.dumps(report['summary'], ensure_ascii=False)}")
                    
                    # 2. 对stale和never_crawled的交易所执行爬取
                    for ex in report["exchanges"]:
                        if ex["status"] in ["stale", "never_crawled"] and ex.get("status") == "active":
                            self.run_crawl_job(ex["exchange_id"], "list")
                    
                    # 3. 质量扫描
                    self.run_quality_scan()
                    
                except Exception as e:
                    logger.error(f"Scheduled task error: {str(e)}")
                
                # 等待下一个周期
                for _ in range(interval_minutes * 60):
                    if not self.running:
                        break
                    time.sleep(1)
        
        self.thread = threading.Thread(target=loop, daemon=True)
        self.thread.start()
        logger.info(f"Scheduler started with {interval_minutes}min interval")
    
    def stop(self):
        """停止调度器"""
        self.running = False
        if self.thread:
            self.thread.join(timeout=5)
        logger.info("Scheduler stopped")


# 全局调度器实例
_scheduler = None

def get_scheduler() -> DataExchangeScheduler:
    global _scheduler
    if _scheduler is None:
        _scheduler = DataExchangeScheduler()
    return _scheduler


if __name__ == "__main__":
    # 测试运行
    sched = get_scheduler()
    report = sched.generate_health_report()
    print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
