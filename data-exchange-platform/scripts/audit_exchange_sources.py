"""Run and report the first-pass audit for all domestic exchange sources."""

from __future__ import annotations

import argparse
import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from intelligence import get_intelligence_service


def main() -> int:
    parser = argparse.ArgumentParser(description="Audit all exchange_* intelligence sources")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()

    service = get_intelligence_service()
    sources = [s for s in service.list_sources(enabled=True) if s["source_id"].startswith("exchange_")]
    source_map = {s["source_id"]: s for s in sources}
    results = []
    with ThreadPoolExecutor(max_workers=max(1, min(args.workers, 8))) as pool:
        futures = {pool.submit(service.run_source, source_id): source_id for source_id in source_map}
        for future in as_completed(futures):
            source_id = futures[future]
            try:
                result = future.result()
            except Exception as exc:
                result = {"source_id": source_id, "status": "failed", "error": str(exc)}
            result["name"] = source_map[source_id]["name"]
            result["adapter"] = source_map[source_id]["adapter"]
            result["collection_mode"] = source_map[source_id].get("config", {}).get("collection_mode")
            results.append(result)
            print(json.dumps(result, ensure_ascii=False), flush=True)

    with service.connect() as conn:
        counts = {
            row["source_id"]: row["count"]
            for row in conn.execute(
                "SELECT source_id, COUNT(*) AS count FROM catalog_items WHERE source_id LIKE 'exchange_%' GROUP BY source_id"
            ).fetchall()
        }
    alerts = service.list_alerts(status="open", limit=500)
    alert_map = {a.get("source_id"): a for a in alerts if a.get("source_id", "").startswith("exchange_")}
    for result in results:
        result["catalog_count"] = counts.get(result["source_id"], 0)
        result["open_alert"] = alert_map.get(result["source_id"])

    priority = {"success": 0, "empty": 1, "failed": 2, "already_running": 3}
    results.sort(key=lambda item: (priority.get(item.get("status"), 9), item["source_id"]))
    summary = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "total": len(results),
        "success": sum(1 for r in results if r.get("status") == "success"),
        "empty": sum(1 for r in results if r.get("status") == "empty"),
        "failed": sum(1 for r in results if r.get("status") == "failed"),
        "with_catalog_data": sum(1 for r in results if r.get("catalog_count", 0) > 0),
        "results": results,
    }
    report_dir = os.path.join(PROJECT_ROOT, "storage", "reports")
    os.makedirs(report_dir, exist_ok=True)
    report_path = os.path.join(report_dir, f"exchange-audit-{datetime.now().strftime('%Y%m%d-%H%M%S')}.json")
    with open(report_path, "w", encoding="utf-8") as report_file:
        json.dump(summary, report_file, ensure_ascii=False, indent=2)
    print(json.dumps({"summary": {k: v for k, v in summary.items() if k != "results"}, "report": report_path}, ensure_ascii=False, indent=2))
    return 1 if summary["failed"] else 0


if __name__ == "__main__":
    raise SystemExit(main())
