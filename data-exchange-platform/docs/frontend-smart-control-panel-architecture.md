# 数据资产定价平台 — 前端智能控制面板架构方案

> **版本**: v1.0  
> **日期**: 2026-07-14  
> **作者**: 平台高级架构师  
> **定位**: 这不是简单的自动爬虫，而是一个具备"智能决策、人机协同、质量感知、策略学习"四大核心特征的**智能控制平台**。

---

## 目录

1. [总体架构概览](#1-总体架构概览)
2. [核心特征设计](#2-核心特征设计)
3. [模块详细设计](#3-模块详细设计)
   - 3.1 智能决策引擎 (Intelligent Decision Engine)
   - 3.2 人机协同中心 (Human-Machine Collaboration Hub)
   - 3.3 质量感知系统 (Quality-Aware System)
   - 3.4 策略学习模块 (Strategy Learning Module)
   - 3.5 调度执行层 (Scheduling & Execution Layer)
   - 3.6 前端交互面板 (Frontend Control Panel)
4. [数据流设计](#4-数据流设计)
5. [API 设计规范](#5-api-设计规范)
6. [状态机定义](#6-状态机定义)
7. [前端交互设计](#7-前端交互设计)
8. [数据库扩展 Schema](#8-数据库扩展-schema)
9. [部署与运维](#9-部署与运维)
10. [附录：参考代码映射](#10-附录参考代码映射)

---

## 1. 总体架构概览

### 1.1 架构全景图（文字描述）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           前端智能控制面板 (Frontend)                         │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐  │
│  │ 决策仪表盘   │ │ 任务审批台   │ │ 质量监控屏   │ │ 策略学习可视化       │  │
│  │ (Dashboard) │ │ (Approval)  │ │ (Quality)   │ │ (Strategy Learning) │  │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼ REST/WebSocket
┌─────────────────────────────────────────────────────────────────────────────┐
│                         API 网关层 (FastAPI Backend)                          │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐  │
│  │ /api/smart/*│ │ /api/collab/*│ │ /api/quality/*│ │ /api/learn/*       │  │
│  └─────────────┘ └─────────────┘ └─────────────┘ └─────────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
│  智能决策引擎         │  │  人机协同中心         │  │  质量感知系统         │
│  (Decision Engine)   │  │  (Collaboration Hub) │  │  (Quality System)    │
│                      │  │                      │  │                      │
│  • 爬取时机决策        │  │  • 任务建议生成       │  │  • 爬前质量评估       │
│  • 目标选择算法        │  │  • 人工确认工作流      │  │  • 爬后质量验证       │
│  • 策略参数优化        │  │  • 异常告警通知        │  │  • 质量趋势追踪       │
│  • 风险预测模型        │  │  • 反馈闭环处理        │  │  • 自动修复建议       │
└──────────────────────┘  └──────────────────────┘  └──────────────────────┘
                    │                 │                 │
                    └─────────────────┼─────────────────┘
                                      ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                         调度执行层 (Scheduling Layer)                         │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  APScheduler (BackgroundScheduler)                                  │   │
│  │  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌──────────────────┐  │   │
│  │  │ 定时任务    │ │ 间隔任务    │ │ 变更检测    │ │ 质量扫描任务      │  │   │
│  │  │ (Cron)     │ │ (Interval) │ │ (Detect)   │ │ (Quality Scan)  │  │   │
│  │  └────────────┘ └────────────┘ └────────────┘ └──────────────────┘  │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
                                      │
                    ┌─────────────────┼─────────────────┐
                    ▼                 ▼                 ▼
┌──────────────────────┐  ┌──────────────────────┐  ┌──────────────────────┐
│   爬虫引擎层          │  │    数据存储层         │  │   策略学习模块        │
│  (Scraper Engine)    │  │   (Storage Layer)    │  │  (Learning Module)   │
│                      │  │                      │  │                      │
│  • BaseScraper       │  │  • SQLite (data_exchange.db)              │  │
│  • 20+ 交易所适配器   │  │  • datasets          │  │  • 成功/失败模式记录   │
│  • 反爬策略          │  │  • crawl_logs        │  │  • 参数优化建议       │
│  • 批量详情抓取      │  │  • dataset_quality   │  │  • 策略效果评估       │
│                      │  │  • crawl_jobs        │  │  • 自适应阈值调整     │
│                      │  │  • smart_* (新增)    │  │  • 知识库积累         │
└──────────────────────┘  └──────────────────────┘  └──────────────────────┘
```

### 1.2 与现有系统的集成关系

| 现有模块 | 文件路径 | 在智能面板中的角色 |
|---------|---------|----------------|
| 调度器 | `scheduler/scheduler.py` | 核心调度执行层，被智能决策引擎动态控制 |
| 后端 API | `server/app.py` | API 网关基础，扩展智能控制端点 |
| 质量引擎 | `storage/quality_engine.py` | 质量感知系统的核心评分引擎 |
| 爬虫基类 | `scraper/base.py` | 调度执行层的执行单元 |
| 数据库 | `storage/data_exchange.db` | 扩展智能控制相关表 |

---

## 2. 核心特征设计

### 2.1 四大核心特征矩阵

| 核心特征 | 解决的问题 | 关键能力 | 实现模块 |
|---------|-----------|---------|---------|
| **智能决策** | 何时爬？爬什么？怎么爬？ | 时机预测、目标排序、参数优化 | 智能决策引擎 |
| **人机协同** | 全自动不可靠，全人工效率低 | 平台建议 + 人工确认 + 反馈闭环 | 人机协同中心 |
| **质量感知** | 爬了垃圾数据怎么办？ | 爬前评估、爬后验证、质量追踪 | 质量感知系统 |
| **策略学习** | 同样的错误反复犯 | 成功/失败模式记录、自适应优化 | 策略学习模块 |

### 2.2 特征交互关系

```
                    ┌─────────────────┐
                    │   人机协同中心    │
                    │  (Human-in-loop) │
                    └────────┬────────┘
                             │ 建议/确认/反馈
         ┌───────────────────┼───────────────────┐
         ▼                   ▼                   ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  智能决策引擎     │ │  质量感知系统     │ │  策略学习模块     │
│  (When/What/How)│ │ (Pre/Post Check)│ │ (Learn/Adapt)   │
└────────┬────────┘ └────────┬────────┘ └────────┬────────┘
         │                   │                   │
         └───────────────────┼───────────────────┘
                             ▼
                    ┌─────────────────┐
                    │   调度执行层     │
                    │  (Scheduler)   │
                    └─────────────────┘
```

---

## 3. 模块详细设计

---

### 3.1 智能决策引擎 (Intelligent Decision Engine)

#### 3.1.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    智能决策引擎                              │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              决策输入层 (Decision Input)              │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 数据新鲜度 │ │ 历史成功率 │ │ 目标价值分 │ │ 资源负载│ │  │
│  │  │  信号     │ │   统计    │ │   排序    │ │  监控  │ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              决策核心层 (Decision Core)              │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  爬取时机决策  │  │  目标选择决策  │  │  参数优化   │ │  │
│  │  │  (Timing)    │  │  (Targeting)  │  │ (Tuning)   │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 新鲜度阈值  │  │ • 价值评分   │  │ • 并发数   │ │  │
│  │  │ • 变更频率    │  │ • 成功率排序  │  │ • 重试次数 │ │  │
│  │  │ • 时间窗口    │  │ • 优先级队列  │  │ • 超时设置 │ │  │
│  │  │ • 资源预测    │  │ • 依赖关系   │  │ • 深度控制 │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              决策输出层 (Decision Output)           │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 执行计划  │ │ 任务队列  │ │ 资源分配  │ │ 风险报告│ │  │
│  │  │  (Plan)  │ │ (Queue)  │ │ (Alloc)  │ │ (Risk) │ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.1.2 数据流

```
[数据新鲜度信号] ──► [新鲜度评估] ──► [时机决策] ──► [生成执行计划]
       │                                    │
       ▼                                    ▼
[历史爬取日志] ──► [成功率统计] ──► [目标排序] ──► [生成任务队列]
       │                                    │
       ▼                                    ▼
[当前系统负载] ──► [资源评估] ──► [参数调优] ──► [生成资源分配]
```

#### 3.1.3 API 设计

```python
# ===== 智能决策引擎 API =====

# 获取智能执行建议（何时爬、爬什么、怎么爬）
GET  /api/smart/recommendation
     ?exchange_id={optional}      # 指定交易所，不指定则全平台
     &strategy={aggressive|balanced|conservative}  # 策略激进程度

Response 200:
{
    "recommendation_id": "rec-20260714-001",
    "generated_at": "2026-07-14T06:00:00+08:00",
    "strategy": "balanced",
    "summary": {
        "total_exchanges": 20,
        "recommended_now": 5,       # 建议立即执行的
        "recommended_soon": 8,    # 建议接下来 6h 内执行的
        "recommended_later": 7,   # 建议延后执行的
        "risk_warnings": 2
    },
    "recommendations": [
        {
            "exchange_id": "hzdex",
            "exchange_name": "杭州数据交易所",
            "action": "crawl_now",          # crawl_now | crawl_soon | wait | skip
            "priority": 95,                 # 0-100 优先级分数
            "reasoning": {
                "freshness_score": 30,     # 数据新鲜度低（0-100）
                "success_rate": 0.95,       # 历史成功率
                "value_score": 88,         # 目标价值分
                "risk_level": "low",       # low | medium | high
                "reasons": [
                    "数据已过期 15 天",
                    "历史成功率 95%",
                    "上次爬取发现 12 条新数据"
                ]
            },
            "suggested_params": {
                "keyword": "医疗",
                "max_pages": 8,            # 智能推荐页数（基于历史成功率）
                "timeout": 30,             # 超时秒数
                "retry_count": 2,          # 重试次数
                "concurrent_workers": 3    # 并发数
            },
            "estimated": {
                "duration_seconds": 180,   # 预估执行时间
                "new_items_expected": 15,   # 预估新数据量
                "success_probability": 0.92 # 预估成功概率
            }
        }
    ],
    "risk_warnings": [
        {
            "level": "high",
            "exchange_id": "bjidex",
            "message": "该交易所近期反爬策略升级，建议降低频率",
            "suggested_action": "reduce_frequency"
        }
    ]
}

# 执行智能推荐（需要人工确认或自动执行）
POST /api/smart/execute
Body:
{
    "recommendation_id": "rec-20260714-001",
    "confirmation_mode": "manual",  # manual | auto（自动模式需配置）
    "selected_exchanges": ["hzdex", "chinadep"],  # 人工确认时选择部分执行
    "override_params": {           # 可选：覆盖推荐参数
        "hzdex": {"max_pages": 10}
    }
}

Response 202:
{
    "execution_id": "exec-20260714-001",
    "status": "accepted",
    "jobs_created": [
        {"exchange_id": "hzdex", "job_id": "job-hzdex-001"},
        {"exchange_id": "chinadep", "job_id": "job-chinadep-001"}
    ],
    "estimated_completion": "2026-07-14T06:05:00+08:00"
}

# 获取决策历史与效果追踪
GET /api/smart/history
     ?limit=50&offset=0

Response 200:
{
    "total": 150,
    "recommendations": [
        {
            "recommendation_id": "rec-20260713-001",
            "generated_at": "2026-07-13T06:00:00+08:00",
            "strategy": "balanced",
            "accuracy": 0.87,              # 推荐准确度（实际 vs 预估）
            "outcomes": {
                "total_recommended": 5,
                "executed": 5,
                "successful": 4,
                "failed": 1,
                "new_items_found": 45,
                "estimated_vs_actual": 0.92
            }
        }
    ]
}
```

#### 3.1.4 状态机

```
                    ┌─────────────┐
                    │   IDLE      │
                    │  (空闲状态)  │
                    └──────┬──────┘
                           │ 触发条件满足
                           ▼
                    ┌─────────────┐
                    │  ANALYZING  │
                    │  (分析状态)  │
                    │ 收集信号数据  │
                    └──────┬──────┘
                           │ 分析完成
                           ▼
                    ┌─────────────┐
              ┌────►│  DECIDING   │◄────┐
              │     │  (决策状态)  │     │
              │     │ 生成执行建议  │     │
              │     └──────┬──────┘     │
              │            │            │
      人工拒绝 │            ▼ 人工确认   │ 自动模式
      或跳过   │     ┌─────────────┐    │
              │     │  CONFIRMED  │    │
              │     │  (已确认)    │    │
              │     └──────┬──────┘    │
              │            │ 调度执行   │
              │            ▼           │
              │     ┌─────────────┐   │
              │     │  EXECUTING  │   │
              │     │  (执行中)    │   │
              │     └──────┬──────┘   │
              │            │ 执行完成  │
              │            ▼          │
              │     ┌─────────────┐  │
              └─────┤  EVALUATING │──┘
                    │  (评估状态)  │
                    │ 记录效果反馈  │
                    └──────┬──────┘
                           │ 评估完成
                           ▼
                    ┌─────────────┐
                    │   IDLE      │
                    │  (返回空闲)  │
                    └─────────────┘
```

**状态转换表：**

| 当前状态 | 事件 | 下一状态 | 触发条件 |
|---------|------|---------|---------|
| IDLE | `trigger_analyze` | ANALYZING | 定时触发 / 手动触发 / 事件触发 |
| ANALYZING | `analysis_complete` | DECIDING | 数据收集完成 |
| DECIDING | `manual_confirm` | CONFIRMED | 用户在前端确认执行 |
| DECIDING | `auto_execute` | EXECUTING | 自动模式且置信度 > threshold |
| DECIDING | `manual_reject` | IDLE | 用户拒绝或跳过 |
| CONFIRMED | `schedule_execute` | EXECUTING | 任务加入调度队列 |
| EXECUTING | `execution_complete` | EVALUATING | 任务执行完成（成功/失败） |
| EVALUATING | `evaluation_complete` | IDLE | 效果评估完成，记录学习数据 |

---

### 3.2 人机协同中心 (Human-Machine Collaboration Hub)

#### 3.2.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    人机协同中心                                │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              建议生成层 (Suggestion Engine)           │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 爬取建议  │ │ 参数建议  │ │ 修复建议  │ │ 告警建议│ │  │
│  │  │ (Crawl)  │ │ (Params) │ │ (Repair) │ │ (Alert)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              工作流引擎 (Workflow Engine)             │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  待确认队列    │  │  审批工作流    │  │  反馈收集   │ │  │
│  │  │  (Pending)   │  │  (Approval)  │  │ (Feedback) │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 新任务建议  │  │ • 单级审批   │  │ • 成功确认  │ │  │
│  │  │ • 异常告警    │  │ • 多级审批   │  │ • 失败报告  │ │  │
│  │  │ • 修复方案    │  │ • 超时处理   │  │ • 参数修正  │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              通知通道层 (Notification Channel)        │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 前端推送  │ │ 邮件通知  │ │ 飞书/钉钉 │ │ Webhook│ │  │
│  │  │ (WebSocket)│ │ (Email) │ │ (IM)    │ │        │ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.2.2 数据流

```
[智能决策引擎] ──► [生成建议] ──► [建议队列] ──► [前端推送通知]
                                           │
                                           ▼
[用户操作] ──► [确认/拒绝/修改] ──► [工作流状态更新] ──► [执行或归档]
                                           │
                                           ▼
                                    [反馈记录] ──► [策略学习模块]
```

#### 3.2.3 API 设计

```python
# ===== 人机协同中心 API =====

# 获取待确认的建议列表
GET /api/collab/pending
     ?type={crawl|repair|alert|all}   # 建议类型过滤
     &priority={high|medium|low|all}   # 优先级过滤
     &limit=20&offset=0

Response 200:
{
    "total_pending": 15,
    "items": [
        {
            "suggestion_id": "sg-20260714-001",
            "type": "crawl",
            "priority": "high",
            "created_at": "2026-07-14T05:30:00+08:00",
            "expires_at": "2026-07-14T07:30:00+08:00",  # 建议有效期
            "title": "建议立即爬取杭州数据交易所",
            "description": "数据已过期 15 天，历史成功率 95%，预估可发现 15 条新数据",
            "proposed_action": {
                "action_type": "crawl",
                "exchange_id": "hzdex",
                "params": {"keyword": "医疗", "max_pages": 8}
            },
            "context": {
                "freshness_days": 15,
                "success_rate": 0.95,
                "last_crawl_items": 12,
                "risk_level": "low"
            },
            "status": "pending",  # pending | confirmed | rejected | expired | executed
            "auto_execute_at": null  # 若用户不处理，自动执行时间（可配置）
        },
        {
            "suggestion_id": "sg-20260714-002",
            "type": "alert",
            "priority": "high",
            "title": "北京数据交易所反爬策略升级告警",
            "description": "最近 3 次爬取均失败，错误码 403，建议暂停爬取并调整策略",
            "proposed_action": {
                "action_type": "pause",
                "exchange_id": "bjidex",
                "params": {"duration_hours": 24}
            },
            "status": "pending"
        }
    ]
}

# 确认或拒绝建议
POST /api/collab/{suggestion_id}/action
Body:
{
    "action": "confirm",      # confirm | reject | modify | defer
    "comment": "同意执行，但增加页数到10",
    "override_params": {      # action=modify 时使用
        "max_pages": 10
    },
    "defer_minutes": 0       # action=defer 时使用
}

Response 200:
{
    "suggestion_id": "sg-20260714-001",
    "action": "confirm",
    "new_status": "confirmed",
    "executed": true,
    "job_id": "job-hzdex-001",
    "message": "建议已确认，任务已加入执行队列"
}

# 获取协同工作流状态
GET /api/collab/workflow/{workflow_id}

Response 200:
{
    "workflow_id": "wf-20260714-001",
    "type": "crawl_approval",
    "status": "in_progress",  # pending | in_progress | completed | cancelled
    "steps": [
        {
            "step": 1,
            "name": "系统建议生成",
            "status": "completed",
            "completed_at": "2026-07-14T05:30:00+08:00"
        },
        {
            "step": 2,
            "name": "用户确认",
            "status": "in_progress",
            "assigned_to": "operator_001",
            "deadline": "2026-07-14T07:30:00+08:00"
        },
        {
            "step": 3,
            "name": "自动执行",
            "status": "pending"
        },
        {
            "step": 4,
            "name": "结果验证",
            "status": "pending"
        }
    ],
    "current_step": 2
}

# 提交执行反馈（用于策略学习）
POST /api/collab/feedback
Body:
{
    "suggestion_id": "sg-20260714-001",
    "feedback_type": "outcome",  # outcome | param_adjust | quality_issue | other
    "rating": 5,                  # 1-5 满意度评分
    "actual_outcome": {
        "success": true,
        "items_found": 18,
        "duration_seconds": 165,
        "new_items": 15
    },
    "comments": "实际发现比预估多3条，执行时间比预估短",
    "improvement_suggestions": ["可以适当提高页数预估"]
}

Response 200:
{
    "feedback_id": "fb-20260714-001",
    "status": "recorded",
    "learning_applied": true,     # 是否已应用到策略学习
    "message": "反馈已记录，将用于优化后续推荐算法"
}
```

#### 3.2.4 状态机

```
建议生命周期状态机：

    ┌─────────────┐
    │   CREATED   │  系统生成建议
    └──────┬──────┘
           │
           ▼
    ┌─────────────┐
    │   PENDING   │  等待用户处理
    │  (待确认)    │  同时推送通知
    └──────┬──────┘
           │
     ┌─────┼─────┬────────┐
     ▼     ▼     ▼        ▼
┌────────┐┌────────┐┌────────┐┌────────┐
│CONFIRMED││REJECTED││MODIFIED││ DEFERRED│
│ 已确认  ││ 已拒绝  ││ 已修改  ││ 已延期  │
└───┬────┘└───┬────┘└───┬────┘└───┬────┘
    │         │         │         │
    ▼         ▼         ▼         ▼
┌────────┐┌────────┐┌────────┐┌────────┐
│EXECUTED││ARCHIVED││EXECUTED││ PENDING │
│ 已执行  ││ 已归档  ││ 已执行  ││(等待触发)│
└───┬────┘└────────┘└───┬────┘└────┬───┘
    │                    │          │
    ▼                    ▼          │ 延期时间到
┌────────┐           ┌────────┐     │
│EVALUATED│          │EVALUATED│     ▼
│ 已评估  │           │ 已评估  │  ┌────────┐
└────────┘           └────────┘  │ PENDING  │
                                 │(重新激活)│
                                 └────────┘

    ┌─────────────┐
    │  EXPIRED    │  超时过期（从任何状态可转入）
    │  (已过期)    │
    └─────────────┘
```

---

### 3.3 质量感知系统 (Quality-Aware System)

#### 3.3.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    质量感知系统                                │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              爬前评估层 (Pre-Crawl Assessment)        │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 源站可用性│ │ 反爬风险  │ │ 历史质量  │ │ 预估价值│ │  │
│  │  │  (Health)│ │  (Risk)  │ │  (History)│ │ (Value)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              爬后验证层 (Post-Crawl Validation)      │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  字段完整度   │  │  价格一致性   │  │  来源新鲜度 │ │  │
│  │  │ (Completeness)│  │ (Consistency)│  │ (Freshness)│ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • EMR 9表覆盖│  │ • 价格波动检测│  │ • 采集时间  │ │  │
│  │  │ • 字段解析率  │  │ • 异常值标记  │  │ • 更新频率  │ │  │
│  │  │ • 结构化程度  │  │ • 历史对比   │  │ • 时效评分  │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              质量追踪层 (Quality Tracking)            │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 质量趋势  │ │ 异常告警  │ │ 修复建议  │ │ 质量报告│ │  │
│  │  │ (Trend)  │ │ (Alert)  │ │ (Repair) │ │ (Report)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

> **参考现有代码**: `storage/quality_engine.py` 已实现字段完整度、价格一致性、来源新鲜度三大评分维度。本架构在此基础上扩展**爬前评估**和**质量追踪**能力。

#### 3.3.2 数据流

```
爬前评估流：
[目标交易所] ──► [源站健康检查] ──► [反爬风险评估] ──► [质量预估] ──► [生成爬前报告]
                                                                  │
                                                                  ▼
                                                           [决策：是否执行]

爬后验证流：
[爬取完成] ──► [字段完整度评分] ──► [价格一致性评分] ──► [来源新鲜度评分] ──► [综合质量评分]
     │                                                                     │
     │                                                                     ▼
     │                                                              [质量分级 A+/A/B/C/D]
     │                                                                     │
     └─────────────────────────────────────────────────────────────────────┘
                                    │
                                    ▼
                            [质量追踪与趋势分析]
```

#### 3.3.3 API 设计

```python
# ===== 质量感知系统 API（扩展现有 /api/quality/*） =====

# 爬前质量评估（新增）
GET /api/quality/pre-assessment/{exchange_id}

Response 200:
{
    "exchange_id": "hzdex",
    "assessed_at": "2026-07-14T06:00:00+08:00",
    "source_health": {
        "status": "healthy",        # healthy | degraded | down
        "response_time_ms": 450,
        "last_check": "2026-07-14T05:59:00+08:00",
        "ssl_valid": true,
        "dns_resolvable": true
    },
    "anti_crawl_risk": {
        "level": "low",             # low | medium | high | critical
        "score": 15,                # 0-100 风险分数
        "factors": [
            "最近 7 天成功率 95%",
            "平均响应时间 450ms",
            "无 403/503 错误记录"
        ],
        "recommendations": [
            "当前风险低，可正常爬取",
            "建议并发数不超过 3"
        ]
    },
    "historical_quality": {
        "avg_overall_score": 78.5,
        "last_scan_grade": "B+",
        "quality_trend": "improving",  # improving | stable | declining
        "common_flags": ["缺少检验记录"]
    },
    "estimated_value": {
        "new_data_probability": 0.85,
        "expected_new_items": 15,
        "expected_quality_score": 75,
        "crawl_worthiness": "high"    # high | medium | low
    },
    "recommendation": {
        "should_crawl": true,
        "confidence": 0.92,
        "suggested_params": {
            "max_pages": 8,
            "timeout": 30,
            "retry_count": 2
        }
    }
}

# 爬后质量验证（扩展现有质量扫描）
POST /api/quality/validate/{job_id}
Body:
{
    "validation_type": "full",  # full | quick | custom
    "custom_rules": []          # validation_type=custom 时使用
}

Response 200:
{
    "job_id": "job-hzdex-001",
    "validated_at": "2026-07-14T06:03:00+08:00",
    "validation_result": {
        "status": "passed",       # passed | warning | failed
        "overall_score": 82.3,
        "grade": "A",
        "dimensions": [
            {
                "name": "field_completeness",
                "score": 75.0,
                "weight": 0.4,
                "weighted_score": 30.0,
                "flags": ["缺少检验记录"],
                "status": "warning"
            },
            {
                "name": "price_consistency",
                "score": 100.0,
                "weight": 0.3,
                "weighted_score": 30.0,
                "flags": [],
                "status": "passed"
            },
            {
                "name": "source_freshness",
                "score": 90.0,
                "weight": 0.3,
                "weighted_score": 27.0,
                "flags": [],
                "status": "passed"
            }
        ]
    },
    "data_quality": {
        "total_items": 150,
        "valid_items": 145,
        "invalid_items": 5,
        "invalid_reasons": [
            {"reason": "价格解析失败", "count": 3},
            {"reason": "缺少必填字段", "count": 2}
        ]
    },
    "comparison_with_previous": {
        "previous_score": 78.5,
        "score_change": +3.8,
        "improved_dimensions": ["source_freshness"],
        "declined_dimensions": []
    }
}

# 质量趋势追踪（新增）
GET /api/quality/trend
     ?exchange_id={optional}
     &days=30

Response 200:
{
    "exchange_id": "hzdex",
    "period": "2026-06-14 to 2026-07-14",
    "trend_summary": {
        "avg_score_start": 72.0,
        "avg_score_end": 82.3,
        "trend_direction": "up",
        "trend_slope": 0.34,        # 每日分数变化
        "volatility": 5.2           # 分数波动标准差
    },
    "daily_scores": [
        {"date": "2026-07-14", "avg_score": 82.3, "item_count": 150, "grade_distribution": {"A+": 20, "A": 80, "B+": 40, "B": 10}}
    ],
    "quality_alerts": [
        {
            "alert_type": "score_drop",
            "triggered_at": "2026-07-10",
            "description": "质量分数单日下降 8 分",
            "severity": "warning",
            "resolved": true
        }
    ]
}

# 质量修复建议（新增）
GET /api/quality/repair-suggestions/{dataset_id}

Response 200:
{
    "dataset_id": "hzdex:prod-001",
    "suggestions": [
        {
            "issue": "缺少检验记录字段",
            "severity": "medium",
            "suggested_action": "re-crawl_detail",
            "description": "详情页可能包含更多字段信息，建议重新抓取详情",
            "expected_improvement": "字段完整度 +15 分"
        },
        {
            "issue": "价格解析失败",
            "severity": "high",
            "suggested_action": "manual_review",
            "description": "原始价格文本 '面议(含税费)' 无法自动解析，建议人工确认",
            "expected_improvement": "价格一致性 +20 分"
        }
    ]
}
```

#### 3.3.4 状态机

```
质量评估生命周期状态机：

爬前评估：
    ┌─────────────┐
    │  NOT_CHECKED│  未评估
    └──────┬──────┘
           │ 触发评估
           ▼
    ┌─────────────┐
    │  ASSESSING  │  评估中
    └──────┬──────┘
           │ 评估完成
           ▼
    ┌─────────────┐
    │  ASSESSED   │  已评估
    │  ├─ HEALTHY │  健康
    │  ├─ DEGRADED│  降级
    │  └─ RISKY   │  高风险
    └─────────────┘

爬后验证：
    ┌─────────────┐
    │  UNVALIDATED│  未验证（刚爬取完）
    └──────┬──────┘
           │ 触发验证
           ▼
    ┌─────────────┐
    │  VALIDATING │  验证中
    └──────┬──────┘
           │ 验证完成
           ▼
    ┌─────────────┐
    │  VALIDATED  │  已验证
    │  ├─ PASSED  │  通过
    │  ├─ WARNING │  警告
    │  └─ FAILED  │  失败
    └──────┬──────┘
           │
     ┌─────┴─────┐
     ▼           ▼
┌────────┐  ┌────────┐
│APPROVED│  │ REPAIR │
│ 已批准  │  │ 待修复  │
└────────┘  └───┬────┘
                │
                ▼
         ┌─────────────┐
         │  REPAIRING  │  修复中
         └──────┬──────┘
                │
                ▼
         ┌─────────────┐
         │  REPAIRED   │  已修复
         └──────┬──────┘
                │ 重新验证
                ▼
         ┌─────────────┐
         │  RE-VALIDATED│  重新验证
         └─────────────┘
```

---

### 3.4 策略学习模块 (Strategy Learning Module)

#### 3.4.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    策略学习模块                                │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              数据采集层 (Data Collection)           │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 执行记录  │ │ 成功模式  │ │ 失败模式  │ │ 用户反馈│ │  │
│  │  │ (Execution)│ │ (Success)│ │ (Failure)│ │(Feedback)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              模式分析层 (Pattern Analysis)            │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  成功因子提取  │  │  失败根因分析  │  │  参数敏感度  │ │  │
│  │  │ (Success      │  │ (Failure      │  │ (Parameter  │ │  │
│  │  │  Factors)     │  │  Root Cause)  │  │  Sensitivity)│ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 最佳时段   │  │ • 错误码模式  │  │ • 页数影响  │ │  │
│  │  │ • 最优并发   │  │ • 失败前兆   │  │ • 超时影响  │ │  │
│  │  │ • 最佳参数   │  │ • 反爬触发条件│  │ • 重试效果  │ │  │
│  │  │ • 目标特征   │  │ • 资源瓶颈   │  │ • 关键词效果│ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              策略优化层 (Strategy Optimization)     │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 参数推荐  │ │ 阈值调整  │ │ 规则更新  │ │ 策略版本│ │  │
│  │  │ (Params) │ │ (Threshold)│ │ (Rules) │ │ (Version)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              知识库层 (Knowledge Base)              │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 交易所画像│ │ 时段模式  │ │ 反爬策略  │ │ 最佳实践│ │  │
│  │  │ (Profile)│ │ (Timing) │ │ (Anti)  │ │ (Best) │ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.4.2 数据流

```
[执行记录] ──► [成功/失败分类] ──► [模式提取] ──► [策略优化] ──► [知识库更新]
    │                                              │
    │                                              ▼
    │                                       [参数推荐]
    │                                              │
    └──────────────────────────────────────────────┘
              （下一轮决策使用优化后的策略）
```

#### 3.4.3 API 设计

```python
# ===== 策略学习模块 API =====

# 获取交易所画像（策略学习成果）
GET /api/learn/exchange-profile/{exchange_id}

Response 200:
{
    "exchange_id": "hzdex",
    "profile_version": "v1.2.3",
    "updated_at": "2026-07-14T05:00:00+08:00",
    "crawl_statistics": {
        "total_attempts": 150,
        "success_count": 142,
        "failure_count": 8,
        "success_rate": 0.947,
        "avg_items_per_crawl": 12.5,
        "avg_duration_seconds": 180
    },
    "optimal_params": {
        "recommended_keyword": "医疗",
        "recommended_max_pages": 8,        # 基于成功率-页数分析
        "recommended_timeout": 30,         # 基于响应时间分布
        "recommended_retry_count": 2,      # 基于重试成功率
        "recommended_concurrent_workers": 3, # 基于资源竞争分析
        "recommended_time_window": "06:00-09:00"  # 基于成功率时段分析
    },
    "success_patterns": [
        {
            "pattern_id": "sp-001",
            "description": "早晨时段成功率最高",
            "confidence": 0.92,
            "conditions": [
                "time_of_day in 06:00-09:00",
                "concurrent_workers <= 3"
            ],
            "observed_success_rate": 0.98,
            "sample_size": 45
        },
        {
            "pattern_id": "sp-002",
            "description": "max_pages=8 时性价比最高",
            "confidence": 0.88,
            "conditions": ["max_pages = 8"],
            "observed_items_per_page": 1.56,
            "sample_size": 80
        }
    ],
    "failure_patterns": [
        {
            "pattern_id": "fp-001",
            "description": "并发数超过 5 时容易触发反爬",
            "confidence": 0.85,
            "conditions": ["concurrent_workers > 5"],
            "observed_failure_rate": 0.35,
            "sample_size": 20,
            "mitigation": "限制并发数不超过 3"
        },
        {
            "pattern_id": "fp-002",
            "description": "晚间时段失败率升高",
            "confidence": 0.72,
            "conditions": ["time_of_day in 22:00-06:00"],
            "observed_failure_rate": 0.18,
            "sample_size": 30,
            "mitigation": "避免在晚间执行爬取"
        }
    ],
    "parameter_sensitivity": {
        "max_pages": {
            "optimal": 8,
            "range_tested": [3, 5, 8, 10, 15],
            "success_by_value": {
                "3": 0.95, "5": 0.96, "8": 0.95, "10": 0.88, "15": 0.72
            }
        },
        "timeout": {
            "optimal": 30,
            "range_tested": [10, 20, 30, 60],
            "success_by_value": {
                "10": 0.82, "20": 0.92, "30": 0.95, "60": 0.95
            }
        }
    }
}

# 获取策略优化建议
GET /api/learn/optimization-suggestions
     ?exchange_id={optional}    # 不指定则返回全平台建议

Response 200:
{
    "generated_at": "2026-07-14T06:00:00+08:00",
    "suggestions": [
        {
            "suggestion_id": "opt-001",
            "type": "parameter_adjustment",
            "exchange_id": "hzdex",
            "current_value": {"max_pages": 5},
            "recommended_value": {"max_pages": 8},
            "reasoning": "基于 80 次执行记录分析，max_pages=8 时成功率保持 95% 且每页获取 1.56 条数据，性价比最高",
            "expected_improvement": {
                "items_per_crawl": "+25%",
                "success_rate": "维持 95%"
            },
            "confidence": 0.88,
            "auto_applicable": true,     # 是否可自动应用
            "applied": false
        },
        {
            "suggestion_id": "opt-002",
            "type": "schedule_adjustment",
            "exchange_id": "bjidex",
            "current_schedule": "daily at 06:00",
            "recommended_schedule": "daily at 07:00",
            "reasoning": "北京交易所早晨 7 点成功率比 6 点高 12%",
            "expected_improvement": {
                "success_rate": "+12%"
            },
            "confidence": 0.75,
            "auto_applicable": true,
            "applied": false
        }
    ]
}

# 应用策略优化建议
POST /api/learn/apply-suggestion/{suggestion_id}
Body:
{
    "confirmation": true,       # 确认应用
    "backup_previous": true,    # 是否备份当前策略
    "test_first": false         # 是否先测试再应用
}

Response 200:
{
    "suggestion_id": "opt-001",
    "status": "applied",
    "previous_strategy": {"max_pages": 5},
    "new_strategy": {"max_pages": 8},
    "backup_id": "backup-20260714-001",
    "next_evaluation": "2026-07-15T06:00:00+08:00",  # 24h 后评估效果
    "rollback_available": true
}

# 回滚策略
POST /api/learn/rollback/{backup_id}

Response 200:
{
    "backup_id": "backup-20260714-001",
    "status": "rolled_back",
    "restored_strategy": {"max_pages": 5},
    "message": "策略已回滚到备份版本"
}

# 获取策略效果评估报告
GET /api/learn/evaluation-report
     ?suggestion_id={optional}   # 指定建议评估
     &days=7

Response 200:
{
    "evaluation_period": "2026-07-07 to 2026-07-14",
    "suggestions_evaluated": 5,
    "summary": {
        "applied": 3,
        "successful": 2,         # 效果达到预期
        "partial": 1,            # 效果部分达到
        "failed": 0,             # 效果未达预期
        "rolled_back": 0
    },
    "details": [
        {
            "suggestion_id": "opt-001",
            "type": "parameter_adjustment",
            "expected_improvement": "+25% items",
            "actual_improvement": "+28% items",
            "success_rate_before": 0.95,
            "success_rate_after": 0.96,
            "evaluation": "successful",
            "recommendation": "继续保持当前参数"
        }
    ]
}
```

#### 3.4.4 状态机

```
策略优化生命周期状态机：

    ┌─────────────┐
    │  OBSERVING  │  观察阶段：收集执行数据
    └──────┬──────┘
           │ 数据充足
           ▼
    ┌─────────────┐
    │  ANALYZING  │  分析阶段：提取模式
    └──────┬──────┘
           │ 发现可优化点
           ▼
    ┌─────────────┐
    │  PROPOSED   │  已提出优化建议
    │  (待确认)    │
    └──────┬──────┘
           │
     ┌─────┼─────┬────────┐
     ▼     ▼     ▼        ▼
┌────────┐┌────────┐┌────────┐┌────────┐
│APPLIED ││REJECTED││TESTING ││DEFERRED│
│ 已应用  ││ 已拒绝  ││ 测试中  ││ 已延期  │
└───┬────┘└────────┘└───┬────┘└───┬────┘
    │                   │         │
    ▼                   ▼         │ 延期到期
┌────────┐          ┌────────┐  │
│EVALUATING│         │EVALUATING│  ▼
│ 评估中  │          │ 评估中  │ ┌────────┐
└───┬────┘          └────────┘ │PROPOSED│
    │                            │(重新激活)│
    ▼                            └────────┘
┌────────┐
│EVALUATED│
│ 已评估  │
└───┬────┘
    │
 ┌──┴───┐
 ▼      ▼
┌────┐┌────┐
│KEEP││ROLL│
│保留││回滚│
│    ││    │
└────┘└────┘
```

---

### 3.5 调度执行层 (Scheduling & Execution Layer)

#### 3.5.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    调度执行层                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              调度引擎 (Scheduling Engine)           │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  APScheduler │  │  自定义调度器  │  │  动态调度   │ │  │
│  │  │  (定时任务)  │  │ (健康检查)   │  │ (智能触发) │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • CronTrigger│  │ • 轮询检查   │  │ • 事件驱动 │ │  │
│  │  │ • Interval   │  │ • 状态监控   │  │ • 条件触发 │ │  │
│  │  │ • DateTrigger│  │ • 告警响应   │  │ • 自适应   │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              任务队列 (Task Queue)                    │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 高优先级  │ │ 中优先级  │ │ 低优先级  │ │ 后台任务│ │  │
│  │  │ (High)   │ │ (Medium) │ │ (Low)    │ │ (Bg)   │ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              执行引擎 (Execution Engine)              │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  爬虫执行器   │  │  质量扫描器   │  │  变更检测器 │ │  │
│  │  │ (Scraper)   │  │ (Quality)   │  │ (Change)  │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 单交易所   │  │ • 全量扫描   │  │ • 快照对比 │ │  │
│  │  │ • 批量详情   │  │ • 增量扫描   │  │ • 差异提取 │ │  │
│  │  │ • 并发控制   │  │ • 定时扫描   │  │ • 告警生成 │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

> **参考现有代码**: `scheduler/scheduler.py` (DataExchangeScheduler) 和 `scheduler.py` (SchedulerManager with APScheduler) 提供基础调度能力。本架构在此基础上增加**动态调度**和**智能触发**能力。

#### 3.5.2 数据流

```
[智能决策引擎] ──► [生成执行计划] ──► [任务队列] ──► [优先级排序] ──► [调度执行]
                                                                    │
                                                                    ▼
[执行结果] ──► [状态更新] ──► [质量验证] ──► [反馈记录] ──► [策略学习]
```

#### 3.5.3 API 设计（扩展现有调度 API）

```python
# ===== 调度执行层 API（扩展 /api/scheduler/*） =====

# 获取动态调度状态（新增）
GET /api/scheduler/dynamic-status

Response 200:
{
    "scheduler_status": "running",  # running | paused | stopped
    "active_jobs": 5,
    "queued_jobs": 3,
    "completed_today": 12,
    "failed_today": 1,
    "dynamic_triggers": [
        {
            "trigger_id": "dt-001",
            "type": "freshness_based",  # freshness_based | change_based | quality_based | manual
            "exchange_id": "hzdex",
            "condition": "data_stale > 7 days",
            "last_triggered": "2026-07-14T05:30:00+08:00",
            "next_check": "2026-07-14T11:30:00+08:00",
            "enabled": true
        },
        {
            "trigger_id": "dt-002",
            "type": "change_based",
            "exchange_id": "chinadep",
            "condition": "snapshot_hash_changed",
            "last_triggered": "2026-07-13T18:00:00+08:00",
            "next_check": "2026-07-14T06:00:00+08:00",
            "enabled": true
        }
    ],
    "resource_usage": {
        "cpu_percent": 25,
        "memory_mb": 512,
        "active_threads": 4,
        "network_requests_per_minute": 12
    }
}

# 添加动态触发器（新增）
POST /api/scheduler/dynamic-trigger
Body:
{
    "exchange_id": "hzdex",
    "trigger_type": "freshness_based",
    "condition": {
        "max_stale_days": 7,
        "time_window": "06:00-23:00"
    },
    "action": {
        "type": "crawl",
        "params": {"keyword": "医疗", "max_pages": 8}
    },
    "cooldown_minutes": 60  # 触发冷却时间
}

Response 201:
{
    "trigger_id": "dt-003",
    "status": "created",
    "message": "动态触发器已创建，将在数据过期时自动触发"
}

# 获取执行队列状态（新增）
GET /api/scheduler/queue
     ?status={pending|running|completed|failed|all}
     &limit=50

Response 200:
{
    "total": 25,
    "queue_stats": {
        "pending": 3,
        "running": 2,
        "completed": 18,
        "failed": 2
    },
    "jobs": [
        {
            "job_id": "job-hzdex-001",
            "exchange_id": "hzdex",
            "type": "crawl",
            "status": "running",
            "priority": 95,
            "created_at": "2026-07-14T05:30:00+08:00",
            "started_at": "2026-07-14T06:00:00+08:00",
            "progress": {
                "total_pages": 8,
                "completed_pages": 5,
                "items_found": 12,
                "estimated_completion": "2026-07-14T06:03:00+08:00"
            },
            "triggered_by": "smart_recommendation",  # smart_recommendation | scheduled | manual | dynamic_trigger
            "suggestion_id": "sg-20260714-001"
        }
    ]
}

# 暂停/恢复特定任务（新增）
POST /api/scheduler/jobs/{job_id}/pause
POST /api/scheduler/jobs/{job_id}/resume
POST /api/scheduler/jobs/{job_id}/cancel

Response 200:
{
    "job_id": "job-hzdex-001",
    "action": "paused",
    "previous_status": "running",
    "current_status": "paused",
    "message": "任务已暂停，可稍后恢复"
}
```

#### 3.5.4 状态机

```
任务执行状态机：

    ┌─────────────┐
    │   PENDING   │  等待执行
    └──────┬──────┘
           │ 调度器分配资源
           ▼
    ┌─────────────┐
    │  QUEUED     │  已入队
    └──────┬──────┘
           │ 开始执行
           ▼
    ┌─────────────┐
    │   RUNNING   │  执行中
    │  ├─ CRAWLING│  爬取中
    │  ├─ SCANNING│  扫描中
    │  └─ DETECTING│ 检测中
    └──────┬──────┘
           │
     ┌─────┼─────┬────────┐
     ▼     ▼     ▼        ▼
┌────────┐┌────────┐┌────────┐┌────────┐
│COMPLETED││ FAILED ││PAUSED  ││CANCELLED│
│ 已完成  ││ 失败   ││ 暂停   ││ 已取消  │
└───┬────┘└───┬────┘└───┬────┘└────────┘
    │         │         │
    ▼         ▼         ▼
┌────────┐┌────────┐┌────────┐
│VALIDATED││REPORTED││RESUMED │
│ 已验证  ││ 已报告  ││ 已恢复  │
│        ││        ││  ▲     │
│        ││        ││  │     │
└────────┘└────────┘└──┼─────┘
                       │
                       └─────── (从 PAUSED 恢复)
```

---

### 3.6 前端交互面板 (Frontend Control Panel)

#### 3.6.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    前端智能控制面板                            │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              导航与布局层 (Navigation & Layout)      │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 侧边导航  │ │ 顶部工具栏│ │ 面包屑   │ │ 全局搜索│ │  │
│  │  │ (Sidebar)│ │ (Toolbar)│ │ (Breadcrumb)│ │(Search)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              核心视图层 (Core Views)                │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  决策仪表盘    │  │  任务审批台   │  │  质量监控屏 │ │  │
│  │  │ (Dashboard)  │  │ (Approval)   │  │ (Quality)  │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 智能推荐卡片│  │ • 待办列表   │  │ • 质量热力图│ │  │
│  │  │ • 执行状态   │  │ • 审批工作流 │  │ • 趋势图表  │ │  │
│  │  │ • 实时统计   │  │ • 操作按钮   │  │ • 告警列表  │ │  │
│  │  │ • 快捷操作   │  │ • 历史记录   │  │ • 修复入口  │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌────────────┐ │  │
│  │  │  策略学习面板 │  │  调度监控台   │  │  数据探索   │ │  │
│  │  │ (Learning)   │  │ (Scheduler)  │  │ (Explorer) │ │  │
│  │  │              │  │              │  │            │ │  │
│  │  │ • 交易所画像 │  │ • 任务队列   │  │ • 数据列表  │ │  │
│  │  │ • 优化建议   │  │ • 执行日志   │  │ • 对比工具  │ │  │
│  │  │ • 效果追踪   │  │ • 资源监控   │  │ • 定价估算  │ │  │
│  │  │ • 知识库    │  │ • 动态配置   │  │ • 导出报表  │ │  │
│  │  └──────────────┘  └──────────────┘  └────────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                  │
│                          ▼                                  │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              交互组件层 (Interaction Components)       │  │
│  │  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌────────┐ │  │
│  │  │ 确认弹窗  │ │ 进度指示  │ │ 通知 toast│ │ 详情抽屉│ │  │
│  │  │ (Modal)  │ │ (Progress)│ │ (Toast)  │ │ (Drawer)│ │  │
│  │  └──────────┘ └──────────┘ └──────────┘ └────────┘ │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.6.2 数据流

```
[用户操作] ──► [前端状态管理] ──► [API 请求] ──► [后端处理] ──► [WebSocket 推送]
     │              │                                      │
     │              ▼                                      ▼
     │         [本地缓存]                              [实时更新]
     │              │                                      │
     └──────────────┴──────────────────────────────────────┘
                    │
                    ▼
             [UI 重新渲染]
```

#### 3.6.3 前端交互设计规范

##### 决策仪表盘 (Dashboard)

```
┌─────────────────────────────────────────────────────────────────┐
│  🔮 智能决策仪表盘                                    [刷新] [设置] │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  📊 今日智能推荐 (5 个交易所建议立即执行)                  │   │
│  │                                                          │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐        │   │
│  │  │ 🟢 杭州  │ │ 🟢 深圳  │ │ 🟡 北京  │ │ 🟢 青岛  │ ... │   │
│  │  │ 优先级95 │ │ 优先级92 │ │ 优先级78 │ │ 优先级88 │     │   │
│  │  │ 过期15天 │ │ 过期12天 │ │ 过期8天  │ │ 过期10天 │     │   │
│  │  │ [一键执行]│ │ [一键执行]│ │ [查看详情]│ │ [一键执行]│     │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘        │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌────────────────────────┐  ┌──────────────────────────────┐   │
│  │  📈 执行状态实时监控      │  │  ⚠️ 风险告警                │   │
│  │                          │  │                              │   │
│  │  运行中: 2  已完成: 12   │  │  🔴 北京交易所反爬升级       │   │
│  │  失败: 1   队列: 3       │  │  🟡 3个交易所数据即将过期    │   │
│  │                          │  │                              │   │
│  │  [查看队列] [查看日志]   │  │  [处理告警] [忽略]          │   │
│  └────────────────────────┘  └──────────────────────────────┘   │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  📋 快速操作                                            │   │
│  │  [🚀 执行全部推荐] [⏸️ 暂停调度] [🔍 手动触发] [⚙️ 策略配置]│   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

##### 任务审批台 (Approval)

```
┌─────────────────────────────────────────────────────────────────┐
│  ✅ 任务审批台                              [全部确认] [全部忽略]  │
├─────────────────────────────────────────────────────────────────┤
│  [全部] [待确认(5)] [已确认] [已拒绝] [已过期]                    │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  🟢 建议立即爬取杭州数据交易所                            │   │
│  │  ─────────────────────────────────────────────────────  │   │
│  │  类型: 爬取建议    优先级: 高    过期: 2小时后           │   │
│  │                                                          │   │
│  │  📋 建议详情:                                            │   │
│  │  • 数据已过期 15 天                                      │   │
│  │  • 历史成功率 95%                                        │   │
│  │  • 预估发现 15 条新数据                                   │   │
│  │  • 建议参数: max_pages=8, timeout=30s                    │   │
│  │                                                          │   │
│  │  📊 预估效果:                                            │   │
│  │  • 执行时间: ~3 分钟                                     │   │
│  │  • 成功概率: 92%                                         │   │
│  │  • 质量预估: A 级                                        │   │
│  │                                                          │   │
│  │  [✅ 确认执行] [❌ 拒绝] [✏️ 修改参数] [⏰ 延后1小时]      │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  🔴 告警: 北京数据交易所反爬策略升级                    │   │
│  │  ─────────────────────────────────────────────────────  │   │
│  │  类型: 风险告警    优先级: 高    过期: 24小时后          │   │
│  │                                                          │   │
│  │  ⚠️ 告警详情:                                            │   │
│  │  • 最近 3 次爬取均失败 (403 Forbidden)                   │   │
│  │  • 建议暂停爬取 24 小时                                   │   │
│  │  • 建议降低并发数到 1                                     │   │
│  │                                                          │   │
│  │  [🛡️ 接受建议] [⚠️ 忽略告警] [🔧 自定义处理]             │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

##### 质量监控屏 (Quality)

```
┌─────────────────────────────────────────────────────────────────┐
│  📊 质量监控屏                                          [导出报告]│
├─────────────────────────────────────────────────────────────────┤
│  [全平台] [杭州] [深圳] [北京] [青岛] ... [时间范围: 最近30天]    │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌────────────────────────┐  ┌──────────────────────────────┐   │
│  │  质量分数分布            │  │  质量趋势 (30天)             │   │
│  │                          │  │                              │   │
│  │   A+ ████████ 20%       │  │  85 ┤    ╭─╮                 │   │
│  │   A  ██████████████ 40% │  │  80 ┤╭──╯  ╰╮                │   │
│  │   B+ ██████ 15%         │  │  75 ┤╯      │                │   │
│  │   B  ████ 10%           │  │  70 ┤       ╰──╮             │   │
│  │   C  ██ 5%              │  │     └───────────┘            │   │
│  │   D  █ 2%               │  │      6/14 6/19 6/24 6/29 7/4 │   │
│  │                          │  │                              │   │
│  │  平均: 78.5  中位数: 82  │  │  [查看详情] [对比历史]       │   │
│  └────────────────────────┘  └──────────────────────────────┘   │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  📋 质量告警列表                                         │   │
│  │                                                          │   │
│  │  🔴 [高] hzdex:prod-001 价格变动 200% (1万→3万)         │   │
│  │     [查看详情] [标记正常] [重新验证]                     │   │
│  │                                                          │   │
│  │  🟡 [中] chinadep:prod-015 数据已过期 90 天              │   │
│  │     [查看详情] [触发重新爬取] [忽略]                     │   │
│  │                                                          │   │
│  │  🟢 [低] 3 个数据集字段完整度提升                        │   │
│  │     [查看详情]                                           │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

##### 策略学习面板 (Learning)

```
┌─────────────────────────────────────────────────────────────────┐
│  🧠 策略学习面板                                        [导出知识库]│
├─────────────────────────────────────────────────────────────────┤
│  [交易所画像] [优化建议] [效果追踪] [知识库]                      │
├─────────────────────────────────────────────────────────────────┤
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  杭州数据交易所 - 交易所画像                            │   │
│  │  ─────────────────────────────────────────────────────  │   │
│  │                                                          │   │
│  │  📊 统计数据:                                            │   │
│  │  • 总执行次数: 150    成功率: 94.7%                      │   │
│  │  • 平均每次: 12.5 条   平均耗时: 3 分钟                   │   │
│  │                                                          │   │
│  │  🎯 最优参数 (基于策略学习):                             │   │
│  │  • 最佳时段: 06:00-09:00 (成功率 98%)                    │   │
│  │  • 推荐页数: 8 页 (性价比最高)                           │   │
│  │  • 推荐超时: 30 秒                                       │   │
│  │  • 推荐并发: 3 个 (超过 5 个触发反爬)                     │   │
│  │                                                          │   │
│  │  ⚠️ 失败模式:                                           │   │
│  │  • 并发 > 5: 失败率 35%                                  │   │
│  │  • 晚间时段: 失败率 18%                                  │   │
│  │                                                          │   │
│  │  [📈 查看详细分析] [🔄 重新学习] [⚙️ 应用建议]            │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
│  ┌─────────────────────────────────────────────────────────┐   │
│  │  💡 待应用优化建议 (3 条)                                │   │
│  │                                                          │   │
│  │  1. 将 max_pages 从 5 调整为 8 (+25% 数据量)             │   │
│  │     [应用] [忽略] [测试] [查看详情]                      │   │
│  │                                                          │   │
│  │  2. 将执行时间从 06:00 调整为 07:00 (+12% 成功率)        │   │
│  │     [应用] [忽略] [测试] [查看详情]                      │   │
│  │                                                          │   │
│  │  3. 新增动态触发: 数据过期超过 7 天自动建议爬取            │   │
│  │     [应用] [忽略] [测试] [查看详情]                      │   │
│  └─────────────────────────────────────────────────────────┘   │
│                                                                  │
└─────────────────────────────────────────────────────────────────┘
```

---

## 4. 数据流设计

### 4.1 端到端数据流

```
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐
│ 数据源   │───►│ 智能决策 │───►│ 人机协同 │───►│ 调度执行 │───►│ 爬虫引擎 │
│(交易所)  │    │ 引擎     │    │ 中心     │    │ 层       │    │         │
└─────────┘    └─────────┘    └─────────┘    └─────────┘    └────┬────┘
                                                                 │
┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐       │
│ 策略学习 │◄───│ 反馈记录 │◄───│ 质量验证 │◄───│ 数据存储 │◄──────┘
│ 模块     │    │         │    │ (爬后)   │    │ (SQLite) │
└─────────┘    └─────────┘    └─────────┘    └─────────┘
     │
     ▼
┌─────────┐
│ 知识库   │────► 优化下一轮决策参数
└─────────┘
```

### 4.2 详细数据流说明

#### 流 1：智能爬取决策流

```
1. 调度器定时触发 → 2. 智能决策引擎收集信号
    │
    ▼
3. 评估数据新鲜度、历史成功率、目标价值
    │
    ▼
4. 生成执行建议（何时/什么/怎么）
    │
    ▼
5. 推送建议到人机协同中心
    │
    ▼
6. 前端展示待确认建议
    │
    ▼
7. 用户确认/拒绝/修改
    │
    ▼
8. 确认后进入调度执行队列
```

#### 流 2：质量感知验证流

```
1. 爬取任务触发前 → 2. 质量感知系统执行爬前评估
    │
    ▼
3. 评估源站健康、反爬风险、预估价值
    │
    ▼
4. 生成爬前报告（是否值得爬取）
    │
    ▼
5. 爬取执行中 → 6. 实时进度推送前端
    │
    ▼
7. 爬取完成后 → 8. 质量感知系统执行爬后验证
    │
    ▼
9. 字段完整度、价格一致性、来源新鲜度评分
    │
    ▼
10. 生成质量报告，推送前端
    │
    ▼
11. 质量异常触发修复建议
```

#### 流 3：策略学习闭环流

```
1. 每次执行完成 → 2. 记录执行结果（成功/失败/数据量/耗时）
    │
    ▼
3. 用户提交反馈（满意度/改进建议）
    │
    ▼
4. 策略学习模块收集数据
    │
    ▼
5. 分析成功/失败模式
    │
    ▼
6. 提取最优参数、时段、并发等模式
    │
    ▼
7. 生成优化建议
    │
    ▼
8. 推送到前端策略学习面板
    │
    ▼
9. 用户确认应用/测试/忽略
    │
    ▼
10. 应用后进入效果评估期
    │
    ▼
11. 24-48h 后评估实际效果
    │
    ▼
12. 效果达标 → 保留策略；未达标 → 回滚
```

---

## 5. API 设计规范

### 5.1 API 命名规范

| 模块 | 前缀 | 示例 |
|------|------|------|
| 智能决策 | `/api/smart/*` | `/api/smart/recommendation` |
| 人机协同 | `/api/collab/*` | `/api/collab/pending` |
| 质量感知 | `/api/quality/*` | `/api/quality/pre-assessment/{id}` |
| 策略学习 | `/api/learn/*` | `/api/learn/exchange-profile/{id}` |
| 调度执行 | `/api/scheduler/*` | `/api/scheduler/dynamic-status` |

### 5.2 统一响应格式

```json
{
    "success": true,
    "code": 200,
    "message": "操作成功",
    "data": { ... },
    "meta": {
        "timestamp": "2026-07-14T06:00:00+08:00",
        "request_id": "req-20260714-001",
        "pagination": {
            "total": 100,
            "page": 1,
            "page_size": 20,
            "has_more": true
        }
    }
}
```

### 5.3 错误响应格式

```json
{
    "success": false,
    "code": 400,
    "message": "参数错误",
    "error": {
        "type": "validation_error",
        "details": [
            {"field": "max_pages", "message": "max_pages 必须在 1-20 之间"}
        ]
    },
    "meta": {
        "timestamp": "2026-07-14T06:00:00+08:00",
        "request_id": "req-20260714-001"
    }
}
```

### 5.4 WebSocket 实时推送

```javascript
// WebSocket 连接
const ws = new WebSocket('wss://api.example.com/ws/control-panel');

// 订阅频道
ws.send(JSON.stringify({
    action: 'subscribe',
    channels: ['job_progress', 'quality_alert', 'suggestion_new']
}));

// 接收实时推送
ws.onmessage = (event) => {
    const msg = JSON.parse(event.data);
    switch(msg.type) {
        case 'job_progress':
            // 更新任务进度条
            updateProgress(msg.data);
            break;
        case 'quality_alert':
            // 显示质量告警 toast
            showQualityAlert(msg.data);
            break;
        case 'suggestion_new':
            // 新增建议通知
            showNewSuggestionBadge(msg.data);
            break;
        case 'execution_complete':
            // 执行完成通知
            showCompletionNotification(msg.data);
            break;
    }
};
```

---

## 6. 状态机定义

### 6.1 全局状态机汇总

| 状态机 | 实体 | 状态数 | 关键状态 |
|-------|------|-------|---------|
| 智能决策 | Recommendation | 6 | IDLE → ANALYZING → DECIDING → CONFIRMED → EXECUTING → EVALUATING |
| 建议生命周期 | Suggestion | 8 | CREATED → PENDING → CONFIRMED/REJECTED/MODIFIED/DEFERRED → EXECUTED → EVALUATED |
| 质量评估 | QualityAssessment | 7 | NOT_CHECKED → ASSESSING → ASSESSED → VALIDATING → VALIDATED → REPAIRING → REPAIRED |
| 任务执行 | JobExecution | 7 | PENDING → QUEUED → RUNNING → COMPLETED/FAILED/PAUSED/CANCELLED |
| 策略优化 | StrategyOptimization | 7 | OBSERVING → ANALYZING → PROPOSED → APPLIED/TESTING → EVALUATING → EVALUATED |

### 6.2 状态机实现代码示例

```python
# ===== 状态机基类 =====
from enum import Enum, auto
from dataclasses import dataclass
from typing import Optional, List, Dict, Any
from datetime import datetime


class StateMachineError(Exception):
    """状态机转换错误"""
    pass


class StateMachine:
    """通用状态机基类"""
    
    def __init__(self, initial_state: str, allowed_transitions: Dict[str, List[str]]):
        self.state = initial_state
        self._transitions = allowed_transitions
        self._history: List[Dict[str, Any]] = []
    
    def transition(self, event: str, new_state: str, metadata: Optional[Dict] = None):
        """执行状态转换"""
        if new_state not in self._transitions.get(self.state, []):
            raise StateMachineError(
                f"Invalid transition: {self.state} -> {new_state} via {event}"
            )
        
        old_state = self.state
        self.state = new_state
        
        self._history.append({
            "from": old_state,
            "to": new_state,
            "event": event,
            "timestamp": datetime.now().isoformat(),
            "metadata": metadata or {}
        })
        
        return self
    
    def can_transition(self, new_state: str) -> bool:
        """检查是否可以转换到目标状态"""
        return new_state in self._transitions.get(self.state, [])
    
    def get_history(self) -> List[Dict[str, Any]]:
        """获取状态转换历史"""
        return self._history.copy()


# ===== 智能决策状态机 =====
class RecommendationState(Enum):
    IDLE = "idle"
    ANALYZING = "analyzing"
    DECIDING = "deciding"
    CONFIRMED = "confirmed"
    EXECUTING = "executing"
    EVALUATING = "evaluating"


RECOMMENDATION_TRANSITIONS = {
    "idle": ["analyzing"],
    "analyzing": ["deciding"],
    "deciding": ["confirmed", "idle"],  # confirm or reject
    "confirmed": ["executing"],
    "executing": ["evaluating"],
    "evaluating": ["idle"]
}


class RecommendationStateMachine(StateMachine):
    """智能决策推荐状态机"""
    
    def __init__(self):
        super().__init__("idle", RECOMMENDATION_TRANSITIONS)
    
    def start_analysis(self):
        """开始分析"""
        return self.transition("trigger_analyze", "analyzing")
    
    def complete_analysis(self):
        """分析完成，进入决策"""
        return self.transition("analysis_complete", "deciding")
    
    def confirm(self, user_id: str):
        """用户确认"""
        return self.transition("manual_confirm", "confirmed", {"user_id": user_id})
    
    def reject(self, user_id: str, reason: str):
        """用户拒绝"""
        return self.transition("manual_reject", "idle", {"user_id": user_id, "reason": reason})
    
    def start_execution(self, job_id: str):
        """开始执行"""
        return self.transition("schedule_execute", "executing", {"job_id": job_id})
    
    def complete_execution(self, outcome: Dict):
        """执行完成，进入评估"""
        return self.transition("execution_complete", "evaluating", {"outcome": outcome})
    
    def complete_evaluation(self, evaluation: Dict):
        """评估完成"""
        return self.transition("evaluation_complete", "idle", {"evaluation": evaluation})


# ===== 建议生命周期状态机 =====
class SuggestionStateMachine(StateMachine):
    """建议生命周期状态机"""
    
    SUGGESTION_TRANSITIONS = {
        "created": ["pending"],
        "pending": ["confirmed", "rejected", "modified", "deferred", "expired"],
        "confirmed": ["executed"],
        "modified": ["executed"],
        "deferred": ["pending"],  # 延期到期后重新激活
        "executed": ["evaluated"],
        "evaluated": ["archived"],
        "rejected": ["archived"],
        "expired": ["archived"]
    }
    
    def __init__(self):
        super().__init__("created", self.SUGGESTION_TRANSITIONS)
    
    def activate(self):
        return self.transition("activate", "pending")
    
    def confirm(self, user_id: str):
        return self.transition("confirm", "confirmed", {"user_id": user_id})
    
    def reject(self, user_id: str, reason: str):
        return self.transition("reject", "rejected", {"user_id": user_id, "reason": reason})
    
    def modify(self, user_id: str, override_params: Dict):
        return self.transition("modify", "modified", {"user_id": user_id, "params": override_params})
    
    def defer(self, minutes: int):
        return self.transition("defer", "deferred", {"defer_minutes": minutes})
    
    def execute(self, job_id: str):
        return self.transition("execute", "executed", {"job_id": job_id})
    
    def evaluate(self, result: Dict):
        return self.transition("evaluate", "evaluated", {"result": result})
    
    def expire(self):
        return self.transition("expire", "expired")
    
    def archive(self):
        return self.transition("archive", "archived")


# ===== 质量评估状态机 =====
class QualityAssessmentStateMachine(StateMachine):
    """质量评估状态机"""
    
    QUALITY_TRANSITIONS = {
        "not_checked": ["assessing"],
        "assessing": ["assessed"],
        "assessed": ["validating"],
        "validating": ["validated"],
        "validated": ["repairing", "approved"],
        "repairing": ["repaired"],
        "repaired": ["re_validating"],
        "re_validating": ["validated"],
        "approved": ["archived"]
    }
    
    def __init__(self):
        super().__init__("not_checked", self.QUALITY_TRANSITIONS)
    
    def start_assessment(self):
        return self.transition("start_assessment", "assessing")
    
    def complete_assessment(self, health_status: str):
        return self.transition("complete_assessment", "assessed", {"health_status": health_status})
    
    def start_validation(self):
        return self.transition("start_validation", "validating")
    
    def complete_validation(self, grade: str):
        return self.transition("complete_validation", "validated", {"grade": grade})
    
    def start_repair(self):
        return self.transition("start_repair", "repairing")
    
    def complete_repair(self):
        return self.transition("complete_repair", "repaired")
    
    def re_validate(self):
        return self.transition("re_validate", "re_validating")
    
    def approve(self):
        return self.transition("approve", "approved")


# ===== 任务执行状态机 =====
class JobExecutionStateMachine(StateMachine):
    """任务执行状态机"""
    
    JOB_TRANSITIONS = {
        "pending": ["queued"],
        "queued": ["running"],
        "running": ["completed", "failed", "paused", "cancelled"],
        "paused": ["running", "cancelled"],
        "completed": ["validated"],
        "failed": ["reported"],
        "cancelled": ["archived"],
        "validated": ["archived"],
        "reported": ["archived"]
    }
    
    def __init__(self):
        super().__init__("pending", self.JOB_TRANSITIONS)
    
    def queue(self):
        return self.transition("queue", "queued")
    
    def start(self):
        return self.transition("start", "running")
    
    def complete(self, result: Dict):
        return self.transition("complete", "completed", {"result": result})
    
    def fail(self, error: str):
        return self.transition("fail", "failed", {"error": error})
    
    def pause(self):
        return self.transition("pause", "paused")
    
    def resume(self):
        return self.transition("resume", "running")
    
    def cancel(self):
        return self.transition("cancel", "cancelled")
    
    def validate(self, quality_score: float):
        return self.transition("validate", "validated", {"quality_score": quality_score})


# ===== 策略优化状态机 =====
class StrategyOptimizationStateMachine(StateMachine):
    """策略优化状态机"""
    
    STRATEGY_TRANSITIONS = {
        "observing": ["analyzing"],
        "analyzing": ["proposed"],
        "proposed": ["applied", "rejected", "testing", "deferred"],
        "testing": ["evaluating"],
        "applied": ["evaluating"],
        "deferred": ["proposed"],
        "evaluating": ["evaluated"],
        "evaluated": ["kept", "rolled_back"]
    }
    
    def __init__(self):
        super().__init__("observing", self.STRATEGY_TRANSITIONS)
    
    def start_analysis(self):
        return self.transition("start_analysis", "analyzing")
    
    def propose(self, suggestion: Dict):
        return self.transition("propose", "proposed", {"suggestion": suggestion})
    
    def apply(self, user_id: str):
        return self.transition("apply", "applied", {"user_id": user_id})
    
    def test(self):
        return self.transition("test", "testing")
    
    def reject(self, reason: str):
        return self.transition("reject", "rejected", {"reason": reason})
    
    def defer(self, hours: int):
        return self.transition("defer", "deferred", {"defer_hours": hours})
    
    def start_evaluation(self):
        return self.transition("start_evaluation", "evaluating")
    
    def complete_evaluation(self, result: str):
        return self.transition("complete_evaluation", "evaluated", {"result": result})
    
    def keep(self):
        return self.transition("keep", "kept")
    
    def rollback(self):
        return self.transition("rollback", "rolled_back")
```

---

## 7. 前端交互设计

### 7.1 技术栈建议

| 层级 | 技术选型 | 说明 |
|------|---------|------|
| 框架 | React 18 + TypeScript | 类型安全，组件化 |
| 状态管理 | Zustand / Redux Toolkit | 轻量状态管理 |
| UI 组件 | Ant Design 5.x | 企业级组件库 |
| 数据可视化 | ECharts / AntV | 图表展示 |
| 实时通信 | WebSocket + Socket.io | 实时推送 |
| 构建工具 | Vite | 快速构建 |
| 路由 | React Router v6 | 单页路由 |

### 7.2 页面路由设计

```
/                           # 决策仪表盘（首页）
/approval                   # 任务审批台
/approval/:suggestionId     # 建议详情
/quality                    # 质量监控屏
/quality/trend              # 质量趋势
/quality/alerts             # 质量告警
/learning                   # 策略学习面板
/learning/profile/:exchangeId  # 交易所画像
/learning/suggestions       # 优化建议
/scheduler                  # 调度监控台
/scheduler/queue            # 任务队列
/scheduler/logs             # 执行日志
/explorer                   # 数据探索
/explorer/datasets          # 数据集列表
/explorer/compare           # 数据对比
/pricing                    # 定价估算
/settings                   # 系统设置
```

### 7.3 前端组件结构

```
src/
├── components/              # 公共组件
│   ├── Layout/               # 布局组件
│   │   ├── Sidebar.tsx
│   │   ├── Header.tsx
│   │   └── Breadcrumb.tsx
│   ├── Common/               # 通用组件
│   │   ├── StatusBadge.tsx   # 状态徽章
│   │   ├── PriorityTag.tsx   # 优先级标签
│   │   ├── ScoreRing.tsx     # 分数环形图
│   │   └── ProgressCard.tsx  # 进度卡片
│   └── Modals/               # 弹窗组件
│       ├── ConfirmModal.tsx
│       ├── DetailDrawer.tsx
│       └── FeedbackModal.tsx
├── pages/                    # 页面组件
│   ├── Dashboard/            # 决策仪表盘
│   │   ├── index.tsx
│   │   ├── RecommendationCards.tsx
│   │   ├── ExecutionStatus.tsx
│   │   └── RiskAlerts.tsx
│   ├── Approval/             # 任务审批台
│   │   ├── index.tsx
│   │   ├── PendingList.tsx
│   │   ├── ApprovalWorkflow.tsx
│   │   └── HistoryList.tsx
│   ├── Quality/                # 质量监控屏
│   │   ├── index.tsx
│   │   ├── QualityHeatmap.tsx
│   │   ├── TrendChart.tsx
│   │   └── AlertList.tsx
│   ├── Learning/               # 策略学习面板
│   │   ├── index.tsx
│   │   ├── ExchangeProfile.tsx
│   │   ├── OptimizationSuggestions.tsx
│   │   └── EffectTracking.tsx
│   └── Scheduler/              # 调度监控台
│       ├── index.tsx
│       ├── TaskQueue.tsx
│       ├── ExecutionLogs.tsx
│       └── DynamicConfig.tsx
├── hooks/                    # 自定义 Hooks
│   ├── useWebSocket.ts       # WebSocket 连接
│   ├── useSmartRecommendation.ts  # 智能推荐
│   ├── useQualityAssessment.ts    # 质量评估
│   └── useStrategyLearning.ts   # 策略学习
├── stores/                   # 状态管理
│   ├── recommendationStore.ts
│   ├── approvalStore.ts
│   ├── qualityStore.ts
│   └── schedulerStore.ts
├── services/                 # API 服务
│   ├── api.ts                # 基础请求
│   ├── smartApi.ts           # 智能决策 API
│   ├── collabApi.ts          # 人机协同 API
│   ├── qualityApi.ts         # 质量感知 API
│   ├── learnApi.ts           # 策略学习 API
│   └── schedulerApi.ts       # 调度执行 API
├── types/                    # TypeScript 类型
│   ├── recommendation.ts
│   ├── approval.ts
│   ├── quality.ts
│   ├── learning.ts
│   └── scheduler.ts
└── utils/                    # 工具函数
    ├── statusUtils.ts        # 状态转换工具
    ├── formatters.ts         # 格式化工具
    └── validators.ts         # 验证工具
```

### 7.4 关键交互流程

#### 流程 1：执行智能推荐

```
用户打开仪表盘
    │
    ▼
系统展示智能推荐卡片（带优先级、预估效果）
    │
    ▼
用户点击 [一键执行] 或 [查看详情]
    │
    ├── [一键执行] → 直接确认，进入执行队列
    │
    └── [查看详情] → 打开详情抽屉
                        │
                        ▼
                    展示详细分析（原因、参数、预估）
                        │
                        ▼
                    用户点击 [确认执行] / [修改参数] / [拒绝]
                        │
                        ├── [确认执行] → 进入执行队列
                        ├── [修改参数] → 参数编辑 → 确认执行
                        └── [拒绝] → 记录拒绝原因
    │
    ▼
任务进入执行队列，前端展示实时进度（WebSocket）
    │
    ▼
执行完成，推送质量验证结果
    │
    ▼
用户收到完成通知，可选择 [查看结果] / [提交反馈]
```

#### 流程 2：处理质量告警

```
系统检测到质量异常（价格变动/数据过期/字段缺失）
    │
    ▼
推送告警到前端（toast + 告警列表）
    │
    ▼
用户点击告警查看详情
    │
    ▼
展示告警详情面板（问题描述、影响范围、修复建议）
    │
    ▼
用户选择处理方式：
    │
    ├── [标记正常] → 记录人工判断，不再告警
    ├── [重新验证] → 触发重新质量扫描
    ├── [触发重新爬取] → 生成爬取建议，进入审批流程
    └── [忽略] → 记录忽略，降低告警频率
```

#### 流程 3：应用策略优化

```
策略学习模块生成优化建议
    │
    ▼
推送到前端策略学习面板
    │
    ▼
用户查看优化建议（当前值 → 推荐值、预期效果、置信度）
    │
    ▼
用户选择操作：
    │
    ├── [应用] → 立即应用新策略，进入 24h 评估期
    ├── [测试] → 在测试环境验证，对比效果
    ├── [查看详情] → 展示详细分析数据（图表、统计）
    └── [忽略] → 记录忽略原因，降低推荐频率
    │
    ▼
评估期结束后，系统推送效果评估报告
    │
    ▼
用户选择 [保留] / [回滚] / [继续观察]
```

---

## 8. 数据库扩展 Schema

### 8.1 新增表定义

```sql
-- ===================== 智能决策相关表 =====================

-- 智能推荐记录表
CREATE TABLE IF NOT EXISTS smart_recommendations (
    id TEXT PRIMARY KEY,              -- rec-YYYYMMDD-NNN
    exchange_id TEXT NOT NULL,
    strategy TEXT DEFAULT 'balanced',  -- aggressive | balanced | conservative
    action TEXT NOT NULL,             -- crawl_now | crawl_soon | wait | skip
    priority INTEGER DEFAULT 50,      -- 0-100
    status TEXT DEFAULT 'pending',    -- pending | confirmed | rejected | executed | expired
    reasoning TEXT,                   -- JSON: 决策原因
    suggested_params TEXT,            -- JSON: 推荐参数
    estimated_outcome TEXT,         -- JSON: 预估结果
    actual_outcome TEXT,            -- JSON: 实际结果
    accuracy_score REAL,            -- 推荐准确度
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    confirmed_at TEXT,
    confirmed_by TEXT,
    executed_at TEXT,
    expired_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_smart_rec_status ON smart_recommendations(status);
CREATE INDEX IF NOT EXISTS idx_smart_rec_exchange ON smart_recommendations(exchange_id);
CREATE INDEX IF NOT EXISTS idx_smart_rec_created ON smart_recommendations(created_at);

-- ===================== 人机协同相关表 =====================

-- 建议/审批记录表
CREATE TABLE IF NOT EXISTS collab_suggestions (
    id TEXT PRIMARY KEY,              -- sg-YYYYMMDD-NNN
    type TEXT NOT NULL,               -- crawl | repair | alert | schedule | other
    priority TEXT DEFAULT 'medium',   -- high | medium | low
    title TEXT NOT NULL,
    description TEXT,
    exchange_id TEXT,
    proposed_action TEXT,             -- JSON: 建议操作
    context TEXT,                     -- JSON: 上下文信息
    status TEXT DEFAULT 'pending',    -- pending | confirmed | rejected | modified | deferred | executed | expired | archived
    override_params TEXT,           -- JSON: 用户修改后的参数
    user_comment TEXT,
    confirmed_by TEXT,
    confirmed_at TEXT,
    executed_job_id TEXT,
    feedback_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    expires_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_collab_status ON collab_suggestions(status);
CREATE INDEX IF NOT EXISTS idx_collab_type ON collab_suggestions(type);
CREATE INDEX IF NOT EXISTS idx_collab_exchange ON collab_suggestions(exchange_id);

-- 用户反馈记录表
CREATE TABLE IF NOT EXISTS collab_feedback (
    id TEXT PRIMARY KEY,              -- fb-YYYYMMDD-NNN
    suggestion_id TEXT,
    feedback_type TEXT,             -- outcome | param_adjust | quality_issue | other
    rating INTEGER,                   -- 1-5
    actual_outcome TEXT,            -- JSON: 实际结果
    comments TEXT,
    improvement_suggestions TEXT,   -- JSON array
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    created_by TEXT,
    learning_applied INTEGER DEFAULT 0,
    FOREIGN KEY (suggestion_id) REFERENCES collab_suggestions(id)
);

-- ===================== 质量感知扩展表 =====================

-- 爬前评估记录表
CREATE TABLE IF NOT EXISTS quality_pre_assessments (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    source_health TEXT,               -- JSON: 源站健康
    anti_crawl_risk TEXT,           -- JSON: 反爬风险
    historical_quality TEXT,        -- JSON: 历史质量
    estimated_value TEXT,           -- JSON: 预估价值
    recommendation TEXT,            -- JSON: 建议
    assessed_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 质量告警记录表
CREATE TABLE IF NOT EXISTS quality_alerts (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id TEXT,
    exchange_id TEXT,
    alert_type TEXT NOT NULL,       -- score_drop | price_change | stale_data | field_missing | other
    severity TEXT DEFAULT 'medium', -- high | medium | low
    description TEXT,
    details TEXT,                     -- JSON: 详细信息
    status TEXT DEFAULT 'active',   -- active | resolved | ignored
    resolved_by TEXT,
    resolved_at TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_quality_alert_status ON quality_alerts(status);
CREATE INDEX IF NOT EXISTS idx_quality_alert_type ON quality_alerts(alert_type);

-- ===================== 策略学习相关表 =====================

-- 执行记录表（用于策略学习）
CREATE TABLE IF NOT EXISTS execution_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    job_id TEXT,
    exchange_id TEXT NOT NULL,
    action_type TEXT,                 -- crawl | scan | detect
    params TEXT,                      -- JSON: 执行参数
    outcome TEXT,                   -- JSON: 执行结果
    success INTEGER,                -- 0 | 1
    items_found INTEGER DEFAULT 0,
    duration_seconds REAL,
    error_msg TEXT,
    executed_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_exec_exchange ON execution_records(exchange_id);
CREATE INDEX IF NOT EXISTS idx_exec_success ON execution_records(success);
CREATE INDEX IF NOT EXISTS idx_exec_time ON execution_records(executed_at);

-- 策略优化建议表
CREATE TABLE IF NOT EXISTS strategy_optimizations (
    id TEXT PRIMARY KEY,              -- opt-YYYYMMDD-NNN
    exchange_id TEXT,
    type TEXT NOT NULL,               -- parameter_adjustment | schedule_adjustment | rule_update | other
    current_value TEXT,               -- JSON
    recommended_value TEXT,         -- JSON
    reasoning TEXT,
    expected_improvement TEXT,      -- JSON
    confidence REAL,
    auto_applicable INTEGER DEFAULT 0,
    status TEXT DEFAULT 'proposed', -- proposed | applied | testing | rejected | rolled_back
    applied_at TEXT,
    applied_by TEXT,
    evaluation_result TEXT,         -- JSON: 评估结果
    evaluated_at TEXT,
    backup_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 策略备份表（用于回滚）
CREATE TABLE IF NOT EXISTS strategy_backups (
    id TEXT PRIMARY KEY,
    exchange_id TEXT,
    backup_data TEXT,                 -- JSON: 备份的策略数据
    reason TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 交易所画像表（策略学习成果）
CREATE TABLE IF NOT EXISTS exchange_profiles (
    exchange_id TEXT PRIMARY KEY,
    profile_version TEXT,
    statistics TEXT,                  -- JSON: 统计数据
    optimal_params TEXT,            -- JSON: 最优参数
    success_patterns TEXT,          -- JSON: 成功模式
    failure_patterns TEXT,          -- JSON: 失败模式
    parameter_sensitivity TEXT,     -- JSON: 参数敏感度
    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- ===================== 调度扩展表 =====================

-- 动态触发器配置表
CREATE TABLE IF NOT EXISTS dynamic_triggers (
    id TEXT PRIMARY KEY,              -- dt-NNN
    exchange_id TEXT,
    trigger_type TEXT NOT NULL,       -- freshness_based | change_based | quality_based | manual
    condition TEXT,                   -- JSON: 触发条件
    action TEXT,                      -- JSON: 触发动作
    cooldown_minutes INTEGER DEFAULT 60,
    enabled INTEGER DEFAULT 1,
    last_triggered TEXT,
    next_check TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 执行队列记录表
CREATE TABLE IF NOT EXISTS execution_queue (
    id TEXT PRIMARY KEY,              -- job-NNN
    exchange_id TEXT,
    job_type TEXT,                    -- crawl | scan | detect | repair
    status TEXT DEFAULT 'pending',    -- pending | queued | running | completed | failed | paused | cancelled
    priority INTEGER DEFAULT 50,
    params TEXT,                      -- JSON
    progress TEXT,                  -- JSON: 进度信息
    triggered_by TEXT,              -- smart_recommendation | scheduled | manual | dynamic_trigger
    suggestion_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    started_at TEXT,
    finished_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_queue_status ON execution_queue(status);
CREATE INDEX IF NOT EXISTS idx_queue_priority ON execution_queue(priority);
```

---

## 9. 部署与运维

### 9.1 部署架构

```
┌─────────────────────────────────────────────────────────────┐
│                         用户层                               │
│  ┌─────────────┐ ┌─────────────┐ ┌─────────────────────┐  │
│  │   Web 浏览器 │ │  移动端     │ │   第三方系统        │  │
│  └─────────────┘ └─────────────┘ └─────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼ HTTPS
┌─────────────────────────────────────────────────────────────┐
│                       负载均衡层                             │
│                    Nginx / Traefik                          │
│              (SSL 终止 / 反向代理 / 静态资源)                 │
└─────────────────────────────────────────────────────────────┘
                              │
            ┌─────────────────┼─────────────────┐
            ▼                 ▼                 ▼
┌─────────────────┐ ┌─────────────────┐ ┌─────────────────┐
│  前端服务        │ │  API 服务       │ │  WebSocket 服务  │
│  (React SPA)    │ │  (FastAPI)      │ │  (实时推送)      │
│  Nginx 静态文件 │ │  Uvicorn  workers│ │  Socket.io     │
└─────────────────┘ └─────────────────┘ └─────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                       数据层                                 │
│  ┌─────────────────┐ ┌─────────────────┐                   │
│  │  SQLite         │ │  缓存 (Redis)   │                   │
│  │  data_exchange.db│ │  (可选，会话/缓存)│                   │
│  └─────────────────┘ └─────────────────┘                   │
└─────────────────────────────────────────────────────────────┘
```

### 9.2 环境配置

```yaml
# docker-compose.yml 扩展
version: '3.8'

services:
  api:
    build: .
    ports:
      - "8000:8000"
    volumes:
      - ./storage:/app/storage
      - ./logs:/app/logs
    environment:
      - DB_PATH=/app/storage/data_exchange.db
      - SCHEDULER_ENABLED=true
      - SMART_DECISION_ENABLED=true
      - AUTO_CONFIRM_THRESHOLD=0.95  # 自动确认置信度阈值
      - QUALITY_SCAN_INTERVAL=3600     # 质量扫描间隔(秒)
      - STRATEGY_LEARNING_INTERVAL=86400  # 策略学习间隔(秒)
    command: uvicorn server.app:app --host 0.0.0.0 --port 8000 --workers 4

  frontend:
    build: ./frontend
    ports:
      - "3000:80"
    depends_on:
      - api
    environment:
      - API_URL=http://api:8000
      - WS_URL=ws://api:8000/ws

  scheduler:
    build: .
    volumes:
      - ./storage:/app/storage
      - ./logs:/app/logs
    environment:
      - DB_PATH=/app/storage/data_exchange.db
    command: python -m scheduler.apscheduler_config
    depends_on:
      - api
```

### 9.3 监控指标

| 指标类别 | 指标名称 | 说明 | 告警阈值 |
|---------|---------|------|---------|
| 执行 | `crawl_success_rate` | 爬取成功率 | < 90% |
| 执行 | `crawl_duration_seconds` | 平均爬取耗时 | > 300s |
| 质量 | `quality_avg_score` | 平均质量分数 | < 70 |
| 质量 | `quality_alert_count` | 质量告警数 | > 10/天 |
| 决策 | `recommendation_accuracy` | 推荐准确度 | < 80% |
| 决策 | `pending_suggestion_count` | 待处理建议数 | > 20 |
| 系统 | `api_response_time` | API 响应时间 | > 2s |
| 系统 | `error_rate` | 错误率 | > 5% |

---

## 10. 附录：参考代码映射

### 10.1 现有代码与架构模块映射

| 现有文件 | 现有功能 | 在智能面板中的角色 | 扩展方向 |
|---------|---------|------------------|---------|
| `scheduler/scheduler.py` | DataExchangeScheduler：健康报告、定时爬取、质量扫描 | 调度执行层基础 | 增加动态触发、智能调度接口 |
| `scheduler.py` | SchedulerManager：APScheduler 封装、变更检测 | 调度执行层核心 | 增加任务队列、优先级管理 |
| `scheduler/apscheduler_config.py` | APScheduler 配置：定时任务定义 | 调度执行层配置 | 增加动态任务配置接口 |
| `server/app.py` | FastAPI：数据集查询、爬虫触发、定价 API | API 网关基础 | 扩展智能控制端点 |
| `storage/quality_engine.py` | QualityEngine：字段/价格/新鲜度评分 | 质量感知系统核心 | 扩展爬前评估、质量追踪 |
| `scraper/base.py` | BaseScraper：爬虫基类、数据解析 | 调度执行层执行单元 | 增加执行记录上报 |
| `scraper/__init__.py` | SCRAPER_REGISTRY：爬虫注册表 | 调度执行层适配器管理 | 增加爬虫画像管理 |
| `storage/schema.sql` | 数据库 Schema | 数据层基础 | 扩展智能控制相关表 |

### 10.2 核心类扩展示例

```python
# ===== 扩展现有 SchedulerManager =====
# 文件: scheduler/scheduler.py

class SmartSchedulerManager(SchedulerManager):
    """智能调度管理器 - 扩展原有 SchedulerManager"""
    
    def __init__(self):
        super().__init__()
        self.decision_engine = IntelligentDecisionEngine()
        self.collaboration_hub = CollaborationHub()
        self.quality_system = QualityAwareSystem()
        self.learning_module = StrategyLearningModule()
    
    def generate_smart_recommendations(self, strategy: str = "balanced") -> List[Dict]:
        """生成智能执行建议"""
        return self.decision_engine.generate_recommendations(strategy)
    
    def execute_with_confirmation(self, recommendation_id: str, 
                                   mode: str = "manual") -> Dict:
        """带确认的执行流程"""
        rec = self.decision_engine.get_recommendation(recommendation_id)
        
        if mode == "manual":
            # 创建待确认建议
            suggestion = self.collaboration_hub.create_suggestion(rec)
            return {"status": "pending_confirmation", "suggestion_id": suggestion.id}
        else:
            # 自动模式：直接执行
            return self._execute_recommendation(rec)
    
    def pre_crawl_assessment(self, exchange_id: str) -> Dict:
        """爬前质量评估"""
        return self.quality_system.assess_before_crawl(exchange_id)
    
    def post_crawl_validation(self, job_id: str) -> Dict:
        """爬后质量验证"""
        return self.quality_system.validate_after_crawl(job_id)
    
    def record_execution(self, job_id: str, outcome: Dict):
        """记录执行结果用于策略学习"""
        self.learning_module.record_execution(job_id, outcome)
    
    def get_optimization_suggestions(self) -> List[Dict]:
        """获取策略优化建议"""
        return self.learning_module.generate_suggestions()


# ===== 扩展现有 QualityEngine =====
# 文件: storage/quality_engine.py

class SmartQualityEngine(QualityEngine):
    """智能质量引擎 - 扩展原有 QualityEngine"""
    
    def __init__(self, db_path: str):
        super().__init__(db_path)
    
    def pre_crawl_assessment(self, exchange_id: str) -> Dict:
        """爬前评估：源站健康、反爬风险、预估价值"""
        # 1. 源站健康检查
        health = self._check_source_health(exchange_id)
        
        # 2. 反爬风险评估
        risk = self._assess_anti_crawl_risk(exchange_id)
        
        # 3. 历史质量分析
        history = self._analyze_historical_quality(exchange_id)
        
        # 4. 预估价值评估
        value = self._estimate_crawl_value(exchange_id)
        
        return {
            "source_health": health,
            "anti_crawl_risk": risk,
            "historical_quality": history,
            "estimated_value": value,
            "recommendation": self._generate_crawl_recommendation(
                health, risk, history, value
            )
        }
    
    def validate_crawl_result(self, job_id: str) -> Dict:
        """爬后验证：综合质量评分 + 异常检测"""
        # 获取爬取结果
        crawl_result = self._get_crawl_result(job_id)
        
        # 执行标准质量扫描
        quality_result = self.scan_all_datasets(exchange_id=crawl_result["exchange_id"])
        
        # 异常检测
        anomalies = self._detect_anomalies(crawl_result, quality_result)
        
        # 生成修复建议
        repair_suggestions = self._generate_repair_suggestions(anomalies)
        
        return {
            "quality_result": quality_result,
            "anomalies": anomalies,
            "repair_suggestions": repair_suggestions,
            "overall_status": "passed" if not anomalies else "warning"
        }
    
    def track_quality_trend(self, exchange_id: Optional[str] = None, 
                            days: int = 30) -> Dict:
        """质量趋势追踪"""
        # 获取历史质量评分
        history = self._get_quality_history(exchange_id, days)
        
        # 计算趋势
        trend = self._calculate_trend(history)
        
        # 检测异常点
        alerts = self._detect_quality_alerts(history)
        
        return {
            "trend_summary": trend,
            "daily_scores": history,
            "quality_alerts": alerts
        }
```

---

## 总结

本架构方案将数据资产定价平台从"自动爬虫"升级为"智能控制平台"，通过四大核心模块实现：

1. **智能决策引擎**：解决"何时爬、爬什么、怎么爬"的决策问题，基于数据信号和历史模式生成可执行建议
2. **人机协同中心**：在全自动和全人工之间找到平衡，平台生成建议、用户确认执行、反馈闭环优化
3. **质量感知系统**：从"爬完不管"到"爬前评估+爬后验证+持续追踪"的全生命周期质量管理
4. **策略学习模块**：记录每一次执行的成功/失败模式，持续优化参数和策略，形成平台知识库

前端智能控制面板作为人机交互的核心入口，整合四大模块的能力，提供决策仪表盘、任务审批台、质量监控屏、策略学习面板四大视图，让运营人员能够高效地管理和优化整个数据爬取与定价流程。

---

*文档结束*
