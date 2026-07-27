# 中国数据交易所医疗数据集聚合平台

## 一、平台定位

实时聚合全国数据交易所的医疗相关数据集，统一字段、统一价格口径、统一来源溯源，支持按交易所/价格类型/医疗细分/数据量筛选与排序。平台的核心商务用途是建立数据交易价格证据账本与可比价格区间，帮助买方识别多付风险、卖方和代理商识别少报价造成的利润流失。六维估值模型只作为模型估算，不能替代外部市场证据。

## 二、架构图

```
┌─────────────────────────────────────────────────────────────────┐
│                        前端仪表盘 (Tailwind + Chart.js)            │
│  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐  │
│  │数据集浏览│ │定价估算器│ │Token计费│ │市场锚点 │ │质量报告 │  │
│  └─────────┘ └─────────┘ └─────────┘ └─────────┘ └─────────┘  │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                    FastAPI 后端 (Python 3.11+)                   │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌────────┐ │
│  │ /api/datasets│  │/api/pricing │  │ /api/quality│  │/api/...│ │
│  └─────────────┘  └─────────────┘  └─────────────┘  └────────┘ │
└─────────────────────────────────────────────────────────────────┘
                              │
              ┌───────────────┼───────────────┐
              ▼               ▼               ▼
        ┌─────────┐    ┌──────────┐    ┌──────────┐
        │ SQLite  │    │ 定价引擎  │    │ 质量引擎  │
        │ 数据库  │    │(六维+Token)│   │(EMR+价格) │
        └─────────┘    └──────────┘    └──────────┘
              │
              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      爬虫引擎 (Playwright + curl_cffi)             │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐      │
│  │杭州数所│ │北京数所│ │广州数所│ │山东数所│ │chinadep│      │
│  │ hzdex  │ │ bjidex │ │  gde   │ │ sddep  │ │ shdexc │      │
│  └────────┘ └────────┘ └────────┘ └────────┘ └────────┘      │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐                 │
│  │深圳数所│ │贵阳数所│ │海南数所│ │批量详情│                 │
│  │ szdex  │ │ gzdex  │ │ hainan │ │batch   │                 │
│  └────────┘ └────────┘ └────────┘ └────────┘                 │
└─────────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────────┐
│                      APScheduler 定时调度器                       │
│              每日爬取 + 变更检测 + 质量扫描                        │
└─────────────────────────────────────────────────────────────────┘
```

## 三、目录结构

```
data-exchange-platform/
├── server/                 # 唯一 Web 服务入口与主仪表盘
├── agent/                  # 智能助手 API、会话服务和独立页面
├── scraper/                # 爬虫框架；各交易所实现统一放在 sites/
├── pricing/                # 六维定价、市场锚点、EMR Schema、Token 模型
├── scheduler/              # 调度管理、健康监控、审批和策略学习
├── storage/                # 唯一正式 SQLite 数据库、Schema 和数据引擎
├── scripts/                # 初始化、爬取、健康检查、启动和工作区检查
├── docs/
│   ├── source-materials/   # 已集中归档的网页抓取物、样例和研究资料
│   └── legacy-hub-integration.md
├── tests/                  # 接口与爬虫检查
├── legacy/                 # 不参与主站运行的早期版本和数据库快照
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
└── README.md
```

相邻目录 `../data-exchange-hub` 是仍可独立运行的旧版运营台，不是第二个主工程。不要在两套 `.db` 文件之间手工复制表；迁移边界见 `docs/legacy-hub-integration.md`。

> 历史 `.venv/` 目录只是本地依赖包集合，不是标准虚拟环境。入口代码会把它作为系统依赖之后的后备路径。新建正式虚拟环境时请使用其他目录名（例如 `.venv-runtime`），不要继续往该目录混装。

## 四、API 文档

### 数据集管理

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/exchanges` | GET | 列出所有交易所 |
| `/api/datasets` | GET | 查询数据集列表（支持过滤、排序、分页） |
| `/api/datasets/{id}` | GET | 获取单个数据集详情 |
| `/api/datasets/compare` | GET | 对比两个数据集（`?a={id}&b={id}`） |
| `/api/stats` | GET | 统计面板 |

### 价格情报与报价防亏

页面入口：`http://127.0.0.1:8081/price-intelligence`

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/price-intelligence/overview` | GET | 证据、来源、核验和审查数量 |
| `/api/price-intelligence/evidence` | GET/POST | 查询或录入成交、挂牌、采购、报价证据 |
| `/api/price-intelligence/sync` | POST | 将现有明码价同步到证据账本 |
| `/api/price-intelligence/benchmark` | POST | 返回加权 P25/P50/P75、置信度和可比证据 |
| `/api/price-intelligence/review-quote` | POST | 按买方、卖方或中间商角色审查报价 |

价格口径必须区分成交价、挂牌价、预算/中标价、内部报价、行业调研和市场总规模。
市场总规模、无直接来源的行业均价以及缺少分母的总价不能进入单位价格基准。调度器在每次
交易所抓取结束后同步价格证据，并通过 `price_evidence_hourly` 每小时兜底刷新。

### 项目级业务 Skills

`.codex/skills/` 中的三个 Skill 是价格功能的内容规范和验收标准：

- `collect-price-evidence`：来源快照、时间、单位归一、零结果告警和入库门槛；
- `benchmark-dataset-price`：可比选择、来源权重、时间衰减、同交易去重和置信度门槛；
- `review-data-deal`：按买/卖/中间商角色计算差额、总暴露和谈判动作。

这些 Skill 的结构借鉴了 [msitarzewski/agency-agents](https://github.com/msitarzewski/agency-agents)
中“专门角色、明确流程、固定交付物、可量化成功指标”的模式，并按其 MIT 许可证用于本项目。

### 爬虫引擎

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/crawl/{exchange_id}` | POST | 触发单交易所列表抓取 |
| `/api/crawl/{exchange_id}/detail/{product_id}` | POST | 触发单产品详情抓取 |
| `/api/crawl/batch` | POST | 批量详情抓取（异步） |
| `/api/crawl/discover` | POST | 发现新产品ID（异步） |
| `/api/crawl/status/{job_id}` | GET | 查询异步任务状态 |
| `/api/crawl/logs` | GET | 爬虫日志 |

### 定价估算

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/pricing/estimate` | POST | 六维加权定价估算 |
| `/api/pricing/anchors` | GET | 市场锚点价格列表 |
| `/api/pricing/market-trend` | GET | 价格趋势（月度/交易所） |
| `/api/pricing/emr-schema` | GET | EMR 9表字段 Schema |
| `/api/pricing/examples` | GET | 预设示例 |
| `/api/pricing/token` | POST | Token 计费估算 |
| `/api/pricing/token-coefficients` | GET | Token 计费系数表 |

### 数据质量

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/quality/scan/{dataset_id}` | GET | 单数据集质量扫描 |
| `/api/quality/batch` | GET | 批量扫描所有数据集 |
| `/api/quality/{dataset_id}` | GET | 获取已保存的质量评分 |

### 调度器

| 端点 | 方法 | 说明 |
|------|------|------|
| `/api/scheduler/status` | GET | 调度器状态 |
| `/api/scheduler/add` | POST | 添加定时任务 |
| `/api/scheduler/{exchange_id}` | DELETE | 删除定时任务 |
| `/api/scheduler/pause` | POST | 暂停所有任务 |
| `/api/scheduler/resume` | POST | 恢复所有任务 |

## 五、启动方式

### 本地开发

```bash
cd E:/1work/data-exchange-platform

# 1. 创建虚拟环境并安装依赖
python -m venv .venv
.venv\Scripts\pip install -r requirements.txt
.venv\Scripts\playwright install

# 2. 初始化数据库并导入种子数据
python storage/init_db.py
python seed_data.py

# 3. 启动服务
python -m uvicorn server.app:app --host 0.0.0.0 --port 8081 --reload

# 4. 浏览器打开 http://localhost:8081
```

### DeepSeek 医疗商务 Agent

打开 `http://localhost:8081/agent`，点击右上角“设置”，填写已经重新生成的
DeepSeek API Key。密钥只写入本机 `.env`，不会返回到浏览器、写入数据库或提交到 Git。

默认使用 `deepseek-v4-flash` 非思考模式；只有显式选择“深度分析”才使用
`deepseek-v4-pro`。调用次数、输入/输出 tokens 和人民币估算费用会进入本地台账，
默认硬上限可在 `.env.example` 中查看和调整。Agent 工具全部只读，CRM 修改仍需在
客户跟进工作台由用户确认。

### Docker 部署

```bash
# 构建并启动
docker-compose up -d

# 查看日志
docker-compose logs -f app

# 健康检查
python scripts/health_check.py
```

## 六、爬虫使用

### 单交易所抓取

```bash
# 抓取杭州数交所列表
python run_scraper.py --exchange hzdex --keyword 医疗 --max-pages 3

# 抓取北数所单个产品详情
python run_scraper.py --exchange bjidex --detail 5549

# 抓取广州数交所
python run_scraper.py --exchange gde --keyword 医疗 --max-pages 3
```

### 批量详情抓取

```bash
# 1. 准备 CSV 文件 product_ids.csv
# exchange_id,product_id
# bjidex,5549
# bjidex,4167
# gde,xxx

# 2. 执行批量抓取
python run_scraper.py --batch product_ids.csv --batch-output results.csv --max-workers 3 --delay 0.5

# 或使用 scraper/batch_detail.py 直接执行
python scraper/batch_detail.py --input product_ids.csv --output results.csv
```

### 批量发现新数据集

```bash
# 通过 API 异步触发
curl -X POST http://localhost:8081/api/crawl/discover \
  -H "Content-Type: application/json" \
  -d '{"exchange_id":"hzdex","keyword":"医疗","max_pages":5}'
```

## 七、定价模型说明

### 六维加权定价模型

```
Price = Base(档位) × Π(六维系数) × ScaleFactor
输出区间 = [0.6×, 1.4×]  (议价带宽)
```

六维权重：
- 合规与权属 25%
- 数据质量 20%
- 稀缺性 20%
- 规模 15%
- 加工深度 10%
- 场景价值 10%

档位定义：
- **L1**: 单专科文本EMR（千级患者）— Base 3万（山东肝病锚点）
- **L2**: 专病高质量数据集（多模态/标注/随访）— Base 150万（宣武颈动脉支架锚点）
- **L3**: 县域/单院整院数据首单 — Base 45万（闽清锚点）
- **L4**: 万级患者影像/病理 — Base 200万（胸科医院结核锚点）

### 市场校准

`calibrate_with_market()` 是模型内部的锚点校准，只能标记为 `model_estimate`。真正的市场参考
由价格情报模块根据可验证外部证据计算 P25/P50/P75；证据少于 3 个观察或 2 个独立来源时，
页面必须显示“证据不足”，不得把模型结果称为市场价。

### Token计费体系（青岛数据集团标准）

```
Token = 基础记录数 × 疾病系数 × 模态系数 × 加工深度系数 × 合规系数
价格 = Token × 单价(0.5~2.0元/Token)
```

疾病系数：
- 常见病 1.0x, 高血压 1.2x, 糖尿病 1.3x
- 肿瘤 2.5x, 罕见病 4.0x, 心血管疾病 2.0x

## 八、数据质量评分

质量引擎从三个维度评分（0-100）：

1. **字段完整度 40%** — 对照 EMR 9表 schema（门诊病历、入院记录、病程记录、手术记录、出院记录、检验记录、检查记录、药品医嘱、非药品医嘱）
2. **价格一致性 30%** — 检测两次抓取间价格变动 >50% 则告警
3. **来源新鲜度 30%** — captured_at 距今越久分数越低

综合评分等级：
- A+ (≥90), A (≥80), B+ (≥70), B (≥60), C (≥50), D (<50)

## 九、已导入的真实数据示例

| 交易所 | 数据集 | 价格 | 质量 |
|--------|--------|------|------|
| 杭州数交所 | 蔡秀军教授"AI分身"之肝癌全景多模态高质量数据集 | 面议 | - |
| 山东数交所 | 山东肝病数据集（1000+例） | **30,000 元** | A |
| 福建大数据交易所 | 闽清县总医院3专科专病库数据集 | **450,000 元** | A |
| 上海数交所 | 头颈部肿瘤肠道菌群数据 | 面议 | - |
| 深圳数交所 | 进展性糖尿病视网膜病变定量化融合数据集 | 面议 | - |
| 北京国际大数据交易所 | CT胸部病变标注数据 | 面议 | - |
| 北数所 | 宣武医院颈动脉支架手术数据集 | **1,500,000 元** | A |
| 北数所 | 清华长庚医院肝癌钇90治疗数据集 | **>2,000,000 元** | A |
| 广州数交所 | 金域医学乳腺癌报告 | 首单（未公开） | - |

## 十、健康检查

```bash
python scripts/health_check.py
```

检查项：数据库连接、爬虫注册表、定价模块、质量引擎、Token计费、Playwright、curl_cffi。

## 十一、TODO

- [x] 定价估算器（六维模型 + 前端 + API）
- [x] 市场锚点展示（带来源URL）
- [x] 接入广州数交所爬虫
- [x] 北数所详情页批量抓取（curl_cffi）
- [x] 批量详情抓取脚本
- [x] 异步爬虫任务系统（batch + discover + status）
- [x] 数据集对比功能
- [x] 价格趋势图
- [x] Token计费体系
- [x] 实时数据质量评分引擎
- [x] 质量报告前端展示
- [x] 定时调度器（APScheduler）
- [x] Docker 部署配置
- [x] 健康检查脚本
- [ ] 对接更多交易所真实 API（如有）
- [ ] 增加数据变更告警（邮件/ webhook）
- [ ] 增加用户认证与权限管理
