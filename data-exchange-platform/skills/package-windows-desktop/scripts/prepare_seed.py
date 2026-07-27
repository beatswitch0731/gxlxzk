"""Create a transactionally consistent first-run data seed for the desktop build."""

from __future__ import annotations

import argparse
import shutil
import sqlite3
from pathlib import Path


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--project-root", required=True)
    parser.add_argument("--output", required=True)
    args = parser.parse_args()

    project_root = Path(args.project_root).resolve()
    output = Path(args.output).resolve()
    build_root = (project_root / "build").resolve()
    if output != build_root and build_root not in output.parents:
        raise SystemExit(f"Refusing to write seed outside project build directory: {output}")

    if output.exists():
        shutil.rmtree(output)
    seed_storage = output / "storage"
    seed_storage.mkdir(parents=True)

    source_db = project_root / "storage" / "data_exchange.db"
    target_db = seed_storage / "data_exchange.db"
    with sqlite3.connect(source_db) as source, sqlite3.connect(target_db) as target:
        source.backup(target)
        target.execute("PRAGMA journal_mode=DELETE")
        target.commit()

    source_snapshots = project_root / "storage" / "snapshots"
    if source_snapshots.exists():
        shutil.copytree(source_snapshots, seed_storage / "snapshots")

    print(f"Prepared desktop seed: {target_db}")
    print(f"Database bytes: {target_db.stat().st_size}")


if __name__ == "__main__":
    main()
