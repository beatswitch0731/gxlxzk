"""Evidence-backed market benchmarks and commercial quote review."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sqlite3
import uuid
from collections import defaultdict
from contextlib import contextmanager
from datetime import datetime, timezone
from typing import Any
from urllib.parse import urlparse

from .anchors import ANCHOR_PRICES


PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
APP_DATA_ROOT = os.environ.get("DATA_EXCHANGE_HOME", PROJECT_ROOT)
DEFAULT_DB_PATH = os.environ.get(
    "DATA_EXCHANGE_DB_PATH",
    os.path.join(APP_DATA_ROOT, "storage", "data_exchange.db"),
)
SCHEMA_PATH = os.path.join(os.path.dirname(__file__), "intelligence_schema.sql")
SNAPSHOT_ROOT = os.environ.get(
    "DATA_EXCHANGE_PRICE_SNAPSHOT_ROOT",
    os.path.join(APP_DATA_ROOT, "storage", "price_evidence_snapshots"),
)

AUTHORITY_WEIGHTS = {
    "official_transaction": 1.00,
    "official_award": 0.95,
    "official_listing": 0.80,
    "official_budget": 0.70,
    "internal_quote": 0.65,
    "reputable_secondary": 0.55,
    "research": 0.40,
    "anonymous": 0.15,
}
VERIFICATION_WEIGHTS = {"verified": 1.0, "partially_verified": 0.65}
UNIT_LABELS = {
    "case": "例", "patient": "患者", "record": "条", "image": "张",
    "study": "检查", "slide": "切片", "hour": "小时", "dataset": "数据集",
    "specialty": "专科", "year": "年", "api_call": "次",
}

# Hand-audited normalization for the legacy anchors. Research estimates and
# market-size figures remain visible but cannot enter a benchmark.
ANCHOR_NORMALIZATION: dict[str, dict[str, Any]] = {
    "shandong_liver": {
        "canonical_deal_key": "shandong_liver_2026",
        "quantity": 1000, "unit": "case", "modality": "文本EMR", "specialty": "肝病",
        "claim_type": "transaction", "source_authority": "official_transaction",
        "verification_status": "verified", "evidence_score": 94, "benchmark_eligible": True,
    },
    "fujian_minqing": {
        "canonical_deal_key": "minqing_3specialty_2026",
        "quantity": 3, "unit": "specialty", "modality": "文本EMR", "specialty": "综合专病",
        "claim_type": "listing", "source_authority": "reputable_secondary",
        "verification_status": "partially_verified", "evidence_score": 58, "benchmark_eligible": True,
    },
    "bjidex_xuanwu": {
        "canonical_deal_key": "xuanwu_carotid_stent_2024",
        "quantity": 2550, "unit": "record", "modality": "手术数据", "specialty": "心血管",
        "claim_type": "transaction", "source_authority": "reputable_secondary",
        "verification_status": "partially_verified", "evidence_score": 62, "benchmark_eligible": False,
        "exclusion_reason": "详情页确认交易和2550条规模，但未支持150万元金额。",
    },
    "bjidex_changgeng": {
        "canonical_deal_key": "changgeng_y90_2025",
        "quantity": 3000, "unit": "case", "modality": "多模态融合", "specialty": "肝癌",
        "claim_type": "transaction", "source_authority": "reputable_secondary",
        "verification_status": "partially_verified", "evidence_score": 70, "benchmark_eligible": True,
        "derivation_note": "公开规模为约3000例，单价为近似值。",
    },
    "bjidex_chest_tuberculosis": {
        "canonical_deal_key": "chest_tuberculosis_ct_2024",
        "quantity": 20000, "unit": "case", "modality": "影像DICOM", "specialty": "结核病",
        "claim_type": "transaction", "source_authority": "reputable_secondary",
        "verification_status": "partially_verified", "evidence_score": 70, "benchmark_eligible": True,
    },
    "bjidex_minqing_3specialty": {
        "canonical_deal_key": "minqing_3specialty_2026",
        "quantity": 3, "unit": "specialty", "modality": "文本EMR", "specialty": "综合专病",
        "claim_type": "transaction", "source_authority": "reputable_secondary",
        "verification_status": "partially_verified", "evidence_score": 66, "benchmark_eligible": True,
    },
    "bjidex_market": {
        "canonical_deal_key": "bjidex_market_scale",
        "claim_type": "market_scale", "source_authority": "official_listing",
        "verification_status": "verified", "evidence_score": 85, "benchmark_eligible": False,
        "exclusion_reason": "市场备案总规模，不是数据集或单位价格。",
    },
    "cardiovascular_avg": {
        "canonical_deal_key": "research_cardiovascular_average",
        "quantity": 1000, "unit": "case", "modality": "医疗数据", "specialty": "心血管",
        "claim_type": "research", "source_authority": "research",
        "verification_status": "unverified", "evidence_score": 30, "benchmark_eligible": False,
        "exclusion_reason": "无可打开的直接来源，不能作为可验证市场证据。",
    },
    "ct_annotation": {
        "canonical_deal_key": "research_ct_annotation",
        "quantity": 1, "unit": "case", "modality": "影像DICOM", "specialty": "CT标注",
        "claim_type": "research", "source_authority": "research",
        "verification_status": "unverified", "evidence_score": 30, "benchmark_eligible": False,
        "exclusion_reason": "行业调研未提供直接来源，保留为研究参考。",
    },
}


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def source_link_status(value: str | None) -> str:
    """Classify whether a public link is a concrete evidence/detail page."""
    url = str(value or "").strip()
    if not url:
        return "missing"
    if url.startswith("internal://"):
        return "internal"
    if not url.startswith(("http://", "https://")):
        return "invalid"
    parsed = urlparse(url)
    path = parsed.path.rstrip("/").lower()
    fragment = parsed.fragment.lower()
    query = parsed.query.lower()
    if "detail" in fragment and ("id=" in fragment or fragment.rstrip("/").endswith("detail")):
        return "detail"
    if any(token in query for token in ("id=", "productid=", "product_id=", "articleid=")):
        return "detail"
    generic_paths = {
        "", "/platform", "/home", "/index", "/index.html", "/market",
        "/tradingmarket", "/data-product/list",
    }
    if path in generic_paths:
        return "portal"
    segments = [segment for segment in path.split("/") if segment]
    return "detail" if len(segments) >= 2 else "portal"


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, default=str)


def _parse_date(value: str | None) -> datetime | None:
    if not value:
        return None
    clean = value.strip().replace("年", "-").replace("月", "").replace("/", "-")
    for candidate in (clean, clean[:10], clean[:7], clean[:4]):
        for fmt in ("%Y-%m-%d", "%Y-%m", "%Y"):
            try:
                return datetime.strptime(candidate, fmt).replace(tzinfo=timezone.utc)
            except ValueError:
                pass
    try:
        parsed = datetime.fromisoformat(clean.replace("Z", "+00:00"))
        return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)
    except ValueError:
        return None


def _weighted_quantile(rows: list[dict], quantile: float) -> float:
    cumulative = 0.0
    for row in sorted(rows, key=lambda item: item["unit_price"]):
        cumulative += row["weight"]
        if cumulative >= quantile:
            return float(row["unit_price"])
    return float(max(rows, key=lambda item: item["unit_price"])["unit_price"])


class PriceIntelligenceService:
    def __init__(self, db_path: str = DEFAULT_DB_PATH, snapshot_root: str = SNAPSHOT_ROOT):
        self.db_path = db_path
        self.snapshot_root = snapshot_root
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout = 30000")
        try:
            yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        os.makedirs(os.path.dirname(self.db_path), exist_ok=True)
        os.makedirs(self.snapshot_root, exist_ok=True)
        with open(SCHEMA_PATH, "r", encoding="utf-8") as file:
            schema = file.read()
        with self.connect() as conn:
            conn.executescript(schema)
            conn.commit()
        self.sync_known_evidence()

    def _snapshot(self, evidence_id: str, payload: dict) -> str:
        snapshot_id = f"price:{evidence_id}"
        path = os.path.join(self.snapshot_root, f"{evidence_id}.json")
        if not os.path.exists(path):
            with open(path, "w", encoding="utf-8") as file:
                json.dump(payload, file, ensure_ascii=False, indent=2, sort_keys=True, default=str)
        return snapshot_id

    def _upsert(self, conn: sqlite3.Connection, payload: dict) -> None:
        payload = dict(payload)
        link_status = source_link_status(payload.get("source_url"))
        if (
            payload.get("is_public", True)
            and payload.get("benchmark_eligible")
            and link_status != "detail"
        ):
            payload["benchmark_eligible"] = False
            existing_reason = str(payload.get("exclusion_reason") or "").strip()
            link_reason = "来源链接不是具体公告、交易报道或单产品详情页。"
            payload["exclusion_reason"] = (
                f"{existing_reason} {link_reason}".strip()
                if existing_reason else link_reason
            )
        now = utc_now()
        fields = {
            "evidence_id": payload["evidence_id"],
            "canonical_deal_key": payload.get("canonical_deal_key"),
            "title": payload["title"],
            "data_category": payload.get("data_category", "medical_dataset"),
            "modality": payload.get("modality", ""),
            "specialty": payload.get("specialty", ""),
            "annotation": payload.get("annotation", ""),
            "license_scope": payload.get("license_scope", ""),
            "region": payload.get("region", ""),
            "claim_type": payload["claim_type"],
            "price_amount": float(payload["price_amount"]),
            "currency": payload.get("currency", "CNY"),
            "quantity": payload.get("quantity"),
            "unit": payload.get("unit"),
            "unit_price": payload.get("unit_price"),
            "price_raw": payload.get("price_raw", ""),
            "quantity_raw": payload.get("quantity_raw", ""),
            "derivation_note": payload.get("derivation_note", ""),
            "source_id": payload["source_id"],
            "source_name": payload["source_name"],
            "source_url": payload["source_url"],
            "source_authority": payload["source_authority"],
            "snapshot_id": payload.get("snapshot_id"),
            "published_at": payload.get("published_at"),
            "captured_at": payload.get("captured_at") or now,
            "date_confidence": payload.get("date_confidence", "unknown"),
            "evidence_score": float(payload.get("evidence_score", 0)),
            "verification_status": payload.get("verification_status", "unverified"),
            "benchmark_eligible": int(bool(payload.get("benchmark_eligible", False))),
            "exclusion_reason": payload.get("exclusion_reason", ""),
            "is_public": int(bool(payload.get("is_public", True))),
            "metadata_json": _json(payload.get("metadata", {})),
            "created_at": payload.get("created_at") or now,
            "updated_at": now,
        }
        columns = list(fields)
        updates = [
            column for column in columns
            if column not in {"evidence_id", "created_at", "captured_at"}
        ]
        conn.execute(
            f"""INSERT INTO price_evidence ({','.join(columns)})
                VALUES ({','.join('?' for _ in columns)})
                ON CONFLICT(evidence_id) DO UPDATE SET
                {','.join(f'{column}=excluded.{column}' for column in updates)}""",
            [fields[column] for column in columns],
        )

    def sync_known_evidence(self) -> dict:
        synced = 0
        with self.connect() as conn:
            for anchor in ANCHOR_PRICES:
                if anchor.get("price") is None:
                    continue
                normalized = ANCHOR_NORMALIZATION.get(anchor["id"], {})
                quantity = normalized.get("quantity")
                source_name = anchor.get("source") or "未知来源"
                payload = {
                    **normalized,
                    "evidence_id": f"anchor:{anchor['id']}",
                    "title": anchor["case"],
                    "price_amount": anchor["price"],
                    "currency": "CNY",
                    "unit_price": float(anchor["price"]) / quantity if quantity else None,
                    "price_raw": str(anchor["price"]),
                    "quantity_raw": anchor.get("scale", ""),
                    "source_id": "anchor:" + hashlib.sha256(source_name.encode()).hexdigest()[:12],
                    "source_name": source_name,
                    "source_url": anchor.get("url") or f"internal://research/{anchor['id']}",
                    "published_at": anchor.get("date"),
                    "captured_at": utc_now(),
                    "date_confidence": "declared",
                    "metadata": {"origin": "pricing.anchors", "note": anchor.get("note", "")},
                }
                payload.setdefault("claim_type", "listing")
                payload.setdefault("source_authority", "anonymous")
                payload.setdefault("verification_status", "unverified")
                payload.setdefault("evidence_score", 20)
                payload.setdefault("benchmark_eligible", False)
                if not payload["benchmark_eligible"]:
                    payload.setdefault("exclusion_reason", "缺少可归一的直接交易证据。")
                else:
                    payload.setdefault("exclusion_reason", "")
                payload["snapshot_id"] = self._snapshot(payload["evidence_id"].replace(":", "_"), payload)
                self._upsert(conn, payload)
                synced += 1

            has_datasets = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='datasets'"
            ).fetchone()
            if has_datasets:
                rows = conn.execute(
                    """SELECT id, exchange_id, product_id, title, subcategory, price_value,
                              price_raw, data_count, release_date, source_url, captured_at,
                              confidence, raw_json
                       FROM datasets WHERE price_value IS NOT NULL AND price_value > 0"""
                ).fetchall()
                for row in rows:
                    known_id = {
                        "sddep_liver": "shandong_liver",
                        "fjbdex_minqing": "fujian_minqing",
                    }.get(row["product_id"])
                    normalized = ANCHOR_NORMALIZATION.get(known_id or "", {})
                    quantity = normalized.get("quantity")
                    payload = {
                        **normalized,
                        "evidence_id": f"dataset:{row['id']}",
                        "title": row["title"],
                        "data_category": row["subcategory"] or "medical_dataset",
                        "claim_type": normalized.get("claim_type", "listing"),
                        "price_amount": row["price_value"],
                        "currency": "CNY",
                        "quantity": quantity,
                        "unit": normalized.get("unit"),
                        "unit_price": float(row["price_value"]) / quantity if quantity else None,
                        "price_raw": row["price_raw"] or str(row["price_value"]),
                        "quantity_raw": row["data_count"] or "",
                        "source_id": f"exchange:{row['exchange_id']}",
                        "source_name": row["exchange_id"],
                        "source_url": row["source_url"] or f"internal://dataset/{row['id']}",
                        "source_authority": normalized.get("source_authority", "official_listing"),
                        "published_at": row["release_date"],
                        "captured_at": row["captured_at"] or utc_now(),
                        "date_confidence": "declared" if row["release_date"] else "unknown",
                        "evidence_score": normalized.get("evidence_score", 65),
                        "verification_status": normalized.get("verification_status", "partially_verified"),
                        "benchmark_eligible": bool(quantity and normalized.get("unit")),
                        "exclusion_reason": "" if quantity and normalized.get("unit") else "价格有值但缺少可验证数量/单位。",
                        "metadata": {"origin": "datasets", "confidence": row["confidence"], "raw_json": row["raw_json"]},
                    }
                    payload["snapshot_id"] = self._snapshot(payload["evidence_id"].replace(":", "_"), payload)
                    self._upsert(conn, payload)
                    synced += 1

            has_catalog = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='catalog_items'"
            ).fetchone()
            if has_catalog:
                rows = conn.execute(
                    """SELECT c.id, c.source_id, c.title, c.category, c.region, c.url,
                              c.published_at, c.captured_at, c.metadata_json,
                              s.name AS source_name, s.authority,
                              (SELECT snapshot_id FROM source_snapshots ss
                               WHERE ss.source_id=c.source_id
                               ORDER BY ss.fetched_at DESC LIMIT 1) AS snapshot_id
                       FROM catalog_items c
                       JOIN intel_sources s ON s.source_id=c.source_id
                       WHERE c.source_id LIKE 'exchange_%'"""
                ).fetchall()
                for row in rows:
                    try:
                        metadata = json.loads(row["metadata_json"] or "{}")
                    except (json.JSONDecodeError, TypeError):
                        metadata = {}
                    raw_price = next((
                        metadata.get(key) for key in (
                            "price_value", "price", "low_price", "price_raw", "fee"
                        ) if metadata.get(key) not in (None, "")
                    ), None)
                    if raw_price is None or any(
                        word in str(raw_price) for word in ("面议", "免费", "暂无", "未知")
                    ):
                        continue
                    if isinstance(raw_price, (int, float)):
                        amount = float(raw_price)
                    else:
                        numbers = re.findall(r"(?<!\d)(\d+(?:\.\d+)?)(?!\d)", str(raw_price).replace(",", ""))
                        if len(numbers) != 1:
                            continue
                        amount = float(numbers[0])
                        if "万元" in str(raw_price):
                            amount *= 10_000
                    if amount <= 0:
                        continue
                    payload = {
                        "evidence_id": f"catalog:{row['id']}",
                        "canonical_deal_key": f"catalog_listing:{row['id']}",
                        "title": row["title"],
                        "data_category": row["category"] or "data_product",
                        "region": row["region"] or "CN",
                        "claim_type": "listing",
                        "price_amount": amount,
                        "currency": "CNY",
                        "price_raw": str(raw_price),
                        "source_id": row["source_id"],
                        "source_name": row["source_name"],
                        "source_url": row["url"],
                        "source_authority": "official_listing",
                        "snapshot_id": row["snapshot_id"],
                        "published_at": row["published_at"],
                        "captured_at": row["captured_at"] or utc_now(),
                        "date_confidence": "declared" if row["published_at"] else "unknown",
                        "evidence_score": 65 if row["authority"] == "official" else 50,
                        "verification_status": "partially_verified",
                        "benchmark_eligible": False,
                        "exclusion_reason": "公开挂牌价格缺少可验证的数量与计价单位。",
                        "metadata": {"origin": "catalog_items", "raw_metadata": metadata},
                    }
                    self._upsert(conn, payload)
                    synced += 1
            conn.commit()
        return {"status": "success", "records_synced": synced}

    def add_evidence(self, payload: dict) -> dict:
        required = ("title", "claim_type", "price_amount", "source_name", "source_url", "source_authority")
        missing = [field for field in required if payload.get(field) in (None, "")]
        if missing:
            raise ValueError("缺少字段: " + ", ".join(missing))
        quantity, unit = payload.get("quantity"), payload.get("unit")
        if payload.get("unit_price") is None and quantity and unit:
            payload["unit_price"] = float(payload["price_amount"]) / float(quantity)
            payload["derivation_note"] = payload.get("derivation_note") or "unit_price = price_amount / quantity"
        if payload.get("benchmark_eligible") and not (payload.get("unit_price") and unit):
            payload["benchmark_eligible"] = False
            payload["exclusion_reason"] = "缺少可归一的单位价格。"
        key = "|".join(str(payload.get(field, "")) for field in (
            "source_url", "title", "claim_type", "price_amount", "quantity", "unit", "published_at"
        ))
        payload["evidence_id"] = payload.get("evidence_id") or "manual:" + hashlib.sha256(key.encode()).hexdigest()[:24]
        payload["source_id"] = payload.get("source_id") or "manual:" + hashlib.sha256(
            payload["source_name"].encode()
        ).hexdigest()[:12]
        payload["captured_at"] = payload.get("captured_at") or utc_now()
        payload["snapshot_id"] = payload.get("snapshot_id") or self._snapshot(
            payload["evidence_id"].replace(":", "_"), payload
        )
        with self.connect() as conn:
            self._upsert(conn, payload)
            conn.commit()
            row = conn.execute("SELECT * FROM price_evidence WHERE evidence_id=?", (payload["evidence_id"],)).fetchone()
        return self._serialize(dict(row), reveal_private=True)

    def _serialize(self, row: dict, reveal_private: bool = False) -> dict:
        row["benchmark_eligible"] = bool(row["benchmark_eligible"])
        row["is_public"] = bool(row["is_public"])
        row["metadata"] = json.loads(row.pop("metadata_json") or "{}")
        if not row["is_public"] and not reveal_private:
            row["source_url"], row["source_name"] = "", "内部证据"
        row["unit_label"] = UNIT_LABELS.get(row.get("unit"), row.get("unit") or "")
        row["source_link_status"] = source_link_status(row.get("source_url"))
        return row

    def list_evidence(
        self,
        unit: str | None = None,
        eligible: bool | None = None,
        verification_status: str | None = None,
        query: str | None = None,
        offset: int = 0,
        limit: int = 200,
    ) -> dict:
        where, params = [], []
        if unit:
            where.append("unit=?")
            params.append(unit)
        if eligible is not None:
            where.append("benchmark_eligible=?")
            params.append(int(eligible))
        if verification_status:
            where.append("verification_status=?")
            params.append(verification_status)
        if query:
            where.append(
                "(title LIKE ? OR source_name LIKE ? OR specialty LIKE ? OR modality LIKE ?)"
            )
            token = f"%{query.strip()}%"
            params.extend([token, token, token, token])
        sql = "SELECT * FROM price_evidence"
        if where:
            sql += " WHERE " + " AND ".join(where)
        count_sql = "SELECT COUNT(*) FROM price_evidence"
        if where:
            count_sql += " WHERE " + " AND ".join(where)
        sql += (
            " ORDER BY benchmark_eligible DESC, evidence_score DESC, captured_at DESC"
            " LIMIT ? OFFSET ?"
        )
        page_params = [*params, limit, offset]
        with self.connect() as conn:
            total = conn.execute(count_sql, params).fetchone()[0]
            rows = [
                self._serialize(dict(row))
                for row in conn.execute(sql, page_params).fetchall()
            ]
        return {"total": total, "offset": offset, "limit": limit, "data": rows}

    def get_evidence(self, evidence_id: str) -> dict:
        with self.connect() as conn:
            row = conn.execute(
                "SELECT * FROM price_evidence WHERE evidence_id=?",
                (evidence_id,),
            ).fetchone()
        if row is None:
            raise KeyError(evidence_id)
        return self._serialize(dict(row))

    def list_reviews(self, offset: int = 0, limit: int = 100) -> dict:
        with self.connect() as conn:
            total = conn.execute("SELECT COUNT(*) FROM price_quote_reviews").fetchone()[0]
            rows = conn.execute(
                """SELECT review_id, role, title, quote_unit_price, quantity, unit,
                          currency, result_json, created_at
                   FROM price_quote_reviews
                   ORDER BY created_at DESC LIMIT ? OFFSET ?""",
                (limit, offset),
            ).fetchall()
        data = []
        for raw in rows:
            row = dict(raw)
            result = json.loads(row.pop("result_json") or "{}")
            row.update({
                "unit_label": UNIT_LABELS.get(row.get("unit"), row.get("unit") or ""),
                "verdict": result.get("verdict"),
                "verdict_label": result.get("verdict_label"),
                "total_exposure": result.get("total_exposure"),
                "confidence": (result.get("benchmark") or {}).get("confidence"),
            })
            data.append(row)
        return {"total": total, "offset": offset, "limit": limit, "data": data}

    def list_evidence_sources(self, eligible: bool = True) -> dict:
        where = "WHERE benchmark_eligible=1" if eligible else ""
        with self.connect() as conn:
            rows = conn.execute(
                f"""SELECT source_id, source_name, source_authority,
                           COUNT(*) evidence_count,
                           SUM(CASE WHEN verification_status='verified' THEN 1 ELSE 0 END)
                               verified_count,
                           MAX(evidence_score) max_score,
                           MAX(captured_at) last_captured_at,
                           MAX(CASE WHEN source_url LIKE 'http%' THEN source_url ELSE '' END)
                               representative_url
                    FROM price_evidence
                    {where}
                    GROUP BY source_id, source_name, source_authority
                    ORDER BY evidence_count DESC, max_score DESC"""
            ).fetchall()
        data = []
        for raw in rows:
            row = dict(raw)
            row["source_link_status"] = source_link_status(row["representative_url"])
            data.append(row)
        return {"total": len(data), "data": data}

    def overview(self) -> dict:
        with self.connect() as conn:
            totals = conn.execute(
                """SELECT COUNT(*) total,
                          SUM(CASE WHEN benchmark_eligible=1 THEN 1 ELSE 0 END) eligible,
                          COUNT(DISTINCT CASE WHEN benchmark_eligible=1 THEN source_id END) sources,
                          SUM(CASE WHEN verification_status='verified' THEN 1 ELSE 0 END) verified
                   FROM price_evidence"""
            ).fetchone()
            units = [dict(row) for row in conn.execute(
                """SELECT unit, COUNT(*) count, COUNT(DISTINCT source_id) sources
                   FROM price_evidence WHERE benchmark_eligible=1
                   GROUP BY unit ORDER BY count DESC"""
            ).fetchall()]
            reviews = conn.execute("SELECT COUNT(*) FROM price_quote_reviews").fetchone()[0]
        return {
            "total_evidence": totals["total"] or 0,
            "eligible_evidence": totals["eligible"] or 0,
            "distinct_sources": totals["sources"] or 0,
            "verified_evidence": totals["verified"] or 0,
            "quote_reviews": reviews,
            "units": units,
            "status": "usable" if (totals["eligible"] or 0) >= 3 else "data_thin",
            "warning": "当前仅部分单位具备低置信度基准；请持续录入真实成交、报价和中标证据。",
        }

    def _comparability(self, target: dict, row: dict) -> tuple[float, list[str]]:
        if row.get("unit") != target.get("unit"):
            return 0.0, ["单位不兼容"]
        score, reasons = 0.30, ["单位一致"]
        target_modality, row_modality = (target.get("modality") or "").strip(), (row.get("modality") or "").strip()
        if not target_modality:
            score += 0.10
        elif target_modality == row_modality:
            score += 0.20
            reasons.append("模态一致")
        elif target_modality in row_modality or row_modality in target_modality:
            score += 0.10
            reasons.append("模态相近")
        target_specialty, row_specialty = (target.get("specialty") or "").strip(), (row.get("specialty") or "").strip()
        if not target_specialty:
            score += 0.07
        elif target_specialty == row_specialty or target_specialty in row_specialty or row_specialty in target_specialty:
            score += 0.15
            reasons.append("专科相近")
        for field, exact, fallback, label in (
            ("annotation", 0.10, 0.05, "标注一致"),
            ("license_scope", 0.10, 0.05, "授权一致"),
            ("region", 0.05, 0.03, "地域一致"),
        ):
            wanted, actual = (target.get(field) or "").strip(), (row.get(field) or "").strip()
            if not wanted:
                score += fallback
            elif wanted == actual:
                score += exact
                reasons.append(label)
        target_quantity, evidence_quantity = float(target.get("quantity") or 0), float(row.get("quantity") or 0)
        if target_quantity and evidence_quantity:
            ratio = max(target_quantity, evidence_quantity) / max(1.0, min(target_quantity, evidence_quantity))
            if ratio <= 10:
                score += 0.10
                reasons.append("规模同档")
            elif ratio <= 100:
                score += 0.05
        else:
            score += 0.05
        return min(1.0, score), reasons

    def _assign_weights(self, rows: list[dict]) -> None:
        totals: dict[str, float] = defaultdict(float)
        for row in rows:
            totals[row["source_id"]] += row["raw_weight"]
        if len(totals) < 3:
            grand_total = sum(totals.values()) or 1
            source_shares = {source: weight / grand_total for source, weight in totals.items()}
        else:
            remaining, source_shares, remaining_share = set(totals), {}, 1.0
            while remaining:
                denominator = sum(totals[source] for source in remaining)
                over = {source for source in remaining if remaining_share * totals[source] / denominator > 0.40}
                if not over:
                    source_shares.update({
                        source: remaining_share * totals[source] / denominator for source in remaining
                    })
                    break
                for source in over:
                    source_shares[source] = 0.40
                    remaining_share -= 0.40
                    remaining.remove(source)
        for row in rows:
            source_total = totals[row["source_id"]]
            row["weight"] = source_shares[row["source_id"]] * row["raw_weight"] / source_total

    def benchmark(self, target: dict) -> dict:
        unit = target.get("unit")
        if not unit:
            raise ValueError("必须指定比较单位 unit。")
        with self.connect() as conn:
            source_rows = [dict(row) for row in conn.execute(
                """SELECT * FROM price_evidence
                   WHERE benchmark_eligible=1 AND unit=? AND unit_price IS NOT NULL AND unit_price>0""",
                (unit,),
            ).fetchall()]
        candidates, rejected = [], []
        now = datetime.now(timezone.utc)
        for row in source_rows:
            match_score, reasons = self._comparability(target, row)
            if match_score < 0.35:
                rejected.append({"evidence_id": row["evidence_id"], "title": row["title"], "reason": "可比度低"})
                continue
            published = _parse_date(row.get("published_at"))
            age_days = max(0, (now - published).days) if published else None
            recency = 0.5 ** (age_days / 730) if age_days is not None else 0.35
            raw_weight = (
                match_score
                * AUTHORITY_WEIGHTS.get(row["source_authority"], 0.15)
                * VERIFICATION_WEIGHTS.get(row["verification_status"], 0.0)
                * recency
            )
            if raw_weight <= 0:
                rejected.append({"evidence_id": row["evidence_id"], "title": row["title"], "reason": "未验证"})
                continue
            row.update({
                "comparability_score": round(match_score, 4), "match_reasons": reasons,
                "recency_weight": round(recency, 4), "raw_weight": raw_weight,
            })
            candidates.append(row)

        deduped: dict[str, dict] = {}
        for row in candidates:
            key = row.get("canonical_deal_key") or row["evidence_id"]
            if key not in deduped or row["raw_weight"] > deduped[key]["raw_weight"]:
                if key in deduped:
                    rejected.append({"evidence_id": deduped[key]["evidence_id"], "title": deduped[key]["title"], "reason": "同一交易的重复来源"})
                deduped[key] = row
            else:
                rejected.append({"evidence_id": row["evidence_id"], "title": row["title"], "reason": "同一交易的重复来源"})
        candidates = list(deduped.values())
        if not candidates:
            return self._insufficient(target, rejected)

        self._assign_weights(candidates)
        count, sources = len(candidates), len({row["source_id"] for row in candidates})
        p25, p50, p75 = (
            _weighted_quantile(candidates, 0.25),
            _weighted_quantile(candidates, 0.50),
            _weighted_quantile(candidates, 0.75),
        )
        avg_quality = sum(row["evidence_score"] for row in candidates) / count
        avg_match = sum(row["comparability_score"] for row in candidates) / count
        avg_recency = sum(row["recency_weight"] for row in candidates) / count
        confidence_score = (
            min(30, count / 8 * 30) + min(25, sources / 3 * 25)
            + min(20, avg_quality / 100 * 20) + min(15, avg_match * 15)
            + min(10, avg_recency * 10)
        )
        if count >= 8 and sources >= 3:
            confidence = "high"
        elif count >= 5 and sources >= 2:
            confidence = "medium"
        elif count >= 3 and sources >= 2:
            confidence = "low"
        else:
            confidence = "insufficient"
        evidence = []
        for row in sorted(candidates, key=lambda item: item["unit_price"]):
            item = self._serialize(row)
            item.update({
                "weight": round(row["weight"], 4),
                "comparability_score": row["comparability_score"],
                "match_reasons": row["match_reasons"],
                "recency_weight": row["recency_weight"],
            })
            item.pop("raw_weight", None)
            evidence.append(item)
        dates = [row["published_at"] for row in candidates if row.get("published_at")]
        caveats = []
        if confidence == "insufficient":
            caveats.append("证据不足：只展示探索性区间，不能称为可靠市场价。")
        if len({row["claim_type"] for row in candidates}) > 1:
            caveats.append("区间混合了不同价格口径，请查看每条证据的 claim_type。")
        if any(row["verification_status"] != "verified" for row in candidates):
            caveats.append("部分证据仅为部分核验，建议补抓具体交易凭证或公告快照。")
        return {
            "target": {**target, "unit_label": UNIT_LABELS.get(unit, unit)},
            "status": "usable" if confidence != "insufficient" else "insufficient",
            "reference": {
                "low_p25": round(p25, 2), "median_p50": round(p50, 2),
                "high_p75": round(p75, 2), "currency": "CNY",
                "unit": unit, "unit_label": UNIT_LABELS.get(unit, unit),
            },
            "confidence": confidence, "confidence_score": round(confidence_score, 1),
            "eligible_count": count, "rejected_count": len(rejected),
            "distinct_sources": sources,
            "newest_evidence_at": max(dates) if dates else None,
            "oldest_evidence_at": min(dates) if dates else None,
            "evidence": evidence, "rejected": rejected, "caveats": caveats,
            "next_actions": self._next_actions(count, sources, target),
        }

    def _insufficient(self, target: dict, rejected: list) -> dict:
        return {
            "target": target, "status": "insufficient", "reference": None,
            "confidence": "insufficient", "confidence_score": 0,
            "eligible_count": 0, "rejected_count": len(rejected), "distinct_sources": 0,
            "newest_evidence_at": None, "oldest_evidence_at": None,
            "evidence": [], "rejected": rejected,
            "caveats": ["没有足够的同单位、可验证、可比价格证据。"],
            "next_actions": self._next_actions(0, 0, target),
        }

    def _next_actions(self, count: int, sources: int, target: dict) -> list[str]:
        actions = []
        if count < 3:
            actions.append(f"至少再收集 {3 - count} 条“{UNIT_LABELS.get(target.get('unit'), target.get('unit'))}”单价证据。")
        if sources < 2:
            actions.append("从至少两个独立来源取得成交、报价或中标证据。")
        if target.get("modality"):
            actions.append(f"优先补充与“{target['modality']}”相同模态的证据。")
        actions.append("确认价格是否含标注、授权范围、税费和交付服务。")
        return actions

    def review_quote(self, payload: dict, persist: bool = True) -> dict:
        role = payload.get("role", "seller")
        if role not in {"seller", "buyer", "intermediary"}:
            raise ValueError("role 必须是 seller、buyer 或 intermediary。")
        quote, quantity = float(payload.get("quote_unit_price") or 0), float(payload.get("quantity") or 0)
        if quote <= 0 or quantity <= 0:
            raise ValueError("报价单价和数量必须大于 0。")
        target = {field: payload.get(field) for field in (
            "unit", "modality", "specialty", "annotation", "license_scope", "region"
        )}
        target["quantity"] = quantity
        benchmark = self.benchmark(target)
        result: dict[str, Any] = {
            "role": role,
            "role_label": {"seller": "卖方/代理报价", "buyer": "买方采购", "intermediary": "中间商"}[role],
            "quote_unit_price": quote, "quantity": quantity, "unit": payload.get("unit"),
            "currency": payload.get("currency", "CNY"), "benchmark": benchmark,
            "formula": None, "unit_gap": None, "gap_percent": None, "total_exposure": None,
            "verdict": "verify", "verdict_label": "先核验",
            "message": "证据不足，暂不能判断吃亏或占优。",
        }
        reference = benchmark.get("reference")
        if not reference:
            result["questions"] = self._deal_questions(benchmark)
            return self._save_review(payload, result) if persist else result
        p25, median, p75 = reference["low_p25"], reference["median_p50"], reference["high_p75"]
        result["suggested_prices"] = {
            "opening": p75 if role != "buyer" else p25,
            "target": median,
            "walk_away": p25 if role != "buyer" else p75,
        }
        result["questions"] = self._deal_questions(benchmark)
        if benchmark["confidence"] == "insufficient":
            result["indicative_reference"] = reference
            result["message"] = "已有探索性价格观察，但来源或样本不足，不能据此认定损失。"
            return self._save_review(payload, result) if persist else result

        if role == "seller":
            gap, formula = median - quote, f"({median:.2f} - {quote:.2f}) × {quantity:g}"
            if quote < p25:
                verdict = ("negotiate", "应提价", "报价低于市场参考下沿，存在明显利润流失风险。")
            elif quote < median:
                verdict = ("negotiate", "有折价", "报价低于参考中位数，应确认折价是否换来了规模或更窄授权。")
            elif quote <= p75:
                verdict = ("accept", "正常区间", "报价处于当前证据支持的正常谈判区间。")
            else:
                verdict = ("verify", "溢价报价", "报价高于参考上沿，需要用质量、稀缺性和授权范围证明溢价。")
        elif role == "buyer":
            gap, formula = quote - median, f"({quote:.2f} - {median:.2f}) × {quantity:g}"
            if quote > p75:
                verdict = ("negotiate", "过高风险", "采购报价高于市场参考上沿，存在明显多付风险。")
            elif quote > median:
                verdict = ("negotiate", "价格偏高", "采购报价高于参考中位数，应压价或要求扩大授权/服务。")
            elif quote >= p25:
                verdict = ("accept", "正常偏优", "采购报价处于正常至有利区间。")
            else:
                verdict = ("verify", "低价待核验", "价格低于参考下沿，先核验质量、权属、重复率和交付口径。")
        else:
            acquisition = float(payload.get("acquisition_unit_price") or 0)
            if acquisition <= 0:
                raise ValueError("中间商审查必须提供 acquisition_unit_price。")
            gap, formula = quote - acquisition, f"({quote:.2f} - {acquisition:.2f}) × {quantity:g}"
            margin = gap / quote if quote else 0
            minimum_margin = float(payload.get("minimum_margin_percent") or 20) / 100
            verdict = (
                ("negotiate", "毛利不足", "当前买卖价差低于最低毛利要求。")
                if margin < minimum_margin
                else ("accept", "毛利达标", "当前报价达到设定的最低毛利要求，仍需核验市场区间。")
            )
            result["gross_margin_percent"] = round(margin * 100, 2)
            result["acquisition_unit_price"] = acquisition
            result["suggested_prices"]["walk_away"] = round(acquisition / max(0.01, 1 - minimum_margin), 2)
        result.update({
            "unit_gap": round(gap, 2),
            "gap_percent": round((gap / median * 100) if median else 0, 2),
            "total_exposure": round(gap * quantity, 2),
            "formula": formula, "verdict": verdict[0],
            "verdict_label": verdict[1], "message": verdict[2],
        })
        return self._save_review(payload, result) if persist else result

    def _deal_questions(self, benchmark: dict) -> list[str]:
        return [
            "这个报价对应的单位和数量口径是什么，是否为去重后的有效例数？",
            "报价包含哪些标注、数据字典、清洗和交付服务？",
            "授权是科研、模型训练、商业使用还是可转授权，期限多长？",
            "权属、伦理审批、脱敏和数据出境限制有哪些可核验证明？",
            f"能否提供同类交易依据？当前只有 {benchmark['eligible_count']} 个可比观察、{benchmark['distinct_sources']} 个独立来源。",
        ]

    def _save_review(self, payload: dict, result: dict) -> dict:
        review_id, created_at = str(uuid.uuid4()), utc_now()
        result.update({"review_id": review_id, "created_at": created_at})
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO price_quote_reviews
                   (review_id, role, title, quote_unit_price, quantity, unit, currency,
                    target_json, result_json, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    review_id, result["role"], payload.get("title", ""), result["quote_unit_price"],
                    result["quantity"], result["unit"], result["currency"],
                    _json(payload), _json(result), created_at,
                ),
            )
            conn.commit()
        return result


_service: PriceIntelligenceService | None = None


def get_price_intelligence_service(db_path: str | None = None) -> PriceIntelligenceService:
    global _service
    resolved = db_path or DEFAULT_DB_PATH
    if _service is None or _service.db_path != resolved:
        _service = PriceIntelligenceService(resolved)
    return _service
