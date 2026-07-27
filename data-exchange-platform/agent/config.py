"""Local-only configuration and DeepSeek key management for the Agent."""

from __future__ import annotations

import hashlib
import json
import os
import re
import threading
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
ENV_PATH = Path(os.environ.get("DATA_EXCHANGE_ENV_PATH", str(PROJECT_ROOT / ".env")))
_KEY_STORE_LOCK = threading.RLock()

ALLOWED_ENV_KEYS = {
    "DEEPSEEK_API_KEY",
    "DEEPSEEK_BASE_URL",
    "DEEPSEEK_MODEL",
    "DEEPSEEK_DEEP_MODEL",
    "AGENT_DAILY_CALL_LIMIT",
    "AGENT_DAILY_INPUT_TOKEN_LIMIT",
    "AGENT_DAILY_OUTPUT_TOKEN_LIMIT",
    "AGENT_MONTHLY_BUDGET_CNY",
    "AGENT_MAX_OUTPUT_TOKENS",
    "AGENT_REPORT_MAX_OUTPUT_TOKENS",
    "AGENT_DEEP_MAX_OUTPUT_TOKENS",
    "AGENT_CONTEXT_MESSAGES",
    "AGENT_CACHE_TTL_SECONDS",
}


def _read_env_file() -> dict[str, str]:
    values: dict[str, str] = {}
    if not ENV_PATH.exists():
        return values
    for raw_line in ENV_PATH.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key not in ALLOWED_ENV_KEYS:
            continue
        if len(value) >= 2 and value[0] == value[-1] and value[0] in {'"', "'"}:
            value = value[1:-1]
        values[key] = value
    return values


def _value(name: str, default: str = "") -> str:
    return os.environ.get(name, _read_env_file().get(name, default))


def _int_value(name: str, default: int, minimum: int, maximum: int) -> int:
    try:
        return min(max(int(_value(name, str(default))), minimum), maximum)
    except (TypeError, ValueError):
        return default


def _float_value(name: str, default: float, minimum: float, maximum: float) -> float:
    try:
        return min(max(float(_value(name, str(default))), minimum), maximum)
    except (TypeError, ValueError):
        return default


@dataclass(frozen=True)
class AgentSettings:
    api_key: str
    base_url: str
    standard_model: str
    deep_model: str
    daily_call_limit: int
    daily_input_token_limit: int
    daily_output_token_limit: int
    monthly_budget_cny: float
    max_output_tokens: int
    report_max_output_tokens: int
    deep_max_output_tokens: int
    context_messages: int
    cache_ttl_seconds: int


def load_settings() -> AgentSettings:
    return AgentSettings(
        api_key=_value("DEEPSEEK_API_KEY"),
        base_url=_value("DEEPSEEK_BASE_URL", "https://api.deepseek.com").rstrip("/"),
        standard_model=_value("DEEPSEEK_MODEL", "deepseek-v4-flash"),
        deep_model=_value("DEEPSEEK_DEEP_MODEL", "deepseek-v4-pro"),
        daily_call_limit=_int_value("AGENT_DAILY_CALL_LIMIT", 100, 1, 10000),
        daily_input_token_limit=_int_value("AGENT_DAILY_INPUT_TOKEN_LIMIT", 500_000, 1000, 100_000_000),
        daily_output_token_limit=_int_value("AGENT_DAILY_OUTPUT_TOKEN_LIMIT", 100_000, 1000, 100_000_000),
        monthly_budget_cny=_float_value("AGENT_MONTHLY_BUDGET_CNY", 50.0, 0.1, 1_000_000),
        max_output_tokens=_int_value("AGENT_MAX_OUTPUT_TOKENS", 800, 128, 8000),
        report_max_output_tokens=_int_value("AGENT_REPORT_MAX_OUTPUT_TOKENS", 1600, 512, 8000),
        deep_max_output_tokens=_int_value("AGENT_DEEP_MAX_OUTPUT_TOKENS", 2000, 256, 16000),
        context_messages=_int_value("AGENT_CONTEXT_MESSAGES", 8, 2, 40),
        cache_ttl_seconds=_int_value("AGENT_CACHE_TTL_SECONDS", 21600, 60, 604800),
    )


def _validate_api_key(api_key: str) -> str:
    key = api_key.strip()
    if not re.fullmatch(r"sk-[A-Za-z0-9_-]{20,200}", key):
        raise ValueError("密钥格式不正确，应为以 sk- 开头的 DeepSeek API Key")
    return key


def _key_store_path() -> Path:
    return ENV_PATH.with_name("deepseek_keys.json")


def _key_id(key: str) -> str:
    return f"dsk_{hashlib.sha256(key.encode('utf-8')).hexdigest()[:16]}"


def _public_key(entry: dict, active_id: str | None) -> dict:
    secret = str(entry.get("secret") or "")
    suffix = secret[-6:] if secret else "------"
    return {
        "id": entry["id"],
        "masked": f"sk-••••••••{suffix}",
        "suffix": suffix,
        "created_at": entry.get("created_at"),
        "last_selected_at": entry.get("last_selected_at"),
        "active": entry["id"] == active_id,
    }


def _read_key_store_unlocked() -> dict:
    path = _key_store_path()
    if not path.exists():
        return {"version": 1, "active_id": None, "keys": []}
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError, TypeError):
        return {"version": 1, "active_id": None, "keys": []}
    keys = [
        entry for entry in payload.get("keys", [])
        if isinstance(entry, dict)
        and isinstance(entry.get("id"), str)
        and isinstance(entry.get("secret"), str)
        and re.fullmatch(r"sk-[A-Za-z0-9_-]{20,200}", entry["secret"])
    ]
    active_id = payload.get("active_id")
    if active_id not in {entry["id"] for entry in keys}:
        active_id = keys[0]["id"] if keys else None
    return {"version": 1, "active_id": active_id, "keys": keys}


def _write_key_store_unlocked(store: dict) -> None:
    path = _key_store_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = path.with_suffix(".json.tmp")
    tmp_path.write_text(
        json.dumps(store, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, path)


def _write_active_env_key(key: str | None) -> None:
    """Keep the selected key compatible with the existing settings loader."""
    lines = ENV_PATH.read_text(encoding="utf-8").splitlines() if ENV_PATH.exists() else []
    output: list[str] = []
    replaced = False
    for line in lines:
        if line.lstrip().startswith("DEEPSEEK_API_KEY="):
            if key:
                output.append(f"DEEPSEEK_API_KEY={key}")
            replaced = True
        else:
            output.append(line)
    if key and not replaced:
        if output and output[-1].strip():
            output.append("")
        output.extend([
            "# Local DeepSeek secret. This file is ignored by Git.",
            f"DEEPSEEK_API_KEY={key}",
        ])
    ENV_PATH.parent.mkdir(parents=True, exist_ok=True)
    tmp_path = ENV_PATH.with_suffix(".env.tmp")
    tmp_path.write_text("\n".join(output).rstrip() + "\n", encoding="utf-8")
    os.chmod(tmp_path, 0o600)
    os.replace(tmp_path, ENV_PATH)


def _ensure_legacy_key_unlocked(store: dict) -> dict:
    """Migrate the former single .env key into the list once."""
    if store["keys"]:
        return store
    legacy_key = _read_env_file().get("DEEPSEEK_API_KEY", "").strip()
    if not re.fullmatch(r"sk-[A-Za-z0-9_-]{20,200}", legacy_key):
        return store
    now = datetime.now(timezone.utc).isoformat()
    entry = {
        "id": _key_id(legacy_key),
        "secret": legacy_key,
        "created_at": now,
        "last_selected_at": now,
    }
    store = {"version": 1, "active_id": entry["id"], "keys": [entry]}
    _write_key_store_unlocked(store)
    return store


def list_api_keys() -> dict:
    """Return browser-safe metadata without exposing complete secrets."""
    with _KEY_STORE_LOCK:
        store = _ensure_legacy_key_unlocked(_read_key_store_unlocked())
        ordered = sorted(
            store["keys"],
            key=lambda entry: (entry["id"] != store["active_id"], entry.get("created_at") or ""),
        )
        return {
            "active_id": store["active_id"],
            "keys": [_public_key(entry, store["active_id"]) for entry in ordered],
        }


def save_api_key(api_key: str) -> dict:
    """Save a key, select it immediately, and return masked metadata."""
    key = _validate_api_key(api_key)
    now = datetime.now(timezone.utc).isoformat()
    with _KEY_STORE_LOCK:
        store = _ensure_legacy_key_unlocked(_read_key_store_unlocked())
        identifier = _key_id(key)
        existing = next((entry for entry in store["keys"] if entry["id"] == identifier), None)
        if existing:
            existing["secret"] = key
            existing["last_selected_at"] = now
            entry = existing
        else:
            entry = {
                "id": identifier,
                "secret": key,
                "created_at": now,
                "last_selected_at": now,
            }
            store["keys"].append(entry)
        store["active_id"] = identifier
        _write_key_store_unlocked(store)
        _write_active_env_key(key)
        return _public_key(entry, identifier)


def activate_api_key(key_id: str) -> tuple[str, dict]:
    with _KEY_STORE_LOCK:
        store = _ensure_legacy_key_unlocked(_read_key_store_unlocked())
        entry = next((item for item in store["keys"] if item["id"] == key_id), None)
        if not entry:
            raise KeyError(key_id)
        entry["last_selected_at"] = datetime.now(timezone.utc).isoformat()
        store["active_id"] = key_id
        _write_key_store_unlocked(store)
        _write_active_env_key(entry["secret"])
        return entry["secret"], _public_key(entry, key_id)


def delete_saved_api_key(key_id: str) -> tuple[str, dict]:
    with _KEY_STORE_LOCK:
        store = _ensure_legacy_key_unlocked(_read_key_store_unlocked())
        if key_id not in {entry["id"] for entry in store["keys"]}:
            raise KeyError(key_id)
        store["keys"] = [entry for entry in store["keys"] if entry["id"] != key_id]
        if store["active_id"] == key_id:
            store["active_id"] = store["keys"][0]["id"] if store["keys"] else None
        active_entry = next(
            (entry for entry in store["keys"] if entry["id"] == store["active_id"]),
            None,
        )
        _write_key_store_unlocked(store)
        _write_active_env_key(active_entry["secret"] if active_entry else None)
        return (
            active_entry["secret"] if active_entry else "",
            {
                "active_id": store["active_id"],
                "keys": [_public_key(entry, store["active_id"]) for entry in store["keys"]],
            },
        )


def remove_api_key() -> None:
    """Delete all locally saved DeepSeek keys."""
    with _KEY_STORE_LOCK:
        path = _key_store_path()
        if path.exists():
            path.unlink()
        _write_active_env_key(None)
