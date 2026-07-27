#!/usr/bin/env python3
"""
数据交易所自动化管理CLI
用法：
  python scheduler_cli.py health          # 生成健康报告
  python scheduler_cli.py crawl hzdex     # 手动触发爬取
  python scheduler_cli.py quality         # 执行质量扫描
  python scheduler_cli.py start           # 启动定时调度
  python scheduler_cli.py stop            # 停止定时调度
"""
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from scheduler import get_scheduler

def main():
    if len(sys.argv) < 2:
        print(__doc__)
        return
    
    cmd = sys.argv[1]
    sched = get_scheduler()
    
    if cmd == "health":
        report = sched.generate_health_report()
        print(json.dumps(report, ensure_ascii=False, indent=2, default=str))
    
    elif cmd == "crawl":
        if len(sys.argv) < 3:
            print("Usage: python scheduler_cli.py crawl <exchange_id>")
            return
        result = sched.run_crawl_job(sys.argv[2])
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    elif cmd == "quality":
        exchange_id = sys.argv[2] if len(sys.argv) > 2 else None
        result = sched.run_quality_scan(exchange_id)
        print(json.dumps(result, ensure_ascii=False, indent=2))
    
    elif cmd == "start":
        interval = int(sys.argv[2]) if len(sys.argv) > 2 else 60
        sched.start(interval)
        print(f"Scheduler started (interval={interval}min)")
        try:
            while True:
                import time
                time.sleep(1)
        except KeyboardInterrupt:
            sched.stop()
            print("Scheduler stopped")
    
    elif cmd == "stop":
        sched.stop()
        print("Scheduler stopped")
    
    else:
        print(f"Unknown command: {cmd}")
        print(__doc__)

if __name__ == "__main__":
    main()
