"""Persistent usage accounting, hard budgets, and response cache."""

from __future__ import annotations

import hashlib
import json
import sqlite3
import uuid
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from typing import Any

from .config import AgentSettings


class BudgetExceeded(RuntimeError):
    pass


# Current official RMB prices per one million tokens. They remain configurable
# in code so historical ledger entries retain the estimate used at request time.
MODEL_PRICES_CNY = {
    "deepseek-v4-flash": {"cache_hit": 0.02, "cache_miss": 1.0, "output": 2.0},
    "deepseek-v4-pro": {"cache_hit": 0.025, "cache_miss": 3.0, "output": 6.0},
}

# Increment when answer structure or safety semantics change so stale cached
# prose cannot survive a deployment that fixes truncation or evidence handling.
RESPONSE_CACHE_VERSION = "2026-07-17-structured-briefing-v2"


class AgentUsageStore:
    def __init__(self, db_path: str, settings: AgentSettings):
        self.db_path = db_path
        self.settings = settings
        self.initialize()

    @contextmanager
    def connect(self):
        conn = sqlite3.connect(self.db_path, timeout=30)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA busy_timeout=30000")
        try:
            yield conn
        finally:
            conn.close()

    def initialize(self) -> None:
        with self.connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS agent_usage (
                    usage_id TEXT PRIMARY KEY,
                    request_id TEXT NOT NULL,
                    session_id TEXT,
                    purpose TEXT NOT NULL,
                    mode TEXT NOT NULL,
                    model TEXT NOT NULL,
                    prompt_tokens INTEGER NOT NULL DEFAULT 0,
                    cache_hit_tokens INTEGER NOT NULL DEFAULT 0,
                    cache_miss_tokens INTEGER NOT NULL DEFAULT 0,
                    completion_tokens INTEGER NOT NULL DEFAULT 0,
                    estimated_cost_cny REAL NOT NULL DEFAULT 0,
                    status TEXT NOT NULL,
                    error TEXT,
                    created_at TEXT NOT NULL
                );
                CREATE INDEX IF NOT EXISTS idx_agent_usage_created
                    ON agent_usage(created_at DESC);
                CREATE TABLE IF NOT EXISTS agent_response_cache (
                    cache_key TEXT PRIMARY KEY,
                    data_version TEXT NOT NULL,
                    response_text TEXT NOT NULL,
                    model TEXT NOT NULL,
                    created_at TEXT NOT NULL,
                    expires_at TEXT NOT NULL,
                    hit_count INTEGER NOT NULL DEFAULT 0
                );
                CREATE INDEX IF NOT EXISTS idx_agent_cache_expiry
                    ON agent_response_cache(expires_at);
                """
            )
            conn.commit()

    @staticmethod
    def estimate_cost(model: str, cache_hit: int, cache_miss: int, output: int) -> float:
        price = MODEL_PRICES_CNY.get(model, MODEL_PRICES_CNY["deepseek-v4-pro"])
        return round(
            (cache_hit * price["cache_hit"] + cache_miss * price["cache_miss"] + output * price["output"])
            / 1_000_000,
            8,
        )

    def check_budget(self) -> dict[str, Any]:
        summary = self.summary()
        today = summary["today"]
        month = summary["month"]
        reasons = []
        if today["api_calls"] >= self.settings.daily_call_limit:
            reasons.append(f"今日调用次数已达 {self.settings.daily_call_limit} 次")
        if today["input_tokens"] >= self.settings.daily_input_token_limit:
            reasons.append(f"今日输入额度已达 {self.settings.daily_input_token_limit} tokens")
        if today["output_tokens"] >= self.settings.daily_output_token_limit:
            reasons.append(f"今日输出额度已达 {self.settings.daily_output_token_limit} tokens")
        if month["estimated_cost_cny"] >= self.settings.monthly_budget_cny:
            reasons.append(f"本月估算费用已达 ¥{self.settings.monthly_budget_cny:g}")
        if reasons:
            raise BudgetExceeded("；".join(reasons) + "。已停止模型调用，可继续使用数据工作台。")
        return summary

    def record(
        self,
        *,
        request_id: str,
        session_id: str,
        purpose: str,
        mode: str,
        model: str,
        usage: Any = None,
        status: str = "success",
        error: str = "",
    ) -> dict[str, Any]:
        def read(name: str) -> int:
            if usage is None:
                return 0
            if isinstance(usage, dict):
                return int(usage.get(name) or 0)
            return int(getattr(usage, name, 0) or 0)

        prompt = read("prompt_tokens")
        hit = read("prompt_cache_hit_tokens")
        miss = read("prompt_cache_miss_tokens") or max(prompt - hit, 0)
        completion = read("completion_tokens")
        cost = self.estimate_cost(model, hit, miss, completion) if status == "success" else 0.0
        created_at = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO agent_usage
                   (usage_id,request_id,session_id,purpose,mode,model,prompt_tokens,
                    cache_hit_tokens,cache_miss_tokens,completion_tokens,estimated_cost_cny,
                    status,error,created_at)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                (
                    uuid.uuid4().hex, request_id, session_id, purpose, mode, model,
                    prompt, hit, miss, completion, cost, status, error[:1000], created_at,
                ),
            )
            conn.commit()
        return {"input_tokens": prompt, "output_tokens": completion, "estimated_cost_cny": cost}

    def summary(self) -> dict[str, Any]:
        now = datetime.now(timezone.utc)
        day_start = now.replace(hour=0, minute=0, second=0, microsecond=0).isoformat()
        month_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0).isoformat()

        def aggregate(since: str) -> dict[str, Any]:
            with self.connect() as conn:
                row = conn.execute(
                    """SELECT COUNT(*) AS api_calls,
                              COALESCE(SUM(prompt_tokens),0) AS input_tokens,
                              COALESCE(SUM(completion_tokens),0) AS output_tokens,
                              COALESCE(SUM(estimated_cost_cny),0) AS estimated_cost_cny
                       FROM agent_usage WHERE status='success' AND created_at>=?""",
                    (since,),
                ).fetchone()
            return {
                "api_calls": int(row["api_calls"]),
                "input_tokens": int(row["input_tokens"]),
                "output_tokens": int(row["output_tokens"]),
                "estimated_cost_cny": round(float(row["estimated_cost_cny"]), 6),
            }

        today, month = aggregate(day_start), aggregate(month_start)
        return {
            "today": today,
            "month": month,
            "limits": {
                "daily_calls": self.settings.daily_call_limit,
                "daily_input_tokens": self.settings.daily_input_token_limit,
                "daily_output_tokens": self.settings.daily_output_token_limit,
                "monthly_budget_cny": self.settings.monthly_budget_cny,
            },
        }

    def data_version(self) -> str:
        probes = (
            ("datasets", "captured_at"),
            ("catalog_items", "captured_at"),
            ("news_articles", "captured_at"),
            ("business_opportunities", "generated_at"),
            ("crm_leads", "updated_at"),
        )
        values: list[str] = []
        with self.connect() as conn:
            tables = {row[0] for row in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
            for table, column in probes:
                if table not in tables:
                    continue
                try:
                    row = conn.execute(f"SELECT COUNT(*), COALESCE(MAX({column}),'') FROM {table}").fetchone()
                    values.append(f"{table}:{row[0]}:{row[1]}")
                except sqlite3.OperationalError:
                    continue
        return hashlib.sha256("|".join(values).encode("utf-8")).hexdigest()[:24]

    @staticmethod
    def make_cache_key(message: str, mode: str, data_version: str) -> str:
        normalized = " ".join(message.casefold().split())
        return hashlib.sha256(
            f"{RESPONSE_CACHE_VERSION}|{mode}|{data_version}|{normalized}".encode("utf-8")
        ).hexdigest()

    def get_cache(self, cache_key: str, data_version: str) -> str | None:
        now = datetime.now(timezone.utc).isoformat()
        with self.connect() as conn:
            row = conn.execute(
                """SELECT response_text FROM agent_response_cache
                   WHERE cache_key=? AND data_version=? AND expires_at>?""",
                (cache_key, data_version, now),
            ).fetchone()
            if not row:
                return None
            conn.execute("UPDATE agent_response_cache SET hit_count=hit_count+1 WHERE cache_key=?", (cache_key,))
            conn.commit()
        return str(row["response_text"])

    def put_cache(self, cache_key: str, data_version: str, response_text: str, model: str) -> None:
        now = datetime.now(timezone.utc)
        expires = now + timedelta(seconds=self.settings.cache_ttl_seconds)
        with self.connect() as conn:
            conn.execute(
                """INSERT INTO agent_response_cache
                   (cache_key,data_version,response_text,model,created_at,expires_at,hit_count)
                   VALUES (?,?,?,?,?,?,0)
                   ON CONFLICT(cache_key) DO UPDATE SET
                     data_version=excluded.data_version,response_text=excluded.response_text,
                     model=excluded.model,created_at=excluded.created_at,
                     expires_at=excluded.expires_at,hit_count=0""",
                (cache_key, data_version, response_text, model, now.isoformat(), expires.isoformat()),
            )
            conn.execute("DELETE FROM agent_response_cache WHERE expires_at<=?", (now.isoformat(),))
            conn.commit()
