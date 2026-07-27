"""爬虫命令行入口"""
import argparse
import csv
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from storage.init_db import init_db, DB_PATH
from scraper import get_scraper, SCRAPER_REGISTRY


def main():
    parser = argparse.ArgumentParser(description="中国数据交易所医疗数据集爬虫")
    parser.add_argument("--init-db", action="store_true", help="初始化数据库")
    parser.add_argument("--exchange", type=str, default="hzdex",
                        help=f"指定交易所ID: {list(SCRAPER_REGISTRY.keys())}")
    parser.add_argument("--keyword", type=str, default="医疗", help="搜索关键词")
    parser.add_argument("--max-pages", type=int, default=5, help="最大页数")
    parser.add_argument("--detail", type=str, help="抓取单个产品详情")
    parser.add_argument("--list", action="store_true", help="列出支持的交易所")
    # 新增批量模式
    parser.add_argument("--batch", type=str, help="批量抓取：CSV文件路径 (exchange_id,product_id)")
    parser.add_argument("--batch-output", type=str, default="batch_results.json", help="批量输出JSON路径")
    parser.add_argument("--max-workers", type=int, default=4, help="批量并发数")
    parser.add_argument("--delay", type=float, default=0.5, help="请求间隔(秒)")
    args = parser.parse_args()

    if args.list:
        from scraper.exchanges import EXCHANGES
        print(f"{'ID':<12} {'名称':<20} {'省份':<6} {'状态':<10} {'实现':<6}")
        print("-" * 60)
        for eid, info in EXCHANGES.items():
            impl = "OK" if eid in SCRAPER_REGISTRY else "--"
            status = info.get("status", "pending")
            print(f"{eid:<12} {info['name']:<20} {info['province']:<6} {status:<10} {impl}")
        return

    if args.init_db:
        init_db()
        return

    if not os.path.exists(DB_PATH):
        print("数据库不存在，先执行 --init-db")
        sys.exit(1)

    # 批量模式
    if args.batch:
        from scraper.batch_detail import read_csv, batch_fetch
        if not os.path.exists(args.batch):
            print(f"CSV文件不存在: {args.batch}")
            sys.exit(1)
        tasks = read_csv(args.batch)
        if not tasks:
            print("CSV中没有有效任务")
            sys.exit(1)
        print(f"读取 {len(tasks)} 条任务，开始批量抓取...")
        summary = batch_fetch(tasks, DB_PATH, max_workers=args.max_workers, delay=args.delay)
        import json
        with open(args.batch_output, "w", encoding="utf-8") as f:
            json.dump(summary, f, ensure_ascii=False, indent=2)
        print(f"完成: 成功 {summary['success']} / 失败 {summary['failed']} / 总计 {summary['total']}")
        print(f"结果已保存至 {args.batch_output}")
        return

    if args.exchange not in SCRAPER_REGISTRY:
        print(f"不支持的交易所: {args.exchange}")
        print(f"可用: {list(SCRAPER_REGISTRY.keys())}")
        sys.exit(1)

    scraper = get_scraper(args.exchange, DB_PATH)

    if args.detail:
        item = scraper.get_product_detail(args.detail)
        if item:
            print(f"标题: {item.title}")
            print(f"提供方: {item.provider}")
            print(f"价格: {item.price_raw} ({item.price_type})")
            print(f"分类: {item.category}/{item.subcategory}")
            print(f"来源: {item.source_url}")
        else:
            print("抓取失败")
        return

    # 列表模式
    items = scraper.list_products(keyword=args.keyword, max_pages=args.max_pages)
    saved = scraper.save(items)
    print(f"[{scraper.name}] 获取 {len(items)} 条，写入 {saved} 条")


if __name__ == "__main__":
    main()
