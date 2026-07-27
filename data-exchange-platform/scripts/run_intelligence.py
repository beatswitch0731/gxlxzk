"""Run public dataset/news intelligence collection from the command line."""

import argparse
import json
import os
import sys

PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if PROJECT_ROOT not in sys.path:
    sys.path.insert(0, PROJECT_ROOT)

from intelligence import get_intelligence_service


def main() -> int:
    parser = argparse.ArgumentParser(description="Run dataset and industry intelligence sources")
    parser.add_argument("--source", help="Run one source id")
    parser.add_argument("--kind", choices=["dataset", "news", "monitor"], help="Run all sources of one kind")
    parser.add_argument("--list", action="store_true", help="List configured sources")
    parser.add_argument("--full", action="store_true", help="Force a full paginated crawl for one source")
    args = parser.parse_args()

    service = get_intelligence_service()
    if args.list:
        result = service.list_sources(enabled=True)
    elif args.source:
        result = service.run_source(args.source, full=args.full)
    else:
        result = service.run_all(kind=args.kind)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if isinstance(result, dict) and result.get("status") == "failed":
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
