"""Persistent collection, snapshot, freshness and alert service."""

from __future__ import annotations

import gzip
import hashlib
import difflib
import json
import math
import os
import re
import sqlite3
import threading
import time
import uuid
from concurrent.futures import ThreadPoolExecutor, as_completed
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from .adapters import (
    build_source_request,
    collect_browser_catalog,
    collect_legacy_exchange,
    enrich_beijing_product_record,
    enrich_beibu_product_record,
    enrich_procurement_record,
    enrich_zhejiang_product_record,
    fetch_url,
    pagination_meta,
    parse_source,
    supports_server_side_keyword,
    supports_pagination,
)
from .sources import EXCHANGE_ALIASES, VERIFIED_PROVIDER_CONTACTS, get_default_sources
from .discovery import (
    classify_match,
    compact_listing_candidate,
    compact_public_contact,
    is_fresh,
    is_verified_exchange_listing,
    parse_discovery_query,
    rank_and_deduplicate,
)


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DATA_ROOT = os.environ.get("DATA_EXCHANGE_HOME", PROJECT_ROOT)
DEFAULT_DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(APP_DATA_ROOT, "storage", "data_exchange.db"),
)
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "schema.sql")
SNAPSHOT_ROOT = os.environ.get(
    "DATA_EXCHANGE_SNAPSHOT_ROOT",
    os.path.join(APP_DATA_ROOT, "storage", "snapshots"),
)

# Identifier-only placeholders from incomplete legacy scrapers remain
# auditable, but must not be presented as usable listed products.
CATALOG_USABLE_SQL = """
    COALESCE(c.url,'') LIKE 'http%'
    AND LOWER(COALESCE(c.url,'')) NOT LIKE '%/404%'
    AND NOT (
        TRIM(COALESCE(c.provider,''))=''
        AND TRIM(COALESCE(c.description,''))=''
        AND (
            c.title GLOB '产品_[0-9]*'
            OR LOWER(COALESCE(c.tags,'')) LIKE '%"unknown"%'
            OR LOWER(TRIM(COALESCE(c.title,''))) IN ('unknown','untitled','未命名产品')
        )
    )
"""


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


class IntelligenceService:
    def __init__(self, db_path: str = DEFAULT_DB_PATH, snapshot_root: str = SNAPSHOT_ROOT):
        self.db_path = db_path
        self.snapshot_root = snapshot_root
        self._locks: dict[str, threading.Lock] = {}
        self._locks_guard = threading.Lock()
        self._opportunity_intent_cache: dict[str, dict] = {}
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        conn.execute("PRAGMA synchronous = NORMAL")
        conn.execute("PRAGMA temp_store = MEMORY")
        conn.execute("PRAGMA cache_size = -32768")
        conn.execute("PRAGMA mmap_size = 134217728")
        try:
            yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        os.makedirs(self.snapshot_root, exist_ok=True)
        with open(SCHEMA_PATH, "r", encoding="utf-8") as schema_file:
            schema = schema_file.read()
        with self.connect() as conn:
            # WAL lets the scheduler write fresh catalog rows while the web
            # process serves searches, avoiding read/write blocking.
            conn.execute("PRAGMA journal_mode = WAL")
            conn.executescript(schema)
            self._migrate_schema(conn)
            now = utc_now()
            source_definitions = get_default_sources()
            for source in source_definitions:
                conn.execute(
                    """
                    INSERT INTO intel_sources
                    (source_id, name, kind, scope, region, adapter, url, enabled,
                     interval_minutes, timeout_seconds, freshness_sla_minutes,
                     zero_result_policy, authority, config_json, created_at, updated_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ON CONFLICT(source_id) DO UPDATE SET
                        name=excluded.name,
                        kind=excluded.kind,
                        scope=excluded.scope,
                        region=excluded.region,
                        adapter=excluded.adapter,
                        url=excluded.url,
                        interval_minutes=excluded.interval_minutes,
                        timeout_seconds=excluded.timeout_seconds,
                        freshness_sla_minutes=excluded.freshness_sla_minutes,
                        zero_result_policy=excluded.zero_result_policy,
                        authority=excluded.authority,
                        config_json=excluded.config_json,
                        updated_at=excluded.updated_at
                    """,
                    (
                        source["source_id"], source["name"], source["kind"], source["scope"],
                        source.get("region", ""), source["adapter"], source["url"],
                        int(source.get("enabled", True)), int(source.get("interval_minutes", 360)),
                        int(source.get("timeout_seconds", 30)), int(source.get("freshness_sla_minutes", 1440)),
                        source.get("zero_result_policy", "alert"), source.get("authority", "aggregator"),
                        _json(source.get("config", {})), now, now,
                    ),
                )
            self._import_existing_exchange_items(conn, source_definitions)
            self._upsert_provider_contacts(conn, now)
            self._retire_alias_sources(conn, now)
            self._backfill_quality_fields(conn)
            conn.commit()

    def _migrate_schema(self, conn: sqlite3.Connection) -> None:
        """Apply additive SQLite migrations to existing desktop databases."""
        additions = {
            "intel_sources": {
                "canonical_source_id": "TEXT",
            },
            "intel_source_runs": {
                "pages_fetched": "INTEGER NOT NULL DEFAULT 1",
                "advertised_total": "INTEGER",
                "raw_items_seen": "INTEGER",
                "normalized_total": "INTEGER",
                "crawl_mode": "TEXT NOT NULL DEFAULT 'single'",
            },
            "catalog_items": {
                "date_confidence": "TEXT NOT NULL DEFAULT 'unknown'",
                "evidence_score": "REAL NOT NULL DEFAULT 0",
            },
            "news_articles": {
                "date_confidence": "TEXT NOT NULL DEFAULT 'unknown'",
                "evidence_score": "REAL NOT NULL DEFAULT 0",
            },
            "business_opportunities": {
                "confidence_score": "REAL NOT NULL DEFAULT 0",
                "evidence_completeness": "REAL NOT NULL DEFAULT 0",
                "buyer": "TEXT",
                "budget_amount": "REAL",
                "budget_currency": "TEXT",
                "deadline": "TEXT",
                "region": "TEXT",
            },
            "crm_leads": {
                "catalog_item_id": "TEXT",
            },
        }
        for table, columns in additions.items():
            existing = {row[1] for row in conn.execute(f"PRAGMA table_info({table})")}
            for column, definition in columns.items():
                if column not in existing:
                    conn.execute(f"ALTER TABLE {table} ADD COLUMN {column} {definition}")
        conn.execute(
            """CREATE UNIQUE INDEX IF NOT EXISTS idx_crm_leads_catalog_item
               ON crm_leads(catalog_item_id) WHERE catalog_item_id IS NOT NULL"""
        )

    def _upsert_provider_contacts(self, conn: sqlite3.Connection, now: str) -> None:
        for contact in VERIFIED_PROVIDER_CONTACTS:
            conn.execute(
                """INSERT INTO provider_contacts
                   (provider_key,provider_name,website_url,contact_name,contact_phone,
                    contact_email,contact_label,evidence_url,verification_status,
                    verified_at,active,created_at,updated_at)
                   VALUES (?,?,?,?,?,?,?,?,? ,?,1,?,?)
                   ON CONFLICT(provider_key) DO UPDATE SET
                     provider_name=excluded.provider_name,
                     website_url=excluded.website_url,
                     contact_name=excluded.contact_name,
                     contact_phone=excluded.contact_phone,
                     contact_email=excluded.contact_email,
                     contact_label=excluded.contact_label,
                     evidence_url=excluded.evidence_url,
                     verification_status=excluded.verification_status,
                     verified_at=excluded.verified_at,
                     active=1,
                     updated_at=excluded.updated_at""",
                (
                    contact["provider_key"], contact["provider_name"], contact["website_url"],
                    contact.get("contact_name", ""), contact.get("contact_phone", ""),
                    contact.get("contact_email", ""), contact["contact_label"],
                    contact["evidence_url"], "verified", contact["verified_at"], now, now,
                ),
            )

    def _retire_alias_sources(self, conn: sqlite3.Connection, now: str) -> None:
        for alias, canonical in EXCHANGE_ALIASES.items():
            source_id = f"exchange_{alias}"
            canonical_id = f"exchange_{canonical}"
            conn.execute(
                "UPDATE intel_sources SET enabled=0, canonical_source_id=?, updated_at=? WHERE source_id=?",
                (canonical_id, now, source_id),
            )
            conn.execute(
                "UPDATE intel_alerts SET status='resolved', resolved_at=?, last_seen_at=? WHERE source_id=? AND status='open'",
                (now, now, source_id),
            )

    def _backfill_quality_fields(self, conn: sqlite3.Connection) -> None:
        conn.execute(
            """UPDATE catalog_items SET date_confidence = CASE
                   WHEN COALESCE(source_updated_at,published_at) IS NULL THEN 'unknown'
                   WHEN (SELECT authority FROM intel_sources s WHERE s.source_id=catalog_items.source_id)
                        IN ('government','international','platform') THEN 'authoritative'
                   ELSE 'declared' END
               WHERE date_confidence='unknown'"""
        )
        conn.execute(
            """UPDATE news_articles SET date_confidence = CASE
                   WHEN COALESCE(source_updated_at,published_at) IS NULL THEN 'unknown'
                   ELSE 'authoritative' END
               WHERE date_confidence='unknown'"""
        )
        for table, provider, description in (
            ("catalog_items", "provider", "description"),
            ("news_articles", "publisher", "summary"),
        ):
            conn.execute(
                f"""UPDATE {table} SET evidence_score = MIN(100,
                     CASE WHEN (SELECT authority FROM intel_sources s WHERE s.source_id={table}.source_id)
                          IN ('government','exchange','international') THEN 25 ELSE 15 END
                     + CASE WHEN COALESCE(url,'')<>'' THEN 20 ELSE 0 END
                     + CASE WHEN COALESCE({provider},'')<>'' THEN 15 ELSE 0 END
                     + CASE WHEN COALESCE({description},'')<>'' THEN 15 ELSE 0 END
                     + CASE date_confidence WHEN 'authoritative' THEN 20 WHEN 'declared' THEN 10 ELSE 0 END)
                     WHERE evidence_score=0"""
            )

    def _import_existing_exchange_items(self, conn: sqlite3.Connection, sources: list[dict]) -> None:
        """One-time bridge for transaction products already collected by the old UI."""
        table = conn.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='datasets'").fetchone()
        if not table:
            return
        # The bridge is only valid for sources that still depend on the legacy
        # scraper/index.  Re-importing these rows into a source backed by a
        # current official API pollutes its exact coverage count and can revive
        # stale or secondary links after every process restart.
        bridge_sources = {
            source["source_id"]
            for source in sources
            if source["source_id"].startswith("exchange_")
            and source.get("adapter") in {"legacy_exchange", "portal_monitor"}
        }
        structured_sources = {
            source["source_id"]
            for source in sources
            if source["source_id"].startswith("exchange_")
            and source.get("adapter") not in {"legacy_exchange", "portal_monitor"}
        }
        for source_id in structured_sources:
            conn.execute(
                """DELETE FROM catalog_items
                   WHERE source_id=?
                     AND json_extract(metadata_json, '$.imported_from')='datasets'""",
                (source_id,),
            )
        rows = conn.execute(
            """SELECT exchange_id, product_id, title, provider, description, source_url, category,
                      subcategory, price_type, price_value, price_unit, price_raw, data_count,
                      storage_size, update_frequency, release_date, contact_phone, contact_email,
                      confidence, captured_at
               FROM datasets"""
        ).fetchall()
        for row in rows:
            source_id = f"exchange_{row['exchange_id']}"
            if source_id not in bridge_sources:
                continue
            item_id = hashlib.sha256(f"{source_id}:{row['product_id']}".encode("utf-8")).hexdigest()
            tags = [value for value in [row["category"], row["subcategory"], row["price_type"]] if value]
            metadata = {
                "price_type": row["price_type"], "price_value": row["price_value"],
                "price_unit": row["price_unit"], "price_raw": row["price_raw"],
                "data_count": row["data_count"], "storage_size": row["storage_size"],
                "update_frequency": row["update_frequency"], "confidence": row["confidence"],
                "contact_phone": row["contact_phone"], "contact_email": row["contact_email"],
                "evidence_level": "official_listing" if row["source_url"] else "legacy_unverified",
                "imported_from": "datasets",
            }
            content = {
                "title": row["title"], "provider": row["provider"], "description": row["description"],
                "url": row["source_url"], "tags": tags, "metadata": metadata,
            }
            captured = row["captured_at"] or utc_now()
            conn.execute(
                """INSERT OR IGNORE INTO catalog_items
                (id, source_id, external_id, title, provider, description, url, category, region,
                 language, license, tags, published_at, source_updated_at, metadata_json,
                 content_hash, first_seen_at, last_seen_at, captured_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, 'CN', 'zh-CN', '', ?, ?, ?, ?, ?, ?, ?, ?)""",
                (item_id, source_id, row["product_id"], row["title"], row["provider"] or "",
                 row["description"] or "", row["source_url"] or "", "数据交易产品", _json(tags),
                 row["release_date"], row["release_date"] or captured, _json(metadata),
                 hashlib.sha256(_json(content).encode("utf-8")).hexdigest(), captured, captured, captured),
            )
            conn.execute(
                """UPDATE catalog_items SET metadata_json=?
                   WHERE id=? AND metadata_json NOT LIKE '%"evidence_level"%'""",
                (_json(metadata), item_id),
            )

    def _source_lock(self, source_id: str) -> threading.Lock:
        with self._locks_guard:
            return self._locks.setdefault(source_id, threading.Lock())

    def get_source(self, source_id: str) -> dict:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM intel_sources WHERE source_id = ?", (source_id,)).fetchone()
        if not row:
            raise KeyError(f"unknown source: {source_id}")
        source = dict(row)
        source["config"] = json.loads(source.pop("config_json") or "{}")
        return source

    def list_sources(self, kind: str | None = None, enabled: bool | None = None) -> list[dict]:
        where = []
        params: list[Any] = []
        if kind:
            where.append("kind = ?")
            params.append(kind)
        if enabled is not None:
            where.append("enabled = ?")
            params.append(int(enabled))
        sql = "SELECT * FROM intel_sources"
        if where:
            sql += " WHERE " + " AND ".join(where)
        sql += " ORDER BY kind, scope, name"
        with self.connect() as conn:
            rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
        for row in rows:
            row["config"] = json.loads(row.pop("config_json") or "{}")
            row["freshness"] = self._freshness_status(row)
        return rows

    def set_source_enabled(self, source_id: str, enabled: bool) -> dict:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE intel_sources SET enabled = ?, updated_at = ? WHERE source_id = ?",
                (int(enabled), utc_now(), source_id),
            )
            conn.commit()
        if not result.rowcount:
            raise KeyError(f"unknown source: {source_id}")
        return self.get_source(source_id)

    def run_source(
        self, source_id: str, full: bool = False,
        keyword: str | None = None, page_limit: int | None = None,
    ) -> dict:
        lock = self._source_lock(source_id)
        if not lock.acquire(blocking=False):
            return {"source_id": source_id, "status": "already_running"}
        run_id = uuid.uuid4().hex
        started_at = utc_now()
        started = time.perf_counter()
        source: dict | None = None
        targeted = bool(str(keyword or "").strip())
        try:
            source = self.get_source(source_id)
            if not source["enabled"]:
                return {"source_id": source_id, "status": "disabled"}
            previous_status = source.get("last_status") or "never"
            if targeted:
                source["config"] = dict(source.get("config", {}))
                source["config"]["keyword"] = str(keyword).strip()
                source["config"]["search"] = str(keyword).strip()
                source["config"]["query"] = str(keyword).strip()
                if page_limit is not None:
                    source["config"]["max_pages"] = max(1, min(int(page_limit), 10))
                    source["config"]["incremental_pages"] = max(1, min(int(page_limit), 10))
            crawl_mode = "targeted" if targeted else self._select_crawl_mode(source, force_full=full)
            with self.connect() as conn:
                conn.execute(
                    "INSERT INTO intel_source_runs (run_id, source_id, status, started_at, crawl_mode) VALUES (?, ?, 'running', ?, ?)",
                    (run_id, source_id, started_at, crawl_mode),
                )
                if targeted:
                    conn.execute(
                        "UPDATE intel_sources SET last_run_at=?, updated_at=? WHERE source_id=?",
                        (started_at, started_at, source_id),
                    )
                else:
                    conn.execute(
                        "UPDATE intel_sources SET last_run_at=?, last_status='running', last_error=NULL, updated_at=? WHERE source_id=?",
                        (started_at, started_at, source_id),
                    )
                conn.commit()

            request_url = source["url"]
            pages_fetched = 1
            advertised_total = None
            raw_items_seen = None
            normalized_total = None
            duplicate_rows = 0
            fetched_bytes = 0
            snapshot_ids: list[str] = []
            skipped_records: list[dict] = []
            if source["adapter"] == "legacy_exchange":
                response, records = collect_legacy_exchange(source, self.db_path)
                fetched_bytes = len(response.body)
                snapshot_ids.append(self._save_snapshot(source_id, run_id, response))
            elif source["adapter"] == "browser_catalog":
                browser_source = dict(source)
                browser_source["config"] = dict(source.get("config", {}))
                if not targeted and crawl_mode != "full":
                    browser_source["config"]["max_pages"] = int(
                        browser_source["config"].get("incremental_pages", 2)
                    )
                response, records, browser_meta = collect_browser_catalog(browser_source)
                fetched_bytes = len(response.body)
                snapshot_ids.append(self._save_snapshot(source_id, run_id, response))
                pages_fetched = int(browser_meta.get("pages_fetched") or 1)
                advertised_total = browser_meta.get("advertised_total")
                raw_items_seen = browser_meta.get("raw_items_seen")
                normalized_total = browser_meta.get("normalized_total")
                duplicate_rows = int(browser_meta.get("duplicate_rows") or 0)
                self._save_checkpoint(source_id, crawl_mode, pages_fetched, advertised_total, len(records))
            else:
                config = source.get("config", {})
                max_pages = 1
                if supports_pagination(source):
                    if targeted:
                        max_pages = int(config.get("max_pages", 3))
                    else:
                        max_pages = int(config.get("max_pages", 100)) if crawl_mode == "full" else int(config.get("incremental_pages", 2))
                records_by_id: dict[str, dict] = {}
                response = None
                for page in range(1, max(1, min(max_pages, 250)) + 1):
                    request = build_source_request(source, page=page)
                    request_url = request["url"] if page == 1 else request_url
                    page_response = fetch_url(
                        request["url"], timeout=int(source["timeout_seconds"]),
                        method=request["method"], json_body=request["json_body"], referer=request["referer"],
                    )
                    response = page_response
                    pages_fetched = page
                    fetched_bytes += len(page_response.body)
                    snapshot_ids.append(self._save_snapshot(source_id, run_id, page_response))
                    page_records = parse_source(source, page_response.body, page_response.url)
                    recovered_page = False
                    if source["adapter"] == "jiangsu_products":
                        try:
                            semantic_code = json.loads(page_response.body).get("code")
                        except (json.JSONDecodeError, UnicodeDecodeError, AttributeError):
                            semantic_code = None
                        if semantic_code != 200:
                            recovered_page = True
                            configured_size = int(source.get("config", {}).get("page_size", 100))
                            first_position = (page - 1) * configured_size + 1
                            last_position = min(
                                page * configured_size,
                                int(advertised_total or page * configured_size),
                            )
                            recovered_records: list[dict] = []
                            recovered_total = advertised_total
                            for position in range(first_position, last_position + 1):
                                fallback_source = dict(source)
                                fallback_source["config"] = dict(source.get("config", {}))
                                fallback_source["config"]["page_size"] = 1
                                fallback_source["config"]["json_body"] = dict(
                                    fallback_source["config"].get("json_body") or {}
                                )
                                fallback_request = build_source_request(
                                    fallback_source, page=position,
                                )
                                fallback_response = fetch_url(
                                    fallback_request["url"],
                                    timeout=int(source["timeout_seconds"]),
                                    method=fallback_request["method"],
                                    json_body=fallback_request["json_body"],
                                    referer=fallback_request["referer"],
                                )
                                fetched_bytes += len(fallback_response.body)
                                snapshot_ids.append(
                                    self._save_snapshot(source_id, run_id, fallback_response)
                                )
                                fallback_records = parse_source(
                                    fallback_source,
                                    fallback_response.body,
                                    fallback_response.url,
                                )
                                fallback_meta = pagination_meta(
                                    fallback_source, fallback_response.body, fallback_records,
                                )
                                recovered_total = fallback_meta["total"] or recovered_total
                                if fallback_records:
                                    recovered_records.extend(fallback_records)
                                else:
                                    skipped_records.append({
                                        "position": position,
                                        "reason": "official_api_semantic_error",
                                    })
                            page_records = recovered_records
                            page_meta = {
                                "total": recovered_total,
                                "page_size": configured_size,
                                "raw_count": configured_size,
                            }
                        else:
                            page_meta = pagination_meta(
                                source, page_response.body, page_records,
                            )
                    else:
                        page_meta = pagination_meta(source, page_response.body, page_records)
                    advertised_total = page_meta["total"] if page_meta["total"] is not None else advertised_total
                    for record in page_records:
                        records_by_id[str(record.get("external_id"))] = record
                    if not supports_pagination(source):
                        break
                    if (
                        not page_records
                        and source["adapter"] != "ccgp_procurement"
                        and not recovered_page
                    ):
                        break
                    if advertised_total is not None and page * page_meta["page_size"] >= advertised_total:
                        break
                    if (
                        page_meta.get("raw_count", len(page_records)) < page_meta["page_size"]
                        and not recovered_page
                    ):
                        break
                records = list(records_by_id.values())
                if source["adapter"] == "ccgp_procurement":
                    for record in records[: int(config.get("detail_limit", 30))]:
                        try:
                            detail = fetch_url(record["url"], timeout=int(source["timeout_seconds"]), retries=1, referer=source["url"])
                            fetched_bytes += len(detail.body)
                            snapshot_ids.append(self._save_snapshot(source_id, run_id, detail))
                            enrich_procurement_record(record, detail.body)
                        except Exception as detail_error:
                            record.setdefault("metadata", {})["detail_error"] = str(detail_error)[:300]
                elif source["adapter"] == "beijing_products" and targeted:
                    detail_api = str(config.get("detail_api") or "")
                    for record in records[: int(config.get("detail_limit", 20))]:
                        try:
                            detail_url = detail_api.format(product_id=record["external_id"])
                            detail = fetch_url(
                                detail_url, timeout=int(source["timeout_seconds"]),
                                retries=1, referer=record["url"],
                            )
                            fetched_bytes += len(detail.body)
                            snapshot_ids.append(self._save_snapshot(source_id, run_id, detail))
                            enrich_beijing_product_record(record, detail.body)
                        except Exception as detail_error:
                            record.setdefault("metadata", {})["detail_error"] = str(detail_error)[:300]
                elif source["adapter"] == "beibu_products":
                    detail_api = str(config.get("detail_api") or "")
                    detail_limit = int(
                        config.get("full_detail_limit", 500)
                        if crawl_mode == "full" and not targeted
                        else config.get("detail_limit", 50)
                    )
                    for record in records[: max(0, detail_limit)]:
                        try:
                            detail_url = detail_api.format(product_id=record["external_id"])
                            detail = fetch_url(
                                detail_url,
                                timeout=int(source["timeout_seconds"]),
                                retries=1,
                                referer=record["url"],
                            )
                            fetched_bytes += len(detail.body)
                            snapshot_ids.append(self._save_snapshot(source_id, run_id, detail))
                            enrich_beibu_product_record(record, detail.body)
                        except Exception as detail_error:
                            metadata = record.setdefault("metadata", {})
                            metadata["detail_page_verified"] = False
                            metadata["detail_error"] = str(detail_error)[:300]
                            metadata["evidence_level"] = "official_index_listing"
                self._save_checkpoint(source_id, crawl_mode, pages_fetched, advertised_total, len(records))
            snapshot_id = snapshot_ids[0] if snapshot_ids else None
            empty_result = len(records) == 0 and source["kind"] != "monitor" and source["adapter"] != "portal_monitor"
            zero = empty_result and not targeted
            invalid_detail_records = [
                {
                    "external_id": str(record.get("external_id") or ""),
                    "title": str(record.get("title") or "")[:160],
                    "url": str(record.get("url") or "")[:500],
                    "reason": "missing_or_invalid_detail_url",
                }
                for record in records
                if record.get("record_type") == "dataset"
                and (
                    not str(record.get("url") or "").startswith(("http://", "https://"))
                    or "/404" in str(record.get("url") or "").casefold()
                )
            ]
            skipped_records.extend(invalid_detail_records)
            expected_normalized_total = (
                int(normalized_total)
                if normalized_total is not None
                else int(advertised_total)
                if advertised_total is not None
                else None
            )
            raw_count_incomplete = bool(
                advertised_total is not None
                and raw_items_seen is not None
                and int(raw_items_seen) != int(advertised_total)
            )
            incomplete = bool(
                not targeted
                and crawl_mode == "full"
                and (
                    (
                        expected_normalized_total is not None
                        and len(records) != expected_normalized_total
                    )
                    or raw_count_incomplete
                    or invalid_detail_records
                )
            )
            status = "success" if targeted else ("empty" if zero else "partial" if incomplete else "success")
            source["_collection_context"] = {
                "run_id": run_id,
                "targeted": targeted,
                "query": str(keyword or source.get("config", {}).get("keyword") or "").strip(),
                "crawl_mode": crawl_mode,
                "advertised_total": advertised_total,
                "raw_items_seen": raw_items_seen,
                "normalized_total": expected_normalized_total,
            }
            new_count, updated_count = self._upsert_records(source, records)
            removed_count = 0
            exact_official_id_set = bool(
                not targeted
                and crawl_mode == "full"
                and expected_normalized_total is not None
                and len(records) == expected_normalized_total
                and not raw_count_incomplete
            )
            if (
                not targeted
                and crawl_mode == "full"
                and records
                and (
                    exact_official_id_set
                    or (
                        status == "success"
                        and source.get("config", {}).get("prune_missing_on_full")
                    )
                )
            ):
                removed_count = self._prune_missing_catalog_records(source_id, records)
            finished_at = utc_now()
            duration_ms = int((time.perf_counter() - started) * 1000)

            with self.connect() as conn:
                conn.execute(
                    """
                    UPDATE intel_source_runs SET status=?, http_status=?, finished_at=?, duration_ms=?,
                        fetched_bytes=?, items_seen=?, items_new=?, items_updated=?, zero_result=?, snapshot_id=?,
                        pages_fetched=?, advertised_total=?, raw_items_seen=?, normalized_total=?, crawl_mode=?
                    WHERE run_id=?
                    """,
                    (status, response.status, finished_at, duration_ms, fetched_bytes, len(records),
                     new_count, updated_count, int(zero), snapshot_id, pages_fetched,
                     advertised_total, raw_items_seen, expected_normalized_total, crawl_mode, run_id),
                )
                if targeted:
                    restored_status = previous_status if previous_status not in {"running", "never"} else "success"
                    conn.execute(
                        """UPDATE intel_sources SET last_success_at=?, last_status=?,
                           updated_at=? WHERE source_id=?""",
                        (finished_at, restored_status, finished_at, source_id),
                    )
                else:
                    last_item_at = finished_at if records else source.get("last_item_at")
                    conn.execute(
                        """
                        UPDATE intel_sources SET last_success_at=?, last_item_at=?, last_status=?, last_count=?,
                            last_error=NULL, updated_at=? WHERE source_id=?
                        """,
                        (finished_at, last_item_at, status, len(records), finished_at, source_id),
                    )
                conn.commit()

            if zero:
                policy = source.get("zero_result_policy", "alert")
                if policy != "ignore":
                    severity = "warning" if policy == "warn" else "critical"
                    self._open_alert(
                        source_id, "zero_result", severity,
                        f"{source['name']} 抓取结果为0",
                        "来源可访问，但解析后没有得到任何记录。可能是接口、页面结构或查询条件发生变化。",
                        {"run_id": run_id, "request_url": request_url, "snapshot_id": snapshot_id},
                    )
            elif not targeted:
                self._resolve_alert(source_id, "zero_result")
                self._resolve_alert(source_id, "source_error")
                self._resolve_alert(source_id, "stale")
                if incomplete:
                    self._open_alert(
                        source_id,
                        "incomplete_result",
                        "warning",
                        f"{source['name']} 全量采集不完整",
                        (
                            f"官方目录展示 {advertised_total if advertised_total is not None else '未提供'} 行，"
                            f"本次读取原始行 {raw_items_seen if raw_items_seen is not None else '未单独统计'}，"
                            f"去重结构化 {len(records)} 个；独立商品缺口 "
                            f"{max(0, int(expected_normalized_total or len(records)) - len(records))} 个，"
                            f"不合格详情链接 {len(invalid_detail_records)} 条。"
                        ),
                        {
                            "run_id": run_id,
                            "request_url": request_url,
                            "snapshot_id": snapshot_id,
                            "skipped_records": skipped_records[:100],
                        },
                    )
                else:
                    self._resolve_alert(source_id, "incomplete_result")

            return {
                "run_id": run_id,
                "source_id": source_id,
                "status": status,
                "items_seen": len(records),
                "items_new": new_count,
                "items_updated": updated_count,
                "items_removed": removed_count,
                "snapshot_id": snapshot_id,
                "pages_fetched": pages_fetched,
                "advertised_total": advertised_total,
                "raw_items_seen": raw_items_seen,
                "normalized_total": expected_normalized_total,
                "duplicate_rows": duplicate_rows,
                "crawl_mode": crawl_mode,
                "duration_ms": duration_ms,
                "keyword": str(keyword).strip() if targeted else None,
                "empty_result": empty_result,
                "incomplete_result": incomplete,
                "missing_count": (
                    max(0, expected_normalized_total - len(records))
                    if expected_normalized_total is not None else 0
                ),
                "invalid_detail_count": len(invalid_detail_records),
                "skipped_records": skipped_records,
            }
        except Exception as exc:
            finished_at = utc_now()
            error = str(exc)[:2000]
            with self.connect() as conn:
                conn.execute(
                    "UPDATE intel_source_runs SET status='failed', finished_at=?, duration_ms=?, error=? WHERE run_id=?",
                    (finished_at, int((time.perf_counter() - started) * 1000), error, run_id),
                )
                if not targeted:
                    conn.execute(
                        "UPDATE intel_sources SET last_status='failed', last_error=?, updated_at=? WHERE source_id=?",
                        (error, finished_at, source_id),
                    )
                conn.commit()
            if not targeted:
                source_name = source["name"] if source else source_id
                self._open_alert(
                    source_id, "source_error", "critical", f"{source_name} 抓取失败", error,
                    {"run_id": run_id},
                )
            return {"run_id": run_id, "source_id": source_id, "status": "failed", "error": error}
        finally:
            lock.release()

    def run_all(self, kind: str | None = None) -> list[dict]:
        return [self.run_source(source["source_id"]) for source in self.list_sources(kind=kind, enabled=True)]

    def _prune_missing_catalog_records(self, source_id: str, records: list[dict]) -> int:
        """Remove records no longer present after one verified complete source crawl."""
        external_ids = sorted({
            str(record.get("external_id") or "").strip()
            for record in records
            if str(record.get("external_id") or "").strip()
        })
        if not external_ids:
            return 0
        placeholders = ",".join("?" for _ in external_ids)
        with self.connect() as conn:
            result = conn.execute(
                f"""DELETE FROM catalog_items
                    WHERE source_id=? AND external_id NOT IN ({placeholders})""",
                [source_id, *external_ids],
            )
            conn.commit()
        return int(result.rowcount or 0)

    def _select_crawl_mode(self, source: dict, force_full: bool = False) -> str:
        if not supports_pagination(source):
            return "single"
        if force_full:
            return "full"
        with self.connect() as conn:
            checkpoint = conn.execute(
                "SELECT last_full_crawl_at FROM source_crawl_checkpoints WHERE source_id=?",
                (source["source_id"],),
            ).fetchone()
        if not checkpoint or not checkpoint["last_full_crawl_at"]:
            return "full"
        try:
            last_full = datetime.fromisoformat(checkpoint["last_full_crawl_at"].replace("Z", "+00:00"))
            if last_full.tzinfo is None:
                last_full = last_full.replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - last_full.astimezone(timezone.utc)).total_seconds() / 86400
            if age_days >= float(source.get("config", {}).get("full_sync_days", 7)):
                return "full"
        except ValueError:
            return "full"
        return "incremental"

    def _save_checkpoint(self, source_id: str, mode: str, pages: int, total: int | None, records: int) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO source_crawl_checkpoints
                   (source_id, crawl_mode, last_page, pages_fetched, advertised_total, records_seen,
                    last_full_crawl_at, last_incremental_crawl_at, checkpoint_json, updated_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, '{}', ?)
                   ON CONFLICT(source_id) DO UPDATE SET
                     crawl_mode=excluded.crawl_mode, last_page=excluded.last_page,
                     pages_fetched=excluded.pages_fetched, advertised_total=excluded.advertised_total,
                     records_seen=excluded.records_seen,
                     last_full_crawl_at=CASE WHEN excluded.crawl_mode='full' THEN excluded.updated_at ELSE source_crawl_checkpoints.last_full_crawl_at END,
                     last_incremental_crawl_at=CASE WHEN excluded.crawl_mode='incremental' THEN excluded.updated_at ELSE source_crawl_checkpoints.last_incremental_crawl_at END,
                     updated_at=excluded.updated_at""",
                (source_id, mode, pages, pages, total, records,
                 now if mode == "full" else None, now if mode == "incremental" else None, now),
            )
            conn.commit()

    def list_checkpoints(self) -> list[dict]:
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(
                """SELECT c.*, s.name AS source_name FROM source_crawl_checkpoints c
                   JOIN intel_sources s ON s.source_id=c.source_id ORDER BY c.updated_at DESC"""
            ).fetchall()]

    def source_coverage_audit(self) -> dict:
        """Return claim-safe coverage evidence for every enabled exchange."""
        with self.connect() as conn:
            rows = conn.execute(
                f"""
                WITH catalog AS (
                    SELECT c.source_id,
                           COUNT(*) AS canonical_count,
                           SUM(CASE WHEN ({CATALOG_USABLE_SQL}) THEN 1 ELSE 0 END)
                             AS qualified_count
                    FROM catalog_items c
                    WHERE COALESCE(
                        json_extract(c.metadata_json,'$.collection_scope'),
                        'canonical'
                    )='canonical'
                    GROUP BY c.source_id
                ),
                latest_full AS (
                    SELECT r.*
                    FROM intel_source_runs r
                    WHERE r.crawl_mode='full'
                      AND r.started_at=(
                        SELECT MAX(r2.started_at)
                        FROM intel_source_runs r2
                        WHERE r2.source_id=r.source_id
                          AND r2.crawl_mode='full'
                      )
                )
                SELECT s.source_id,s.name,s.adapter,s.url,s.last_status,
                       s.last_success_at,s.last_error,s.config_json,
                       COALESCE(canonical_count,0) AS canonical_count,
                       COALESCE(qualified_count,0) AS qualified_count,
                       f.run_id AS full_run_id,f.status AS full_status,
                       f.items_seen AS full_items_seen,
                       f.advertised_total,f.raw_items_seen,f.normalized_total,
                       f.finished_at AS full_finished_at
                FROM intel_sources s
                LEFT JOIN catalog c ON c.source_id=s.source_id
                LEFT JOIN latest_full f ON f.source_id=s.source_id
                WHERE s.enabled=1 AND s.source_id LIKE 'exchange_%'
                ORDER BY s.name
                """
            ).fetchall()
        data = []
        counts = {"verified": 0, "partial": 0, "link_incomplete": 0, "unverifiable": 0}
        for raw in rows:
            item = dict(raw)
            config = json.loads(item.pop("config_json") or "{}")
            advertised = item.get("advertised_total")
            raw_items_seen = item.get("raw_items_seen")
            normalized_total = item.get("normalized_total")
            canonical = int(item.get("canonical_count") or 0)
            qualified = int(item.get("qualified_count") or 0)
            full_seen = int(item.get("full_items_seen") or 0)
            expected_unique = (
                int(normalized_total)
                if normalized_total is not None
                else int(advertised)
                if advertised is not None
                else None
            )
            raw_exact = bool(
                advertised is None
                or raw_items_seen is None
                or int(raw_items_seen) == int(advertised)
            )
            if advertised is None:
                state = "unverifiable"
                reason = "official_total_unavailable_or_no_full_sync"
            elif (
                item.get("full_status") not in {"success", "partial"}
                or expected_unique is None
                or full_seen != expected_unique
                or canonical != expected_unique
                or not raw_exact
            ):
                state = "partial"
                reason = "official_total_and_canonical_index_mismatch"
            elif qualified != expected_unique:
                state = "link_incomplete"
                reason = "one_or_more_records_lack_qualified_detail_links"
            elif item.get("full_status") != "success":
                state = "partial"
                reason = "full_sync_has_non_link_validation_errors"
            else:
                state = "verified"
                reason = (
                    "official_listing_rows_deduplicated_products_and_links_exact"
                    if normalized_total is not None and int(advertised) != expected_unique
                    else "official_total_index_and_detail_links_exact"
                )
            counts[state] += 1
            item.update({
                "exchange_id": item["source_id"].removeprefix("exchange_"),
                "coverage_state": state,
                "coverage_reason": reason,
                "official_listing_rows": (
                    int(advertised) if advertised is not None else None
                ),
                "deduplicated_product_total": expected_unique,
                "duplicate_listing_rows": (
                    max(0, int(advertised) - expected_unique)
                    if advertised is not None and expected_unique is not None
                    else None
                ),
                "claimable_total": expected_unique if state == "verified" else None,
                "claimable_total_label": (
                    "去重独立商品数"
                    if normalized_total is not None
                    and advertised is not None
                    and int(advertised) != expected_unique
                    else "官方查询口径总数"
                ),
                "count_scope": config.get("official_count_scope")
                               or config.get("category")
                               or "未声明官方计数口径",
                "configured_keyword": config.get("keyword", ""),
                "retry_recommended": state in {"partial", "link_incomplete"},
            })
            data.append(item)
        return {
            "registered_exchange_count": len(data),
            "summary": counts,
            "claim_rule": (
                "仅 coverage_state=verified 的 claimable_total 可称为该配置查询口径的官方总数；"
                "partial、link_incomplete、unverifiable 均只能报告当前索引或覆盖缺口。"
            ),
            "data": data,
            "generated_at": utc_now(),
        }

    def touch_heartbeat(self, service_name: str, status: str = "running", details: dict | None = None) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO service_heartbeats
                   (service_name,process_id,status,started_at,last_seen_at,details_json)
                   VALUES (?,?,?,?,?,?)
                   ON CONFLICT(service_name) DO UPDATE SET process_id=excluded.process_id,
                     status=excluded.status,
                     started_at=CASE WHEN service_heartbeats.process_id<>excluded.process_id THEN excluded.started_at ELSE service_heartbeats.started_at END,
                     last_seen_at=excluded.last_seen_at,details_json=excluded.details_json""",
                (service_name, os.getpid(), status, now, now, _json(details or {})),
            )
            conn.commit()

    def service_status(self) -> list[dict]:
        with self.connect() as conn:
            rows = [dict(row) for row in conn.execute("SELECT * FROM service_heartbeats ORDER BY service_name").fetchall()]
        now = datetime.now(timezone.utc)
        for row in rows:
            try:
                seen = datetime.fromisoformat(row["last_seen_at"].replace("Z", "+00:00"))
                age = (now - seen.astimezone(timezone.utc)).total_seconds()
            except (ValueError, AttributeError):
                age = 999999
            row["age_seconds"] = round(max(0, age), 1)
            row["healthy"] = row["status"] == "running" and age <= 90
            row["details"] = json.loads(row.pop("details_json") or "{}")
        return rows

    def _save_snapshot(self, source_id: str, run_id: str, response) -> str:
        digest = hashlib.sha256(response.body).hexdigest()
        snapshot_id = uuid.uuid4().hex
        now = datetime.now(timezone.utc)
        folder = os.path.join(self.snapshot_root, now.strftime("%Y"), now.strftime("%m"), now.strftime("%d"), source_id)
        os.makedirs(folder, exist_ok=True)
        filename = f"{run_id}-{digest[:12]}.raw.gz"
        path = os.path.join(folder, filename)
        with gzip.open(path, "wb", compresslevel=6) as snapshot_file:
            snapshot_file.write(response.body)
        try:
            relative_path = os.path.relpath(path, APP_DATA_ROOT).replace("\\", "/")
        except ValueError:
            # Windows cannot make a relative path across drive letters.
            relative_path = os.path.abspath(path).replace("\\", "/")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO source_snapshots
                (snapshot_id, source_id, run_id, sha256, file_path, source_url, http_status, content_type, size_bytes, fetched_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (snapshot_id, source_id, run_id, digest, relative_path, response.url, response.status,
                 response.content_type, len(response.body), response.fetched_at),
            )
            conn.commit()
        return snapshot_id

    def _upsert_records(self, source: dict, records: Iterable[dict]) -> tuple[int, int]:
        new_count = 0
        updated_count = 0
        with self.connect() as conn:
            for record in records:
                if record.get("record_type") == "dataset":
                    created, updated = self._upsert_catalog(conn, source, record)
                else:
                    created, updated = self._upsert_news(conn, source, record)
                new_count += int(created)
                updated_count += int(updated)
            conn.commit()
        return new_count, updated_count

    def _upsert_catalog(self, conn: sqlite3.Connection, source: dict, record: dict) -> tuple[bool, bool]:
        now = utc_now()
        date_confidence, evidence_score = _record_evidence(source, record)
        external_id = str(record["external_id"])
        item_id = hashlib.sha256(f"{source['source_id']}:{external_id}".encode("utf-8")).hexdigest()
        payload = {
            "title": record.get("title", ""), "provider": record.get("provider", ""),
            "description": record.get("description", ""), "url": record.get("url", ""),
            "category": record.get("category", ""), "region": record.get("region", ""),
            "language": record.get("language", ""), "license": record.get("license", ""),
            "tags": record.get("tags", []), "published_at": record.get("published_at"),
            "source_updated_at": record.get("source_updated_at"), "metadata": record.get("metadata", {}),
        }
        previous = conn.execute(
            "SELECT content_hash,metadata_json FROM catalog_items WHERE id=?",
            (item_id,),
        ).fetchone()
        metadata = dict(record.get("metadata") or {})
        context = dict(source.get("_collection_context") or {})
        targeted = bool(context.get("targeted"))
        metadata.update({
            "collection_run_id": context.get("run_id"),
            "collection_query": context.get("query") or "",
            "collection_crawl_mode": context.get("crawl_mode") or "",
            "collection_scope": "targeted" if targeted else "canonical",
        })
        if targeted:
            if metadata.get("official_query_total") is not None:
                metadata["targeted_query_total"] = metadata.pop("official_query_total")
            metadata["targeted_query"] = context.get("query") or ""
            if previous:
                try:
                    previous_metadata = json.loads(previous["metadata_json"] or "{}")
                except (json.JSONDecodeError, TypeError):
                    previous_metadata = {}
                for key in (
                    "official_query_total", "official_count_scope",
                    "canonical_query", "canonical_full_run_id",
                ):
                    if previous_metadata.get(key) not in (None, ""):
                        metadata[key] = previous_metadata[key]
                if previous_metadata.get("collection_scope") == "canonical":
                    metadata["collection_scope"] = "canonical"
        else:
            metadata["canonical_query"] = context.get("query") or ""
            if context.get("crawl_mode") == "full":
                metadata["canonical_full_run_id"] = context.get("run_id")
            if context.get("advertised_total") is not None:
                metadata["official_query_total"] = int(context["advertised_total"])
            if source.get("config", {}).get("official_count_scope"):
                metadata["official_count_scope"] = source["config"]["official_count_scope"]
        payload["metadata"] = metadata
        content_hash = hashlib.sha256(_json(payload).encode("utf-8")).hexdigest()
        conn.execute(
            """
            INSERT INTO catalog_items
            (id, source_id, external_id, title, provider, description, url, category, region, language,
             license, tags, published_at, source_updated_at, metadata_json, content_hash, first_seen_at,
             last_seen_at, captured_at, date_confidence, evidence_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, provider=excluded.provider, description=excluded.description,
                url=excluded.url, category=excluded.category, region=excluded.region,
                language=excluded.language, license=excluded.license, tags=excluded.tags,
                published_at=excluded.published_at, source_updated_at=excluded.source_updated_at,
                metadata_json=excluded.metadata_json, content_hash=excluded.content_hash,
                last_seen_at=excluded.last_seen_at, captured_at=excluded.captured_at,
                date_confidence=excluded.date_confidence, evidence_score=excluded.evidence_score
            """,
            (item_id, source["source_id"], external_id, _clean(record.get("title")), _clean(record.get("provider")),
             _clean(record.get("description")), str(record.get("url") or source["url"]),
             _clean(record.get("category")), _clean(record.get("region")), _clean(record.get("language")),
             _clean(record.get("license")), _json(record.get("tags", [])), record.get("published_at"),
             record.get("source_updated_at"), _json(metadata), content_hash,
             now, now, now, date_confidence, evidence_score),
        )
        return previous is None, previous is not None and previous["content_hash"] != content_hash

    def _upsert_news(self, conn: sqlite3.Connection, source: dict, record: dict) -> tuple[bool, bool]:
        now = utc_now()
        date_confidence, evidence_score = _record_evidence(source, record)
        external_id = str(record["external_id"])
        item_id = hashlib.sha256(f"{source['source_id']}:{external_id}".encode("utf-8")).hexdigest()
        payload = {
            "title": record.get("title", ""), "summary": record.get("summary", ""),
            "url": record.get("url", ""), "publisher": record.get("publisher", ""),
            "topic": record.get("topic", ""), "tags": record.get("tags", []),
            "published_at": record.get("published_at"), "metadata": record.get("metadata", {}),
        }
        content_hash = hashlib.sha256(_json(payload).encode("utf-8")).hexdigest()
        previous = conn.execute(
            "SELECT content_hash, metadata_json FROM news_articles WHERE id=?", (item_id,),
        ).fetchone()
        stored_metadata = dict(record.get("metadata") or {})
        if previous is not None and previous["content_hash"] == content_hash:
            try:
                previous_metadata = json.loads(previous["metadata_json"] or "{}")
            except (json.JSONDecodeError, TypeError):
                previous_metadata = {}
            for key in (
                "ai_takeaway", "ai_summary_at", "ai_summary_model",
                "ai_summary_content_hash",
            ):
                if previous_metadata.get(key) not in (None, ""):
                    stored_metadata[key] = previous_metadata[key]
        conn.execute(
            """
            INSERT INTO news_articles
            (id, source_id, external_id, title, summary, url, publisher, region, language, topic, tags,
             published_at, source_updated_at, relevance_score, metadata_json, content_hash, first_seen_at,
             last_seen_at, captured_at, date_confidence, evidence_score)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(id) DO UPDATE SET
                title=excluded.title, summary=excluded.summary, url=excluded.url,
                publisher=excluded.publisher, region=excluded.region, language=excluded.language,
                topic=excluded.topic, tags=excluded.tags, published_at=excluded.published_at,
                source_updated_at=excluded.source_updated_at, relevance_score=excluded.relevance_score,
                metadata_json=excluded.metadata_json, content_hash=excluded.content_hash,
                last_seen_at=excluded.last_seen_at, captured_at=excluded.captured_at,
                date_confidence=excluded.date_confidence, evidence_score=excluded.evidence_score
            """,
            (item_id, source["source_id"], external_id, _clean(record.get("title")),
             _clean(record.get("summary")), str(record.get("url") or source["url"]),
             _clean(record.get("publisher")), _clean(record.get("region")), _clean(record.get("language")),
             _clean(record.get("topic")), _json(record.get("tags", [])), record.get("published_at"),
             record.get("source_updated_at"), float(record.get("relevance_score", 0)),
             _json(stored_metadata), content_hash, now, now, now, date_confidence, evidence_score),
        )
        return previous is None, previous is not None and previous["content_hash"] != content_hash

    def _open_alert(self, source_id: str | None, alert_type: str, severity: str, title: str, message: str, context: dict) -> str:
        now = utc_now()
        with self.connect() as conn:
            existing = conn.execute(
                "SELECT alert_id FROM intel_alerts WHERE source_id IS ? AND alert_type=? AND status='open' ORDER BY first_seen_at DESC LIMIT 1",
                (source_id, alert_type),
            ).fetchone()
            if existing:
                alert_id = existing["alert_id"]
                conn.execute(
                    "UPDATE intel_alerts SET severity=?, title=?, message=?, last_seen_at=?, context_json=? WHERE alert_id=?",
                    (severity, title, message, now, _json(context), alert_id),
                )
            else:
                alert_id = uuid.uuid4().hex
                conn.execute(
                    """
                    INSERT INTO intel_alerts
                    (alert_id, source_id, alert_type, severity, title, message, status, first_seen_at, last_seen_at, context_json)
                    VALUES (?, ?, ?, ?, ?, ?, 'open', ?, ?, ?)
                    """,
                    (alert_id, source_id, alert_type, severity, title, message, now, now, _json(context)),
                )
            conn.commit()
        return alert_id

    def _resolve_alert(self, source_id: str, alert_type: str) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE intel_alerts SET status='resolved', resolved_at=?, last_seen_at=? WHERE source_id=? AND alert_type=? AND status='open'",
                (now, now, source_id, alert_type),
            )
            conn.commit()

    def acknowledge_alert(self, alert_id: str) -> bool:
        with self.connect() as conn:
            result = conn.execute(
                "UPDATE intel_alerts SET status='acknowledged', last_seen_at=? WHERE alert_id=? AND status='open'",
                (utc_now(), alert_id),
            )
            conn.commit()
        return bool(result.rowcount)

    def record_alert(self, alert_type: str, severity: str, title: str, message: str,
                     context: dict | None = None, source_id: str | None = None) -> str:
        """Public alert hook for legacy collectors and operational checks."""
        return self._open_alert(source_id, alert_type, severity, title, message, context or {})

    def resolve_alert(self, alert_type: str, source_id: str | None = None) -> None:
        now = utc_now()
        with self.connect() as conn:
            conn.execute(
                "UPDATE intel_alerts SET status='resolved', resolved_at=?, last_seen_at=? "
                "WHERE source_id IS ? AND alert_type=? AND status='open'",
                (now, now, source_id, alert_type),
            )
            conn.commit()

    def check_freshness(self) -> list[dict]:
        sources = self.list_sources(enabled=True)
        results = []
        for source in sources:
            freshness = self._freshness_status(source)
            results.append({"source_id": source["source_id"], **freshness})
            if freshness["status"] == "stale":
                self._open_alert(
                    source["source_id"], "stale", "warning", f"{source['name']} 数据已过期",
                    f"最近成功抓取超过 {source['freshness_sla_minutes']} 分钟。",
                    freshness,
                )
            elif freshness["status"] == "fresh":
                self._resolve_alert(source["source_id"], "stale")
        return results

    def check_contact_health(self) -> dict:
        """Verify channel syntax and whether its official evidence page remains reachable.

        This does not pretend to place calls or deliver email.  A healthy result
        means the public value has valid syntax and its official evidence page is
        reachable; when the raw page exposes the value it is marked confirmed.
        """
        targets: list[dict] = []
        with self.connect() as conn:
            sources = conn.execute(
                """SELECT source_id,name,config_json FROM intel_sources
                   WHERE enabled=1 AND source_id LIKE 'exchange_%'"""
            ).fetchall()
            providers = conn.execute(
                "SELECT * FROM provider_contacts WHERE active=1"
            ).fetchall()
        for source in sources:
            config = json.loads(source["config_json"] or "{}")
            evidence_url = str(config.get("exchange_contact_source_url") or "")
            for channel in config.get("exchange_contact_channels") or []:
                if channel.get("value") and evidence_url:
                    targets.append({
                        "target_type": "exchange",
                        "target_key": source["source_id"],
                        "target_name": source["name"],
                        "channel_type": channel.get("type") or "other",
                        "channel_value": str(channel["value"]).strip(),
                        "evidence_url": evidence_url,
                    })
        for provider in providers:
            for kind, field in (
                ("phone", "contact_phone"), ("email", "contact_email"),
            ):
                if provider[field] and provider["evidence_url"]:
                    targets.append({
                        "target_type": "provider",
                        "target_key": provider["provider_key"],
                        "target_name": provider["provider_name"],
                        "channel_type": kind,
                        "channel_value": provider[field],
                        "evidence_url": provider["evidence_url"],
                    })

        pages: dict[str, dict] = {}
        for url in {target["evidence_url"] for target in targets}:
            try:
                response = fetch_url(url, timeout=20, max_bytes=3_000_000, retries=1)
                pages[url] = {
                    "status": response.status,
                    "text": response.body.decode("utf-8", errors="ignore"),
                    "error": "",
                }
            except Exception as exc:
                pages[url] = {"status": None, "text": "", "error": str(exc)[:1000]}

        checked_at = utc_now()
        counts: dict[str, int] = {}
        target_health: dict[tuple[str, str], list[str]] = {}
        with self.connect() as conn:
            for target in targets:
                page = pages[target["evidence_url"]]
                syntax_ok = _valid_contact_channel(
                    target["channel_type"], target["channel_value"]
                )
                if not syntax_ok:
                    status, error = "invalid_format", "联系方式格式无效"
                elif page["error"] or not page["status"] or page["status"] >= 400:
                    status, error = "evidence_unreachable", (
                        page["error"] or f"HTTP {page['status']}"
                    )
                elif _contact_value_present(
                    page["text"], target["channel_type"], target["channel_value"]
                ):
                    status, error = "confirmed_on_page", ""
                else:
                    # Many exchange sites inject footer contacts through a JS
                    # bundle. Reachability can be verified without falsely
                    # claiming that static HTML still contains the value.
                    status, error = "evidence_reachable", "动态页面原始 HTML 未直接出现该值"
                counts[status] = counts.get(status, 0) + 1
                target_health.setdefault(
                    (target["target_type"], target["target_key"]), []
                ).append(status)
                conn.execute(
                    """INSERT INTO contact_health_checks
                       (check_id,target_type,target_key,target_name,channel_type,
                        channel_value,evidence_url,status,http_status,error,checked_at)
                       VALUES (?,?,?,?,?,?,?,?,?,?,?)""",
                    (
                        uuid.uuid4().hex, target["target_type"], target["target_key"],
                        target["target_name"], target["channel_type"],
                        target["channel_value"], target["evidence_url"], status,
                        page["status"], error, checked_at,
                    ),
                )
            for provider in providers:
                page = pages.get(provider["evidence_url"], {})
                conn.execute(
                    """UPDATE provider_contacts SET last_checked_at=?,
                       last_http_status=?,last_error=?,updated_at=?
                       WHERE provider_key=?""",
                    (
                        checked_at, page.get("status"), page.get("error") or "",
                        checked_at, provider["provider_key"],
                    ),
                )
            conn.commit()

        healthy_statuses = {"confirmed_on_page", "evidence_reachable"}
        for (target_type, target_key), statuses in target_health.items():
            failed = [status for status in statuses if status not in healthy_statuses]
            if target_type == "exchange":
                alert_type, source_id = "contact_health", target_key
            else:
                alert_type, source_id = f"provider_contact_health:{target_key}", None
            if failed:
                self._open_alert(
                    source_id,
                    alert_type,
                    "warning",
                    f"{target_key} 公开联系方式或证据页需复核",
                    "；".join(sorted(set(failed))),
                    {"target_type": target_type, "target_key": target_key, "statuses": statuses},
                )
            else:
                self.resolve_alert(alert_type, source_id=source_id)
        return {
            "checked_at": checked_at,
            "targets": len(targets),
            "pages": len(pages),
            "counts": counts,
        }

    def list_contact_health(self, limit: int = 300) -> dict:
        with self.connect() as conn:
            rows = [
                dict(row) for row in conn.execute(
                    """SELECT * FROM contact_health_checks
                       ORDER BY checked_at DESC LIMIT ?""",
                    (max(1, min(int(limit), 1000)),),
                ).fetchall()
            ]
        return {"total": len(rows), "data": rows}

    def _freshness_status(self, source: dict) -> dict:
        last_success = source.get("last_success_at")
        if not last_success:
            return {"status": "never", "age_minutes": None, "sla_minutes": source["freshness_sla_minutes"]}
        try:
            dt = datetime.fromisoformat(last_success.replace("Z", "+00:00"))
            if dt.tzinfo is None:
                dt = dt.replace(tzinfo=timezone.utc)
            age = (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 60
        except ValueError:
            return {"status": "unknown", "age_minutes": None, "sla_minutes": source["freshness_sla_minutes"]}
        return {
            "status": "fresh" if age <= source["freshness_sla_minutes"] else "stale",
            "age_minutes": round(max(0, age), 1),
            "sla_minutes": source["freshness_sla_minutes"],
        }

    def list_runs(self, source_id: str | None = None, limit: int = 100) -> list[dict]:
        sql = "SELECT r.*, s.name AS source_name, s.kind FROM intel_source_runs r JOIN intel_sources s ON s.source_id=r.source_id"
        params: list[Any] = []
        if source_id:
            sql += " WHERE r.source_id=?"
            params.append(source_id)
        sql += " ORDER BY r.started_at DESC LIMIT ?"
        params.append(min(max(limit, 1), 500))
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def list_snapshots(self, source_id: str | None = None, limit: int = 100) -> list[dict]:
        sql = "SELECT * FROM source_snapshots"
        params: list[Any] = []
        if source_id:
            sql += " WHERE source_id=?"
            params.append(source_id)
        sql += " ORDER BY fetched_at DESC LIMIT ?"
        params.append(min(max(limit, 1), 500))
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def list_alerts(self, status: str | None = "open", limit: int = 100) -> list[dict]:
        sql = "SELECT a.*, s.name AS source_name FROM intel_alerts a LEFT JOIN intel_sources s ON s.source_id=a.source_id"
        params: list[Any] = []
        if status:
            sql += " WHERE a.status=?"
            params.append(status)
        sql += " ORDER BY CASE a.severity WHEN 'critical' THEN 0 WHEN 'warning' THEN 1 ELSE 2 END, a.last_seen_at DESC LIMIT ?"
        params.append(min(max(limit, 1), 500))
        with self.connect() as conn:
            rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
        for row in rows:
            row["context"] = json.loads(row.pop("context_json") or "{}")
        return rows

    def query_catalog(
        self,
        keyword: str | None = None,
        source_id: str | None = None,
        scope: str | None = None,
        page: int = 1,
        page_size: int = 30,
        include_unusable: bool = False,
    ) -> dict:
        where = ["1=1"]
        params: list[Any] = []
        if keyword:
            where.append("(c.title LIKE ? OR c.provider LIKE ? OR c.description LIKE ? OR c.tags LIKE ?)")
            params.extend([f"%{keyword}%"] * 4)
        if source_id:
            where.append("c.source_id=?")
            params.append(source_id)
        if scope:
            where.append("s.scope=?")
            params.append(scope)
        base_where_sql = " AND ".join(where)
        where_sql = (
            base_where_sql
            if include_unusable
            else f"{base_where_sql} AND ({CATALOG_USABLE_SQL})"
        )
        safe_page_size = min(max(page_size, 1), 100)
        with self.connect() as conn:
            raw_total = conn.execute(
                f"""SELECT COUNT(*) FROM catalog_items c
                    JOIN intel_sources s ON s.source_id=c.source_id
                    WHERE {base_where_sql}""",
                params,
            ).fetchone()[0]
            usable_total = conn.execute(
                f"""SELECT COUNT(*) FROM catalog_items c
                    JOIN intel_sources s ON s.source_id=c.source_id
                    WHERE {base_where_sql} AND ({CATALOG_USABLE_SQL})""",
                params,
            ).fetchone()[0]
            total = conn.execute(
                f"SELECT COUNT(*) FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id WHERE {where_sql}", params,
            ).fetchone()[0]
            rows = conn.execute(
                f"""SELECT c.*, s.name AS source_name, s.scope, s.authority,
                    CASE WHEN ({CATALOG_USABLE_SQL})
                         THEN 'usable' ELSE 'quarantined' END AS catalog_quality_status
                FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id
                WHERE {where_sql}
                ORDER BY COALESCE(c.source_updated_at, c.published_at, c.captured_at) DESC
                LIMIT ? OFFSET ?""",
                [*params, safe_page_size, max(page - 1, 0) * safe_page_size],
            ).fetchall()
        data = []
        for raw in rows:
            row = _decode_row(raw)
            reasons = []
            if row.get("catalog_quality_status") == "quarantined":
                if not str(row.get("url") or "").startswith(("http://", "https://")):
                    reasons.append("缺少公开详情链接")
                if "/404" in str(row.get("url") or "").casefold():
                    reasons.append("链接指向404页面")
                if (
                    re.fullmatch(r"产品_\d+", str(row.get("title") or ""))
                    and not row.get("provider")
                    and not row.get("description")
                ):
                    reasons.append("只有产品编号，没有名称、供应方和描述")
                if (row.get("tags") or []) == ["unknown"]:
                    reasons.append("字段解析状态未知")
            row["catalog_quality_reasons"] = reasons
            data.append(row)
        return {
            "total": total,
            "raw_total": raw_total,
            "usable_total": usable_total,
            "excluded_total": max(0, raw_total - usable_total),
            "include_unusable": bool(include_unusable),
            "page": page,
            "page_size": safe_page_size,
            "data": data,
        }

    def search_exchange_datasets(
        self, query: str, high_quality: bool | None = None, refresh: bool = True,
        force_refresh: bool = False, max_pages: int = 3, limit: int = 20,
        cache_hours: int = 6,
    ) -> dict:
        """Search all maintainable Chinese exchange sources with coverage evidence."""
        parsed = parse_discovery_query(query, high_quality=high_quality)
        if not parsed["subject"]:
            raise ValueError("请提供疾病、模态、机构或数据主题关键词。")
        started_at = utc_now()
        search_id = uuid.uuid4().hex
        sources = [
            source for source in self.list_sources(kind="dataset", enabled=True)
            if source["source_id"].startswith("exchange_")
        ]
        searchable = [source for source in sources if source["adapter"] != "portal_monitor"]
        maintainable = [
            source for source in searchable
            if source["adapter"] != "legacy_exchange"
        ]
        keyword_targetable = [
            source for source in maintainable
            if supports_server_side_keyword(source)
        ]
        catalog_index_sources = [
            source for source in maintainable
            if not supports_server_side_keyword(source)
        ]
        stale_catalog_sources = [
            source for source in catalog_index_sources
            if not is_fresh(source.get("last_success_at"), source["freshness_sla_minutes"])
        ]
        fresh_catalog_skipped = [
            source for source in catalog_index_sources
            if source not in stale_catalog_sources
        ]
        # Keyword-capable sources are refreshed against the query. Catalog-only
        # sources are refreshed synchronously only when stale; otherwise their
        # already-fresh full index has identical recall and avoids reloading a
        # browser-rendered catalog on every search.
        targetable = [*keyword_targetable, *stale_catalog_sources]
        indexed_only = [
            source for source in searchable
            if source["adapter"] == "legacy_exchange"
        ]
        portal_only = [source for source in sources if source["adapter"] == "portal_monitor"]
        cache_cutoff = (
            datetime.now(timezone.utc) - timedelta(hours=max(1, min(int(cache_hours), 72)))
        ).isoformat()
        cached = None
        if refresh and not force_refresh:
            with self.connect() as conn:
                cached = conn.execute(
                    """SELECT * FROM exchange_dataset_search_runs
                       WHERE normalized_query=? AND high_quality_intent=? AND status='completed'
                         AND cache_hit=0 AND searched_sources>0 AND finished_at>=?
                       ORDER BY finished_at DESC LIMIT 1""",
                    (parsed["normalized_query"], int(parsed["high_quality_intent"]), cache_cutoff),
                ).fetchone()

        source_results: list[dict] = []
        cache_hit = bool(cached)
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO exchange_dataset_search_runs
                   (search_id, query_text, normalized_query, expanded_terms_json,
                    high_quality_intent, force_refresh, cache_hit, status,
                    registered_sources, searchable_sources, started_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, 'running', ?, ?, ?)""",
                (
                    search_id, parsed["original_query"], parsed["normalized_query"],
                    _json(parsed["expanded_terms"]), int(parsed["high_quality_intent"]),
                    int(force_refresh), int(cache_hit), len(sources), len(searchable), started_at,
                ),
            )
            conn.commit()

        if cached:
            source_results = json.loads(cached["source_results_json"] or "[]")
        elif refresh:
            remote_terms = parsed.get("remote_terms") or [parsed["subject"]]

            def refresh_source_terms(source: dict) -> dict:
                attempts = []
                source_terms = (
                    remote_terms[:2]
                    if supports_server_side_keyword(source)
                    else remote_terms[:1]
                )
                for term in source_terms:
                    try:
                        outcome = self.run_source(
                            source["source_id"],
                            False,
                            term,
                            max(1, min(int(max_pages), 5)),
                        )
                    except Exception as exc:
                        outcome = {"status": "failed", "error": str(exc)[:500]}
                    attempts.append({"term": term, **outcome})
                successful_attempts = [
                    item for item in attempts if item.get("status") == "success"
                ]
                statuses = [item.get("status", "failed") for item in attempts]
                if successful_attempts:
                    status = "success"
                elif statuses and all(value == "already_running" for value in statuses):
                    status = "already_running"
                else:
                    status = "failed"
                return {
                    "status": status,
                    "empty_result": bool(successful_attempts) and all(
                        bool(item.get("empty_result")) for item in successful_attempts
                    ),
                    "items_seen": sum(int(item.get("items_seen") or 0) for item in attempts),
                    "items_new": sum(int(item.get("items_new") or 0) for item in attempts),
                    "duration_ms": sum(int(item.get("duration_ms") or 0) for item in attempts),
                    "snapshot_id": next(
                        (item.get("snapshot_id") for item in reversed(attempts) if item.get("snapshot_id")),
                        None,
                    ),
                    "error": next(
                        (item.get("error") for item in attempts if item.get("error")),
                        None,
                    ),
                    "search_terms": [item["term"] for item in attempts],
                    "term_outcomes": [
                        {
                            "term": item["term"],
                            "status": item.get("status"),
                            "items_seen": int(item.get("items_seen") or 0),
                            "error": item.get("error"),
                        }
                        for item in attempts
                    ],
                }

            workers = min(4, max(1, len(targetable)))
            with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="exchange-search") as executor:
                futures = {
                    executor.submit(refresh_source_terms, source): source
                    for source in targetable
                }
                for future in as_completed(futures):
                    source = futures[future]
                    try:
                        outcome = future.result()
                    except Exception as exc:
                        outcome = {"status": "failed", "error": str(exc)[:500]}
                    status = outcome.get("status", "failed")
                    if status == "success" and outcome.get("empty_result"):
                        status = "empty"
                    elif status == "already_running":
                        status = "skipped"
                    source_results.append({
                        "source_id": source["source_id"],
                        "source_name": source["name"],
                        "adapter": source["adapter"],
                        "status": status,
                        "items_seen": int(outcome.get("items_seen") or 0),
                        "items_new": int(outcome.get("items_new") or 0),
                        "duration_ms": outcome.get("duration_ms"),
                        "snapshot_id": outcome.get("snapshot_id"),
                        "error": outcome.get("error"),
                        "search_terms": outcome.get("search_terms") or remote_terms[:2],
                        "term_outcomes": outcome.get("term_outcomes") or [],
                    })

        rows = self._query_exchange_catalog_terms(parsed["expanded_terms"])
        detail_validation = self._validate_zhejiang_detail_candidates(
            rows, parsed, limit=limit, cache_hours=cache_hours, search_id=search_id,
        )
        verified_rows = [row for row in rows if is_verified_exchange_listing(row)]
        results = rank_and_deduplicate(verified_rows, parsed, limit=limit)
        status_candidates = [
            candidate for row in rows
            if (candidate := compact_listing_candidate(row, parsed))
        ]
        candidate_best: dict[str, dict] = {}
        for candidate in status_candidates:
            key = str(candidate.get("source_url") or candidate.get("id") or "")
            if key and (
                key not in candidate_best
                or float(candidate.get("evidence_score") or 0)
                > float(candidate_best[key].get("evidence_score") or 0)
            ):
                candidate_best[key] = candidate
        status_priority = {
            "availability_unconfirmed": 4,
            "prelisted": 3,
            "inactive": 2,
            "detail_unverified": 1,
            "policy_excluded": 0,
        }
        match_priority = {"exact": 4, "strong": 3, "alias": 2, "broad": 1}
        status_candidates = sorted(
            candidate_best.values(),
            key=lambda item: (
                match_priority.get(item.get("match_level"), 0),
                status_priority.get(item.get("candidate_status"), 0),
                float(item.get("evidence_score") or 0),
                str(item.get("captured_at") or ""),
            ),
            reverse=True,
        )[: max(1, min(int(limit), 20))]
        excluded_non_listing = len(rows) - len(verified_rows)
        specific_count = sum(item["match_level"] in {"exact", "strong", "alias"} for item in results)
        broad_count = sum(item["match_level"] == "broad" for item in results)
        confirmed_quality_count = sum(
            item["match_level"] in {"exact", "strong", "alias"}
            and item["quality_status"] == "claimed_high_quality"
            for item in results
        )
        if parsed["high_quality_intent"]:
            if confirmed_quality_count:
                conclusion = "confirmed_high_quality_matches"
            elif specific_count:
                conclusion = "subject_matches_quality_unconfirmed"
            elif broad_count:
                conclusion = "broad_candidates_only"
            elif status_candidates:
                conclusion = "status_candidates_only"
            else:
                conclusion = "no_indexed_match"
        else:
            conclusion = "subject_matches_found" if specific_count else (
                "broad_candidates_only" if broad_count else (
                    "status_candidates_only" if status_candidates else "no_indexed_match"
                )
            )

        price_sync = None
        if refresh and not cache_hit:
            try:
                from pricing import get_price_intelligence_service
                price_sync = get_price_intelligence_service(self.db_path).sync_known_evidence()
            except Exception as exc:
                price_sync = {"status": "failed", "error": str(exc)[:300]}

        successful = sum(item["status"] == "success" for item in source_results)
        empty = sum(item["status"] == "empty" for item in source_results)
        failed = sum(item["status"] == "failed" for item in source_results)
        finished_at = utc_now()
        with self.connect() as conn:
            conn.execute(
                """UPDATE exchange_dataset_search_runs SET status='completed',
                   searched_sources=?, successful_sources=?, empty_sources=?, failed_sources=?,
                   result_count=?, source_results_json=?, finished_at=?
                   WHERE search_id=?""",
                (
                    0 if cache_hit or not refresh else len(source_results),
                    successful, empty, failed, len(results), _json(source_results),
                    finished_at, search_id,
                ),
            )
            conn.commit()

        refreshed_source_map = {
            source["source_id"]: source
            for source in self.list_sources(kind="dataset", enabled=True)
        }
        fresh_sources = sum(
            is_fresh(
                refreshed_source_map.get(source["source_id"], source).get("last_success_at"),
                source["freshness_sla_minutes"],
            )
            for source in searchable
        )
        return {
            "search_id": search_id,
            "query": parsed,
            "conclusion": conclusion,
            "counts": {
                "results": len(results),
                "specific_matches": specific_count,
                "broad_candidates": broad_count,
                "confirmed_high_quality": confirmed_quality_count,
                "verified_listing_candidates": len(verified_rows),
                "excluded_non_listing_candidates": excluded_non_listing,
                "status_candidates": len(status_candidates),
            },
            "filter_policy": {
                "official_listings_only": True,
                "single_product_detail_page_required": True,
                "included": [
                    "official_listing", "official_rendered_listing",
                    "official_structured_listing",
                ],
                "excluded": [
                    "official_registration", "official_catalog_scope",
                    "official_public_signal", "home_or_market_or_search_page",
                    "news_or_secondary_page", "known_inactive_or_delisted",
                ],
                "contact_policy": "仅展示官方公开字段；未公开时不推断、不生成。",
            },
            "results": results,
            "status_candidates": status_candidates,
            "coverage": {
                "registered_exchanges": len(sources),
                "searchable_exchanges": len(searchable),
                "target_refresh_exchanges": len(targetable),
                "keyword_search_exchanges": len(keyword_targetable),
                "catalog_index_exchanges": len(catalog_index_sources),
                "fresh_catalog_skipped": len(fresh_catalog_skipped),
                "indexed_only_exchanges": len(indexed_only),
                "portal_only_exchanges": len(portal_only),
                "fresh_searchable_exchanges": fresh_sources,
                "searched_now": 0 if cache_hit or not refresh else len(source_results),
                "successful_now": successful if refresh and not cache_hit else 0,
                "empty_now": empty if refresh and not cache_hit else 0,
                "failed_now": failed if refresh and not cache_hit else 0,
                "operational_coverage_percent": round(
                    len(searchable) / len(sources) * 100, 1
                ) if sources else 0,
                "portal_only": [
                    {"source_id": source["source_id"], "source_name": source["name"]}
                    for source in portal_only
                ],
                "indexed_only": [
                    {"source_id": source["source_id"], "source_name": source["name"]}
                    for source in indexed_only
                ],
            },
            "refresh": {
                "requested": bool(refresh),
                "executed": bool(refresh and not cache_hit),
                "cache_hit": cache_hit,
                "cache_hours": cache_hours,
                "source_results": source_results,
            },
            "price_evidence_sync": price_sync,
            "detail_validation": detail_validation,
            "started_at": started_at,
            "finished_at": finished_at,
            "limitations": [
                "检索覆盖仅限公开页面、官方接口和已维护采集器，不绕过登录或付费访问。",
                "结果只展示可直达且带稳定产品 ID 的交易所单产品详情页；首页、市场列表、搜索页、新闻页、登记目录和失效/下架记录不进入结果。",
                "未检出只能表述为“当前索引和本次可检索来源未发现”，不能证明全国不存在。",
                "只有来源明确写出“高质量数据集”时才标记为官方/来源质量声明。",
                "联系方式仅来自官方公开字段；未公开的产品需通过来源链接联系交易所或供应方。",
            ],
        }

    def _validate_zhejiang_detail_candidates(
        self, rows: list[dict], parsed: dict, limit: int, cache_hours: int, search_id: str,
    ) -> dict:
        """Confirm Zhejiang candidates through the official product-detail API.

        The public list endpoint does not reliably apply its keyword parameter, so
        only locally matched candidates are checked. Positive and negative checks
        are cached in catalog metadata to avoid excessive requests.
        """
        candidates = [
            row for row in rows
            if row.get("source_id") == "exchange_zjdex" and classify_match(row, parsed)[0]
        ][: max(20, min(int(limit) * 3, 100))]
        if not candidates:
            return {"checked": 0, "valid": 0, "invalid": 0, "cached": 0}
        source = self.get_source("exchange_zjdex")
        config = source.get("config", {})
        detail_api = str(config.get("detail_api") or "")
        if not detail_api:
            return {"checked": 0, "valid": 0, "invalid": len(candidates), "cached": 0}
        now = datetime.now(timezone.utc)
        checked = valid = invalid = cached = 0
        for row in candidates:
            metadata = dict(row.get("metadata") or {})
            checked_at = metadata.get("detail_checked_at")
            recent = False
            if checked_at:
                try:
                    dt = datetime.fromisoformat(str(checked_at).replace("Z", "+00:00"))
                    if dt.tzinfo is None:
                        dt = dt.replace(tzinfo=timezone.utc)
                    recent = (now - dt.astimezone(timezone.utc)) <= timedelta(hours=max(1, cache_hours))
                except ValueError:
                    recent = False
            if recent:
                cached += 1
                valid += int(metadata.get("detail_page_verified") is True)
                invalid += int(metadata.get("detail_page_verified") is not True)
                continue
            checked += 1
            record = {
                "external_id": row.get("external_id"),
                "title": row.get("title"),
                "provider": row.get("provider"),
                "description": row.get("description"),
                "url": row.get("url"),
                "metadata": metadata,
            }
            try:
                response = fetch_url(
                    detail_api,
                    timeout=int(source.get("timeout_seconds") or 30),
                    retries=1,
                    method="POST",
                    json_body={"id": str(row.get("external_id")), "timestamp": int(time.time() * 1000)},
                    referer=str(config.get("referer") or source["url"]),
                )
                self._save_snapshot(source["source_id"], search_id, response)
                enrich_zhejiang_product_record(record, response.body)
                valid += 1
            except Exception as exc:
                metadata.update({
                    "detail_page_verified": False,
                    "detail_checked_at": utc_now(),
                    "detail_validation_error": str(exc)[:300],
                })
                record["metadata"] = metadata
                invalid += 1
            row.update({
                "title": record.get("title") or row.get("title"),
                "provider": record.get("provider") or row.get("provider"),
                "description": record.get("description") or row.get("description"),
                "url": record.get("url") or row.get("url"),
                "metadata": record.get("metadata") or metadata,
            })
            with self.connect() as conn:
                conn.execute(
                    """UPDATE catalog_items SET title=?, provider=?, description=?, url=?,
                       metadata_json=? WHERE id=?""",
                    (
                        row["title"], row["provider"], row["description"], row["url"],
                        _json(row["metadata"]), row["id"],
                    ),
                )
                conn.commit()
        return {"checked": checked, "valid": valid, "invalid": invalid, "cached": cached}

    def _query_exchange_catalog_terms(self, terms: list[str]) -> list[dict]:
        clean_terms = [str(term).strip() for term in terms if str(term).strip()]
        if not clean_terms:
            return []
        clauses, params = [], []
        for term in clean_terms:
            clauses.append("(c.title LIKE ? OR c.provider LIKE ? OR c.description LIKE ? OR c.tags LIKE ?)")
            params.extend([f"%{term}%"] * 4)
        with self.connect() as conn:
            rows = conn.execute(
                f"""SELECT c.*, s.name AS source_name, s.scope, s.authority,
                      s.config_json AS source_config_json
                    FROM catalog_items c
                    JOIN intel_sources s ON s.source_id=c.source_id
                    WHERE s.enabled=1 AND c.source_id LIKE 'exchange_%'
                      AND ({' OR '.join(clauses)})
                    ORDER BY c.evidence_score DESC,
                      COALESCE(c.source_updated_at,c.published_at,c.captured_at) DESC
                    LIMIT 1000""",
                params,
            ).fetchall()
            provider_rows = conn.execute(
                "SELECT * FROM provider_contacts WHERE active=1"
            ).fetchall()
        provider_map = {
            _provider_key(row["provider_name"]): dict(row)
            for row in provider_rows
            if _provider_key(row["provider_name"])
        }
        data = [_decode_row(row) for row in rows]
        for item in data:
            item["provider_contact"] = provider_map.get(
                _provider_key(item.get("provider")), {}
            )
        return data

    def list_provider_contacts(self, active: bool | None = True) -> list[dict]:
        sql, params = "SELECT * FROM provider_contacts", []
        if active is not None:
            sql += " WHERE active=?"
            params.append(int(active))
        sql += " ORDER BY provider_name"
        with self.connect() as conn:
            return [dict(row) for row in conn.execute(sql, params).fetchall()]

    def list_exchange_search_runs(self, limit: int = 50) -> list[dict]:
        with self.connect() as conn:
            rows = conn.execute(
                """SELECT * FROM exchange_dataset_search_runs
                   ORDER BY started_at DESC LIMIT ?""",
                (max(1, min(int(limit), 200)),),
            ).fetchall()
        data = []
        for row in rows:
            item = dict(row)
            item["expanded_terms"] = json.loads(item.pop("expanded_terms_json") or "[]")
            item["source_results"] = json.loads(item.pop("source_results_json") or "[]")
            data.append(item)
        return data

    def query_news(self, keyword: str | None = None, source_id: str | None = None, topic: str | None = None,
                   scope: str | None = None, hours: int | None = None,
                   page: int = 1, page_size: int = 30) -> dict:
        where = ["1=1"]
        params: list[Any] = []
        if keyword:
            where.append("(n.title LIKE ? OR n.summary LIKE ? OR n.publisher LIKE ? OR n.tags LIKE ?)")
            params.extend([f"%{keyword}%"] * 4)
        if source_id:
            where.append("n.source_id=?")
            params.append(source_id)
        if topic:
            where.append("n.topic=?")
            params.append(topic)
        if scope:
            where.append("s.scope=?")
            params.append(scope)
        if hours:
            cutoff = (datetime.now(timezone.utc) - timedelta(hours=max(1, hours))).isoformat()
            where.append("COALESCE(n.published_at, n.captured_at) >= ?")
            params.append(cutoff)
        where_sql = " AND ".join(where)
        with self.connect() as conn:
            total = conn.execute(f"SELECT COUNT(*) FROM news_articles n WHERE {where_sql}", params).fetchone()[0]
            rows = conn.execute(
                f"""SELECT n.*, s.name AS source_name, s.scope, s.authority
                FROM news_articles n JOIN intel_sources s ON s.source_id=n.source_id
                WHERE {where_sql}
                ORDER BY COALESCE(n.published_at, n.captured_at) DESC, n.relevance_score DESC
                LIMIT ? OFFSET ?""",
                [*params, min(max(page_size, 1), 100), max(page - 1, 0) * min(max(page_size, 1), 100)],
            ).fetchall()
        return {"total": total, "page": page, "page_size": page_size, "data": [_decode_row(row) for row in rows]}

    def news_feed(
        self, keyword: str | None = None, theme: str | None = None, scope: str | None = None,
        hours: int = 168, limit: int = 24, ai: bool = True,
    ) -> dict:
        """Return a curated, source-backed data-trading intelligence feed."""
        where = ["1=1"]
        params: list[Any] = []
        if keyword:
            where.append("(n.title LIKE ? OR n.summary LIKE ? OR n.publisher LIKE ? OR n.tags LIKE ?)")
            params.extend([f"%{keyword}%"] * 4)
        if scope:
            where.append("s.scope=?")
            params.append(scope)
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=max(1, hours))).isoformat()
        where.append("COALESCE(n.published_at,n.captured_at)>=?")
        params.append(cutoff)
        with self.connect() as conn:
            rows = conn.execute(
                f"""SELECT n.*, s.name AS source_name, s.scope, s.authority
                    FROM news_articles n JOIN intel_sources s ON s.source_id=n.source_id
                    WHERE {' AND '.join(where)}
                    ORDER BY COALESCE(n.published_at,n.captured_at) DESC,
                      n.relevance_score DESC LIMIT 1000""",
                params,
            ).fetchall()
        raw = [_decode_row(row) for row in rows]
        ranked: list[dict] = []
        seen_titles: list[str] = []
        for row in raw:
            matched_theme, matched_terms = _classify_industry_news(row)
            if not matched_theme or (theme and matched_theme != theme):
                continue
            title_base = re.sub(
                r"\s+-\s+[^-]{2,60}$", "", str(row.get("title") or "").casefold(),
            )
            title_key = re.sub(r"\W+", "", title_base)
            if not title_key or any(
                difflib.SequenceMatcher(None, title_key, previous).ratio() >= 0.72
                for previous in seen_titles
            ):
                continue
            seen_titles.append(title_key)
            authority = str(row.get("authority") or "")
            trust_label = {
                "government": "政府官方",
                "exchange": "交易所官方",
                "international": "国际机构官方",
                "aggregator": "公开聚合索引",
            }.get(authority, "公开来源")
            metadata = dict(row.get("metadata") or {})
            cached_ai = (
                metadata.get("ai_takeaway")
                if metadata.get("ai_summary_content_hash") == row.get("content_hash")
                else ""
            )
            source_text = str(row.get("summary") or "").strip()
            takeaway = str(cached_ai or _fallback_news_takeaway(row, matched_theme)).strip()
            title_hits = sum(
                term.casefold() in str(row.get("title") or "").casefold()
                for term in matched_terms
            )
            rank = (
                title_hits * 25
                + min(len(matched_terms), 5) * 8
                + (25 if authority in {"government", "exchange", "international"} else 8)
                + min(float(row.get("evidence_score") or 0), 100) / 5
            )
            ranked.append({
                **row,
                "theme": matched_theme,
                "matched_terms": matched_terms,
                "trust_label": trust_label,
                "takeaway": takeaway,
                "summary_method": "deepseek_cached" if cached_ai else (
                    "source_extract" if source_text else "title_extract"
                ),
                "_rank": rank,
            })
        ranked.sort(
            key=lambda item: (
                item["_rank"],
                str(item.get("published_at") or item.get("captured_at") or ""),
            ),
            reverse=True,
        )
        feed_limit = max(1, min(int(limit), 50))
        feed: list[dict] = []
        theme_counts: dict[str, int] = {}
        for item in ranked:
            if theme_counts.get(item["theme"], 0) >= 3:
                continue
            feed.append(item)
            theme_counts[item["theme"]] = theme_counts.get(item["theme"], 0) + 1
            if len(feed) >= feed_limit:
                break
        if len(feed) < feed_limit:
            selected_ids = {item["id"] for item in feed}
            feed.extend(
                item for item in ranked
                if item["id"] not in selected_ids
            )
            feed = feed[:feed_limit]
        ai_status = "not_requested"
        ai_model = None
        ai_candidates = [
            item for item in feed
            if item["summary_method"] != "deepseek_cached"
        ][:12]
        if ai and ai_candidates:
            try:
                from agent.chat_service import get_chat_service
                summaries, ai_model = get_chat_service().summarize_news_items(ai_candidates)
                if summaries:
                    now = utc_now()
                    with self.connect() as conn:
                        for item in ai_candidates:
                            takeaway = str(summaries.get(str(item["id"])) or "").strip()
                            if not takeaway:
                                continue
                            item["takeaway"] = takeaway
                            item["summary_method"] = "deepseek"
                            metadata = dict(item.get("metadata") or {})
                            metadata.update({
                                "ai_takeaway": takeaway,
                                "ai_summary_at": now,
                                "ai_summary_model": ai_model,
                                "ai_summary_content_hash": item.get("content_hash"),
                            })
                            item["metadata"] = metadata
                            conn.execute(
                                "UPDATE news_articles SET metadata_json=? WHERE id=?",
                                (_json(metadata), item["id"]),
                            )
                        conn.commit()
                    ai_status = "generated"
                else:
                    ai_status = "fallback"
            except Exception as exc:
                ai_status = "fallback"
                ai_model = None
                self._open_alert(
                    None,
                    "news_ai_summary",
                    "warning",
                    "产业情报AI要点生成失败",
                    str(exc)[:500],
                    {"items": len(ai_candidates)},
                )
        elif ai:
            ai_status = "cached"
        for item in feed:
            item.pop("_rank", None)
            item.pop("content_hash", None)
            item["publication_status"] = "published_time_known" if item.get("published_at") else "not_publicly_disclosed"
        return {
            "hours": hours,
            "count": len(feed),
            "themes": list(INDUSTRY_NEWS_THEMES),
            "active_theme": theme,
            "scope": scope,
            "ai": {"status": ai_status, "model": ai_model, "batch_limit": 12},
            "generated_at": utc_now(),
            "data": feed,
        }

    def refresh_opportunities(self) -> dict:
        """Build a reproducible medical-business leaderboard from collected records."""
        with self.connect() as conn:
            catalog = conn.execute(
                """SELECT c.*, s.name AS source_name, s.authority, s.scope, s.kind AS source_kind
                   FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id"""
            ).fetchall()
            news = conn.execute(
                """SELECT n.*, s.name AS source_name, s.authority, s.scope, s.kind AS source_kind
                   FROM news_articles n JOIN intel_sources s ON s.source_id=n.source_id"""
            ).fetchall()

        candidates = []
        for row in catalog:
            decoded = _decode_row(row)
            scored = _score_opportunity("catalog", decoded)
            if scored:
                candidates.append(scored)
        for row in news:
            decoded = _decode_row(row)
            scored = _score_opportunity("news", decoded)
            if scored:
                candidates.append(scored)

        generated_at = utc_now()
        candidates.sort(key=lambda item: (item["score"], item.get("published_at") or ""), reverse=True)
        with self.connect() as conn:
            conn.execute("DELETE FROM business_opportunities")
            for item in candidates:
                record_key = f"{item['source_record_type']}:{item['source_record_id']}"
                opportunity_id = hashlib.sha256(record_key.encode("utf-8")).hexdigest()
                conn.execute(
                    """INSERT INTO business_opportunities
                    (id, source_record_type, source_record_id, source_id, opportunity_type, title,
                     summary, source_url, provider, score, strategic_fit_score, commercial_signal_score,
                     freshness_score, data_readiness_score, rationale, recommended_action,
                     matched_keywords, published_at, generated_at, confidence_score, evidence_completeness,
                     buyer, budget_amount, budget_currency, deadline, region)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                    (
                        opportunity_id, item["source_record_type"], item["source_record_id"], item["source_id"],
                        item["opportunity_type"], item["title"], item["summary"], item["source_url"],
                        item["provider"], item["score"], item["strategic_fit_score"],
                        item["commercial_signal_score"], item["freshness_score"], item["data_readiness_score"],
                        item["rationale"], item["recommended_action"], _json(item["matched_keywords"]),
                        item.get("published_at"), generated_at, item["confidence_score"], item["evidence_completeness"],
                        item.get("buyer"), item.get("budget_amount"), item.get("budget_currency"),
                        item.get("deadline"), item.get("region"),
                    ),
                )
            conn.commit()
        return {
            "generated_at": generated_at,
            "candidates": len(candidates),
            "top_score": candidates[0]["score"] if candidates else 0,
            "types": _count_values(item["opportunity_type"] for item in candidates),
        }

    def query_opportunities(
        self,
        opportunity_type: str | None = None,
        min_score: float = 0,
        limit: int = 100,
        offset: int = 0,
        dimension: str = "overall",
        keywords: list[str] | None = None,
        intent: dict | None = None,
        include_raw: bool = False,
    ) -> dict:
        where = ["o.score >= ?"]
        params: list[Any] = [float(min_score)]
        if opportunity_type:
            where.append("o.opportunity_type = ?")
            params.append(opportunity_type)
        intent = intent or {}
        types = [
            value for value in intent.get("opportunity_types", [])
            if value in {"buyer_signal", "benchmark_product", "policy_window", "industry_signal"}
        ]
        if types:
            where.append(f"o.opportunity_type IN ({','.join('?' for _ in types)})")
            params.extend(types)
        regions = [str(value).strip() for value in intent.get("regions", []) if str(value).strip()]
        if regions:
            where.append("(" + " OR ".join("o.region LIKE ?" for _ in regions) + ")")
            params.extend([f"%{value}%" for value in regions])
        min_budget = intent.get("min_budget")
        if isinstance(min_budget, (int, float)) and min_budget > 0:
            where.append("COALESCE(o.budget_amount,0) >= ?")
            params.append(float(min_budget))
        with self.connect() as conn:
            rows = conn.execute(
                f"""SELECT o.*, s.name AS source_name, s.authority, s.scope
                    FROM business_opportunities o JOIN intel_sources s ON s.source_id=o.source_id
                    WHERE {' AND '.join(where)}""",
                params,
            ).fetchall()
        terms = [
            str(value).strip().casefold()
            for value in (keywords or [])
            if str(value).strip()
        ][:12]
        exclude_terms = [
            str(value).strip().casefold()
            for value in intent.get("exclude_keywords", [])
            if str(value).strip()
        ][:10]
        ranked = []
        for row in rows:
            item = dict(row)
            item["matched_keywords"] = json.loads(item.get("matched_keywords") or "[]")
            if not include_raw and not _opportunity_is_actionable(item):
                continue
            searchable = " ".join([
                str(item.get("title") or ""),
                str(item.get("summary") or ""),
                str(item.get("buyer") or ""),
                str(item.get("provider") or ""),
                " ".join(item["matched_keywords"]),
            ]).casefold()
            if exclude_terms and any(term in searchable for term in exclude_terms):
                continue
            semantic_score = _opportunity_semantic_score(item, terms)
            if terms and semantic_score <= 0:
                continue
            deadline_days = intent.get("deadline_days")
            if isinstance(deadline_days, (int, float)) and deadline_days >= 0:
                remaining = _deadline_days(item.get("deadline"))
                if remaining is None or remaining > float(deadline_days):
                    continue
            item["summary"] = _clean_opportunity_summary(
                item.get("summary"), item.get("title")
            )
            item["semantic_score"] = round(semantic_score, 1)
            item["rank_score"] = round(
                _opportunity_dimension_score(item, dimension, semantic_score), 1
            )
            ranked.append(item)
        ranked.sort(
            key=lambda item: (
                item["rank_score"],
                item.get("score") or 0,
                item.get("published_at") or "",
            ),
            reverse=True,
        )
        total = len(ranked)
        safe_limit = min(max(int(limit), 1), 100)
        safe_offset = max(int(offset), 0)
        data = ranked[safe_offset:safe_offset + safe_limit]
        return {
            "total": total,
            "offset": safe_offset,
            "limit": safe_limit,
            "dimension": dimension,
            "include_raw": bool(include_raw),
            "dimensions": OPPORTUNITY_DIMENSIONS,
            "data": data,
            "generated_at": data[0]["generated_at"] if data else None,
        }

    def search_opportunities(
        self,
        query: str,
        dimension: str = "overall",
        limit: int = 100,
        offset: int = 0,
        use_ai: bool = True,
        include_raw: bool = False,
    ) -> dict:
        text = str(query or "").strip()[:500]
        if not text:
            return self.query_opportunities(
                dimension=dimension, limit=limit, offset=offset,
                include_raw=include_raw,
            )
        cache_key = re.sub(r"\s+", " ", text.casefold())
        cached = self._opportunity_intent_cache.get(cache_key)
        if cached:
            intent = dict(cached["intent"])
            ai_meta = dict(cached["ai"])
            ai_meta["cache_hit"] = True
        else:
            intent = _fallback_opportunity_intent(text)
            ai_meta = {
                "used": False,
                "status": "deterministic_fallback",
                "model": None,
                "cache_hit": False,
            }
            if use_ai:
                try:
                    from agent.chat_service import get_chat_service
                    parsed, model = get_chat_service().interpret_opportunity_search(text)
                    if parsed.get("keywords"):
                        intent.update({
                            key: value for key, value in parsed.items()
                            if value not in (None, "", [])
                        })
                        ai_meta.update({
                            "used": True,
                            "status": "parsed",
                            "model": model,
                        })
                except Exception as exc:
                    ai_meta["error"] = str(exc)[:160]
            self._opportunity_intent_cache[cache_key] = {
                "intent": dict(intent),
                "ai": dict(ai_meta),
            }
            if len(self._opportunity_intent_cache) > 100:
                self._opportunity_intent_cache.pop(next(iter(self._opportunity_intent_cache)))
        selected_dimension = (
            dimension if dimension in OPPORTUNITY_DIMENSIONS
            else str(intent.get("recommended_dimension") or "overall")
        )
        result = self.query_opportunities(
            dimension=selected_dimension,
            keywords=intent.get("keywords") or [],
            intent=intent,
            limit=limit,
            offset=offset,
            include_raw=include_raw,
        )
        result.update({
            "query": text,
            "intent": intent,
            "ai": ai_meta,
        })
        return result

    def create_lead_from_opportunity(self, opportunity_id: str, owner: str = "") -> dict:
        with self.connect() as conn:
            opportunity = conn.execute("SELECT * FROM business_opportunities WHERE id=?", (opportunity_id,)).fetchone()
        if not opportunity:
            raise KeyError("opportunity not found")
        row = dict(opportunity)
        return self.create_lead({
            "opportunity_id": opportunity_id, "title": row["title"],
            "buyer": row.get("buyer") or row.get("provider") or "", "provider": row.get("provider") or "",
            "source_url": row.get("source_url") or "", "source_id": row.get("source_id"),
            "priority": "high" if row.get("score", 0) >= 75 else "medium", "owner": owner,
            "budget_amount": row.get("budget_amount"), "budget_currency": row.get("budget_currency") or "CNY",
            "deadline": row.get("deadline"), "region": row.get("region"),
            "next_action": row.get("recommended_action") or "核验采购文件并联系采购方",
            "tags": [row.get("opportunity_type"), "医疗商机"],
        })

    def create_lead_from_catalog(self, catalog_item_id: str, owner: str = "") -> dict:
        with self.connect() as conn:
            row = conn.execute(
                """SELECT c.*,s.name AS source_name,s.config_json AS source_config_json
                   FROM catalog_items c JOIN intel_sources s ON s.source_id=c.source_id
                   WHERE c.id=?""",
                (catalog_item_id,),
            ).fetchone()
            provider_rows = conn.execute(
                "SELECT * FROM provider_contacts WHERE active=1"
            ).fetchall()
        if not row:
            raise KeyError("catalog item not found")
        item = _decode_row(row)
        provider_map = {
            _provider_key(provider["provider_name"]): dict(provider)
            for provider in provider_rows
        }
        provider_contact = provider_map.get(_provider_key(item.get("provider")), {})
        contact = compact_public_contact(
            item.get("metadata") or {},
            item.get("source_config") or {},
            item.get("url") or "",
            provider_contact,
        )
        primary_type = contact.get("primary_type") or "none"
        primary_labels = {
            "seller": "商品供应方公开联系",
            "exchange": "交易所业务咨询（非卖家直线）",
            "enterprise": "企业/机构公开总机（非商品负责人）",
            "none": "暂无公开联系",
        }
        evidence_url = contact.get("source_url") or item.get("url") or ""
        script = (
            f"您好，我们正在评估贵平台挂牌的《{item['title']}》。"
            "请确认当前是否仍在架，并提供计价单位、有效样本/病例数量、"
            "数据字段与标注范围、授权用途、交付方式、含税报价及报价有效期。"
        )
        notes = "\n".join(filter(None, [
            f"联系口径：{primary_labels.get(primary_type, primary_type)}",
            f"商品证据页：{item.get('url') or ''}",
            f"联系证据页：{evidence_url}",
            f"建议咨询话术：{script}",
            (
                f"企业公开联系：{provider_contact.get('contact_phone') or provider_contact.get('contact_email')}"
                "（非商品负责人）"
            ) if provider_contact else "",
        ]))
        return self.create_lead({
            "catalog_item_id": catalog_item_id,
            "title": f"询价：{item['title']}",
            "buyer": item.get("provider") or "",
            "provider": item.get("provider") or "",
            "source_url": item.get("url") or "",
            "source_id": item.get("source_id"),
            "priority": "high",
            "owner": owner,
            "contact_name": contact.get("name") or primary_labels.get(primary_type, ""),
            "contact_phone": contact.get("phone") or "",
            "contact_email": contact.get("email") or "",
            "region": item.get("region") or "CN",
            "next_action": "按咨询话术核验在架状态、报价单位、有效例数与授权范围",
            "notes": notes,
            "tags": ["数据集询价", "交易所挂牌", primary_type],
        })

    def create_lead(self, payload: dict) -> dict:
        if not str(payload.get("title") or "").strip():
            raise ValueError("title is required")
        now, lead_id = utc_now(), uuid.uuid4().hex
        fields = {
            "opportunity_id": payload.get("opportunity_id"),
            "catalog_item_id": payload.get("catalog_item_id"),
            "title": _clean(payload.get("title"), 500),
            "buyer": _clean(payload.get("buyer"), 500), "provider": _clean(payload.get("provider"), 500),
            "source_url": _clean(payload.get("source_url"), 2000), "source_id": payload.get("source_id"),
            "status": payload.get("status") or "new", "priority": payload.get("priority") or "medium",
            "owner": _clean(payload.get("owner"), 200), "contact_name": _clean(payload.get("contact_name"), 200),
            "contact_phone": _clean(payload.get("contact_phone"), 100), "contact_email": _clean(payload.get("contact_email"), 300),
            "budget_amount": payload.get("budget_amount"), "budget_currency": payload.get("budget_currency") or "CNY",
            "deadline": payload.get("deadline"), "region": _clean(payload.get("region"), 100),
            "next_action": _clean(payload.get("next_action"), 2000), "next_action_at": payload.get("next_action_at"),
            "notes": _clean(payload.get("notes"), 10000), "tags_json": _json([x for x in (payload.get("tags") or []) if x]),
        }
        if fields["status"] not in {"new", "qualified", "contacted", "proposal", "won", "lost", "paused"}:
            raise ValueError("invalid status")
        if fields["priority"] not in {"low", "medium", "high", "urgent"}:
            raise ValueError("invalid priority")
        with self.connect() as conn:
            if fields["opportunity_id"]:
                existing = conn.execute("SELECT lead_id FROM crm_leads WHERE opportunity_id=?", (fields["opportunity_id"],)).fetchone()
                if existing:
                    return self.get_lead(existing["lead_id"])
            if fields["catalog_item_id"]:
                existing = conn.execute(
                    "SELECT lead_id FROM crm_leads WHERE catalog_item_id=?",
                    (fields["catalog_item_id"],),
                ).fetchone()
                if existing:
                    return self.get_lead(existing["lead_id"])
            columns = ",".join(fields)
            placeholders = ",".join("?" for _ in fields)
            conn.execute(
                f"INSERT INTO crm_leads (lead_id,{columns},created_at,updated_at) VALUES (?,{placeholders},?,?)",
                (lead_id, *fields.values(), now, now),
            )
            conn.execute(
                "INSERT INTO crm_activities (activity_id,lead_id,activity_type,content,actor,created_at) VALUES (?,?,'created',?,?,?)",
                (uuid.uuid4().hex, lead_id, "线索已建立", fields["owner"], now),
            )
            conn.commit()
        return self.get_lead(lead_id)

    def get_lead(self, lead_id: str) -> dict:
        with self.connect() as conn:
            row = conn.execute("SELECT * FROM crm_leads WHERE lead_id=?", (lead_id,)).fetchone()
        if not row:
            raise KeyError("lead not found")
        item = dict(row)
        item["tags"] = json.loads(item.pop("tags_json") or "[]")
        return item

    def list_leads(self, status: str | None = None, owner: str | None = None, keyword: str | None = None) -> dict:
        where, params = ["1=1"], []
        if status:
            where.append("status=?"); params.append(status)
        if owner:
            where.append("owner=?"); params.append(owner)
        if keyword:
            where.append("(title LIKE ? OR buyer LIKE ? OR notes LIKE ?)"); params.extend([f"%{keyword}%"] * 3)
        with self.connect() as conn:
            rows = conn.execute(
                f"SELECT * FROM crm_leads WHERE {' AND '.join(where)} ORDER BY CASE priority WHEN 'urgent' THEN 0 WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END, COALESCE(next_action_at,'9999') ASC, updated_at DESC",
                params,
            ).fetchall()
        data = []
        for row in rows:
            item = dict(row); item["tags"] = json.loads(item.pop("tags_json") or "[]"); data.append(item)
        return {"total": len(data), "data": data, "stats": _count_values(item["status"] for item in data)}

    def update_lead(self, lead_id: str, payload: dict, actor: str = "") -> dict:
        allowed = {"title", "buyer", "provider", "status", "priority", "owner", "contact_name", "contact_phone",
                   "contact_email", "budget_amount", "budget_currency", "deadline", "region", "next_action",
                   "next_action_at", "notes", "source_url"}
        changes = {key: value for key, value in payload.items() if key in allowed}
        if "tags" in payload:
            changes["tags_json"] = _json(payload.get("tags") or [])
        if not changes:
            return self.get_lead(lead_id)
        before = self.get_lead(lead_id)
        changes["updated_at"] = utc_now()
        with self.connect() as conn:
            result = conn.execute(
                f"UPDATE crm_leads SET {','.join(f'{key}=?' for key in changes)} WHERE lead_id=?",
                (*changes.values(), lead_id),
            )
            if not result.rowcount:
                raise KeyError("lead not found")
            summary = "；".join(f"{key}: {before.get(key)} → {value}" for key, value in changes.items() if key != "updated_at")
            conn.execute(
                "INSERT INTO crm_activities (activity_id,lead_id,activity_type,content,actor,created_at) VALUES (?,?,'updated',?,?,?)",
                (uuid.uuid4().hex, lead_id, summary[:4000], actor, changes["updated_at"]),
            )
            conn.commit()
        return self.get_lead(lead_id)

    def add_lead_activity(self, lead_id: str, activity_type: str, content: str, actor: str = "", next_action_at: str | None = None) -> dict:
        self.get_lead(lead_id)
        activity_id, now = uuid.uuid4().hex, utc_now()
        with self.connect() as conn:
            conn.execute(
                "INSERT INTO crm_activities (activity_id,lead_id,activity_type,content,actor,next_action_at,created_at) VALUES (?,?,?,?,?,?,?)",
                (activity_id, lead_id, activity_type or "note", _clean(content, 4000), _clean(actor, 200), next_action_at, now),
            )
            if next_action_at:
                conn.execute("UPDATE crm_leads SET next_action_at=?,updated_at=? WHERE lead_id=?", (next_action_at, now, lead_id))
            conn.commit()
        return {"activity_id": activity_id, "lead_id": lead_id, "created_at": now}

    def list_lead_activities(self, lead_id: str) -> list[dict]:
        with self.connect() as conn:
            return [dict(row) for row in conn.execute("SELECT * FROM crm_activities WHERE lead_id=? ORDER BY created_at DESC", (lead_id,)).fetchall()]

    def add_price_observation(self, lead_id: str, payload: dict) -> dict:
        lead = self.get_lead(lead_id)
        observation_type = str(payload.get("observation_type") or "inquiry_quote")
        if observation_type not in {"inquiry_quote", "counter_offer", "transaction"}:
            raise ValueError("invalid observation_type")
        unit = str(payload.get("unit") or "").strip()
        if unit not in {
            "case", "patient", "record", "image", "study", "slide",
            "dataset", "specialty", "year", "api_call", "hour",
        }:
            raise ValueError("invalid unit")
        try:
            price_amount = float(payload.get("price_amount"))
            quantity = float(payload.get("quantity"))
        except (TypeError, ValueError) as exc:
            raise ValueError("price_amount and quantity must be numbers") from exc
        if price_amount <= 0 or quantity <= 0:
            raise ValueError("price_amount and quantity must be greater than zero")
        unit_price = round(price_amount / quantity, 6)
        quote_date = str(payload.get("quote_date") or datetime.now().date().isoformat())
        verification_status = str(
            payload.get("verification_status") or "partially_verified"
        )
        if verification_status not in {"unverified", "partially_verified", "verified"}:
            raise ValueError("invalid verification_status")
        benchmark_eligible = verification_status in {"partially_verified", "verified"}
        now, observation_id = utc_now(), uuid.uuid4().hex
        fields = {
            "lead_id": lead_id,
            "catalog_item_id": lead.get("catalog_item_id"),
            "observation_type": observation_type,
            "counterparty": _clean(payload.get("counterparty") or lead.get("provider") or lead.get("buyer"), 500),
            "price_amount": price_amount,
            "currency": _clean(payload.get("currency") or "CNY", 10),
            "quantity": quantity,
            "unit": unit,
            "unit_price": unit_price,
            "quote_date": quote_date,
            "valid_until": payload.get("valid_until"),
            "tax_included": None if payload.get("tax_included") is None else int(bool(payload.get("tax_included"))),
            "annotation_included": None if payload.get("annotation_included") is None else int(bool(payload.get("annotation_included"))),
            "license_scope": _clean(payload.get("license_scope"), 2000),
            "evidence_url": _clean(payload.get("evidence_url") or lead.get("source_url"), 2000),
            "notes": _clean(payload.get("notes"), 5000),
            "verification_status": verification_status,
            "benchmark_eligible": int(benchmark_eligible),
        }
        columns = ",".join(fields)
        with self.connect() as conn:
            conn.execute(
                f"""INSERT INTO crm_price_observations
                    (observation_id,{columns},created_at,updated_at)
                    VALUES (?,{','.join('?' for _ in fields)},?,?)""",
                (observation_id, *fields.values(), now, now),
            )
            conn.execute(
                """INSERT INTO crm_activities
                   (activity_id,lead_id,activity_type,content,actor,created_at)
                   VALUES (?,?,'price_observation',?,?,?)""",
                (
                    uuid.uuid4().hex,
                    lead_id,
                    f"记录{observation_type}：{price_amount:g} {fields['currency']} / "
                    f"{quantity:g} {unit} = {unit_price:g} {fields['currency']}/{unit}",
                    _clean(payload.get("actor"), 200),
                    now,
                ),
            )
            conn.commit()

        from pricing import get_price_intelligence_service
        evidence = get_price_intelligence_service(self.db_path).add_evidence({
            "evidence_id": f"crm:{observation_id}",
            "canonical_deal_key": f"crm:{lead_id}:{quote_date}:{observation_type}",
            "title": lead["title"],
            "data_category": "medical_dataset",
            "license_scope": fields["license_scope"],
            "region": lead.get("region") or "CN",
            "claim_type": "transaction" if observation_type == "transaction" else "quote",
            "price_amount": price_amount,
            "currency": fields["currency"],
            "quantity": quantity,
            "unit": unit,
            "unit_price": unit_price,
            "price_raw": str(price_amount),
            "quantity_raw": str(quantity),
            "derivation_note": "CRM 实际询价记录：unit_price = price_amount / quantity",
            "source_id": f"crm:{lead_id}",
            "source_name": f"内部询价 · {fields['counterparty'] or '待核验对手方'}",
            "source_url": fields["evidence_url"] or f"internal://crm/{observation_id}",
            "source_authority": "internal_quote",
            "published_at": quote_date,
            "captured_at": now,
            "date_confidence": "declared",
            "evidence_score": 78 if observation_type == "transaction" else 68,
            "verification_status": verification_status,
            "benchmark_eligible": benchmark_eligible,
            "exclusion_reason": "" if benchmark_eligible else "询价记录尚未完成证据核验。",
            "is_public": False,
            "metadata": {
                "origin": "crm_price_observations",
                "lead_id": lead_id,
                "observation_id": observation_id,
                "tax_included": fields["tax_included"],
                "annotation_included": fields["annotation_included"],
                "notes": fields["notes"],
            },
        })
        with self.connect() as conn:
            conn.execute(
                "UPDATE crm_price_observations SET price_evidence_id=?,updated_at=? WHERE observation_id=?",
                (evidence["evidence_id"], utc_now(), observation_id),
            )
            conn.commit()
        return self.get_price_observation(observation_id)

    def get_price_observation(self, observation_id: str) -> dict:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM crm_price_observations WHERE observation_id=?",
                (observation_id,),
            ).fetchone()
        if not row:
            raise KeyError("price observation not found")
        item = dict(row)
        for field in ("tax_included", "annotation_included", "benchmark_eligible"):
            item[field] = None if item[field] is None else bool(item[field])
        return item

    def list_price_observations(
        self, lead_id: str | None = None, limit: int = 200,
    ) -> dict:
        sql, params = (
            """SELECT p.*,l.title AS lead_title,l.provider
               FROM crm_price_observations p
               JOIN crm_leads l ON l.lead_id=p.lead_id""",
            [],
        )
        if lead_id:
            sql += " WHERE p.lead_id=?"
            params.append(lead_id)
        sql += " ORDER BY p.quote_date DESC,p.created_at DESC LIMIT ?"
        params.append(max(1, min(int(limit), 500)))
        with self.connect() as conn:
            rows = [dict(row) for row in conn.execute(sql, params).fetchall()]
        for item in rows:
            for field in ("tax_included", "annotation_included", "benchmark_eligible"):
                item[field] = None if item[field] is None else bool(item[field])
        return {"total": len(rows), "data": rows}

    def overview(self) -> dict:
        with self.connect() as conn:
            source_counts = dict(conn.execute("SELECT kind, COUNT(*) FROM intel_sources WHERE enabled=1 GROUP BY kind").fetchall())
            catalog_raw_count = conn.execute("SELECT COUNT(*) FROM catalog_items").fetchone()[0]
            catalog_count = conn.execute(
                f"SELECT COUNT(*) FROM catalog_items c WHERE ({CATALOG_USABLE_SQL})"
            ).fetchone()[0]
            news_count = conn.execute("SELECT COUNT(*) FROM news_articles").fetchone()[0]
            news_24h = conn.execute(
                "SELECT COUNT(*) FROM news_articles WHERE COALESCE(published_at, captured_at) >= ?",
                ((datetime.now(timezone.utc) - timedelta(hours=24)).isoformat(),),
            ).fetchone()[0]
            open_alerts = conn.execute("SELECT COUNT(*) FROM intel_alerts WHERE status='open'").fetchone()[0]
            successful_runs = conn.execute("SELECT COUNT(*) FROM intel_source_runs WHERE status IN ('success','empty')").fetchone()[0]
            failed_runs = conn.execute("SELECT COUNT(*) FROM intel_source_runs WHERE status='failed'").fetchone()[0]
            snapshot_count = conn.execute("SELECT COUNT(*) FROM source_snapshots").fetchone()[0]
            opportunity_count = conn.execute("SELECT COUNT(*) FROM business_opportunities").fetchone()[0]
        freshness = self.check_freshness()
        return {
            "sources": source_counts,
            "catalog_items": catalog_count,
            "catalog_items_raw": catalog_raw_count,
            "catalog_items_quarantined": max(0, catalog_raw_count - catalog_count),
            "news_articles": news_count,
            "news_last_24h": news_24h,
            "open_alerts": open_alerts,
            "successful_runs": successful_runs,
            "failed_runs": failed_runs,
            "snapshots": snapshot_count,
            "business_opportunities": opportunity_count,
            "fresh_sources": sum(1 for item in freshness if item["status"] == "fresh"),
            "stale_sources": sum(1 for item in freshness if item["status"] == "stale"),
            "never_run_sources": sum(1 for item in freshness if item["status"] == "never"),
            "generated_at": utc_now(),
        }

    def briefing(self, hours: int = 72) -> dict:
        news_result = self.query_news(hours=hours, page_size=100)
        news = news_result["data"]
        signal_keywords = {
            "政策监管": ["政策", "监管", "国家数据局", "regulation", "policy"],
            "医疗数据": ["医疗", "医学", "health data", "medical", "hospital"],
            "可信计算": ["TEE", "隐私计算", "可信数据", "trusted data", "confidential computing"],
            "市场交易": ["交易所", "数据产品", "定价", "marketplace", "data exchange", "pricing"],
            "AI数据集": ["数据集", "dataset", "training data", "人工智能", "AI"],
        }
        signals = []
        for name, keywords in signal_keywords.items():
            matches = [
                item for item in news
                if any(
                    _contains_signal_keyword(
                        item.get("title", "") + " " + item.get("summary", ""),
                        keyword,
                    )
                    for keyword in keywords
                )
            ]
            signals.append({"name": name, "count": len(matches), "examples": matches[:3]})
        alerts = self.list_alerts(status="open", limit=20)
        recommendations = []
        critical = [item for item in alerts if item["severity"] == "critical"]
        if critical:
            recommendations.append(f"优先处理 {len(critical)} 个关键采集告警，避免基于断流数据作出商务判断。")
        if any(signal["name"] == "政策监管" and signal["count"] for signal in signals):
            recommendations.append("将最新政策条目加入医院数据产品合规清单，并核对授权运营、用途限制和交付边界。")
        if any(signal["name"] == "市场交易" and signal["count"] for signal in signals):
            recommendations.append("对近期数据产品与交易案例做价格、授权方式和购买方场景三维对标。")
        recommendations.append("咨询结论应绑定来源链接、抓取时间和原始快照；未验证的信息不进入正式报价。")
        return {
            "period_hours": hours,
            "news_count": news_result["total"],
            "analyzed_news_count": len(news),
            "signals": signals,
            "recommendations": recommendations,
            "latest": news[:20],
            "open_alerts": alerts,
            "generated_at": utc_now(),
        }


def _contains_signal_keyword(text: str, keyword: str) -> bool:
    """Match short Latin keywords as complete terms so AI does not match AIDS."""
    haystack = str(text or "")
    needle = str(keyword or "").strip()
    if not needle:
        return False
    if needle.isascii():
        return re.search(
            rf"(?<![A-Za-z0-9]){re.escape(needle)}(?![A-Za-z0-9])",
            haystack,
            flags=re.IGNORECASE,
        ) is not None
    return needle.casefold() in haystack.casefold()


MEDICAL_KEYWORDS = [
    "医疗", "医学", "医院", "健康", "临床", "患者", "诊疗", "医药", "药品", "器械", "疾控",
    "影像", "DICOM", "CT", "MRI", "内镜", "消化", "骨科", "泌尿", "肿瘤", "放疗", "射波刀",
    "病理", "病历", "检验", "随访", "health", "medical", "clinical", "hospital", "patient",
]

INDUSTRY_NEWS_THEMES = {
    "交易市场": [
        "数据交易所", "数据交易", "数据市场", "数据产品", "数据商品", "挂牌", "上架",
        "data exchange", "data marketplace", "data broker", "data product",
    ],
    "定价与资产化": [
        "数据定价", "数据估值", "数据资产", "数据入表", "数据资本化", "数据收益",
        "data pricing", "data valuation", "data asset", "data monetization",
    ],
    "流通与合规": [
        "数据流通", "授权运营", "公共数据", "数据确权", "数据授权", "数据跨境",
        "数据治理", "data licensing", "data sharing", "data governance", "cross-border data",
    ],
    "可信技术": [
        "可信数据空间", "数据空间", "隐私计算", "联邦学习", "数据沙箱", "数据清洁室",
        "trusted data space", "data clean room", "privacy-enhancing", "confidential computing",
    ],
    "AI数据供给": [
        "高质量数据集", "训练数据", "数据标注", "合成数据", "多模态数据", "语料",
        "training data", "synthetic data", "data annotation", "dataset", "benchmark data",
    ],
    "采购与合作": [
        "采购", "招标", "中标", "签约", "合作", "成交", "交易案例", "需求发布",
        "procurement", "tender", "partnership", "deal", "launch",
    ],
}

INDUSTRY_CORE_TERMS = [
    "数据交易", "数据要素", "数据市场", "数据产品", "数据资产", "数据定价", "数据估值",
    "数据入表", "数据流通", "数据授权", "授权运营", "公共数据", "数据跨境",
    "可信数据", "数据空间", "隐私计算", "联邦学习", "数据沙箱", "数据清洁室",
    "高质量数据集", "训练数据", "数据标注", "合成数据", "多模态数据",
    "data exchange", "data marketplace", "data product", "data asset", "data pricing",
    "data valuation", "data monetization", "data licensing", "data sharing",
    "data governance", "data clean room", "trusted data space", "training data",
    "synthetic data", "data annotation", "medical dataset",
]


def _classify_industry_news(row: dict) -> tuple[str | None, list[str]]:
    text = " ".join([
        str(row.get("title") or ""),
        str(row.get("summary") or ""),
        str(row.get("tags") or ""),
    ]).casefold()
    if not any(term.casefold() in text for term in INDUSTRY_CORE_TERMS):
        return None, []
    best_theme = None
    best_terms: list[str] = []
    for theme, terms in INDUSTRY_NEWS_THEMES.items():
        matched = [term for term in terms if term.casefold() in text]
        if len(matched) > len(best_terms):
            best_theme, best_terms = theme, matched
    return best_theme, best_terms


def _fallback_news_takeaway(row: dict, theme: str) -> str:
    raw = re.sub(r"\s+", " ", str(row.get("summary") or "")).strip()
    if raw:
        sentence = re.split(r"(?<=[。！？.!?])\s*", raw)[0].strip()
        if sentence:
            return f"{theme}：{sentence[:72]}"
    title = re.sub(r"\s+", " ", str(row.get("title") or "")).strip()
    return f"{theme}：{title[:72]}"


COMMERCIAL_KEYWORDS = [
    "采购", "需求", "合作", "交易", "挂牌", "登记", "授权", "价格", "面议", "产品", "市场",
    "保险", "药企", "器械", "科研", "模型训练", "数据集", "数据服务", "DRG", "DIP",
    "procurement", "marketplace", "partnership", "license", "pricing", "dataset", "product",
]
POLICY_KEYWORDS = ["政策", "办法", "条例", "监管", "试点", "规划", "标准", "指南", "国家数据局", "policy", "regulation", "guideline"]
TRUST_KEYWORDS = ["可信数据空间", "隐私计算", "TEE", "脱敏", "国密", "合规", "安全", "privacy", "trusted data", "confidential computing"]

OPPORTUNITY_DIMENSIONS = {
    "overall": {"label": "综合商务价值", "description": "医疗匹配、商务信号、时效、证据和可执行性综合排序"},
    "buyer": {"label": "真实采购与买方", "description": "优先采购公告、明确买方、预算和截止日期"},
    "urgent": {"label": "近期最紧迫", "description": "优先临近截止且仍具执行窗口的项目"},
    "budget": {"label": "预算规模", "description": "优先公开预算较大且证据完整的机会"},
    "medical_fit": {"label": "医疗数据匹配", "description": "优先医疗数据、影像、病理、AI和数字化场景"},
    "data_trade": {"label": "数据交易与合作", "description": "优先挂牌产品、授权流通、数据空间和合作信号"},
    "evidence": {"label": "证据可信", "description": "优先来源权威、详情可达、字段完整的机会"},
    "freshness": {"label": "最新上新", "description": "优先近期发布且时间字段可信的机会"},
}

OPPORTUNITY_FOCUS_TERMS = (
    "数据", "数据集", "数据库", "数据产品", "信息化", "数字化", "系统", "平台",
    "软件", "人工智能", "AI", "影像", "CT", "MRI", "病理", "检验", "诊断",
    "临床", "医疗设备", "医用设备", "器械", "耗材", "模型", "算法", "接口",
    "网络安全", "隐私计算", "可信数据", "SPD", "DRG", "DIP", "大模型",
)
OPPORTUNITY_NOISE_TERMS = (
    "防水工程", "保洁服务", "物业服务", "食堂", "被服洗涤", "安保服务",
    "消防改造", "电梯维保", "停车场", "屋面工程", "绿化养护", "零星维修",
)


def _opportunity_is_actionable(item: dict) -> bool:
    title = str(item.get("title") or "")
    lowered = title.casefold()
    if any(term.casefold() in lowered for term in OPPORTUNITY_NOISE_TERMS):
        # Government pages often prepend “公共资源交易平台”, which must not
        # turn an otherwise unrelated cleaning/property tender into a data
        # opportunity merely because the generic word “平台” is present.
        return False
    if item.get("opportunity_type") == "buyer_signal":
        return any(term.casefold() in lowered for term in OPPORTUNITY_FOCUS_TERMS)
    return bool(title and item.get("source_url"))


def _deadline_days(value: Any) -> float | None:
    if not value:
        return None
    text = str(value)
    match = re.search(r"(20\d{2})[-年/.](\d{1,2})[-月/.](\d{1,2})", text)
    if not match:
        return None
    try:
        deadline = datetime(
            int(match.group(1)), int(match.group(2)), int(match.group(3)),
            tzinfo=timezone.utc,
        )
    except ValueError:
        return None
    return (deadline - datetime.now(timezone.utc)).total_seconds() / 86400


def _opportunity_semantic_score(item: dict, terms: list[str]) -> float:
    if not terms:
        return 0.0
    fields = {
        "title": str(item.get("title") or "").casefold(),
        "party": " ".join([
            str(item.get("buyer") or ""), str(item.get("provider") or ""),
        ]).casefold(),
        "keywords": " ".join(item.get("matched_keywords") or []).casefold(),
        "summary": str(item.get("summary") or "").casefold(),
    }
    score = 0.0
    for term in terms:
        if term in fields["title"]:
            score += 12
        elif term in fields["party"]:
            score += 8
        elif term in fields["keywords"]:
            score += 6
        elif term in fields["summary"]:
            score += 3
    return min(100.0, score)


def _opportunity_dimension_score(
    item: dict, dimension: str, semantic_score: float = 0.0,
) -> float:
    strategic = float(item.get("strategic_fit_score") or 0)
    commercial = float(item.get("commercial_signal_score") or 0)
    freshness = float(item.get("freshness_score") or 0)
    readiness = float(item.get("data_readiness_score") or 0)
    confidence = float(item.get("confidence_score") or 0)
    completeness = float(item.get("evidence_completeness") or 0)
    budget = float(item.get("budget_amount") or 0)
    budget_score = min(100.0, max(0.0, math.log10(max(1.0, budget)) - 3) * 20)
    remaining = _deadline_days(item.get("deadline"))
    urgency = 0.0
    if remaining is not None:
        if remaining < 0:
            urgency = -30.0
        elif remaining <= 3:
            urgency = 100.0
        elif remaining <= 7:
            urgency = 88.0
        elif remaining <= 14:
            urgency = 74.0
        elif remaining <= 30:
            urgency = 55.0
        else:
            urgency = 25.0
    buyer_bonus = 100.0 if item.get("opportunity_type") == "buyer_signal" else 0.0
    trade_bonus = 100.0 if item.get("opportunity_type") == "benchmark_product" else 0.0
    scores = {
        "overall": float(item.get("score") or 0) * .65 + confidence * .2 + semantic_score * .15,
        "buyer": buyer_bonus * .3 + commercial / 30 * 30 + confidence * .2 + (10 if budget else 0) + (10 if remaining is not None else 0),
        "urgent": urgency * .55 + freshness / 20 * 25 + buyer_bonus * .15 + confidence * .05,
        "budget": budget_score * .7 + confidence * .2 + buyer_bonus * .1,
        "medical_fit": strategic / 35 * 65 + readiness / 15 * 20 + semantic_score * .15,
        "data_trade": trade_bonus * .25 + commercial / 30 * 35 + strategic / 35 * 20 + confidence * .2,
        "evidence": confidence * .5 + completeness * .35 + (15 if item.get("source_url") else 0),
        "freshness": freshness / 20 * 70 + confidence * .2 + semantic_score * .1,
    }
    return max(0.0, min(100.0, scores.get(dimension, scores["overall"])))


def _clean_opportunity_summary(value: Any, title: Any) -> str:
    text = re.sub(r"\s+", " ", str(value or "")).strip()
    title_text = re.sub(r"\s+", " ", str(title or "")).strip()
    if not text:
        return ""
    if title_text and title_text in text:
        start = text.find(title_text)
        text = text[start + len(title_text):].lstrip(" ：:-")
    for marker in ("服务投诉", "当前位置：", "首页 政采法规", "【打印】"):
        text = text.replace(marker, " ")
    text = re.sub(r"\s+", " ", text).strip()
    return text[:600]


def _fallback_opportunity_intent(query: str) -> dict:
    parsed = parse_discovery_query(query)
    terms = list(parsed.get("expanded_terms") or [])
    lowered = query.casefold()
    for term in (*OPPORTUNITY_FOCUS_TERMS, *COMMERCIAL_KEYWORDS, *TRUST_KEYWORDS):
        if term.casefold() in lowered and term not in terms:
            terms.append(term)
    dimension = "overall"
    if any(term in query for term in ("预算", "金额", "大项目")):
        dimension = "budget"
    elif any(term in query for term in ("截止", "紧急", "马上", "近期")):
        dimension = "urgent"
    elif any(term in query for term in ("采购", "买方", "招标", "需求")):
        dimension = "buyer"
    elif any(term in query for term in ("可信", "证据", "官方")):
        dimension = "evidence"
    return {
        "subject": query,
        "keywords": terms[:10] or [query],
        "exclude_keywords": [],
        "opportunity_types": [],
        "regions": [],
        "min_budget": None,
        "deadline_days": None,
        "recommended_dimension": dimension,
    }


def _record_evidence(source: dict, record: dict) -> tuple[str, float]:
    metadata = record.get("metadata") if isinstance(record.get("metadata"), dict) else {}
    confidence = str(metadata.get("date_confidence") or ("authoritative" if (record.get("published_at") or record.get("source_updated_at")) else "unknown"))
    score = 0.0
    score += 25.0 if source.get("authority") in {"government", "exchange", "international"} else 15.0
    score += 20.0 if record.get("url") else 0.0
    score += 15.0 if record.get("provider") or record.get("publisher") or metadata.get("buyer") else 0.0
    score += 15.0 if record.get("description") or record.get("summary") else 0.0
    score += {"authoritative": 20.0, "declared": 10.0, "unknown": 0.0}.get(confidence, 5.0)
    score += 5.0 if metadata.get("detail_verified") else 0.0
    return confidence, min(100.0, score)


def _score_opportunity(record_type: str, row: dict) -> dict | None:
    title = str(row.get("title") or "")
    summary = str(row.get("description") or row.get("summary") or "")
    provider = str(row.get("provider") or row.get("publisher") or "")
    tags = " ".join(str(tag) for tag in (row.get("tags") or []))
    metadata = row.get("metadata") if isinstance(row.get("metadata"), dict) else {}
    haystack = " ".join([title, summary, provider, tags, _json(metadata)]).casefold()
    title_haystack = title.casefold()
    is_procurement = row.get("source_kind") == "procurement" or metadata.get("notice_type")

    medical = [word for word in MEDICAL_KEYWORDS if word.casefold() in haystack]
    if not medical:
        return None
    if is_procurement:
        has_business_focus = any(
            term.casefold() in title_haystack for term in OPPORTUNITY_FOCUS_TERMS
        )
        is_obvious_noise = any(
            term.casefold() in title_haystack for term in OPPORTUNITY_NOISE_TERMS
        )
        if is_obvious_noise or not has_business_focus:
            return None
    commercial = [word for word in COMMERCIAL_KEYWORDS if word.casefold() in haystack]
    policy = [word for word in POLICY_KEYWORDS if word.casefold() in haystack]
    trust = [word for word in TRUST_KEYWORDS if word.casefold() in haystack]

    specialty_terms = {word for word in medical if word not in {"医疗", "医学", "健康", "health", "medical"}}
    strategic = min(35.0, 14.0 + min(len(specialty_terms), 7) * 3.0)
    commercial_score = min(30.0, 5.0 + min(len(set(commercial)), 8) * 3.0 + (4.0 if record_type == "catalog" else 0.0))
    if policy:
        commercial_score = min(30.0, commercial_score + 3.0)
    if trust:
        strategic = min(35.0, strategic + 3.0)

    date_value = row.get("source_updated_at") or row.get("published_at")
    date_confidence = str(row.get("date_confidence") or metadata.get("date_confidence") or "unknown")
    freshness = _freshness_score(date_value, date_confidence)
    readiness = 0.0
    readiness += 3.0 if provider else 0.0
    readiness += 4.0 if len(summary) >= 80 else (2.0 if summary else 0.0)
    readiness += 2.0 if row.get("url") else 0.0
    readiness += 2.0 if row.get("tags") else 0.0
    readiness += 2.0 if any(metadata.get(key) for key in ("price", "registration_code", "certificate_code", "product_code")) else 0.0
    readiness += 2.0 if any(metadata.get(key) for key in ("update_frequency", "total_data_volume", "data_scale", "data_scope")) else 0.0
    readiness = min(15.0, readiness)

    if is_procurement:
        opportunity_type = "buyer_signal"
        commercial_score = min(30.0, commercial_score + 10.0)
        action = "核验预算、截止日期与采购文件，分配负责人并在客户跟进工作台建立下一步行动。"
    elif record_type == "news" and policy:
        opportunity_type = "policy_window"
        action = "核验政策适用范围与申报期限，形成医院数据产品登记、授权运营和合规交付清单。"
    elif record_type == "news" and any(
        word in haystack for word in ("采购公告", "采购需求", "招标", "征集", "求购", "procurement")
    ):
        opportunity_type = "buyer_signal"
        action = "核验采购方、数据规格、授权边界和预算，建立商机负责人及下一次跟进时间。"
    elif record_type == "catalog":
        opportunity_type = "benchmark_product"
        action = "提取字段、样本规模、更新频率、授权方式和价格，制作对标产品卡并联系潜在合作方。"
    else:
        opportunity_type = "industry_signal"
        action = "跟踪事件主体与落地项目，评估对医院、药企、器械或保险场景的咨询切入点。"

    evidence = float(row.get("evidence_score") or 0)
    completeness = min(100.0, evidence + (10.0 if metadata.get("budget_amount") else 0.0) + (10.0 if metadata.get("deadline_raw") else 0.0))
    confidence = min(100.0, evidence + (15.0 if metadata.get("detail_verified") else 0.0))
    score = round(min(100.0, strategic + commercial_score + freshness + readiness), 1)
    reasons = [
        f"医疗匹配 {len(set(medical))} 项",
        f"商务信号 {len(set(commercial))} 项",
        f"时效分 {freshness:g}",
        f"数据完备分 {readiness:g}",
        f"证据可信度 {confidence:g}",
    ]
    matched = list(dict.fromkeys([*medical, *commercial, *policy, *trust]))
    return {
        "source_record_type": record_type,
        "source_record_id": row["id"],
        "source_id": row["source_id"],
        "opportunity_type": opportunity_type,
        "title": title,
        "summary": _clean_opportunity_summary(summary, title),
        "source_url": str(row.get("url") or ""),
        "provider": provider,
        "score": score,
        "strategic_fit_score": round(strategic, 1),
        "commercial_signal_score": round(commercial_score, 1),
        "freshness_score": freshness,
        "data_readiness_score": readiness,
        "rationale": "；".join(reasons),
        "recommended_action": action,
        "matched_keywords": matched[:30],
        "published_at": date_value,
        "confidence_score": round(confidence, 1),
        "evidence_completeness": round(completeness, 1),
        "buyer": metadata.get("buyer") or (provider if is_procurement else ""),
        "budget_amount": metadata.get("budget_amount"),
        "budget_currency": metadata.get("budget_currency") or ("CNY" if metadata.get("budget_amount") else None),
        "deadline": metadata.get("deadline_raw"),
        "region": row.get("region"),
    }


def _freshness_score(value: Any, confidence: str = "unknown") -> float:
    if not value:
        return 0.0
    try:
        dt = datetime.fromisoformat(str(value).replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        days = max(0.0, (datetime.now(timezone.utc) - dt.astimezone(timezone.utc)).total_seconds() / 86400)
    except ValueError:
        return 0.0
    if days <= 7:
        base = 20.0
    elif days <= 30:
        base = 16.0
    elif days <= 90:
        base = 12.0
    elif days <= 365:
        base = 8.0
    else:
        base = 4.0
    multiplier = {"authoritative": 1.0, "declared": 0.6, "unknown": 0.25}.get(confidence, 0.4)
    return round(base * multiplier, 1)


def _count_values(values: Iterable[str]) -> dict[str, int]:
    counts: dict[str, int] = {}
    for value in values:
        counts[value] = counts.get(value, 0) + 1
    return counts


def _decode_row(row: sqlite3.Row) -> dict:
    value = dict(row)
    for field in ("tags", "metadata_json", "source_config_json"):
        if field in value:
            target = {
                "metadata_json": "metadata",
                "source_config_json": "source_config",
            }.get(field, field)
            try:
                default = "[]" if field == "tags" else "{}"
                value[target] = json.loads(value.pop(field) or default)
            except json.JSONDecodeError:
                value[target] = [] if field == "tags" else {}
    return value


def _clean(value: Any, limit: int = 20_000) -> str:
    return str(value or "").strip()[:limit]


def _provider_key(value: Any) -> str:
    """Conservative exact-name key used for verified provider contacts."""
    return re.sub(r"[\s\u3000·•]+", "", str(value or "")).casefold()


def _valid_contact_channel(channel_type: str, value: str) -> bool:
    clean = str(value or "").strip()
    if channel_type == "email":
        return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", clean))
    if channel_type == "phone":
        digits = re.sub(r"\D", "", clean)
        return 7 <= len(digits) <= 16
    return bool(clean)


def _contact_value_present(text: str, channel_type: str, value: str) -> bool:
    if channel_type == "phone":
        return re.sub(r"\D", "", value) in re.sub(r"\D", "", text)
    return str(value or "").casefold() in str(text or "").casefold()


_service: IntelligenceService | None = None
_service_lock = threading.Lock()


def get_intelligence_service(db_path: str = DEFAULT_DB_PATH) -> IntelligenceService:
    global _service
    with _service_lock:
        if _service is None or os.path.abspath(_service.db_path) != os.path.abspath(db_path):
            _service = IntelligenceService(db_path=db_path)
        return _service
