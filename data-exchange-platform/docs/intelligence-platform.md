# 全国数据集与全球产业情报平台

## 当前能力

- 统一注册公开数据集、新闻、官方门户监测三类来源。
- 每次抓取记录请求结果、条目数、新增数、更新数、耗时与错误。
- 原始响应按日期压缩保存到 `storage/snapshots/`，数据库保存 SHA-256、来源 URL、HTTP 状态和抓取时间。
- 对抓取失败、解析结果为 0、超过时效 SLA 三类情况自动生成告警；来源恢复后自动关闭对应告警。
- 数据集记录保存首次发现、最后发现、来源更新时间和本次采集时间。
- 新闻按中国/全球、主题、关键词和时间检索，并生成带来源的咨询摘要。

## 首批来源

当前启用 36 个唯一来源；上海、全国聚合、北京详情等历史别名已经退役，不再重复调度或重复报警。来源类型包括数据目录、产业新闻、官方采购需求和门户监测。

数据集来源包括魔搭医疗数据集、Hugging Face 医疗及中文医疗数据集、英国国家数据目录健康数据、联合国人道数据交换平台健康数据。

国内官方监测包括国家数据集管理服务平台、国家公共数据资源登记平台、国家数据局官方动态。

新闻来源包括中国数据要素产业聚合、全球数据产业聚合、GDELT 全球医疗数据资讯和 WHO 全球卫生动态。

来源配置位于 `intelligence/sources.py`。优先使用公开 API、RSS 和官方公开页面；不绕过登录、付费、验证码或访问控制。

## 调度

主服务启动时会自动注册来源任务：

- 新闻：每 60–120 分钟；
- 数据集目录：每 120–360 分钟；
- 国家级门户在线监测：每 360 分钟；
- 时效检查：每小时；
- 原有数据质量扫描：每日一次。

可用环境变量：

- `ENABLE_SCHEDULER=0`：主进程不启动调度器，适用于 Docker 中独立 scheduler 容器；
- `INTEL_CRAWL_ON_START=0`：注册周期任务，但启动后不立即执行首轮抓取。

## 使用

```powershell
# 查看来源
python scripts/run_intelligence.py --list

# 抓取全部数据集来源
python scripts/run_intelligence.py --kind dataset

# 抓取全部新闻来源
python scripts/run_intelligence.py --kind news

# 抓取指定来源
python scripts/run_intelligence.py --source cn_modelscope_medical
```

驾驶舱：`http://127.0.0.1:8081/intelligence`

主要 API：

- `GET /api/intelligence/overview`
- `GET /api/intelligence/sources`
- `POST /api/intelligence/crawl?kind=dataset|news|monitor`
- `POST /api/intelligence/crawl/{source_id}`
- `GET /api/intelligence/catalog`
- `GET /api/intelligence/news`
- `GET /api/intelligence/briefing`
- `GET /api/intelligence/alerts`
- `GET /api/intelligence/runs`
- `GET /api/intelligence/snapshots`

## 全国扩展方式

“全国全网”不是一次写死一批页面，而是持续维护来源注册表。后续接入按可靠性排序：

1. 国家和省市开放数据平台公开 API；
2. 数据交易机构、数据产品登记机构公开 API；
3. AI 数据集社区和科研数据中心公开 API；
4. RSS/Atom；
5. 在许可范围内解析公开 HTML；
6. 需要账号、合同或 API Key 的来源，取得授权后再启用专用适配器。

每个新来源上线前必须通过：非 0 结果、来源 URL 可追溯、更新时间可解释、重复数据可控、失败与过期告警有效五项验收。

## 2026-07-16 国内来源首轮普查与核心修复

首轮普查报告保存在 `storage/reports/exchange-audit-20260716-132108.json`。23 个国内来源中，初始结果为 9 个成功、12 个空结果、2 个连接失败。随后优先修复并回归六个核心来源：

- 上海数据交易所：官方公开产品接口，按“医疗”返回 32 条；
- 杭州数据交易所：官方商城接口，按“医疗”返回 53 条；
- 山东数据交易中心：官方登记页，解析 9 条当前登记；
- 深圳数据交易所：官方数据产权登记接口，返回 1 条医疗登记；
- 广州数据交易所：官方产品接口，全量 44 页、4,283 条，日常使用增量检查点；
- 北京国际大数据交易所：现有抓取器回归成功，返回 14 条。

六个来源均保留本次原始响应快照、SHA-256、来源 URL、抓取时间和运行结果。对应的零结果或来源错误告警在成功恢复后自动关闭。

## 医疗商务机会榜单

榜单从目录和产业新闻中筛选医疗相关记录，并按四个可解释维度计算 0–100 分：战略匹配 35 分、商务信号 30 分、时效性 20 分、数据完备度 15 分。结果保存到 `business_opportunities`，调度器每小时重新计算。

- `GET /api/intelligence/opportunities`
- `POST /api/intelligence/opportunities/refresh`

榜单输出机会类型、评分拆解、命中关键词、来源与更新时间，并给出下一步商务动作。评分用于线索排序，不替代对采购主体、预算、授权边界和数据合规性的人工核验。

## 2026-07-17 生产化升级

### 常驻服务

网页服务和调度器是两个独立进程，分别由 Windows 任务计划程序在当前用户登录时启动；进程退出后由监督脚本自动拉起。`/health` 同时报告 web 与 scheduler 心跳。

```powershell
# 安装并立即启动
powershell -ExecutionPolicy Bypass -File scripts/install_autostart.ps1

# 移除登录自启
powershell -ExecutionPolicy Bypass -File scripts/uninstall_autostart.ps1
```

### 时间与证据可信度

- `published_at`、`source_updated_at`、`captured_at` 分开保存；抓取时间不参与榜单时效分。
- 中国官方页面的无时区日期按 `Asia/Shanghai` 解释后统一保存为 UTC。
- 记录保存 `date_confidence` 和 `evidence_score`；榜单保存可信度与证据完整度。
- 官方声明日期、来源声明日期和未知日期采用不同的时效权重。

### 分页与检查点

支持 ModelScope、CKAN、杭州、上海、深圳、广州和中国政府采购网分页。首次或超过全量周期执行完整同步，其余任务只抓最新页；每次记录抓取模式、页数、官方总量和检查点。

- `GET /api/intelligence/checkpoints`
- `POST /api/intelligence/crawl/{source_id}?full=true`

### 真实采购需求

已接入财政部中国政府采购网的地方公开招标、中央公开招标和竞争性磋商三类官方公告。详情页提取采购人、项目编号、预算、截止日期和联系人；这类记录固定标记为 `buyer_signal`，不再与普通产品混淆。

### 客户跟进工作台

驾驶舱“客户跟进工作台”支持机会转线索、手工建线索、阶段、优先级、负责人、预算、截止日期、联系人、下一步行动、跟进历史及 CSV 导出。

- `GET/POST /api/intelligence/leads`
- `POST /api/intelligence/leads/from-opportunity/{id}`
- `PATCH /api/intelligence/leads/{id}`
- `GET/POST /api/intelligence/leads/{id}/activities`
- `GET /api/intelligence/leads-export.csv`
