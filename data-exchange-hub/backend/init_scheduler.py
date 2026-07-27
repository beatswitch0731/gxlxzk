"""初始化定时调度配置"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from database import get_db, init_db
from scheduler import start_scheduler, get_schedule_status

init_db()

with get_db() as conn:
    platforms = conn.execute("SELECT code, name FROM platforms").fetchall()
    for p in platforms:
        existing = conn.execute(
            "SELECT id FROM scrape_schedule WHERE platform_code = ?", (p["code"],)
        ).fetchone()
        if not existing:
            conn.execute(
                "INSERT INTO scrape_schedule (platform_code, enabled, frequency) VALUES (?, 1, 'daily')",
                (p["code"],),
            )
    count = conn.execute("SELECT COUNT(*) as c FROM scrape_schedule").fetchone()["c"]
    print(f"已配置 {count} 个平台的定时调度（daily）")

start_scheduler("daily")
print("调度器已启动（每日执行）")

status = get_schedule_status()
print(f"调度状态: {len(status)} 条配置")
for s in status[:5]:
    code = s.get("platform_code", "?")
    en = s.get("enabled", 0)
    freq = s.get("frequency", "?")
    nr = s.get("next_run", "未计算")
    print(f"  {code}: enabled={en}, freq={freq}, next_run={nr}")
print("...")
