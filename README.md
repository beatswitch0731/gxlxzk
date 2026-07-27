# 网站工作区导航

这个目录里的数据交易网站内容现按“主工程、旧版运营台、项目资料、业务原始材料”四类管理。以后开发请从主工程进入，不再直接使用根目录里散落的 HTML、JS 和 JSON。

## 1. 主工程

路径：[`data-exchange-platform`](data-exchange-platform/README.md)

这是当前唯一的主站工程，包含：

- FastAPI 统一后端与主仪表盘
- 全国数据交易所爬虫
- 六维定价、Token 计费与市场锚点
- 数据质量、需求匹配、智能调度
- 智能助手 `/agent`
- 旧版运营台统一跳转 `/legacy-hub`

常用命令：

```powershell
# 启动主站
.\start-websites.cmd

# 同时启动旧版运营台
.\start-websites.cmd -Legacy

# 检查目录与当前服务
.\check-websites.cmd
```

`.cmd` 入口已经处理本机 PowerShell 执行策略；如直接运行 `.ps1`，需要自行允许脚本执行。

主站默认地址：<http://127.0.0.1:8081/>；全国数据集与全球情报驾驶舱：<http://127.0.0.1:8081/intelligence>

## 2. 旧版运营台

路径：[`data-exchange-hub`](data-exchange-hub/USER_MANUAL.md)

这是 legacy 工程，保留主工程暂未完全迁移的联系方式维护、资讯、平台评分、API 密钥管理等功能。它使用另一套 SQLite 数据模型，当前不与主库强行合并，以免丢字段或污染数据。

旧版默认地址：<http://127.0.0.1:8000/>

功能边界与后续迁移顺序见 [`data-exchange-platform/docs/legacy-hub-integration.md`](data-exchange-platform/docs/legacy-hub-integration.md)。

## 3. 已归档的网站相关资料

原先散落在根目录的网页抓取文件、样例 JSON、核验报告、图表和定价技能压缩包，已统一移动到：

[`data-exchange-platform/docs/source-materials`](data-exchange-platform/docs/source-materials/README.md)

## 4. 未纳入网站工程的内容

根目录中的公司 PDF、PPTX、DOCX 属于业务原始材料；`Obsidian` 是独立软件目录；`kimicode` 当前为空。为避免改变外部使用方式，这些内容未移动。隐藏的 `.codebuddy`、`.workbuddy` 也保持原样。
