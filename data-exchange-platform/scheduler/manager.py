"""定时调度器 —— APScheduler 驱动的爬虫任务管理"""

import hashlib
import json
import os
import sqlite3
import sys
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(PROJECT_ROOT, "storage", "data_exchange.db"),
)

# 爬虫注册表：从 scraper 包导入
try:
    from scraper import SCRAPER_REGISTRY as _REG
    SCRAPER_REGISTRY = _REG
except ImportError:
    SCRAPER_REGISTRY = {}


class SchedulerManager:
    """统一爬虫调度器"""

    def __init__(self):
        self.scheduler = BackgroundScheduler(
            timezone="Asia/Shanghai",
            job_defaults={"coalesce": True, "max_instances": 1},
        )
        self._snapshots: Dict[str, str] = {}  # exchange_id -> hash

    def start(self):
        self.scheduler.start()
        print("[Scheduler] Started")

    def shutdown(self):
        self.scheduler.shutdown(wait=False)
        print("[Scheduler] Shutdown")

    # ---- 任务定义 ----

    def crawl_exchange(self, exchange_id: str, keyword: str = "医疗", max_pages: int = 5):
        """爬取指定交易所"""
        if exchange_id not in SCRAPER_REGISTRY:
            print(f"[Scheduler] No scraper for {exchange_id}")
            return {"exchange": exchange_id, "items": 0, "status": "no_scraper"}

        scraper_cls = SCRAPER_REGISTRY[exchange_id]
        scraper = scraper_cls(DB_PATH)
        try:
            items = scraper.list_products(keyword=keyword, max_pages=max_pages)
            count = scraper.save(items)
            status = "success" if count > 0 else "empty"
            scraper.log("crawl", status, count)
            try:
                from intelligence import get_intelligence_service
                intelligence = get_intelligence_service(DB_PATH)
                alert_type = f"legacy_zero_result:{exchange_id}"
                if count == 0:
                    intelligence.record_alert(
                        alert_type=alert_type,
                        severity="critical",
                        title=f"{scraper.name} 抓取结果为0",
                        message="旧版交易所抓取器完成请求但没有解析到任何产品，请检查接口和页面结构。",
                        context={"exchange_id": exchange_id, "keyword": keyword, "max_pages": max_pages},
                    )
                else:
                    intelligence.resolve_alert(alert_type=alert_type)
            except Exception as alert_error:
                print(f"[Scheduler] unable to record zero-result alert: {alert_error}")
            try:
                from pricing import get_price_intelligence_service
                get_price_intelligence_service(DB_PATH).sync_known_evidence()
            except Exception as price_error:
                print(f"[Scheduler] unable to sync price evidence: {price_error}")
            print(f"[Scheduler] {scraper.name}: {count} items ({status})")
            return {"exchange": exchange_id, "items": count, "status": status}
        except Exception as e:
            scraper.log("crawl", "failed", 0, str(e))
            print(f"[Scheduler] {exchange_id} failed: {e}")
            return {"exchange": exchange_id, "items": 0, "status": "failed", "error": str(e)}

    def crawl_all_exchanges(self, keyword: str = "医疗"):
        """爬取所有已注册交易所"""
        results = {}
        for eid in SCRAPER_REGISTRY:
            results[eid] = self.crawl_exchange(eid, keyword)
        return results

    def detect_changes(self, exchange_id: str):
        """检测数据变更：对比数据库快照"""
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            "SELECT product_id, title, price_type, price_value, price_raw FROM datasets WHERE exchange_id = ? ORDER BY product_id",
            (exchange_id,),
        )
        rows = cur.fetchall()
        conn.close()

        current_snapshot = hashlib.md5(json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()).hexdigest()

        if exchange_id in self._snapshots:
            prev = self._snapshots[exchange_id]
            if prev != current_snapshot:
                changes = self._diff_exchange(exchange_id)
                self._snapshots[exchange_id] = current_snapshot
                return {"changed": True, "changes": changes}
            else:
                return {"changed": False, "changes": []}
        else:
            self._snapshots[exchange_id] = current_snapshot
            return {"changed": False, "changes": [], "note": "initial snapshot"}

    def _diff_exchange(self, exchange_id: str) -> List[Dict]:
        """对比变更详情"""
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute(
            "SELECT product_id, title, price_type, price_value, price_raw, captured_at FROM datasets WHERE exchange_id = ? ORDER BY captured_at DESC",
            (exchange_id,),
        )
        rows = cur.fetchall()
        conn.close()

        pid_map = {}
        for pid, title, ptype, pval, praw, cap in rows:
            if pid not in pid_map:
                pid_map[pid] = []
            pid_map[pid].append({"title": title, "price_type": ptype, "price_value": pval, "price_raw": praw, "captured_at": cap})

        changes = []
        for pid, entries in pid_map.items():
            if len(entries) >= 2:
                latest = entries[0]
                prev = entries[1]
                if latest["price_value"] != prev["price_value"] or latest["price_raw"] != prev["price_raw"]:
                    changes.append({
                        "product_id": pid,
                        "field": "price",
                        "old": prev["price_raw"],
                        "new": latest["price_raw"],
                    })
            elif len(entries) == 1:
                changes.append({
                    "product_id": pid,
                    "field": "new",
                    "note": "新增产品",
                })

        return changes

    def run_quality_scan(self, exchange_id: Optional[str] = None):
        """运行数据质量扫描"""
        try:
            from storage.quality_engine import run_quality_scan
            report = run_quality_scan(DB_PATH, exchange_id)
            print(f"[Scheduler] Quality scan completed: {report['total_scanned']} datasets, avg score {report['average_score']}")
            return report
        except Exception as e:
            print(f"[Scheduler] Quality scan failed: {e}")
            return {"error": str(e)}

    # ---- 调度配置 ----

    def add_daily_job(self, exchange_id: str, hour: int = 6):
        """每日定时爬取（默认早6点）"""
        job_id = f"crawl_{exchange_id}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        self.scheduler.add_job(
            self.crawl_exchange,
            CronTrigger(hour=hour, minute=0),
            args=[exchange_id],
            id=job_id,
            name=f"Daily crawl {exchange_id}",
            replace_existing=True,
        )
        print(f"[Scheduler] Added daily job: {job_id} at {hour}:00")

    def add_interval_job(self, exchange_id: str, hours: int = 6):
        """间隔爬取"""
        job_id = f"crawl_{exchange_id}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        self.scheduler.add_job(
            self.crawl_exchange,
            IntervalTrigger(hours=hours),
            args=[exchange_id],
            id=job_id,
            name=f"Interval crawl {exchange_id} every {hours}h",
            replace_existing=True,
        )
        print(f"[Scheduler] Added interval job: {job_id} every {hours}h")

    def add_change_detection_job(self, exchange_id: str, hours: int = 12):
        """变更检测"""
        job_id = f"detect_{exchange_id}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        self.scheduler.add_job(
            self.detect_changes,
            IntervalTrigger(hours=hours),
            args=[exchange_id],
            id=job_id,
            name=f"Change detection {exchange_id}",
            replace_existing=True,
        )
        print(f"[Scheduler] Added detection job: {job_id} every {hours}h")

    def add_daily_quality_scan(self, hour: int = 3):
        """每日质量扫描（默认凌晨3点）"""
        job_id = "quality_scan_daily"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
        self.scheduler.add_job(
            self.run_quality_scan,
            CronTrigger(hour=hour, minute=17),
            id=job_id,
            name=f"Daily quality scan at {hour}:17",
            replace_existing=True,
        )
        print(f"[Scheduler] Added daily quality scan at {hour}:17")

    def run_intelligence_source(self, source_id: str):
        """Run one public dataset/news intelligence source."""
        from intelligence import get_intelligence_service
        return get_intelligence_service(DB_PATH).run_source(source_id)

    def run_intelligence_freshness_check(self):
        from intelligence import get_intelligence_service
        return get_intelligence_service(DB_PATH).check_freshness()

    def run_business_opportunity_refresh(self):
        from intelligence import get_intelligence_service
        return get_intelligence_service(DB_PATH).refresh_opportunities()

    def run_price_evidence_sync(self):
        """Normalize newly collected price fields into the auditable evidence ledger."""
        from pricing import get_price_intelligence_service
        return get_price_intelligence_service(DB_PATH).sync_known_evidence()

    def run_contact_health_check(self):
        """Check official contact evidence pages and raise invalidation alerts."""
        from intelligence import get_intelligence_service
        return get_intelligence_service(DB_PATH).check_contact_health()

    def add_intelligence_jobs(self, crawl_on_start: bool = True):
        """Register persistent jobs for all enabled intelligence sources."""
        from intelligence import get_intelligence_service
        service = get_intelligence_service(DB_PATH)
        sources = service.list_sources(enabled=True)
        start_base = datetime.now() + timedelta(seconds=15)
        for index, source in enumerate(sources):
            job_id = f"intel_{source['source_id']}"
            run_immediately = crawl_on_start and not source["source_id"].startswith("exchange_")
            interval_minutes = max(15, int(source["interval_minutes"]))
            next_run = (
                start_base + timedelta(seconds=index * 8)
                if run_immediately
                else datetime.now() + timedelta(minutes=interval_minutes)
            )
            self.scheduler.add_job(
                self.run_intelligence_source,
                IntervalTrigger(minutes=interval_minutes),
                args=[source["source_id"]],
                id=job_id,
                name=f"Intelligence: {source['name']}",
                replace_existing=True,
                next_run_time=next_run,
            )
        self.scheduler.add_job(
            self.run_intelligence_freshness_check,
            IntervalTrigger(hours=1),
            id="intel_freshness_hourly",
            name="Intelligence freshness and stale alerts",
            replace_existing=True,
            next_run_time=start_base + timedelta(minutes=3) if crawl_on_start else datetime.now() + timedelta(hours=1),
        )
        self.scheduler.add_job(
            self.run_business_opportunity_refresh,
            IntervalTrigger(hours=1),
            id="intel_opportunities_hourly",
            name="Medical business opportunity leaderboard refresh",
            replace_existing=True,
            next_run_time=start_base + timedelta(minutes=5) if crawl_on_start else datetime.now() + timedelta(hours=1),
        )
        self.scheduler.add_job(
            self.run_price_evidence_sync,
            IntervalTrigger(hours=1),
            id="price_evidence_hourly",
            name="Price evidence normalization and benchmark refresh",
            replace_existing=True,
            next_run_time=start_base + timedelta(minutes=6) if crawl_on_start else datetime.now() + timedelta(hours=1),
        )
        self.scheduler.add_job(
            self.run_contact_health_check,
            IntervalTrigger(hours=24),
            id="contact_health_daily",
            name="Official contact and evidence-page health check",
            replace_existing=True,
            next_run_time=start_base + timedelta(minutes=8) if crawl_on_start else datetime.now() + timedelta(hours=24),
        )
        print(f"[Scheduler] Added {len(sources)} intelligence source jobs")

    def remove_job(self, exchange_id: str, job_type: str = "crawl"):
        job_id = f"{job_type}_{exchange_id}"
        if self.scheduler.get_job(job_id):
            self.scheduler.remove_job(job_id)
            print(f"[Scheduler] Removed job: {job_id}")

    def list_jobs(self) -> List[Dict]:
        jobs = []
        for job in self.scheduler.get_jobs():
            jobs.append({
                "id": job.id,
                "name": job.name,
                "next_run": job.next_run_time.isoformat() if job.next_run_time else None,
                "trigger": str(job.trigger),
            })
        return jobs

    def pause_all(self):
        self.scheduler.pause()
        return {"status": "paused"}

    def resume_all(self):
        self.scheduler.resume()
        return {"status": "resumed"}


# 全局单例
_scheduler_instance: Optional[SchedulerManager] = None


def get_scheduler() -> SchedulerManager:
    global _scheduler_instance
    if _scheduler_instance is None:
        _scheduler_instance = SchedulerManager()
        _scheduler_instance.start()
        # Default quality and public-intelligence collection jobs.
        _scheduler_instance.add_daily_quality_scan(hour=3)
        crawl_on_start = os.environ.get("INTEL_CRAWL_ON_START", "1").lower() not in {"0", "false", "no"}
        _scheduler_instance.add_intelligence_jobs(crawl_on_start=crawl_on_start)
    return _scheduler_instance
