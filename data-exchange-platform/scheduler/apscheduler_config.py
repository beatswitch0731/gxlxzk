"""
APScheduler高级调度配置
需要：pip install apscheduler

使用方式：
  from scheduler.apscheduler_config import setup_scheduler
  scheduler = setup_scheduler()
  scheduler.start()
"""
import logging

logger = logging.getLogger('APSchedulerConfig')


def setup_scheduler():
    """配置APScheduler定时任务"""
    # 延迟导入，避免未安装时报错
    from apscheduler.schedulers.background import BackgroundScheduler
    from apscheduler.triggers.cron import CronTrigger
    
    scheduler = BackgroundScheduler()
    
    # 任务1: 每小时生成健康报告
    scheduler.add_job(
        func=generate_health_report_job,
        trigger=CronTrigger(minute=0),
        id='health_report',
        name='Generate Health Report',
        replace_existing=True,
    )
    
    # 任务2: 每天凌晨2点执行全量爬取
    scheduler.add_job(
        func=full_crawl_job,
        trigger=CronTrigger(hour=2, minute=0),
        id='full_crawl',
        name='Full Crawl All Exchanges',
        replace_existing=True,
    )
    
    # 任务3: 每周一早上9点执行质量扫描
    scheduler.add_job(
        func=quality_scan_job,
        trigger=CronTrigger(day_of_week='mon', hour=9, minute=0),
        id='quality_scan',
        name='Weekly Quality Scan',
        replace_existing=True,
    )
    
    # 任务4: 每6小时检查一次数据新鲜度
    scheduler.add_job(
        func=freshness_check_job,
        trigger=CronTrigger(hour='*/6'),
        id='freshness_check',
        name='Check Data Freshness',
        replace_existing=True,
    )
    
    return scheduler


def generate_health_report_job():
    from scheduler.health_monitor import get_scheduler
    sched = get_scheduler()
    report = sched.generate_health_report()
    logger.info(f"Health report generated: {report['summary']}")
    # TODO: 发送通知（邮件/飞书/钉钉）


def full_crawl_job():
    from scheduler.manager import get_scheduler
    sched = get_scheduler()
    result = sched.crawl_all_exchanges()
    logger.info(f"Full crawl: {result}")


def quality_scan_job():
    from scheduler.manager import get_scheduler
    sched = get_scheduler()
    result = sched.run_quality_scan()
    logger.info(f"Quality scan: {result}")


def freshness_check_job():
    from scheduler.health_monitor import get_scheduler
    sched = get_scheduler()
    exchanges = sched.list_exchanges(status='active')
    stale = []
    for ex in exchanges:
        freshness = sched.check_freshness(ex['exchange_id'])
        if freshness['status'] == 'stale':
            stale.append(ex['exchange_id'])
    
    if stale:
        logger.warning(f"Stale exchanges detected: {stale}")
        # TODO: 发送告警通知


if __name__ == "__main__":
    scheduler = setup_scheduler()
    scheduler.start()
    print("APScheduler started. Press Ctrl+C to exit.")
    try:
        import time
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        scheduler.shutdown()
