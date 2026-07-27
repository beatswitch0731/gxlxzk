"""数据交易所爬虫注册表。

部分历史爬虫源码在 2026-07-15 被替换成 0 字节占位文件，只留下与当前
Python 版本匹配的 ``.pyc`` 缓存。本模块集中隔离这个兼容层：能安全加载的
旧爬虫继续可用，无法加载的爬虫明确列在 ``SCRAPER_LOAD_ERRORS``，避免一个
损坏文件导致整个 Web 服务和全部爬虫都无法导入。
"""

from __future__ import annotations

from runtime_paths import configure_local_dependencies

configure_local_dependencies()

from .base import BaseScraper, DatasetItem, normalize_medical_subcategory, parse_data_count, parse_price
from .legacy_loader import CachedScraperUnavailable, load_cached_scraper_class


# exchange_id -> (历史模块名, 类名)
SCRAPER_SPECS = {
    "hzdex": ("hangzhou", "HangzhouScraper"),
    "shdexc": ("chinadep", "ShanghaiDataExchangeScraper"),
    "szdex": ("chinadep", "ShenzhenDataExchangeScraper"),
    "bjidex": ("beijing", "BeijingExchangeScraper"),
    "bjidex_detail": ("beijing_detail", "BeijingDetailScraper"),
    "sddep": ("shandong", "ShandongScraper"),
    "gzdex": ("guizhou", "GuizhouScraper"),
    "hainan": ("hainan", "HainanScraper"),
    "chinadep": ("chinadep", "ChinaDepScraper"),
    "gde_guangzhou": ("guangzhou", "GuangzhouScraper"),
    "tjbde": ("tianjin", "TianjinScraper"),
    "shanghai": ("shanghai", "ShanghaiScraper"),
    "qddata": ("qingdao", "QingdaoScraper"),
    "zzbdex": ("zhengzhou", "ZhengzhouScraper"),
    "hunandex": ("hunan", "HunanScraper"),
    "ccde": ("changchun", "ChangchunScraper"),
    "xmdex": ("xiamen", "XiamenScraper"),
    "sdex": ("sichuan", "SichuanScraper"),
    "nmdex": ("neimenggu", "NeimengguScraper"),
    "njdata": ("nanjing", "NanjingExchangeScraper"),
}

SCRAPER_REGISTRY = {}
SCRAPER_LOAD_ERRORS = {"fjbde": "尚未实现"}

for exchange_id, (module_name, class_name) in SCRAPER_SPECS.items():
    try:
        scraper_class = load_cached_scraper_class(module_name, class_name)
        SCRAPER_REGISTRY[exchange_id] = scraper_class
        globals()[class_name] = scraper_class
    except (CachedScraperUnavailable, ImportError, AttributeError) as exc:
        SCRAPER_LOAD_ERRORS[exchange_id] = str(exc)


def get_scraper(exchange_id: str, db_path: str) -> BaseScraper:
    """按交易所 ID 创建爬虫，并为不可用实现给出明确原因。"""
    scraper_class = SCRAPER_REGISTRY.get(exchange_id)
    if scraper_class is None:
        reason = SCRAPER_LOAD_ERRORS.get(exchange_id, "未知交易所")
        available = ", ".join(sorted(SCRAPER_REGISTRY))
        raise ValueError(f"Exchange '{exchange_id}' unavailable: {reason}. Available: {available}")
    return scraper_class(db_path)


__all__ = [
    "BaseScraper",
    "DatasetItem",
    "SCRAPER_LOAD_ERRORS",
    "SCRAPER_REGISTRY",
    "get_scraper",
    "normalize_medical_subcategory",
    "parse_data_count",
    "parse_price",
]
