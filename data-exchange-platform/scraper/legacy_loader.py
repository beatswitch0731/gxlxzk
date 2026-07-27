"""隔离加载仍可用的历史爬虫字节码。

这是源码恢复前的临时兼容层，不是长期发布形式。加载器只读取当前 Python
解释器标签对应的缓存，绝不会尝试跨版本执行 ``.pyc``。
"""

from __future__ import annotations

import importlib.machinery
import importlib.util
import os
import sys
from types import ModuleType


SCRAPER_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT_ROOT = os.path.dirname(SCRAPER_DIR)
CACHE_DIR = os.path.join(PROJECT_ROOT, "legacy", "scraper-bytecode")
_MODULE_CACHE: dict[str, ModuleType] = {}


class CachedScraperUnavailable(ImportError):
    """当前解释器没有可执行的历史爬虫缓存。"""


def load_cached_module(module_name: str) -> ModuleType:
    if module_name in _MODULE_CACHE:
        return _MODULE_CACHE[module_name]

    cache_tag = sys.implementation.cache_tag
    cache_path = os.path.join(CACHE_DIR, f"{module_name}.{cache_tag}.pyc")
    if not os.path.isfile(cache_path):
        raise CachedScraperUnavailable(
            f"缺少当前解释器缓存 {os.path.basename(cache_path)}；需要从源码恢复"
        )

    qualified_name = f"scraper.{module_name}"
    loader = importlib.machinery.SourcelessFileLoader(qualified_name, cache_path)
    spec = importlib.util.spec_from_loader(qualified_name, loader)
    if spec is None:
        raise CachedScraperUnavailable(f"无法创建模块规范: {qualified_name}")

    module = importlib.util.module_from_spec(spec)
    sys.modules[qualified_name] = module
    try:
        loader.exec_module(module)
    except Exception:
        sys.modules.pop(qualified_name, None)
        raise

    _MODULE_CACHE[module_name] = module
    return module


def load_cached_scraper_class(module_name: str, class_name: str):
    module = load_cached_module(module_name)
    try:
        return getattr(module, class_name)
    except AttributeError as exc:
        raise CachedScraperUnavailable(
            f"历史模块 {module_name} 不包含 {class_name}"
        ) from exc
