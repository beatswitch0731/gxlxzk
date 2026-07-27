# 交易所爬虫源码恢复区

原 `sites/*.py` 文件在 2026-07-15 已全部变成 0 字节占位文件，现已移动到 `legacy/empty-scraper-stubs/sites/`，避免继续伪装成有效源码。

当前仍可执行的历史实现由 `scraper/legacy_loader.py` 从当前 Python 版本对应的字节码缓存中隔离加载。新的或恢复出的交易所爬虫源码应放回本目录，并随后移除注册表中的字节码兼容逻辑。

恢复优先级与当前可用情况可通过以下命令查看：

```powershell
E:\5e\python\python.exe scripts\run_scraper.py --list
```
