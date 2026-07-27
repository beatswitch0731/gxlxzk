"""Rebuild North Bay catalog records from already captured official snapshots."""

from __future__ import annotations

import argparse
import gzip
import json
import os
import sys
import urllib.parse

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from intelligence import get_intelligence_service
from intelligence.adapters import enrich_beibu_product_record, parse_source


def read_snapshot(path: str) -> bytes:
    absolute = path if os.path.isabs(path) else os.path.join(PROJECT_ROOT, path)
    with gzip.open(absolute, "rb") as handle:
        return handle.read()


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run-id", help="Replay a specific successful run")
    args = parser.parse_args()

    service = get_intelligence_service()
    source = service.get_source("exchange_bbgdex")
    with service.connect() as conn:
        if args.run_id:
            run_id = args.run_id
        else:
            row = conn.execute(
                """SELECT run_id FROM intel_source_runs
                   WHERE source_id='exchange_bbgdex' AND status='success'
                   ORDER BY finished_at DESC LIMIT 1"""
            ).fetchone()
            if not row:
                raise RuntimeError("No successful North Bay run is available")
            run_id = row["run_id"]
        snapshots = conn.execute(
            """SELECT source_url, file_path FROM source_snapshots
               WHERE source_id='exchange_bbgdex' AND run_id=?
               ORDER BY fetched_at""",
            (run_id,),
        ).fetchall()

    records: dict[str, dict] = {}
    detail_snapshots = []
    for snapshot in snapshots:
        if "productList" in snapshot["source_url"]:
            for record in parse_source(
                source,
                read_snapshot(snapshot["file_path"]),
                snapshot["source_url"],
            ):
                records[record["external_id"]] = record
        elif "getDetail" in snapshot["source_url"]:
            detail_snapshots.append(snapshot)

    valid = invalid = 0
    for snapshot in detail_snapshots:
        product_id = (
            urllib.parse.parse_qs(urllib.parse.urlparse(snapshot["source_url"]).query)
            .get("id", [""])[0]
        )
        record = records.get(str(product_id))
        if not record:
            invalid += 1
            continue
        try:
            enrich_beibu_product_record(record, read_snapshot(snapshot["file_path"]))
            valid += 1
        except Exception as exc:
            metadata = record.setdefault("metadata", {})
            metadata["detail_page_verified"] = False
            metadata["detail_error"] = str(exc)[:300]
            metadata["evidence_level"] = "official_index_listing"
            invalid += 1

    new_count, updated_count = service._upsert_records(source, list(records.values()))
    print(json.dumps({
        "run_id": run_id,
        "records": len(records),
        "detail_snapshots": len(detail_snapshots),
        "detail_valid": valid,
        "detail_invalid": invalid,
        "items_new": new_count,
        "items_updated": updated_count,
    }, ensure_ascii=False, indent=2))
    return 0 if records and not invalid else 1


if __name__ == "__main__":
    raise SystemExit(main())
