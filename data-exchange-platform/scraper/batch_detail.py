"""批量详情抓取脚本

读取 CSV 文件中的 product_id 列表，批量抓取多个交易所的详情页。

CSV 格式（至少包含 exchange_id, product_id 两列）：
    exchange_id,product_id,note
    bjidex,5549,CT胸部病变标注
    bjidex,4167,二级医疗机构信息
    gde,xxx,广州某产品

用法：
    python scraper/batch_detail.py --input product_ids.csv --output details.csv --delay 1.0
"""

import argparse
import csv
import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from typing import List, Dict

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))

from storage.init_db import DB_PATH
from scraper import get_scraper, SCRAPER_REGISTRY
from scraper.base import DatasetItem


def read_csv(path: str) -> List[Dict[str, str]]:
    rows = []
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            rows.append(row)
    return rows


def read_ids_from_csv(path: str) -> List[str]:
    """从 CSV 读取 product_id 列表（兼容单列表格）"""
    ids = []
    with open(path, "r", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for row in reader:
            pid = row.get("product_id", "").strip()
            if pid:
                ids.append(pid)
    return ids


def fetch_one(exchange_id: str, product_id: str, db_path: str) -> Dict:
    """单条抓取，返回结果字典"""
    try:
        scraper = get_scraper(exchange_id, db_path)
        item = scraper.get_product_detail(product_id)
        if item:
            scraper.save([item])
            return {
                "exchange_id": exchange_id,
                "product_id": product_id,
                "status": "success",
                "title": item.title,
                "provider": item.provider,
                "price_type": item.price_type,
                "price_value": item.price_value,
                "price_raw": item.price_raw,
                "source_url": item.source_url,
                "error": "",
            }
        return {
            "exchange_id": exchange_id,
            "product_id": product_id,
            "status": "failed",
            "title": "",
            "provider": "",
            "price_type": "",
            "price_value": "",
            "price_raw": "",
            "source_url": "",
            "error": "fetch returned None",
        }
    except Exception as e:
        return {
            "exchange_id": exchange_id,
            "product_id": product_id,
            "status": "failed",
            "title": "",
            "provider": "",
            "price_type": "",
            "price_value": "",
            "price_raw": "",
            "source_url": "",
            "error": str(e),
        }


def batch_fetch(
    rows: List[Dict[str, str]],
    db_path: str,
    max_workers: int = 3,
    delay: float = 0.5,
) -> List[Dict]:
    """使用 ThreadPoolExecutor 批量抓取，每个 worker 内带延迟"""
    results = []
    # 按 exchange_id 分组，减少浏览器重复启动
    grouped: Dict[str, List[str]] = {}
    for row in rows:
        eid = row.get("exchange_id", "").strip()
        pid = row.get("product_id", "").strip()
        if not eid or not pid:
            continue
        if eid not in grouped:
            grouped[eid] = []
        grouped[eid].append(pid)

    total = sum(len(v) for v in grouped.values())
    completed = 0

    def worker(eid: str, pid: str) -> Dict:
        res = fetch_one(eid, pid, db_path)
        time.sleep(delay)
        return res

    with ThreadPoolExecutor(max_workers=max_workers) as executor:
        futures = []
        for eid, pids in grouped.items():
            for pid in pids:
                futures.append(executor.submit(worker, eid, pid))

        for future in as_completed(futures):
            res = future.result()
            results.append(res)
            completed += 1
            if completed % 10 == 0 or completed == total:
                success_count = sum(1 for r in results if r["status"] == "success")
                print(f"[Batch] {completed}/{total} done, {success_count} success")

    return results


def write_csv(results: List[Dict], path: str):
    fieldnames = [
        "exchange_id", "product_id", "status", "title", "provider",
        "price_type", "price_value", "price_raw", "source_url", "error",
    ]
    with open(path, "w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(results)
    print(f"Results written to {path}")


def main():
    parser = argparse.ArgumentParser(description="批量抓取交易所产品详情")
    parser.add_argument("--input", type=str, required=True, help="输入 CSV 文件路径")
    parser.add_argument("--output", type=str, default="batch_detail_results.csv", help="输出 CSV 文件路径")
    parser.add_argument("--max-workers", type=int, default=3, help="并发线程数")
    parser.add_argument("--delay", type=float, default=0.5, help="每条请求间隔(秒)")
    args = parser.parse_args()

    if not os.path.exists(args.input):
        print(f"Input file not found: {args.input}")
        sys.exit(1)

    rows = read_csv(args.input)
    print(f"Loaded {len(rows)} rows from {args.input}")

    results = batch_fetch(rows, DB_PATH, max_workers=args.max_workers, delay=args.delay)
    write_csv(results, args.output)

    success = sum(1 for r in results if r["status"] == "success")
    failed = len(results) - success
    print(f"\nBatch complete: {success} success, {failed} failed, total {len(results)}")


if __name__ == "__main__":
    main()
