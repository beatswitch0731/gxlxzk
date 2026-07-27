"""健康检查脚本 — 验证平台所有组件是否正常工作"""

import os
import sys
import sqlite3
import importlib

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

DB_PATH = os.path.join(PROJECT_ROOT, "storage", "data_exchange.db")


def check_db() -> dict:
    """检查数据库"""
    result = {"name": "数据库", "status": "ok", "detail": ""}
    if not os.path.exists(DB_PATH):
        result["status"] = "error"
        result["detail"] = f"数据库文件不存在: {DB_PATH}"
        return result
    try:
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        # 检查核心表
        tables = ["exchanges", "datasets", "crawl_logs", "crawl_jobs", "dataset_quality"]
        for t in tables:
            cur.execute(f"SELECT name FROM sqlite_master WHERE type='table' AND name='{t}'")
            if not cur.fetchone():
                result["status"] = "warning"
                result["detail"] += f"表 {t} 缺失; "
        # 检查数据量
        cur.execute("SELECT COUNT(*) FROM datasets")
        count = cur.fetchone()[0]
        conn.close()
        result["detail"] += f"数据集 {count} 条"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def check_scrapers() -> dict:
    """检查爬虫模块"""
    result = {"name": "爬虫模块", "status": "ok", "detail": ""}
    try:
        from scraper import SCRAPER_LOAD_ERRORS, SCRAPER_REGISTRY
        result["detail"] = f"已注册 {len(SCRAPER_REGISTRY)} 个爬虫: {', '.join(SCRAPER_REGISTRY.keys())}"
        if SCRAPER_LOAD_ERRORS:
            unavailable = ", ".join(sorted(SCRAPER_LOAD_ERRORS))
            result["detail"] += f"\n  待恢复源码/未实现: {unavailable}"
            result["status"] = "warning"
        # 尝试导入每个爬虫
        for name, cls in SCRAPER_REGISTRY.items():
            try:
                instance = cls(DB_PATH)
                result["detail"] += f"\n  {name}: {instance.name} OK"
            except Exception as e:
                result["detail"] += f"\n  {name}: 初始化失败 - {e}"
                result["status"] = "warning"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def check_pricing() -> dict:
    """检查定价模块"""
    result = {"name": "定价模块", "status": "ok", "detail": ""}
    try:
        from pricing import PricingCalculator, PricingInput
        calc = PricingCalculator()
        inp = PricingInput(
            dataset_name="测试",
            data_source="自有",
            authorization="个人授权",
            modality="文本EMR",
            patient_count=1000,
        )
        res = calc.calculate(inp)
        result["detail"] = f"定价测试通过: {res.tier}档 {res.estimated_price:,.0f}元"

        # Token 模型
        from pricing.token_model import TokenPricingModel, TokenPricingInput
        tmodel = TokenPricingModel()
        tinp = TokenPricingInput(disease_type="高血压", data_volume=5000, data_modality="文本EMR")
        tres = tmodel.calculate(tinp)
        result["detail"] += f"\nToken计费测试通过: {tres.total_tokens:,.0f}Tokens {tres.total_price:,.0f}元"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def check_quality() -> dict:
    """检查质量引擎"""
    result = {"name": "质量引擎", "status": "ok", "detail": ""}
    try:
        from storage.quality_engine import QualityEngine
        engine = QualityEngine(DB_PATH)
        result["detail"] = "QualityEngine 导入成功"
        # 尝试扫描（如果有数据）
        conn = sqlite3.connect(DB_PATH)
        cur = conn.cursor()
        cur.execute("SELECT COUNT(*) FROM datasets LIMIT 1")
        if cur.fetchone()[0] > 0:
            cur.execute("SELECT id FROM datasets WHERE is_medical = 1 LIMIT 1")
            row = cur.fetchone()
            if row:
                scan = engine.scan_dataset(row[0])
                result["detail"] += f"\n扫描测试通过: 总分={scan['overall_score']}"
        conn.close()
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def check_scheduler() -> dict:
    """检查调度器"""
    result = {"name": "调度器", "status": "ok", "detail": ""}
    try:
        from scheduler import SchedulerManager
        s = SchedulerManager()
        result["detail"] = "SchedulerManager 导入成功"
    except ImportError as e:
        result["status"] = "warning"
        result["detail"] = f"APScheduler 未安装: {e}"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def check_server() -> dict:
    """检查服务器可访问性"""
    result = {"name": "FastAPI服务", "status": "ok", "detail": ""}
    try:
        import urllib.request
        req = urllib.request.Request("http://localhost:8081/health")
        try:
            with urllib.request.urlopen(req, timeout=3) as resp:
                data = resp.read().decode()
                result["detail"] = f"服务运行中: {data}"
        except Exception as e:
            result["status"] = "warning"
            result["detail"] = f"服务未启动或无法访问: {e}"
    except Exception as e:
        result["status"] = "error"
        result["detail"] = str(e)
    return result


def run_health_check():
    """运行完整健康检查"""
    print("=" * 60)
    print("  中国数据交易所医疗数据集聚合平台 - 健康检查")
    print("=" * 60)

    checks = [
        check_db(),
        check_scrapers(),
        check_pricing(),
        check_quality(),
        check_scheduler(),
        check_server(),
    ]

    ok_count = 0
    warn_count = 0
    err_count = 0

    for c in checks:
        icon = "[OK]" if c["status"] == "ok" else "[WARN]" if c["status"] == "warning" else "[ERR]"
        color = "\033[92m" if c["status"] == "ok" else "\033[93m" if c["status"] == "warning" else "\033[91m"
        reset = "\033[0m"
        print(f"\n{color}{icon} {c['name']}: {c['status'].upper()}{reset}")
        for line in c["detail"].split("\n"):
            print(f"   {line}")

        if c["status"] == "ok":
            ok_count += 1
        elif c["status"] == "warning":
            warn_count += 1
        else:
            err_count += 1

    print("\n" + "=" * 60)
    print(f"  检查结果: {ok_count} 通过 | {warn_count} 警告 | {err_count} 错误")
    print("=" * 60)

    return err_count == 0


if __name__ == "__main__":
    success = run_health_check()
    sys.exit(0 if success else 1)
