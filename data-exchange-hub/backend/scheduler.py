"""
定时抓取调度模块
使用 threading.Timer 实现后台定时调度，支持 daily/weekly 两种频率
每次运行调用 selenium_scraper.run_all_scrapers，并将运行状态记录到 scrape_schedule 表
"""
import os
import sys
import json
import logging
import threading
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(__file__))
from database import get_db

logger = logging.getLogger("scheduler")
if not logger.handlers:
    logging.basicConfig(
        level=logging.INFO,
        format='%(asctime)s [%(levelname)s] [%(name)s] %(message)s',
        handlers=[logging.StreamHandler()]
    )

# 调度间隔（秒）
FREQUENCY_INTERVAL = {
    "daily": 24 * 60 * 60,   # 每日
    "weekly": 7 * 24 * 60 * 60,  # 每周
}
FREQUENCY_INTERVAL_DEFAULT = FREQUENCY_INTERVAL["daily"]

# 全局调度状态
_scheduler_state = {
    "running": False,
    "timer": None,
    "lock": threading.Lock(),
    "last_run_start": None,
    "last_run_end": None,
    "last_run_status": None,
    "last_run_result": None,
    "current_task": None,
}


def _compute_next_run(frequency: str, base: datetime = None) -> str:
    """根据频率计算下一次运行时间"""
    base = base or datetime.now()
    seconds = FREQUENCY_INTERVAL.get(frequency, FREQUENCY_INTERVAL["daily"])
    return (base + timedelta(seconds=seconds)).strftime("%Y-%m-%d %H:%M:%S")


def _record_run(platform_code: str, status: str, result: str, frequency: str = "daily"):
    """记录运行状态到 scrape_schedule 表"""
    now = datetime.now()
    next_run = _compute_next_run(frequency, now)
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT id FROM scrape_schedule WHERE platform_code = ?",
                (platform_code,)
            ).fetchone()
            if row:
                conn.execute("""
                    UPDATE scrape_schedule
                    SET last_run = ?, next_run = ?, last_status = ?, last_result = ?
                    WHERE platform_code = ?
                """, (
                    now.strftime("%Y-%m-%d %H:%M:%S"),
                    next_run, status, result, platform_code
                ))
            else:
                conn.execute("""
                    INSERT INTO scrape_schedule
                        (platform_code, enabled, frequency, last_run, next_run, last_status, last_result)
                    VALUES (?, 1, ?, ?, ?, ?, ?)
                """, (
                    platform_code, frequency,
                    now.strftime("%Y-%m-%d %H:%M:%S"),
                    next_run, status, result
                ))
        logger.info(f"[scheduler] 记录运行状态: platform={platform_code}, status={status}")
    except Exception as e:
        logger.error(f"[scheduler] 记录运行状态失败: {e}")


def _run_scrape_task():
    """实际执行抓取任务"""
    with _scheduler_state["lock"]:
        if _scheduler_state["running"]:
            logger.warning("[scheduler] 已有抓取任务在运行，跳过本次")
            return
        _scheduler_state["running"] = True
        _scheduler_state["last_run_start"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        _scheduler_state["current_task"] = "full_scrape"

    logger.info("[scheduler] 开始执行全量抓取任务")
    status = "success"
    result_summary = ""
    try:
        from selenium_scraper import run_all_scrapers
        results = run_all_scrapers(headless=True)
        total_found = sum(r.get("total_found", 0) for r in results)
        total_saved = sum(r.get("saved", 0) for r in results)
        result_summary = json.dumps({
            "platforms": len(results),
            "total_found": total_found,
            "total_saved": total_saved,
        }, ensure_ascii=False)
        # 为每个平台记录状态
        for r in results:
            platform_code = r.get("platform", "unknown")
            p_status = "success" if r.get("success") else "failed"
            p_result = json.dumps({
                "found": r.get("total_found", 0),
                "saved": r.get("saved", 0),
                "message": r.get("message", ""),
            }, ensure_ascii=False)
            _record_run(platform_code, p_status, p_result, "daily")
        logger.info(f"[scheduler] 全量抓取完成: {result_summary}")
    except ImportError:
        status = "failed"
        result_summary = "Selenium 爬虫未安装"
        logger.error(f"[scheduler] {result_summary}")
    except Exception as e:
        status = "failed"
        result_summary = str(e)
        logger.error(f"[scheduler] 抓取任务异常: {e}")
    finally:
        with _scheduler_state["lock"]:
            _scheduler_state["running"] = False
            _scheduler_state["last_run_end"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            _scheduler_state["last_run_status"] = status
            _scheduler_state["last_run_result"] = result_summary
            _scheduler_state["current_task"] = None
        # 记录一条全局调度记录（使用 all 标识）
        _record_run("all", status, result_summary, "daily")


def _schedule_next():
    """安排下一次定时任务"""
    with _scheduler_state["lock"]:
        if _scheduler_state["timer"] is None:
            return
        timer = threading.Timer(FREQUENCY_INTERVAL_DEFAULT, _run_scheduled)
        timer.daemon = True
        timer.start()


def _run_scheduled():
    """定时触发的回调"""
    _run_scrape_task()
    _schedule_next()


def start_scheduler(frequency: str = "daily"):
    """启动定时调度器"""
    with _scheduler_state["lock"]:
        if _scheduler_state["timer"] is not None:
            logger.warning("[scheduler] 调度器已在运行")
            return False
        interval = FREQUENCY_INTERVAL.get(frequency, FREQUENCY_INTERVAL_DEFAULT)
        timer = threading.Timer(interval, _run_scheduled)
        timer.daemon = True
        timer.start()
        _scheduler_state["timer"] = timer
        logger.info(f"[scheduler] 调度器已启动，频率={frequency}, 间隔={interval}秒")
    return True


def stop_scheduler():
    """停止定时调度器"""
    with _scheduler_state["lock"]:
        if _scheduler_state["timer"] is not None:
            _scheduler_state["timer"].cancel()
            _scheduler_state["timer"] = None
            logger.info("[scheduler] 调度器已停止")
            return True
        return False


def get_schedule_status():
    """返回调度状态（包括数据库中各平台的调度配置）"""
    status = {
        "scheduler_running": _scheduler_state["timer"] is not None,
        "current_task": _scheduler_state["current_task"],
        "last_run_start": _scheduler_state["last_run_start"],
        "last_run_end": _scheduler_state["last_run_end"],
        "last_run_status": _scheduler_state["last_run_status"],
        "last_run_result": _scheduler_state["last_run_result"],
        "platforms": [],
    }
    try:
        with get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM scrape_schedule ORDER BY platform_code"
            ).fetchall()
            status["platforms"] = [dict(r) for r in rows]
    except Exception as e:
        logger.error(f"[scheduler] 读取调度状态失败: {e}")
    return status


def set_platform_schedule(platform_code: str, enabled: bool, frequency: str = "daily"):
    """设置单个平台的调度配置"""
    if frequency not in FREQUENCY_INTERVAL:
        frequency = "daily"
    now = datetime.now()
    next_run = _compute_next_run(frequency, now) if enabled else None
    try:
        with get_db() as conn:
            row = conn.execute(
                "SELECT id FROM scrape_schedule WHERE platform_code = ?",
                (platform_code,)
            ).fetchone()
            if row:
                conn.execute("""
                    UPDATE scrape_schedule
                    SET enabled = ?, frequency = ?, next_run = ?
                    WHERE platform_code = ?
                """, (1 if enabled else 0, frequency, next_run, platform_code))
            else:
                conn.execute("""
                    INSERT INTO scrape_schedule
                        (platform_code, enabled, frequency, next_run)
                    VALUES (?, ?, ?, ?)
                """, (platform_code, 1 if enabled else 0, frequency, next_run))
        return True
    except Exception as e:
        logger.error(f"[scheduler] 设置调度失败: {e}")
        return False


def run_now():
    """立即触发一次全量抓取（非阻塞，在后台线程中执行）"""
    with _scheduler_state["lock"]:
        if _scheduler_state["running"]:
            return False, "已有抓取任务在运行"
    thread = threading.Thread(target=_run_scrape_task, daemon=True)
    thread.start()
    return True, "已触发立即抓取"


if __name__ == "__main__":
    # 命令行测试
    print(json.dumps(get_schedule_status(), ensure_ascii=False, indent=2))
