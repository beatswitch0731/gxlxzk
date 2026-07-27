# 历史爬虫字节码

这里保存源码丢失后仅存的交易所爬虫字节码，供 `scraper/legacy_loader.py` 临时兼容加载。

- 加载器只执行与当前 `sys.implementation.cache_tag` 完全匹配的文件。
- Python 3.12 缓存仅用于后续源码恢复研究，Python 3.13 不会跨版本加载它。
- 这些文件不是长期源码；从备份或上游仓库找回 `.py` 后应替换兼容层。
