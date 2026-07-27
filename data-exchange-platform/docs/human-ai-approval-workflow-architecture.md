# 数据资产定价平台 — 人机协同审批工作流架构方案

> **版本**: v1.0  
> **日期**: 2025-07-14  
> **定位**: 这不是简单的自动爬虫，而是具备"智能决策、人机协同、质量感知、策略学习"四大核心特征的智能数据资产定价平台。  
> **参考基线**: `scheduler/scheduler.py` · `server/app.py` · `storage/quality_engine.py`

---

## 目录

1. [总体架构概述](#1-总体架构概述)
2. [核心特征设计](#2-核心特征设计)
3. [模块一：智能决策引擎（Intelligent Decision Engine）](#3-模块一智能决策引擎)
4. [模块二：人机协同审批中心（Human-AI Collaboration Hub）](#4-模块二人机协同审批中心)
5. [模块三：质量感知系统（Quality-Aware System）](#5-模块三质量感知系统)
6. [模块四：策略学习引擎（Strategy Learning Engine）](#6-模块四策略学习引擎)
7. [数据流总图](#7-数据流总图)
8. [数据库Schema扩展](#8-数据库schema扩展)
9. [部署与运维](#9-部署与运维)
10. [附录：完整状态机定义](#10-附录完整状态机定义)

---

## 1. 总体架构概述

### 1.1 架构愿景

将现有"定时爬取 + 质量扫描"的被动模式，升级为**"感知-决策-执行-验证-学习"**的闭环智能系统。平台不再盲目爬取，而是：

- **感知**数据市场动态（价格变化、新上架、下架）
- **决策**何时爬、爬什么、怎么爬（基于多维度策略评分）
- **执行**爬取任务（支持人机协同确认关键操作）
- **验证**爬取结果质量（爬前评估 + 爬后验证）
- **学习**成功/失败模式，持续优化策略

### 1.2 系统架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              前端交互层 (Frontend)                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌──────────────────┐  │
│  │ 审批工作台   │  │ 策略配置面板 │  │ 质量仪表盘   │  │ 学习报告中心     │  │
│  │ (审批流UI)   │  │ (规则编辑)   │  │ (实时评分)   │  │ (策略效果分析)   │  │
│  └──────┬───────┘  └──────┬───────┘  └──────┬───────┘  └────────┬─────────┘  │
└─────────┼─────────────────┼─────────────────┼───────────────────┼───────────┘
          │                 │                 │                   │
          ▼                 ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           API 网关层 (FastAPI)                                │
│  /api/v2/decision/*  │  /api/v2/approval/*  │  /api/v2/quality/*  │  /api/v2/learn/* │
└─────────────────────────────────────────────────────────────────────────────┘
          │                 │                 │                   │
          ▼                 ▼                 ▼                   ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           核心服务层 (Core Services)                          │
│  ┌─────────────────┐  ┌─────────────────┐  ┌─────────────────┐             │
│  │ 智能决策引擎     │  │ 人机协同审批中心 │  │ 质量感知系统     │             │
│  │ (IDE)           │  │ (HAC Hub)       │  │ (QAS)           │             │
│  │                 │  │                 │  │                 │             │
│  │ • 爬取时机决策   │  │ • 审批流引擎     │  │ • 爬前质量预测   │             │
│  │ • 爬取目标选择   │  │ • 人机任务分配   │  │ • 爬后质量验证   │             │
│  │ • 爬取策略生成   │  │ • 冲突仲裁机制   │  │ • 异常自动标记   │             │
│  │ • 风险评估模型   │  │ • 审批历史追踪   │  │ • 质量趋势分析   │             │
│  └────────┬────────┘  └────────┬────────┘  └────────┬────────┘             │
│           │                      │                      │                      │
│           └──────────────────────┼──────────────────────┘                      │
│                                  ▼                                           │
│                     ┌─────────────────────┐                                  │
│                     │   策略学习引擎 (SLE)   │                                  │
│                     │  • 成功模式提取        │                                  │
│                     │  • 失败根因分析        │                                  │
│                     │  • 策略参数自动调优     │                                  │
│                     │  • A/B 测试框架        │                                  │
│                     └─────────────────────┘                                  │
└─────────────────────────────────────────────────────────────────────────────┘
          │
          ▼
┌─────────────────────────────────────────────────────────────────────────────┐
│                           执行层 (Execution Layer)                            │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────────────┐  │
│  │ 爬虫调度器   │  │ 任务队列     │  │ 数据存储     │  │ 通知系统       │  │
│  │ (Scheduler)  │  │ (Redis/RQ)   │  │ (SQLite/     │  │ (Webhook/      │  │
│  │              │  │              │  │  PostgreSQL) │  │  Email/IM)     │  │
│  └──────────────┘  └──────────────┘  └──────────────┘  └────────────────┘  │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 1.3 与现有系统的集成关系

| 现有模块 | 角色定位 | 升级方式 |
|---------|---------|---------|
| `scheduler.py` | 基础调度器 | 升级为**智能调度器**，接收决策引擎指令而非固定周期 |
| `app.py` | REST API 网关 | 扩展为 v2 API，新增审批流、决策、学习端点 |
| `quality_engine.py` | 质量评分引擎 | 扩展为**质量感知系统**，增加预测能力和实时反馈 |
| `schema.sql` | 数据存储 | 扩展审批流、策略、学习相关表 |

---

## 2. 核心特征设计

### 2.1 特征矩阵

| 核心特征 | 能力描述 | 关键指标 |
|---------|---------|---------|
| **智能决策** | 基于多维度信号（新鲜度、变化率、历史成功率、资源成本）自动决定"何时爬、爬什么、怎么爬" | 决策准确率 > 85%，减少无效爬取 60% |
| **人机协同** | 平台提供智能建议（置信度评分），人工确认/修正/拒绝关键操作，形成审批闭环 | 关键操作人工介入率 100%，审批平均耗时 < 2min |
| **质量感知** | 爬取前预测目标质量，爬取后验证实际质量，形成质量反馈闭环 | 质量预测准确率 > 80%，异常检出率 > 95% |
| **策略学习** | 记录每次决策的成功/失败模式，自动优化策略参数，支持 A/B 测试 | 策略迭代周期 < 7 天，ROI 提升 > 20% |

### 2.2 设计原则

1. **渐进式智能化**：从"人工审批为主、AI 建议为辅"逐步过渡到"AI 自主为主、人工抽检为辅"
2. **可解释性**：每个决策必须附带推理链（Chain of Thought），便于人工审查
3. **安全兜底**：涉及数据写入、价格变更、交易所状态变更的操作必须经过审批流
4. **回滚能力**：所有操作支持版本化，可随时回滚到历史状态

---

## 3. 模块一：智能决策引擎（Intelligent Decision Engine, IDE）

### 3.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│                    智能决策引擎 (IDE)                          │
├─────────────────────────────────────────────────────────────┤
│  输入层                                                       │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐       │
│  │ 市场信号    │  │ 历史数据    │  │ 资源状态    │       │
│  │ • 价格变动  │  │ • 爬取日志  │  │ • 队列深度  │       │
│  │ • 新上架    │  │ • 质量历史  │  │ • 成功率    │       │
│  │ • 页面结构  │  │ • 成功模式  │  │ • 响应时间  │       │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘       │
│         │                │                │                │
│         └────────────────┼────────────────┘                │
│                          ▼                                 │
│  特征工程层                                                 │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  信号聚合器 (Signal Aggregator)                      │  │
│  │  • 时间窗口特征 (7d/30d/90d)                         │  │
│  │  • 变化率特征 (价格变化率、上架频率)                  │  │
│  │  • 关联特征 (交易所-品类关联度)                       │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                 │
│                          ▼                                 │
│  决策模型层                                                 │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  多策略评分器 (Multi-Strategy Scorer)                │  │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐   │  │
│  │  │ 时机决策器  │ │ 目标选择器  │ │ 策略生成器  │   │  │
│  │  │ When to Crawl│ │ What to Crawl│ │ How to Crawl │   │  │
│  │  │             │ │             │ │             │   │  │
│  │  │ 输出:       │ │ 输出:       │ │ 输出:       │   │  │
│  │  │ • 优先级    │ │ • 目标列表  │ │ • 爬取策略  │   │  │
│  │  │ • 时间窗口  │ │ • 预期收益  │ │ • 参数配置  │   │  │
│  │  │ • 置信度    │ │ • 风险评分  │ │ • 回退方案  │   │  │
│  │  └─────────────┘ └─────────────┘ └─────────────┘   │  │
│  └─────────────────────────────────────────────────────┘  │
│                          │                                 │
│                          ▼                                 │
│  输出层                                                     │
│  ┌─────────────────────────────────────────────────────┐  │
│  │  决策包 (Decision Package)                           │  │
│  │  {                                                   │  │
│  │    "decision_id": "uuid",                            │  │
│  │    "confidence": 0.87,                               │  │
│  │    "reasoning": "...",  ← 推理链                     │  │
│  │    "actions": [...],                                 │  │
│  │    "requires_approval": true/false,                    │  │
│  │    "risk_level": "low/medium/high"                    │  │
│  │  }                                                   │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 数据流

```
[市场信号采集] → [特征工程] → [多策略评分] → [决策包生成] → [审批流判断]
                                                    │
                    ┌───────────────────────────────┘
                    ▼
            [requires_approval=true?]
                    │
        ┌───────────┴───────────┐
        ▼                       ▼
   [是: 进入审批流]        [否: 自动执行]
        │                       │
        ▼                       ▼
   [人工确认/修正]         [调度器执行]
        │                       │
        ▼                       ▼
   [决策包更新]            [执行结果反馈]
        │                       │
        └───────────┬───────────┘
                    ▼
            [策略学习引擎]
```

### 3.3 API 设计

#### 3.3.1 决策生成 API

```python
# POST /api/v2/decision/generate
# 请求体
class DecisionGenerateRequest(BaseModel):
    exchange_id: Optional[str] = None      # 指定交易所，None 则为全平台
    decision_type: str                    # "crawl_timing" | "crawl_target" | "crawl_strategy"
    context: Dict[str, Any] = {}          # 额外上下文
    force_refresh: bool = False           # 强制重新计算（忽略缓存）

# 响应体
class DecisionPackage(BaseModel):
    decision_id: str
    decision_type: str
    created_at: datetime
    expires_at: datetime                  # 决策有效期（默认 1 小时）
    confidence: float                     # 0.0 ~ 1.0
    confidence_level: str                 # "high" (>=0.8) | "medium" (0.5-0.8) | "low" (<0.5)
    reasoning: str                      # 自然语言推理链（可解释性）
    reasoning_chain: List[str]           # 结构化推理步骤
    actions: List[DecisionAction]
    requires_approval: bool
    risk_level: str                       # "low" | "medium" | "high" | "critical"
    estimated_cost: Dict[str, float]     # 预估资源消耗
    expected_value: Dict[str, float]    # 预期收益
    alternatives: List[DecisionAlternative]  # 备选方案

class DecisionAction(BaseModel):
    action_id: str
    action_type: str                      # "crawl" | "skip" | "delay" | "escalate" | "alert"
    target: Dict[str, Any]              # 操作目标
    parameters: Dict[str, Any]          # 操作参数
    priority: int                       # 1-10
    deadline: Optional[datetime]        # 执行截止时间

class DecisionAlternative(BaseModel):
    description: str
    confidence: float
    trade_offs: List[str]              # 权衡说明
```

#### 3.3.2 决策执行 API

```python
# POST /api/v2/decision/{decision_id}/execute
# 请求体
class DecisionExecuteRequest(BaseModel):
    approved_by: Optional[str] = None   # 审批人 ID（如需审批）
    approval_note: Optional[str] = None # 审批备注
    override_actions: Optional[List[DecisionAction]] = None  # 人工修正后的动作
    reject_reason: Optional[str] = None  # 拒绝原因（如拒绝执行）

# 响应体
class DecisionExecuteResponse(BaseModel):
    decision_id: str
    execution_id: str
    status: str                         # "executing" | "completed" | "failed" | "rejected"
    executed_actions: List[Dict[str, Any]]
    failed_actions: List[Dict[str, Any]]
    started_at: datetime
    finished_at: Optional[datetime]
    results: Dict[str, Any]
```

#### 3.3.3 决策历史 API

```python
# GET /api/v2/decision/history
# 查询参数
#   - exchange_id: str
#   - decision_type: str
#   - status: str
#   - from_date: datetime
#   - to_date: datetime
#   - page: int
#   - page_size: int

# GET /api/v2/decision/{decision_id}
# 获取单个决策详情

# GET /api/v2/decision/stats
# 获取决策统计（按类型、成功率、平均置信度等聚合）
```

### 3.4 状态机

```
                    ┌─────────────┐
                    │   CREATED   │ ← 决策生成完成
                    └──────┬──────┘
                           │
              ┌────────────┼────────────┐
              ▼            ▼            ▼
        ┌─────────┐  ┌─────────┐  ┌─────────┐
        │PENDING  │  │PENDING  │  │ AUTO    │
        │APPROVAL │  │REVIEW   │  │ EXECUTE │
        │(高风险) │  │(中风险) │  │(低风险) │
        └────┬────┘  └────┬────┘  └────┬────┘
             │            │            │
             ▼            ▼            ▼
        ┌─────────┐  ┌─────────┐  ┌─────────┐
        │APPROVED │  │ REVIEWED│  │EXECUTING│
        │         │  │         │  │         │
        └────┬────┘  └────┬────┘  └────┬────┘
             │            │            │
             └────────────┼────────────┘
                          ▼
                    ┌─────────┐
                    │EXECUTING│
                    └────┬────┘
                         │
              ┌──────────┼──────────┐
              ▼          ▼          ▼
        ┌─────────┐ ┌─────────┐ ┌─────────┐
        │COMPLETED│ │ PARTIAL │ │ FAILED  │
        │         │ │         │ │         │
        └────┬────┘ └────┬────┘ └────┬────┘
             │           │           │
             └───────────┴───────────┘
                         │
                         ▼
                   ┌─────────┐
                   │ARCHIVED │ ← 进入策略学习
                   └─────────┘
```

**状态转换规则**：

| 从状态 | 到状态 | 触发条件 | 执行者 |
|-------|-------|---------|-------|
| CREATED | PENDING_APPROVAL | confidence < 0.5 或 risk_level = "high" | 系统自动 |
| CREATED | PENDING_REVIEW | 0.5 <= confidence < 0.8 且 risk_level = "medium" | 系统自动 |
| CREATED | AUTO_EXECUTE | confidence >= 0.8 且 risk_level = "low" | 系统自动 |
| PENDING_APPROVAL | APPROVED | 审批人通过 | 人工 |
| PENDING_APPROVAL | REJECTED | 审批人拒绝 | 人工 |
| PENDING_REVIEW | REVIEWED | 审核人确认（可修改） | 人工 |
| PENDING_REVIEW | REJECTED | 审核人拒绝 | 人工 |
| APPROVED / REVIEWED / AUTO_EXECUTE | EXECUTING | 开始执行动作 | 系统 |
| EXECUTING | COMPLETED | 所有动作成功 | 系统 |
| EXECUTING | PARTIAL | 部分动作成功 | 系统 |
| EXECUTING | FAILED | 所有动作失败 | 系统 |
| COMPLETED / PARTIAL / FAILED | ARCHIVED | 结果已反馈学习引擎 | 系统 |

### 3.5 代码示例

```python
# scheduler/intelligent_decision_engine.py

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import json
import uuid


class RiskLevel(str, Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"


class ConfidenceLevel(str, Enum):
    HIGH = "high"      # >= 0.8
    MEDIUM = "medium"  # 0.5 - 0.8
    LOW = "low"        # < 0.5


class DecisionStatus(str, Enum):
    CREATED = "created"
    PENDING_APPROVAL = "pending_approval"
    PENDING_REVIEW = "pending_review"
    APPROVED = "approved"
    REVIEWED = "reviewed"
    AUTO_EXECUTE = "auto_execute"
    EXECUTING = "executing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    REJECTED = "rejected"
    ARCHIVED = "archived"


@dataclass
class DecisionAction:
    action_id: str
    action_type: str
    target: Dict[str, Any]
    parameters: Dict[str, Any] = field(default_factory=dict)
    priority: int = 5
    deadline: Optional[datetime] = None


@dataclass
class DecisionPackage:
    decision_id: str
    decision_type: str
    exchange_id: Optional[str]
    created_at: datetime
    expires_at: datetime
    confidence: float
    confidence_level: ConfidenceLevel
    reasoning: str
    reasoning_chain: List[str]
    actions: List[DecisionAction]
    requires_approval: bool
    risk_level: RiskLevel
    estimated_cost: Dict[str, float]
    expected_value: Dict[str, float]
    status: DecisionStatus = DecisionStatus.CREATED
    executed_by: Optional[str] = None
    executed_at: Optional[datetime] = None
    results: Dict[str, Any] = field(default_factory=dict)


class IntelligentDecisionEngine:
    """智能决策引擎 - 核心实现"""
    
    # 决策阈值配置（可从数据库动态加载）
    APPROVAL_THRESHOLD = 0.5    # 低于此值需人工审批
    REVIEW_THRESHOLD = 0.8      # 低于此值需人工审核
    AUTO_EXECUTE_THRESHOLD = 0.8  # 高于此值可自动执行
    
    # 风险权重矩阵
    RISK_WEIGHTS = {
        "price_change": 0.3,      # 价格变动风险
        "data_volume": 0.2,        # 数据量风险
        "source_reliability": 0.25, # 来源可靠性
        "resource_cost": 0.15,     # 资源成本
        "compliance": 0.1,         # 合规风险
    }
    
    def __init__(self, db_path: str, quality_engine=None):
        self.db_path = db_path
        self.quality_engine = quality_engine
        self._decision_cache: Dict[str, DecisionPackage] = {}
    
    def generate_crawl_timing_decision(self, exchange_id: str) -> DecisionPackage:
        """生成"何时爬取"决策"""
        # 1. 采集信号
        signals = self._collect_signals(exchange_id)
        
        # 2. 特征工程
        features = self._extract_features(signals)
        
        # 3. 计算评分
        urgency_score = self._calculate_urgency(features)
        value_score = self._calculate_value_potential(features)
        cost_score = self._calculate_resource_cost(features)
        
        # 4. 综合决策
        confidence = (urgency_score * 0.4 + value_score * 0.4 + cost_score * 0.2)
        
        # 5. 构建推理链
        reasoning_chain = [
            f"数据新鲜度: {features['freshness_days']} 天 (阈值: 7天)",
            f"价格变动率: {features['price_change_rate']:.1%} (阈值: 20%)",
            f"新上架数量: {features['new_items_count']} 条",
            f"历史成功率: {features['historical_success_rate']:.1%}",
            f"队列深度: {features['queue_depth']} 任务",
        ]
        
        # 6. 确定风险等级
        risk_level = self._assess_risk(features)
        
        # 7. 生成动作
        actions = self._generate_timing_actions(exchange_id, features, confidence)
        
        # 8. 判断是否需要审批
        requires_approval = confidence < self.APPROVAL_THRESHOLD or risk_level in [RiskLevel.HIGH, RiskLevel.CRITICAL]
        
        decision = DecisionPackage(
            decision_id=str(uuid.uuid4()),
            decision_type="crawl_timing",
            exchange_id=exchange_id,
            created_at=datetime.now(),
            expires_at=datetime.now() + timedelta(hours=1),
            confidence=round(confidence, 3),
            confidence_level=self._get_confidence_level(confidence),
            reasoning=f"基于 {len(signals)} 个信号的综合分析，建议{'立即' if urgency_score > 0.8 else '适时'}执行爬取。",
            reasoning_chain=reasoning_chain,
            actions=actions,
            requires_approval=requires_approval,
            risk_level=risk_level,
            estimated_cost={
                "cpu_minutes": features.get("estimated_cpu", 5),
                "network_requests": features.get("estimated_requests", 100),
                "storage_mb": features.get("estimated_storage", 10),
            },
            expected_value={
                "new_datasets": features.get("expected_new_items", 5),
                "price_updates": features.get("expected_price_updates", 2),
                "quality_improvement": features.get("expected_quality_gain", 0.1),
            }
        )
        
        # 自动设置状态
        decision.status = self._determine_initial_status(decision)
        
        # 缓存决策
        self._decision_cache[decision.decision_id] = decision
        self._save_decision(decision)
        
        return decision
    
    def _collect_signals(self, exchange_id: str) -> List[Dict[str, Any]]:
        """采集市场信号"""
        signals = []
        
        # 信号1: 数据新鲜度
        from scheduler.scheduler import get_scheduler
        sched = get_scheduler()
        freshness = sched.check_freshness(exchange_id)
        signals.append({
            "type": "freshness",
            "value": freshness.get("days_old", 999),
            "threshold": 7,
            "weight": 0.3
        })
        
        # 信号2: 历史爬取成功率
        signals.append(self._get_historical_success_signal(exchange_id))
        
        # 信号3: 价格变动检测
        signals.append(self._get_price_change_signal(exchange_id))
        
        # 信号4: 队列状态
        signals.append(self._get_queue_status_signal())
        
        return signals
    
    def _extract_features(self, signals: List[Dict]) -> Dict[str, Any]:
        """从信号中提取特征"""
        features = {}
        for sig in signals:
            if sig["type"] == "freshness":
                features["freshness_days"] = sig["value"]
                features["freshness_score"] = max(0, 1 - sig["value"] / 30)
            elif sig["type"] == "success_rate":
                features["historical_success_rate"] = sig["value"]
            elif sig["type"] == "price_change":
                features["price_change_rate"] = sig["value"]
            elif sig["type"] == "queue":
                features["queue_depth"] = sig["value"]
        
        return features
    
    def _calculate_urgency(self, features: Dict) -> float:
        """计算紧急度评分 (0-1)"""
        freshness_score = features.get("freshness_score", 0)
        price_change = features.get("price_change_rate", 0)
        
        # 数据越旧、价格变动越大，紧急度越高
        urgency = freshness_score * 0.6 + min(price_change * 2, 1.0) * 0.4
        return min(urgency, 1.0)
    
    def _calculate_value_potential(self, features: Dict) -> float:
        """计算价值潜力评分 (0-1)"""
        success_rate = features.get("historical_success_rate", 0.5)
        return success_rate
    
    def _calculate_resource_cost(self, features: Dict) -> float:
        """计算资源成本评分 (0-1, 越高表示成本越低)"""
        queue_depth = features.get("queue_depth", 0)
        # 队列越深，成本越高（评分越低）
        return max(0, 1 - queue_depth / 100)
    
    def _assess_risk(self, features: Dict) -> RiskLevel:
        """评估风险等级"""
        risk_score = 0
        
        # 价格变动风险
        if features.get("price_change_rate", 0) > 0.5:
            risk_score += self.RISK_WEIGHTS["price_change"] * 2
        elif features.get("price_change_rate", 0) > 0.2:
            risk_score += self.RISK_WEIGHTS["price_change"]
        
        # 来源可靠性风险
        if features.get("historical_success_rate", 1.0) < 0.3:
            risk_score += self.RISK_WEIGHTS["source_reliability"] * 2
        
        if risk_score > 0.6:
            return RiskLevel.HIGH
        elif risk_score > 0.3:
            return RiskLevel.MEDIUM
        return RiskLevel.LOW
    
    def _get_confidence_level(self, confidence: float) -> ConfidenceLevel:
        if confidence >= 0.8:
            return ConfidenceLevel.HIGH
        elif confidence >= 0.5:
            return ConfidenceLevel.MEDIUM
        return ConfidenceLevel.LOW
    
    def _determine_initial_status(self, decision: DecisionPackage) -> DecisionStatus:
        """根据决策属性确定初始状态"""
        if decision.confidence >= self.AUTO_EXECUTE_THRESHOLD and decision.risk_level == RiskLevel.LOW:
            return DecisionStatus.AUTO_EXECUTE
        elif decision.confidence >= self.REVIEW_THRESHOLD:
            return DecisionStatus.PENDING_REVIEW
        return DecisionStatus.PENDING_APPROVAL
    
    def _generate_timing_actions(self, exchange_id: str, features: Dict, confidence: float) -> List[DecisionAction]:
        """生成时机决策的动作列表"""
        actions = []
        
        if features.get("freshness_days", 0) > 7:
            actions.append(DecisionAction(
                action_id=str(uuid.uuid4()),
                action_type="crawl",
                target={"exchange_id": exchange_id, "scope": "list"},
                parameters={"priority": "high", "max_pages": 10},
                priority=8
            ))
        
        if features.get("price_change_rate", 0) > 0.2:
            actions.append(DecisionAction(
                action_id=str(uuid.uuid4()),
                action_type="crawl",
                target={"exchange_id": exchange_id, "scope": "detail"},
                parameters={"focus": "price_update", "priority": "urgent"},
                priority=9
            ))
        
        if not actions:
            actions.append(DecisionAction(
                action_id=str(uuid.uuid4()),
                action_type="skip",
                target={"exchange_id": exchange_id},
                parameters={"reason": "no_urgent_signals", "next_check": "24h"},
                priority=1
            ))
        
        return actions
    
    def _save_decision(self, decision: DecisionPackage):
        """保存决策到数据库"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO decisions 
            (decision_id, decision_type, exchange_id, status, confidence, 
             risk_level, requires_approval, reasoning, reasoning_chain, 
             actions, estimated_cost, expected_value, created_at, expires_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            decision.decision_id,
            decision.decision_type,
            decision.exchange_id,
            decision.status.value,
            decision.confidence,
            decision.risk_level.value,
            decision.requires_approval,
            decision.reasoning,
            json.dumps(decision.reasoning_chain, ensure_ascii=False),
            json.dumps([{"action_id": a.action_id, "action_type": a.action_type, 
                        "target": a.target, "parameters": a.parameters, 
                        "priority": a.priority} for a in decision.actions], ensure_ascii=False),
            json.dumps(decision.estimated_cost),
            json.dumps(decision.expected_value),
            decision.created_at.isoformat(),
            decision.expires_at.isoformat(),
        ))
        conn.commit()
        conn.close()
    
    def execute_decision(self, decision_id: str, approved_by: Optional[str] = None,
                        approval_note: Optional[str] = None) -> Dict[str, Any]:
        """执行决策"""
        decision = self._decision_cache.get(decision_id)
        if not decision:
            raise ValueError(f"Decision {decision_id} not found")
        
        if decision.status == DecisionStatus.REJECTED:
            return {"status": "rejected", "reason": "Decision was previously rejected"}
        
        if decision.requires_approval and not approved_by:
            return {"status": "error", "reason": "Approval required but no approver provided"}
        
        # 更新状态
        decision.status = DecisionStatus.EXECUTING
        decision.executed_by = approved_by or "system"
        decision.executed_at = datetime.now()
        
        # 执行动作
        results = []
        failed = []
        
        for action in decision.actions:
            try:
                result = self._execute_action(action)
                results.append({"action_id": action.action_id, "status": "success", "result": result})
            except Exception as e:
                failed.append({"action_id": action.action_id, "status": "failed", "error": str(e)})
        
        # 更新最终状态
        if not results:
            decision.status = DecisionStatus.FAILED
        elif failed:
            decision.status = DecisionStatus.PARTIAL
        else:
            decision.status = DecisionStatus.COMPLETED
        
        decision.results = {
            "successful": results,
            "failed": failed,
            "approved_by": approved_by,
            "approval_note": approval_note,
        }
        
        self._update_decision_status(decision)
        
        return {
            "decision_id": decision_id,
            "status": decision.status.value,
            "successful_count": len(results),
            "failed_count": len(failed),
        }
    
    def _execute_action(self, action: DecisionAction) -> Dict[str, Any]:
        """执行单个动作"""
        from scheduler.scheduler import get_scheduler
        sched = get_scheduler()
        
        if action.action_type == "crawl":
            exchange_id = action.target.get("exchange_id")
            scope = action.target.get("scope", "list")
            return sched.run_crawl_job(exchange_id, scope)
        elif action.action_type == "skip":
            return {"status": "skipped", "reason": action.parameters.get("reason")}
        elif action.action_type == "delay":
            return {"status": "delayed", "until": action.parameters.get("delay_until")}
        else:
            raise ValueError(f"Unknown action type: {action.action_type}")
    
    def _update_decision_status(self, decision: DecisionPackage):
        """更新决策状态到数据库"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            UPDATE decisions SET status = ?, executed_by = ?, executed_at = ?, results = ?
            WHERE decision_id = ?
        """, (
            decision.status.value,
            decision.executed_by,
            decision.executed_at.isoformat() if decision.executed_at else None,
            json.dumps(decision.results, ensure_ascii=False),
            decision.decision_id,
        ))
        conn.commit()
        conn.close()
```

### 3.6 前端交互设计

#### 决策卡片组件

```
┌─────────────────────────────────────────────────────────────┐
│  🎯 爬取时机决策                                    [高风险]  │
│  交易所: 上海数据交易所    置信度: 72%    建议: 立即执行       │
├─────────────────────────────────────────────────────────────┤
│  📊 推理链                                                   │
│  ├─ 数据新鲜度: 12 天 (超过 7 天阈值)                       │
│  ├─ 价格变动率: 35% (超过 20% 阈值)                         │
│  ├─ 新上架数量: 8 条                                        │
│  ├─ 历史成功率: 85%                                         │
│  └─ 队列深度: 3 任务 (资源充裕)                             │
├─────────────────────────────────────────────────────────────┤
│  📋 建议动作                                                 │
│  ├─ [P8] 执行列表爬取 (max_pages=10)                        │
│  └─ [P9] 执行详情爬取 (focus=price_update)                  │
├─────────────────────────────────────────────────────────────┤
│  💰 预估成本: CPU 5min | 网络 100请求 | 存储 10MB          │
│  📈 预期收益: 新数据集 ~5条 | 价格更新 ~2条 | 质量提升 10%   │
├─────────────────────────────────────────────────────────────┤
│  [查看详情]  [修改参数]  [✅ 批准执行]  [❌ 拒绝]  [⏸️ 延迟]  │
└─────────────────────────────────────────────────────────────┘
```

---

## 4. 模块二：人机协同审批中心（Human-AI Collaboration Hub, HAC Hub）

### 4.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│              人机协同审批中心 (HAC Hub)                        │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              审批流引擎 (Workflow Engine)              │   │
│  │  ┌─────────┐  ┌─────────┐  ┌─────────┐  ┌────────┐ │   │
│  │  │ 规则配置 │→│ 流程定义 │→│ 状态流转 │→│ 历史归档│ │   │
│  │  │  (DSL)  │  │ (BPMN)  │  │ (FSM)   │  │        │ │   │
│  │  └─────────┘  └─────────┘  └─────────┘  └────────┘ │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│  ┌───────────────────────┼───────────────────────┐          │
│  │                       ▼                       │          │
│  │  ┌─────────────────────────────────────────┐  │          │
│  │  │         任务分配器 (Task Router)          │  │          │
│  │  │                                         │  │          │
│  │  │  智能分配策略:                           │  │          │
│  │  │  • 负载均衡 (按审批人当前待办数量)        │  │          │
│  │  │  • 专业匹配 (按交易所/品类 expertise)      │  │          │
│  │  │  • 优先级插队 (高价值/高风险优先)         │  │          │
│  │  │  • 自动升级 (超时自动升级至上级)          │  │          │
│  │  └─────────────────────────────────────────┘  │          │
│  │                       │                       │          │
│  │           ┌───────────┼───────────┐           │          │
│  │           ▼           ▼           ▼           │          │
│  │  ┌─────────────┐ ┌─────────────┐ ┌─────────────┐│          │
│  │  │ 审批人 A    │ │ 审批人 B    │ │ 审批人 C    ││          │
│  │  │ (数据专家)  │ │ (合规专家)  │ │ (运营专家)  ││          │
│  │  └─────────────┘ └─────────────┘ └─────────────┘│          │
│  └─────────────────────────────────────────────────┘          │
│                          │                                   │
│  ┌───────────────────────┼───────────────────────┐          │
│  │                       ▼                       │          │
│  │  ┌─────────────────────────────────────────┐  │          │
│  │  │         冲突仲裁机制 (Arbitration)       │  │          │
│  │  │                                         │  │          │
│  │  │  冲突类型:                               │  │          │
│  │  │  • 审批人意见分歧 → 升级至上级           │  │          │
│  │  │  • 系统建议与人工判断冲突 → 记录并学习    │  │          │
│  │  │  • 紧急绕过 → 事后审计                   │  │          │
│  │  └─────────────────────────────────────────┘  │          │
│  └─────────────────────────────────────────────────┘          │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │         通知系统 (Notification Hub)                  │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐ │   │
│  │  │ 站内消息 │ │ 邮件    │ │ 飞书    │ │ 钉钉    │ │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘ │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 4.2 数据流

```
[决策引擎生成决策包] → [审批流引擎解析] → [规则匹配] → [任务分配]
                                                        │
                                    ┌───────────────────┼───────────────────┐
                                    ▼                   ▼                   ▼
                              [自动执行]          [待审核队列]          [待审批队列]
                                    │                   │                   │
                                    ▼                   ▼                   ▼
                              [调度器执行]        [审核人处理]        [审批人处理]
                                    │              (可修改参数)      (通过/拒绝/驳回)
                                    │                   │                   │
                                    └───────────────────┼───────────────────┘
                                                        ▼
                                              [结果记录 + 通知]
                                                        │
                                                        ▼
                                              [策略学习引擎]
```

### 4.3 API 设计

#### 4.3.1 审批流定义 API

```python
# POST /api/v2/approval/flow-definitions
# 创建审批流定义
class ApprovalFlowDefinition(BaseModel):
    name: str
    description: str
    trigger_conditions: List[Dict[str, Any]]  # 触发条件
    stages: List[ApprovalStage]              # 审批阶段
    timeout_policy: TimeoutPolicy            # 超时策略
    escalation_policy: EscalationPolicy      # 升级策略

class ApprovalStage(BaseModel):
    stage_id: str
    stage_name: str
    stage_order: int
    approver_type: str        # "role" | "user" | "auto" | "any"
    approver_ids: List[str]   # 审批人/角色 ID 列表
    approval_mode: str        # "any" (任一通过) | "all" (全部通过) | "majority" (多数)
    auto_approve_conditions: Optional[List[Dict]]  # 自动通过条件
    can_modify: bool          # 是否允许修改决策内容

class TimeoutPolicy(BaseModel):
    default_timeout_minutes: int = 60
    reminder_interval_minutes: int = 15
    auto_action: str = "escalate"  # "escalate" | "reject" | "approve"

class EscalationPolicy(BaseModel):
    max_escalation_levels: int = 3
    escalation_trigger: str = "timeout"  # "timeout" | "disagreement" | "manual"
    escalation_targets: List[str]  # 升级目标审批人/角色
```

#### 4.3.2 审批任务 API

```python
# GET /api/v2/approval/tasks
# 查询审批任务（支持审批人视角）
# 查询参数:
#   - status: "pending" | "approved" | "rejected" | "escalated"
#   - assigned_to: str (审批人 ID)
#   - priority: "low" | "medium" | "high" | "urgent"
#   - decision_type: str
#   - from_date / to_date

# GET /api/v2/approval/tasks/{task_id}
# 获取审批任务详情

# POST /api/v2/approval/tasks/{task_id}/action
# 执行审批动作
class ApprovalActionRequest(BaseModel):
    action: str              # "approve" | "reject" | "modify" | "escalate" | "delegate"
    comment: Optional[str] = None
    modified_actions: Optional[List[DecisionAction]] = None  # 修改后的动作（action=modify）
    delegate_to: Optional[str] = None  # 转交目标（action=delegate）
    rejection_reason: Optional[str] = None  # 拒绝原因（action=reject）

# POST /api/v2/approval/tasks/{task_id}/claim
# 认领任务（防止多人重复处理）
```

#### 4.3.3 审批统计 API

```python
# GET /api/v2/approval/stats
# 获取审批统计
# 返回:
# {
#   "total_tasks": 100,
#   "pending_count": 20,
#   "avg_response_time_minutes": 12.5,
#   "approval_rate": 0.85,
#   "by_approver": [...],
#   "by_decision_type": [...],
#   "trend": [...]  // 时间序列
# }
```

### 4.4 状态机

#### 审批任务状态机

```
                         ┌─────────────┐
                         │   PENDING   │ ← 任务创建
                         └──────┬──────┘
                                │
              ┌─────────────────┼─────────────────┐
              ▼                 ▼                 ▼
        ┌─────────┐      ┌─────────┐      ┌─────────┐
        │ CLAIMED │      │ASSIGNED │      │AUTO     │
        │(已认领) │      │(已分配) │      │ROUTED   │
        └────┬────┘      └────┬────┘      └────┬────┘
             │                │                │
             └────────────────┼────────────────┘
                              ▼
                        ┌─────────┐
                        │IN       │
                        │REVIEW   │ ← 审批人处理中
                        └────┬────┘
                             │
        ┌────────────────────┼────────────────────┐
        ▼                    ▼                    ▼
   ┌─────────┐         ┌─────────┐          ┌─────────┐
   │APPROVED │         │MODIFIED │          │REJECTED │
   │(通过)   │         │(已修改) │          │(拒绝)   │
   └────┬────┘         └────┬────┘          └────┬────┘
        │                   │                      │
        ▼                   ▼                      ▼
   ┌─────────┐         ┌─────────┐          ┌─────────┐
   │EXECUTING│         │PENDING  │          │ARCHIVED │
   │(执行中) │         │APPROVAL │          │(已归档) │
   └────┬────┘         │(需二次) │          └─────────┘
        │              │审批     │
        ▼              └────┬────┘
   ┌─────────┐              │
   │COMPLETED│              ▼
   │(已完成) │         ┌─────────┐
   └────┬────┘         │APPROVED │
        │              └────┬────┘
        ▼                   │
   ┌─────────┐              ▼
   │ARCHIVED │         ┌─────────┐
   └─────────┘         │EXECUTING│
                       └─────────┘
                              │
                              ▼
                        ┌─────────┐
                        │COMPLETED│
                        └────┬────┘
                             │
                             ▼
                       ┌─────────┐
                       │ARCHIVED │
                       └─────────┘
        
        ┌────────────────────────────────────────┐
        │              ESCALATED                 │
        │  (可从 IN_REVIEW / PENDING_APPROVAL    │
        │   升级至更高层级审批人)                 │
        └────────────────────────────────────────┘
```

**状态转换详细规则**：

| 当前状态 | 动作 | 新状态 | 条件 | 触发者 |
|---------|------|-------|------|-------|
| PENDING | claim | CLAIMED | 审批人主动认领 | 审批人 |
| PENDING | auto_assign | ASSIGNED | 系统根据规则自动分配 | 系统 |
| PENDING | auto_route | AUTO_ROUTED | 匹配到自动路由规则 | 系统 |
| CLAIMED / ASSIGNED / AUTO_ROUTED | start_review | IN_REVIEW | 审批人开始处理 | 审批人 |
| IN_REVIEW | approve | APPROVED | 审批人通过 | 审批人 |
| IN_REVIEW | modify | MODIFIED | 审批人修改后通过 | 审批人 |
| MODIFIED | submit | PENDING_APPROVAL | 修改内容需二次审批 | 系统 |
| IN_REVIEW | reject | REJECTED | 审批人拒绝 | 审批人 |
| IN_REVIEW | escalate | ESCALATED | 审批人升级/超时/分歧 | 审批人/系统 |
| ESCALATED | reassign | PENDING | 重新分配给上级 | 系统 |
| APPROVED | execute | EXECUTING | 开始执行决策动作 | 系统 |
| EXECUTING | complete | COMPLETED | 所有动作成功 | 系统 |
| EXECUTING | partial | PARTIAL | 部分动作成功 | 系统 |
| EXECUTING | fail | FAILED | 所有动作失败 | 系统 |
| COMPLETED / PARTIAL / FAILED / REJECTED | archive | ARCHIVED | 归档至历史 | 系统 |

### 4.5 代码示例

```python
# scheduler/approval_hub.py

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any
from dataclasses import dataclass, field
from enum import Enum
import uuid
import json


class ApprovalStatus(str, Enum):
    PENDING = "pending"
    CLAIMED = "claimed"
    ASSIGNED = "assigned"
    AUTO_ROUTED = "auto_routed"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    MODIFIED = "modified"
    PENDING_APPROVAL = "pending_approval"  # 二次审批
    REJECTED = "rejected"
    ESCALATED = "escalated"
    EXECUTING = "executing"
    COMPLETED = "completed"
    PARTIAL = "partial"
    FAILED = "failed"
    ARCHIVED = "archived"


class ApprovalAction(str, Enum):
    CLAIM = "claim"
    START_REVIEW = "start_review"
    APPROVE = "approve"
    MODIFY = "modify"
    REJECT = "reject"
    ESCALATE = "escalate"
    DELEGATE = "delegate"


@dataclass
class ApprovalTask:
    task_id: str
    decision_id: str
    flow_definition_id: str
    stage_id: str
    status: ApprovalStatus
    assigned_to: Optional[str] = None
    claimed_by: Optional[str] = None
    claimed_at: Optional[datetime] = None
    started_at: Optional[datetime] = None
    completed_at: Optional[datetime] = None
    action_taken: Optional[str] = None
    comment: Optional[str] = None
    modified_actions: Optional[List[Dict]] = None
    rejection_reason: Optional[str] = None
    escalation_level: int = 0
    escalation_reason: Optional[str] = None
    deadline: Optional[datetime] = None
    created_at: datetime = field(default_factory=datetime.now)
    priority: int = 5  # 1-10


class ApprovalHub:
    """人机协同审批中心 - 核心实现"""
    
    # 默认超时配置（分钟）
    DEFAULT_TIMEOUT = 60
    REMINDER_INTERVAL = 15
    
    # 审批人 expertise 映射
    EXPERTISE_MAP = {
        "shanghai": ["user_001", "user_002"],  # 上海交易所专家
        "beijing": ["user_003"],                # 北京交易所专家
        "guangzhou": ["user_004", "user_005"], # 广州交易所专家
        "compliance": ["user_006", "user_007"], # 合规专家
        "operations": ["user_008"],             # 运营专家
    }
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._active_tasks: Dict[str, ApprovalTask] = {}
    
    def create_task(self, decision_id: str, decision_package: Dict[str, Any],
                    flow_definition_id: str = "default") -> ApprovalTask:
        """为决策创建审批任务"""
        task = ApprovalTask(
            task_id=str(uuid.uuid4()),
            decision_id=decision_id,
            flow_definition_id=flow_definition_id,
            stage_id="stage_1",
            status=ApprovalStatus.PENDING,
            deadline=datetime.now() + timedelta(minutes=self.DEFAULT_TIMEOUT),
            priority=self._calculate_priority(decision_package),
        )
        
        # 自动分配审批人
        assigned = self._auto_assign(task, decision_package)
        if assigned:
            task.assigned_to = assigned
            task.status = ApprovalStatus.ASSIGNED
        
        self._active_tasks[task.task_id] = task
        self._save_task(task)
        
        # 发送通知
        self._notify_task_created(task)
        
        return task
    
    def _calculate_priority(self, decision_package: Dict[str, Any]) -> int:
        """计算任务优先级"""
        priority = 5
        
        # 风险越高，优先级越高
        risk_level = decision_package.get("risk_level", "low")
        if risk_level == "critical":
            priority = 10
        elif risk_level == "high":
            priority = 8
        elif risk_level == "medium":
            priority = 6
        
        # 置信度越低，越需要人工关注
        confidence = decision_package.get("confidence", 1.0)
        if confidence < 0.3:
            priority += 2
        elif confidence < 0.5:
            priority += 1
        
        return min(priority, 10)
    
    def _auto_assign(self, task: ApprovalTask, decision_package: Dict[str, Any]) -> Optional[str]:
        """根据决策内容自动分配审批人"""
        exchange_id = decision_package.get("exchange_id", "")
        
        # 策略1: 交易所 expertise 匹配
        for key, users in self.EXPERTISE_MAP.items():
            if key in exchange_id.lower():
                # 选择负载最低的审批人
                return self._select_least_loaded(users)
        
        # 策略2: 默认运营专家
        return self._select_least_loaded(self.EXPERTISE_MAP.get("operations", []))
    
    def _select_least_loaded(self, user_ids: List[str]) -> Optional[str]:
        """选择当前待办任务最少的审批人"""
        if not user_ids:
            return None
        
        # 查询每个用户的待办数量
        load_map = {}
        for uid in user_ids:
            load_map[uid] = self._count_pending_tasks(uid)
        
        return min(load_map, key=load_map.get) if load_map else None
    
    def _count_pending_tasks(self, user_id: str) -> int:
        """统计用户的待办任务数"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        count = conn.execute(
            "SELECT COUNT(*) FROM approval_tasks WHERE assigned_to = ? AND status IN (?, ?, ?)",
            (user_id, ApprovalStatus.PENDING.value, ApprovalStatus.CLAIMED.value, ApprovalStatus.IN_REVIEW.value)
        ).fetchone()[0]
        conn.close()
        return count
    
    def claim_task(self, task_id: str, user_id: str) -> ApprovalTask:
        """审批人认领任务"""
        task = self._active_tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        if task.status not in [ApprovalStatus.PENDING, ApprovalStatus.ASSIGNED]:
            raise ValueError(f"Task cannot be claimed in status {task.status}")
        
        task.status = ApprovalStatus.CLAIMED
        task.claimed_by = user_id
        task.claimed_at = datetime.now()
        
        self._save_task(task)
        return task
    
    def process_action(self, task_id: str, user_id: str, action: ApprovalAction,
                       comment: Optional[str] = None, **kwargs) -> ApprovalTask:
        """处理审批动作"""
        task = self._active_tasks.get(task_id)
        if not task:
            raise ValueError(f"Task {task_id} not found")
        
        # 验证权限
        if task.claimed_by and task.claimed_by != user_id:
            raise PermissionError(f"Task is claimed by {task.claimed_by}")
        
        task.action_taken = action.value
        task.comment = comment
        
        if action == ApprovalAction.START_REVIEW:
            task.status = ApprovalStatus.IN_REVIEW
            task.started_at = datetime.now()
        
        elif action == ApprovalAction.APPROVE:
            task.status = ApprovalStatus.APPROVED
            task.completed_at = datetime.now()
            # 触发执行
            self._trigger_execution(task)
        
        elif action == ApprovalAction.MODIFY:
            modified_actions = kwargs.get("modified_actions")
            if modified_actions:
                task.modified_actions = modified_actions
                task.status = ApprovalStatus.MODIFIED
                # 修改后的内容可能需要二次审批
                self._create_secondary_approval(task)
            else:
                raise ValueError("modified_actions required for MODIFY action")
        
        elif action == ApprovalAction.REJECT:
            task.status = ApprovalStatus.REJECTED
            task.rejection_reason = kwargs.get("rejection_reason", "No reason provided")
            task.completed_at = datetime.now()
            # 通知决策引擎
            self._notify_rejection(task)
        
        elif action == ApprovalAction.ESCALATE:
            task.status = ApprovalStatus.ESCALATED
            task.escalation_level += 1
            task.escalation_reason = kwargs.get("escalation_reason", "Manual escalation")
            # 升级处理
            self._handle_escalation(task)
        
        elif action == ApprovalAction.DELEGATE:
            delegate_to = kwargs.get("delegate_to")
            if delegate_to:
                task.assigned_to = delegate_to
                task.status = ApprovalStatus.ASSIGNED
                task.claimed_by = None
                task.claimed_at = None
            else:
                raise ValueError("delegate_to required for DELEGATE action")
        
        self._save_task(task)
        self._notify_task_updated(task)
        
        return task
    
    def _trigger_execution(self, task: ApprovalTask):
        """触发决策执行"""
        # 调用决策引擎执行
        from scheduler.intelligent_decision_engine import IntelligentDecisionEngine
        engine = IntelligentDecisionEngine(self.db_path)
        
        modified_actions = task.modified_actions
        # 如果有修改，使用修改后的动作
        if modified_actions:
            # 更新决策包中的动作
            pass
        
        result = engine.execute_decision(
            task.decision_id,
            approved_by=task.claimed_by or task.assigned_to,
            approval_note=task.comment
        )
        
        # 更新任务状态
        if result["status"] == "completed":
            task.status = ApprovalStatus.COMPLETED
        elif result["status"] == "partial":
            task.status = ApprovalStatus.PARTIAL
        else:
            task.status = ApprovalStatus.FAILED
        
        task.completed_at = datetime.now()
        self._save_task(task)
    
    def _create_secondary_approval(self, task: ApprovalTask):
        """创建二次审批任务"""
        # 当审批人修改了决策内容时，需要更高级别的审批人确认
        secondary_task = ApprovalTask(
            task_id=str(uuid.uuid4()),
            decision_id=task.decision_id,
            flow_definition_id=task.flow_definition_id,
            stage_id="stage_2",
            status=ApprovalStatus.PENDING_APPROVAL,
            assigned_to=self._get_supervisor(task.assigned_to),
            deadline=datetime.now() + timedelta(minutes=self.DEFAULT_TIMEOUT),
            priority=task.priority,
        )
        self._active_tasks[secondary_task.task_id] = secondary_task
        self._save_task(secondary_task)
        self._notify_task_created(secondary_task)
    
    def _get_supervisor(self, user_id: Optional[str]) -> Optional[str]:
        """获取上级审批人"""
        # 简化的上级映射
        supervisor_map = {
            "user_001": "user_009",
            "user_002": "user_009",
            "user_003": "user_009",
            "user_004": "user_010",
            "user_005": "user_010",
        }
        return supervisor_map.get(user_id)
    
    def _handle_escalation(self, task: ApprovalTask):
        """处理升级"""
        if task.escalation_level >= 3:
            # 最高级升级，直接拒绝或转交管理员
            task.status = ApprovalStatus.REJECTED
            task.rejection_reason = "Maximum escalation level reached"
            return
        
        # 重新分配给上级
        new_assignee = self._get_supervisor(task.assigned_to)
        if new_assignee:
            task.assigned_to = new_assignee
            task.status = ApprovalStatus.ASSIGNED
            task.claimed_by = None
            task.claimed_at = None
    
    def _save_task(self, task: ApprovalTask):
        """保存任务到数据库"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT OR REPLACE INTO approval_tasks
            (task_id, decision_id, flow_definition_id, stage_id, status, assigned_to,
             claimed_by, claimed_at, started_at, completed_at, action_taken, comment,
             modified_actions, rejection_reason, escalation_level, escalation_reason,
             deadline, priority, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            task.task_id, task.decision_id, task.flow_definition_id, task.stage_id,
            task.status.value, task.assigned_to, task.claimed_by,
            task.claimed_at.isoformat() if task.claimed_at else None,
            task.started_at.isoformat() if task.started_at else None,
            task.completed_at.isoformat() if task.completed_at else None,
            task.action_taken, task.comment,
            json.dumps(task.modified_actions, ensure_ascii=False) if task.modified_actions else None,
            task.rejection_reason, task.escalation_level, task.escalation_reason,
            task.deadline.isoformat() if task.deadline else None,
            task.priority, task.created_at.isoformat(),
        ))
        conn.commit()
        conn.close()
    
    def _notify_task_created(self, task: ApprovalTask):
        """通知任务创建"""
        # TODO: 集成通知系统（邮件/飞书/钉钉）
        print(f"[NOTIFY] Task {task.task_id} created for {task.assigned_to}, priority={task.priority}")
    
    def _notify_task_updated(self, task: ApprovalTask):
        """通知任务更新"""
        print(f"[NOTIFY] Task {task.task_id} updated to {task.status.value}")
    
    def _notify_rejection(self, task: ApprovalTask):
        """通知拒绝"""
        print(f"[NOTIFY] Task {task.task_id} rejected: {task.rejection_reason}")
    
    def check_timeouts(self):
        """检查超时任务并执行超时策略"""
        now = datetime.now()
        for task in list(self._active_tasks.values()):
            if task.status in [ApprovalStatus.PENDING, ApprovalStatus.ASSIGNED, 
                               ApprovalStatus.CLAIMED, ApprovalStatus.IN_REVIEW]:
                if task.deadline and now > task.deadline:
                    # 执行超时策略：升级
                    task.status = ApprovalStatus.ESCALATED
                    task.escalation_reason = "Timeout"
                    self._handle_escalation(task)
                    self._save_task(task)
                    self._notify_task_updated(task)
```

### 4.6 前端交互设计

#### 审批工作台界面

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  🏠 审批工作台                                    [🔔 3]  [👤 管理员]        │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  筛选: [全部 ▼] [优先级 ▼] [类型 ▼]      [🔍 搜索...]              │    │
│  ├─────────────────────────────────────────────────────────────────────┤    │
│  │  待处理 (5)  │  已处理 (12)  │  我参与的 (8)  │  全部历史 (100)     │    │
│  ├─────────────────────────────────────────────────────────────────────┤    │
│  │                                                                     │    │
│  │  ⚡ [P9] 爬取策略决策 - 北京数据交易所                              │    │
│  │      置信度: 45% | 风险: HIGH | 创建于 5分钟前                      │    │
│  │      [立即处理]                                                     │    │
│  │                                                                     │    │
│  │  ⚡ [P8] 数据质量异常 - 上海数据交易所 (3条数据集)                  │    │
│  │      置信度: 62% | 风险: MEDIUM | 创建于 12分钟前                  │    │
│  │      [立即处理]                                                     │    │
│  │                                                                     │    │
│  │  📋 [P5] 定时爬取任务 - 广州数据交易所                              │    │
│  │      置信度: 88% | 风险: LOW | 创建于 1小时前                       │    │
│  │      [查看详情] (已自动执行)                                        │    │
│  │                                                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

#### 审批详情弹窗

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  🎯 决策详情                                    [X]                         │
├─────────────────────────────────────────────────────────────────────────────┤
│  决策 ID: dec-xxx-xxx                                                         │
│  类型: 爬取时机决策    交易所: 北京数据交易所    创建: 2025-07-14 10:30       │
│  置信度: ████░░░░░░ 45% (LOW)    风险: 🔴 HIGH                              │
├─────────────────────────────────────────────────────────────────────────────┤
│  📊 AI 推理链                                                                │
│  ├─ 数据新鲜度: 15 天 (⚠️ 超过 7 天阈值)                                    │
│  ├─ 价格变动率: 52% (🔴 超过 50% 阈值，可能存在异常)                        │
│  ├─ 新上架数量: 0 条                                                         │
│  ├─ 历史成功率: 45% (⚠️ 低于 50% 阈值)                                      │
│  └─ 队列深度: 12 任务 (⚠️ 队列较深，可能影响性能)                            │
├─────────────────────────────────────────────────────────────────────────────┤
│  📋 建议动作                                                                 │
│  ├─ [P8] 执行列表爬取 (max_pages=10, priority=high)                        │
│  │   预估: CPU 8min | 网络 150请求 | 存储 15MB                              │
│  └─ [P9] 执行价格详情爬取 (focus=price_update, priority=urgent)            │
│      预估: CPU 12min | 网络 300请求 | 存储 30MB                              │
├─────────────────────────────────────────────────────────────────────────────┤
│  ⚠️ 风险提示                                                                 │
│  • 价格变动率异常高，建议先人工确认数据源是否正常                            │
│  • 历史成功率较低，建议降低并发或增加重试次数                                │
├─────────────────────────────────────────────────────────────────────────────┤
│  [✅ 批准执行]  [📝 修改后执行]  [❌ 拒绝]  [⬆️ 升级]  [⏸️ 延迟 24h]        │
│                                                                              │
│  审批备注: [________________________________________]                        │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 5. 模块三：质量感知系统（Quality-Aware System, QAS）

### 5.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│              质量感知系统 (QAS) - 扩展现有 quality_engine.py    │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              质量预测层 (Pre-Crawl Prediction)        │   │
│  │                                                     │   │
│  │  输入: 目标 URL / 交易所 / 历史模式                  │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │   │
│  │  │ 页面结构    │  │ 历史质量    │  │ 来源可信度  │ │   │
│  │  │ 预测模型    │  │ 回归模型    │  │ 评分模型    │ │   │
│  │  │             │  │             │  │             │ │   │
│  │  │ 预测:       │  │ 预测:       │  │ 预测:       │ │   │
│  │  │ • 字段完整度│  │ • 价格一致性│  │ • 来源可靠  │ │   │
│  │  │ • 数据可获得│  │ • 更新频率  │  │ • 反爬风险  │ │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘ │   │
│  │                                                     │   │
│  │  输出: 预期质量评分 (0-100) + 置信区间               │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              质量验证层 (Post-Crawl Validation)      │   │
│  │  (基于现有 quality_engine.py 扩展)                   │   │
│  │                                                     │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │   │
│  │  │ 字段完整度  │  │ 价格一致性  │  │ 来源新鲜度  │ │   │
│  │  │ 评分 (现有) │  │ 评分 (现有) │  │ 评分 (现有) │ │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘ │   │
│  │                                                     │   │
│  │  新增验证维度:                                       │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │   │
│  │  │ 结构完整性  │  │ 语义一致性  │  │ 异常检测    │ │   │
│  │  │ • HTML结构  │  │ • 标题-描述 │  │ • 离群值    │ │   │
│  │  │   变化检测  │  │   匹配度    │  │ • 重复数据  │ │   │
│  │  │ • 反爬标记  │  │ • 分类一致性│  │ • 空值异常  │ │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘ │   │
│  │                                                     │   │
│  │  输出: 实际质量评分 + 异常标记 + 改进建议            │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              质量反馈层 (Quality Feedback Loop)        │   │
│  │                                                     │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  预测 vs 实际 对比分析                        │   │   │
│  │  │                                             │   │   │
│  │  │  预测质量: 75 ± 10                          │   │   │
│  │  │  实际质量: 82                                 │   │   │
│  │  │  偏差: +7 (在置信区间内 ✓)                   │   │   │
│  │  │                                             │   │   │
│  │  │  若偏差 > 阈值 → 触发模型重训练信号          │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  │                                                     │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  质量趋势分析                                │   │   │
│  │  │  • 交易所质量趋势                            │   │   │
│  │  │  • 品类质量趋势                              │   │   │
│  │  │  • 季节性模式                                │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 5.2 数据流

```
[爬取目标确定] → [质量预测] → [预测结果反馈至决策引擎]
      │                              │
      │ (预测质量 < 阈值?)            │
      ▼                              │
 [进入审批流] ←─── 是 ──────────────┘
      │
      否
      ▼
 [执行爬取] → [质量验证] → [预测 vs 实际对比]
                              │
                  ┌───────────┼───────────┐
                  ▼           ▼           ▼
            [偏差正常]    [偏差过大]    [异常检出]
                  │           │           │
                  ▼           ▼           ▼
            [归档记录]  [触发模型更新]  [标记异常 + 通知]
                  │           │           │
                  └───────────┴───────────┘
                              │
                              ▼
                        [策略学习引擎]
```

### 5.3 API 设计

#### 5.3.1 质量预测 API（新增）

```python
# POST /api/v2/quality/predict
# 爬取前质量预测
class QualityPredictRequest(BaseModel):
    exchange_id: str
    target_type: str              # "exchange_overview" | "product_list" | "product_detail"
    target_url: Optional[str] = None
    historical_patterns: Optional[Dict[str, Any]] = None

class QualityPredictResponse(BaseModel):
    prediction_id: str
    predicted_scores: Dict[str, float]
    # {
    #   "field_completeness": 72.5,
    #   "price_consistency": 85.0,
    #   "source_freshness": 90.0,
    #   "structure_integrity": 68.0,
    #   "semantic_consistency": 75.0,
    #   "overall": 78.1
    # }
    confidence_interval: Dict[str, tuple[float, float]]  # 各维度置信区间
    # {
    #   "overall": (68.0, 88.0)
    # }
    confidence: float             # 预测置信度
    risk_flags: List[str]       # 风险标记
    recommendations: List[str]  # 改进建议
    estimated_crawl_success_rate: float  # 预估爬取成功率
```

#### 5.3.2 质量验证 API（扩展现有）

```python
# POST /api/v2/quality/validate
# 爬取后质量验证（批量）
class QualityValidateRequest(BaseModel):
    dataset_ids: List[str]
    validation_depth: str = "standard"  # "quick" | "standard" | "deep"
    compare_with_prediction: Optional[str] = None  # 关联预测 ID

class QualityValidateResponse(BaseModel):
    validation_id: str
    results: List[QualityValidationResult]
    summary: QualityValidationSummary
    prediction_comparison: Optional[PredictionComparison]  # 与预测对比

class QualityValidationResult(BaseModel):
    dataset_id: str
    scores: Dict[str, float]    # 各维度评分
    overall_score: float
    grade: str                  # "A+" | "A" | "B+" | "B" | "C" | "D"
    color: str                  # "green" | "yellow" | "red"
    flags: List[str]            # 异常标记
    anomalies: List[Anomaly]     # 检出的异常
    recommendations: List[str]  # 改进建议

class Anomaly(BaseModel):
    type: str                   # "price_spike" | "duplicate" | "null_field" | "structure_change" | "semantic_mismatch"
    severity: str               # "info" | "warning" | "critical"
    field: Optional[str] = None
    expected: Optional[Any] = None
    actual: Optional[Any] = None
    description: str

class PredictionComparison(BaseModel):
    prediction_id: str
    overall_deviation: float    # 整体偏差
    within_confidence: bool   # 是否在置信区间内
    dimension_deviations: Dict[str, float]  # 各维度偏差
    model_update_recommended: bool  # 是否建议更新模型
```

#### 5.3.3 质量趋势 API（新增）

```python
# GET /api/v2/quality/trends
# 质量趋势分析
# 查询参数:
#   - exchange_id: str (可选)
#   - dimension: str (可选, "overall" | "field_completeness" | ...)
#   - granularity: str = "daily"  # "hourly" | "daily" | "weekly" | "monthly"
#   - days: int = 30

# GET /api/v2/quality/prediction-accuracy
# 预测准确率统计
# 返回:
# {
#   "total_predictions": 100,
#   "within_confidence": 85,
#   "accuracy_rate": 0.85,
#   "avg_deviation": 5.2,
#   "by_dimension": {...},
#   "trend": [...]
# }
```

### 5.4 状态机

#### 质量预测状态机

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  REQUESTED  │ →→→ │ PREDICTING  │ →→→ │  COMPLETED  │
│  (请求预测)  │     │ (预测中)    │     │ (预测完成)  │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                               │
                          ┌────────────────────┼────────────────────┐
                          ▼                    ▼                    ▼
                    ┌─────────┐        ┌─────────┐        ┌─────────┐
                    │ USED    │        │ EXPIRED │        │ FEEDBACK│
                    │ (已使用)│        │ (已过期)│        │ (已反馈)│
                    │         │        │         │        │         │
                    │ 关联到  │        │ 超过有效│        │ 与实际  │
                    │ 爬取任务│        │ 期      │        │ 对比    │
                    └─────────┘        └─────────┘        └─────────┘
```

#### 质量验证状态机

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   QUEUED    │ →→→ │ VALIDATING  │ →→→ │  COMPLETED  │
│  (排队中)   │     │ (验证中)    │     │ (验证完成)  │
└─────────────┘     └─────────────┘     └──────┬──────┘
                                                 │
                            ┌────────────────────┼────────────────────┐
                            ▼                    ▼                    ▼
                      ┌─────────┐          ┌─────────┐          ┌─────────┐
                      │ NORMAL  │          │ FLAGGED │          │ARCHIVED │
                      │ (正常)  │          │ (已标记)│          │ (已归档)│
                      │         │          │         │          │         │
                      │ 无异常  │          │ 有异常  │          │ 进入    │
                      │ 直接归档│          │ 需处理  │          │ 历史库  │
                      └─────────┘          └────┬────┘          └─────────┘
                                                │
                           ┌────────────────────┼────────────────────┐
                           ▼                    ▼                    ▼
                     ┌─────────┐          ┌─────────┐          ┌─────────┐
                     │RESOLVED │          │ESCALATED│          │IGNORED  │
                     │ (已解决)│          │ (已升级)│          │ (已忽略)│
                     │         │          │         │          │         │
                     │ 人工确认│          │ 进入审批│          │ 人工确认│
                     │ 修复    │          │ 流      │          │ 无需处理│
                     └─────────┘          └─────────┘          └─────────┘
```

### 5.5 代码示例

```python
# storage/quality_predictor.py
# 质量预测模块（新增）

from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass
import json
import statistics


@dataclass
class QualityPrediction:
    prediction_id: str
    exchange_id: str
    target_type: str
    predicted_scores: Dict[str, float]
    confidence_interval: Dict[str, Tuple[float, float]]
    confidence: float
    risk_flags: List[str]
    recommendations: List[str]
    estimated_success_rate: float
    created_at: datetime
    expires_at: datetime


class QualityPredictor:
    """质量预测器 - 基于历史模式预测爬取质量"""
    
    # 预测模型权重
    PREDICTION_WEIGHTS = {
        "historical_avg": 0.4,
        "recent_trend": 0.3,
        "source_reliability": 0.2,
        "structural_stability": 0.1,
    }
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.quality_engine = None  # 延迟导入，避免循环依赖
    
    def predict(self, exchange_id: str, target_type: str = "exchange_overview") -> QualityPrediction:
        """预测指定目标的质量评分"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        
        # 1. 获取历史质量数据
        historical = self._get_historical_quality(conn, exchange_id)
        
        # 2. 获取近期趋势
        recent_trend = self._get_recent_trend(conn, exchange_id)
        
        # 3. 获取来源可靠性
        source_reliability = self._get_source_reliability(conn, exchange_id)
        
        # 4. 获取结构稳定性
        structural_stability = self._get_structural_stability(conn, exchange_id)
        
        conn.close()
        
        # 5. 综合预测
        predicted_scores = self._calculate_prediction(
            historical, recent_trend, source_reliability, structural_stability
        )
        
        # 6. 计算置信区间
        confidence_interval = self._calculate_confidence_interval(
            historical, predicted_scores
        )
        
        # 7. 生成风险标记和建议
        risk_flags = self._generate_risk_flags(predicted_scores, source_reliability)
        recommendations = self._generate_recommendations(risk_flags, predicted_scores)
        
        # 8. 预估成功率
        estimated_success_rate = self._estimate_success_rate(
            predicted_scores, source_reliability, structural_stability
        )
        
        # 9. 计算整体置信度
        confidence = self._calculate_overall_confidence(historical)
        
        return QualityPrediction(
            prediction_id=f"pred_{exchange_id}_{datetime.now().strftime('%Y%m%d%H%M%S')}",
            exchange_id=exchange_id,
            target_type=target_type,
            predicted_scores=predicted_scores,
            confidence_interval=confidence_interval,
            confidence=confidence,
            risk_flags=risk_flags,
            recommendations=recommendations,
            estimated_success_rate=estimated_success_rate,
            created_at=datetime.now(),
            expires_at=datetime.now() + timedelta(hours=24),
        )
    
    def _get_historical_quality(self, conn, exchange_id: str) -> Dict[str, List[float]]:
        """获取历史质量数据"""
        rows = conn.execute("""
            SELECT q.overall_score, q.field_completeness_score, 
                   q.price_consistency_score, q.source_freshness_score
            FROM dataset_quality q
            JOIN datasets d ON q.dataset_id = d.id
            WHERE d.exchange_id = ?
            ORDER BY q.scanned_at DESC
            LIMIT 100
        """, (exchange_id,)).fetchall()
        
        if not rows:
            return {"overall": [50.0], "field_completeness": [50.0], 
                    "price_consistency": [50.0], "source_freshness": [50.0]}
        
        return {
            "overall": [r["overall_score"] for r in rows],
            "field_completeness": [r["field_completeness_score"] for r in rows],
            "price_consistency": [r["price_consistency_score"] for r in rows],
            "source_freshness": [r["source_freshness_score"] for r in rows],
        }
    
    def _get_recent_trend(self, conn, exchange_id: str) -> Dict[str, float]:
        """获取近期质量趋势（7天 vs 30天）"""
        # 最近7天平均
        recent_7d = conn.execute("""
            SELECT AVG(overall_score) as avg_score
            FROM dataset_quality q
            JOIN datasets d ON q.dataset_id = d.id
            WHERE d.exchange_id = ? AND q.scanned_at >= date('now', '-7 days')
        """, (exchange_id,)).fetchone()
        
        # 最近30天平均
        recent_30d = conn.execute("""
            SELECT AVG(overall_score) as avg_score
            FROM dataset_quality q
            JOIN datasets d ON q.dataset_id = d.id
            WHERE d.exchange_id = ? AND q.scanned_at >= date('now', '-30 days')
        """, (exchange_id,)).fetchone()
        
        avg_7d = recent_7d["avg_score"] or 50.0
        avg_30d = recent_30d["avg_score"] or 50.0
        
        # 趋势方向: 正数表示改善，负数表示恶化
        trend = avg_7d - avg_30d
        
        return {
            "direction": "improving" if trend > 5 else "declining" if trend < -5 else "stable",
            "magnitude": abs(trend),
            "recent_avg": avg_7d,
        }
    
    def _get_source_reliability(self, conn, exchange_id: str) -> Dict[str, Any]:
        """获取来源可靠性评分"""
        # 基于爬取日志计算成功率
        logs = conn.execute("""
            SELECT status, COUNT(*) as cnt
            FROM crawl_logs
            WHERE exchange_id = ?
            GROUP BY status
        """, (exchange_id,)).fetchall()
        
        total = sum(r["cnt"] for r in logs)
        success = sum(r["cnt"] for r in logs if r["status"] == "success")
        
        success_rate = success / total if total > 0 else 0.5
        
        return {
            "success_rate": success_rate,
            "total_attempts": total,
            "reliability_score": min(success_rate * 100, 100),
        }
    
    def _get_structural_stability(self, conn, exchange_id: str) -> Dict[str, Any]:
        """获取页面结构稳定性"""
        # 基于历史爬取中结构变化检测
        # 简化实现：假设结构稳定
        return {
            "stable": True,
            "last_change": None,
            "stability_score": 85.0,  # 默认较高
        }
    
    def _calculate_prediction(self, historical: Dict, recent_trend: Dict,
                              source_reliability: Dict, structural: Dict) -> Dict[str, float]:
        """计算综合预测评分"""
        scores = {}
        
        for dimension in ["overall", "field_completeness", "price_consistency", "source_freshness"]:
            hist_values = historical.get(dimension, [50.0])
            hist_avg = statistics.mean(hist_values[-20:]) if len(hist_values) >= 20 else statistics.mean(hist_values)
            
            # 应用趋势调整
            trend_adjustment = 0
            if recent_trend["direction"] == "improving":
                trend_adjustment = recent_trend["magnitude"] * 0.3
            elif recent_trend["direction"] == "declining":
                trend_adjustment = -recent_trend["magnitude"] * 0.3
            
            # 来源可靠性调整
            reliability_adjustment = (source_reliability["reliability_score"] - 50) * 0.1
            
            # 结构稳定性调整
            stability_adjustment = (structural["stability_score"] - 50) * 0.05
            
            predicted = hist_avg + trend_adjustment + reliability_adjustment + stability_adjustment
            scores[dimension] = round(max(0, min(100, predicted)), 2)
        
        return scores
    
    def _calculate_confidence_interval(self, historical: Dict, 
                                       predicted: Dict) -> Dict[str, Tuple[float, float]]:
        """计算置信区间"""
        intervals = {}
        
        for dimension in ["overall", "field_completeness", "price_consistency", "source_freshness"]:
            hist_values = historical.get(dimension, [50.0])
            if len(hist_values) >= 10:
                std_dev = statistics.stdev(hist_values[-20:]) if len(hist_values) >= 20 else statistics.stdev(hist_values)
                margin = 1.96 * std_dev  # 95% 置信区间
            else:
                margin = 15  # 数据不足时使用较大区间
            
            predicted_val = predicted.get(dimension, 50.0)
            intervals[dimension] = (round(max(0, predicted_val - margin), 2), 
                                       round(min(100, predicted_val + margin), 2))
        
        return intervals
    
    def _generate_risk_flags(self, predicted: Dict, source_reliability: Dict) -> List[str]:
        """生成风险标记"""
        flags = []
        
        if predicted.get("overall", 100) < 60:
            flags.append("predicted_quality_low: 预测整体质量低于60分，建议谨慎爬取")
        
        if predicted.get("price_consistency", 100) < 50:
            flags.append("price_volatility: 预测价格一致性较差，可能存在频繁变动")
        
        if source_reliability["success_rate"] < 0.5:
            flags.append("low_reliability: 历史成功率低于50%，爬取失败风险较高")
        
        if source_reliability["total_attempts"] < 5:
            flags.append("insufficient_data: 历史数据不足，预测置信度较低")
        
        return flags
    
    def _generate_recommendations(self, flags: List[str], predicted: Dict) -> List[str]:
        """生成改进建议"""
        recommendations = []
        
        if "predicted_quality_low" in str(flags):
            recommendations.append("建议降低爬取并发，增加重试机制")
        
        if "price_volatility" in str(flags):
            recommendations.append("建议增加价格变动检测频率，设置价格告警阈值")
        
        if "low_reliability" in str(flags):
            recommendations.append("建议检查目标网站反爬策略，考虑使用代理池")
        
        if not recommendations:
            recommendations.append("预测质量良好，可按标准策略执行")
        
        return recommendations
    
    def _estimate_success_rate(self, predicted: Dict, source_reliability: Dict, structural: Dict) -> float:
        """预估爬取成功率"""
        base_rate = source_reliability["success_rate"]
        quality_factor = predicted.get("overall", 50) / 100
        stability_factor = structural["stability_score"] / 100
        
        estimated = base_rate * 0.5 + quality_factor * 0.3 + stability_factor * 0.2
        return round(min(estimated, 0.99), 3)
    
    def _calculate_overall_confidence(self, historical: Dict) -> float:
        """计算整体预测置信度"""
        # 基于历史数据量计算
        total_records = len(historical.get("overall", []))
        if total_records >= 50:
            return 0.9
        elif total_records >= 20:
            return 0.75
        elif total_records >= 10:
            return 0.6
        return 0.4
    
    def compare_with_actual(self, prediction_id: str, actual_scores: Dict[str, float]) -> Dict[str, Any]:
        """对比预测与实际结果"""
        # 从数据库加载预测记录
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        row = conn.execute(
            "SELECT * FROM quality_predictions WHERE prediction_id = ?",
            (prediction_id,)
        ).fetchone()
        conn.close()
        
        if not row:
            return {"error": "Prediction not found"}
        
        predicted = json.loads(row["predicted_scores"])
        confidence_interval = json.loads(row["confidence_interval"])
        
        deviations = {}
        within_interval = {}
        
        for dimension in ["overall", "field_completeness", "price_consistency", "source_freshness"]:
            pred_val = predicted.get(dimension, 0)
            actual_val = actual_scores.get(dimension, 0)
            deviation = actual_val - pred_val
            deviations[dimension] = round(deviation, 2)
            
            interval = confidence_interval.get(dimension, [0, 100])
            within_interval[dimension] = interval[0] <= actual_val <= interval[1]
        
        overall_within = all(within_interval.values())
        avg_deviation = statistics.mean(abs(v) for v in deviations.values())
        
        # 如果偏差过大，建议更新模型
        model_update_recommended = avg_deviation > 10 or not overall_within
        
        return {
            "prediction_id": prediction_id,
            "overall_deviation": round(statistics.mean(deviations.values()), 2),
            "within_confidence": overall_within,
            "dimension_deviations": deviations,
            "within_interval_by_dimension": within_interval,
            "model_update_recommended": model_update_recommended,
        }


# 扩展现有 QualityEngine 类，增加验证后对比功能
class QualityEngineExtended:
    """质量引擎扩展 - 集成预测与验证"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.predictor = QualityPredictor(db_path)
        # 导入现有引擎
        from storage.quality_engine import QualityEngine
        self.base_engine = QualityEngine(db_path)
    
    def validate_with_prediction(self, dataset_id: str, prediction_id: Optional[str] = None) -> Dict[str, Any]:
        """验证数据集并与预测对比"""
        # 使用现有引擎扫描
        result = self.base_engine.scan_dataset(dataset_id)
        if not result:
            return {"error": "Dataset not found"}
        
        actual_scores = {
            "overall": result["overall_score"],
            "field_completeness": result["field_completeness_score"],
            "price_consistency": result["price_consistency_score"],
            "source_freshness": result["source_freshness_score"],
        }
        
        # 如果有预测 ID，进行对比
        comparison = None
        if prediction_id:
            comparison = self.predictor.compare_with_prediction(prediction_id, actual_scores)
        
        return {
            "validation": result,
            "prediction_comparison": comparison,
        }
```

### 5.6 前端交互设计

#### 质量预测卡片

```
┌─────────────────────────────────────────────────────────────┐
│  🔮 质量预测 - 上海数据交易所                                  │
│  预测 ID: pred-shanghai-20250714103000    置信度: 75%         │
├─────────────────────────────────────────────────────────────┤
│  预测评分 (95% 置信区间)                                      │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ 整体质量     ████████████████████░░░░░  78.5        │   │
│  │              [68.0 ~ 89.0] ✓ 在置信区间内            │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │ 字段完整度   ██████████████████░░░░░░░  72.3        │   │
│  │              [58.0 ~ 86.0]                          │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │ 价格一致性   █████████████████████░░░  85.0        │   │
│  │              [75.0 ~ 95.0]                          │   │
│  ├─────────────────────────────────────────────────────┤   │
│  │ 来源新鲜度   ██████████████████████░░  90.2        │   │
│  │              [80.0 ~ 100.0]                          │   │
│  └─────────────────────────────────────────────────────┘   │
├─────────────────────────────────────────────────────────────┤
│  ⚠️ 风险标记                                                 │
│  • 历史数据不足，预测置信度较低                               │
├─────────────────────────────────────────────────────────────┤
│  💡 建议                                                     │
│  • 预测质量良好，可按标准策略执行                             │
│  • 预估爬取成功率: 78%                                        │
├─────────────────────────────────────────────────────────────┤
│  [使用此预测]  [重新预测]  [查看历史预测]                     │
└─────────────────────────────────────────────────────────────┘
```

#### 质量验证对比面板

```
┌─────────────────────────────────────────────────────────────┐
│  📊 质量验证对比 - 数据集: shanghai:prod-12345               │
├─────────────────────────────────────────────────────────────┤
│                    预测        实际        偏差        状态    │
│  ┌─────────────────────────────────────────────────────┐   │
│  │ 整体质量      78.5      82.0       +3.5       ✅     │   │
│  │ 字段完整度    72.3      68.5       -3.8       ✅     │   │
│  │ 价格一致性    85.0      90.0       +5.0       ✅     │   │
│  │ 来源新鲜度    90.2      95.0       +4.8       ✅     │   │
│  └─────────────────────────────────────────────────────┘   │
│  平均偏差: +2.4    整体在置信区间内: ✓                        │
│  模型更新建议: 否 (偏差在可接受范围内)                        │
├─────────────────────────────────────────────────────────────┤
│  🏷️ 质量徽章: A    颜色: 🟢 绿色                              │
│  ⚠️ 异常标记: 无                                             │
├─────────────────────────────────────────────────────────────┤
│  [查看详细报告]  [加入质量趋势]  [导出 PDF]                   │
└─────────────────────────────────────────────────────────────┘
```

---

## 6. 模块四：策略学习引擎（Strategy Learning Engine, SLE）

### 6.1 架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────┐
│              策略学习引擎 (SLE)                              │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              数据收集层 (Data Collection)            │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │ 决策记录    │  │ 执行结果    │  │ 人工反馈    │  │   │
│  │  │ • 决策参数  │  │ • 成功/失败 │  │ • 审批意见  │  │   │
│  │  │ • 置信度    │  │ • 耗时      │  │ • 修改内容  │  │   │
│  │  │ • 推理链    │  │ • 产出      │  │ • 拒绝原因  │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              模式提取层 (Pattern Extraction)         │   │
│  │                                                     │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │ 成功模式    │  │ 失败模式    │  │ 优化机会    │  │   │
│  │  │ 挖掘        │  │ 根因分析    │  │ 识别        │  │   │
│  │  │             │  │             │  │             │  │   │
│  │  │ 输出:       │  │ 输出:       │  │ 输出:       │  │   │
│  │  │ • 高价值    │  │ • 常见失败  │  │ • 参数优化  │  │   │
│  │  │   特征组合  │  │   原因      │  │   空间      │  │   │
│  │  │ • 最佳时机  │  │ • 风险信号  │  │ • 策略改进  │  │   │
│  │  │   窗口      │  │   模式      │  │   建议      │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              策略优化层 (Strategy Optimization)      │   │
│  │                                                     │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  A/B 测试框架                               │   │   │
│  │  │  • 控制组: 现有策略                         │   │   │
│  │  │  • 实验组: 新策略                           │   │   │
│  │  │  • 评估指标: 成功率、ROI、审批率            │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  │                                                     │   │
│  │  ┌─────────────────────────────────────────────┐   │   │
│  │  │  参数自动调优                               │   │   │
│  │  │  • 决策阈值动态调整                         │   │   │
│  │  │  • 权重矩阵优化                             │   │   │
│  │  │  • 风险模型校准                             │   │   │
│  │  └─────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              知识库层 (Knowledge Base)               │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  │   │
│  │  │ 策略规则库  │  │ 案例库      │  │ 参数快照    │  │   │
│  │  │ (版本化)    │  │ (可检索)    │  │ (可回滚)    │  │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 6.2 数据流

```
[决策执行完成] → [结果收集] → [特征标注] → [模式挖掘]
                                              │
                              ┌───────────────┼───────────────┐
                              ▼               ▼               ▼
                        [成功模式]      [失败模式]      [优化机会]
                              │               │               │
                              └───────────────┼───────────────┘
                                              ▼
                                        [策略评估]
                                              │
                              ┌───────────────┼───────────────┐
                              ▼               ▼               ▼
                        [直接应用]      [A/B 测试]      [人工审核]
                              │               │               │
                              └───────────────┼───────────────┘
                                              ▼
                                        [策略更新]
                                              │
                                              ▼
                                        [知识库存储]
                                              │
                                              ▼
                                        [通知相关系统]
```

### 6.3 API 设计

#### 6.3.1 学习记录 API

```python
# POST /api/v2/learn/record
# 记录决策执行结果（由决策引擎自动调用）
class LearningRecordRequest(BaseModel):
    decision_id: str
    execution_id: str
    outcome: str              # "success" | "partial" | "failure"
    outcome_details: Dict[str, Any]
    # {
    #   "items_crawled": 50,
    #   "items_saved": 45,
    #   "errors": [...],
    #   "duration_seconds": 120,
    #   "resource_cost": {"cpu": 10, "network": 200}
    # }
    human_feedback: Optional[Dict[str, Any]] = None
    # {
    #   "approver_id": "user_001",
    #   "was_modified": True,
    #   "modification_type": "increased_pages",
    #   "satisfaction": 4  # 1-5
    # }

# GET /api/v2/learn/patterns
# 获取学习到的模式
# 查询参数:
#   - pattern_type: "success" | "failure" | "optimization"
#   - exchange_id: str (可选)
#   - min_confidence: float = 0.7
#   - limit: int = 20

# GET /api/v2/learn/strategies
# 获取当前策略配置
# 返回:
# {
#   "current_version": "v2.3",
#   "thresholds": {...},
#   "weights": {...},
#   "ab_tests": [...]
# }
```

#### 6.3.2 策略管理 API

```python
# POST /api/v2/learn/strategies
# 创建/更新策略
class StrategyUpdateRequest(BaseModel):
    name: str
    description: str
    changes: Dict[str, Any]   # 变更内容
    change_type: str          # "threshold" | "weight" | "rule" | "model"
    requires_ab_test: bool = True
    ab_test_duration_days: int = 7

# POST /api/v2/learn/strategies/{strategy_id}/activate
# 激活策略（从 A/B 测试转正或回滚）
class StrategyActivateRequest(BaseModel):
    action: str               # "promote" | "rollback" | "extend_test"
    reason: str

# GET /api/v2/learn/ab-tests
# 获取 A/B 测试状态
# GET /api/v2/learn/ab-tests/{test_id}
# 获取单个 A/B 测试详情
# POST /api/v2/learn/ab-tests/{test_id}/stop
# 停止 A/B 测试
```

#### 6.3.3 知识库 API

```python
# GET /api/v2/learn/knowledge/cases
# 查询案例库
# 查询参数:
#   - exchange_id: str
#   - decision_type: str
#   - outcome: str
#   - similarity_to: str  # 基于决策 ID 查找相似案例

# GET /api/v2/learn/knowledge/rules
# 获取规则库

# GET /api/v2/learn/reports
# 获取学习报告
# 查询参数:
#   - period: str = "7d"  # "1d" | "7d" | "30d" | "90d"
#   - report_type: str = "summary"  # "summary" | "detailed" | "trends"
```

### 6.4 状态机

#### 策略版本状态机

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   DRAFT     │ →→→ │  TESTING    │ →→→ │  ACTIVE     │
│  (草稿)     │     │ (A/B 测试)  │     │ (生效中)    │
└─────────────┘     └──────┬──────┘     └──────┬──────┘
                           │                   │
                           ▼                   ▼
                     ┌─────────┐        ┌─────────┐
                     │REJECTED │        │DEPRECATED│
                     │(测试失败)│        │(已弃用)  │
                     └─────────┘        └─────────┘
                           │                   │
                           ▼                   ▼
                     ┌─────────┐        ┌─────────┐
                     │ARCHIVED │        │ARCHIVED │
                     └─────────┘        └─────────┘
```

#### A/B 测试状态机

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  PLANNED    │ →→→ │  RUNNING    │ →→→ │  COMPLETED  │
│  (计划中)   │     │ (运行中)    │     │ (已完成)    │
└─────────────┘     └──────┬──────┘     └──────┬──────┘
                           │                   │
              ┌─────────────┘                   │
              ▼                                 ▼
        ┌─────────┐                       ┌─────────┐
        │STOPPED  │                       │PROMOTED │
        │(已停止) │                       │(已推广) │
        │         │                       │         │
        │ 手动停止│                       │ 实验组  │
        │ 或异常  │                       │ 优于对照│
        └─────────┘                       └─────────┘
                                              │
                                              ▼
                                        ┌─────────┐
                                        │ROLLEDBACK│
                                        │(已回滚) │
                                        │         │
                                        │ 实验组  │
                                        │ 劣于对照│
                                        └─────────┘
```

### 6.5 代码示例

```python
# scheduler/strategy_learning_engine.py

from datetime import datetime, timedelta
from typing import List, Dict, Optional, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
import json
import uuid
import statistics
from collections import defaultdict


class StrategyVersionStatus(str, Enum):
    DRAFT = "draft"
    TESTING = "testing"
    ACTIVE = "active"
    REJECTED = "rejected"
    DEPRECATED = "deprecated"
    ARCHIVED = "archived"


class ABTestStatus(str, Enum):
    PLANNED = "planned"
    RUNNING = "running"
    COMPLETED = "completed"
    STOPPED = "stopped"
    PROMOTED = "promoted"
    ROLLEDBACK = "rolledback"


@dataclass
class LearningRecord:
    record_id: str
    decision_id: str
    execution_id: str
    decision_type: str
    exchange_id: Optional[str]
    outcome: str
    outcome_details: Dict[str, Any]
    human_feedback: Optional[Dict[str, Any]]
    features: Dict[str, Any]  # 决策时的特征快照
    created_at: datetime


@dataclass
class Pattern:
    pattern_id: str
    pattern_type: str           # "success" | "failure" | "optimization"
    description: str
    conditions: Dict[str, Any]  # 触发条件
    effects: Dict[str, Any]   # 产生效果
    confidence: float
    occurrence_count: int
    first_seen: datetime
    last_seen: datetime
    examples: List[str]         # 关联记录 ID


@dataclass
class StrategyVersion:
    version_id: str
    name: str
    description: str
    status: StrategyVersionStatus
    changes: Dict[str, Any]
    change_type: str
    ab_test_id: Optional[str]
    created_at: datetime
    activated_at: Optional[datetime]
    deprecated_at: Optional[datetime]


class StrategyLearningEngine:
    """策略学习引擎 - 核心实现"""
    
    # 模式挖掘阈值
    MIN_PATTERN_OCCURRENCE = 5
    MIN_PATTERN_CONFIDENCE = 0.7
    
    # A/B 测试配置
    AB_TEST_MIN_SAMPLES = 50
    AB_TEST_SIGNIFICANCE_LEVEL = 0.05
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._records_cache: List[LearningRecord] = []
    
    def record_outcome(self, decision_id: str, execution_id: str, outcome: str,
                       outcome_details: Dict[str, Any],
                       human_feedback: Optional[Dict[str, Any]] = None) -> LearningRecord:
        """记录决策执行结果"""
        # 获取决策时的特征
        features = self._get_decision_features(decision_id)
        
        record = LearningRecord(
            record_id=str(uuid.uuid4()),
            decision_id=decision_id,
            execution_id=execution_id,
            decision_type=features.get("decision_type", "unknown"),
            exchange_id=features.get("exchange_id"),
            outcome=outcome,
            outcome_details=outcome_details,
            human_feedback=human_feedback,
            features=features,
            created_at=datetime.now(),
        )
        
        self._save_record(record)
        self._records_cache.append(record)
        
        # 触发模式挖掘（异步）
        self._trigger_pattern_mining()
        
        return record
    
    def _get_decision_features(self, decision_id: str) -> Dict[str, Any]:
        """获取决策时的特征快照"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM decisions WHERE decision_id = ?",
            (decision_id,)
        ).fetchone()
        conn.close()
        
        if not row:
            return {}
        
        return {
            "decision_type": row["decision_type"],
            "exchange_id": row["exchange_id"],
            "confidence": row["confidence"],
            "risk_level": row["risk_level"],
            "actions": json.loads(row["actions"]) if row["actions"] else [],
        }
    
    def _save_record(self, record: LearningRecord):
        """保存学习记录"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO learning_records
            (record_id, decision_id, execution_id, decision_type, exchange_id,
             outcome, outcome_details, human_feedback, features, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            record.record_id, record.decision_id, record.execution_id,
            record.decision_type, record.exchange_id, record.outcome,
            json.dumps(record.outcome_details, ensure_ascii=False),
            json.dumps(record.human_feedback, ensure_ascii=False) if record.human_feedback else None,
            json.dumps(record.features, ensure_ascii=False),
            record.created_at.isoformat(),
        ))
        conn.commit()
        conn.close()
    
    def mine_patterns(self, pattern_type: Optional[str] = None) -> List[Pattern]:
        """挖掘模式"""
        # 加载最近 30 天的记录
        records = self._load_recent_records(days=30)
        
        patterns = []
        
        if pattern_type in [None, "success"]:
            success_patterns = self._mine_success_patterns(records)
            patterns.extend(success_patterns)
        
        if pattern_type in [None, "failure"]:
            failure_patterns = self._mine_failure_patterns(records)
            patterns.extend(failure_patterns)
        
        if pattern_type in [None, "optimization"]:
            optimization_patterns = self._mine_optimization_patterns(records)
            patterns.extend(optimization_patterns)
        
        # 保存挖掘到的模式
        for pattern in patterns:
            self._save_pattern(pattern)
        
        return patterns
    
    def _mine_success_patterns(self, records: List[LearningRecord]) -> List[Pattern]:
        """挖掘成功模式"""
        success_records = [r for r in records if r.outcome == "success"]
        
        if len(success_records) < self.MIN_PATTERN_OCCURRENCE:
            return []
        
        patterns = []
        
        # 模式1: 高置信度 + 低风险 → 高成功率
        high_conf_low_risk = [
            r for r in success_records
            if r.features.get("confidence", 0) >= 0.8
            and r.features.get("risk_level") == "low"
        ]
        
        if len(high_conf_low_risk) >= self.MIN_PATTERN_OCCURRENCE:
            success_rate = len(high_conf_low_risk) / len(success_records)
            patterns.append(Pattern(
                pattern_id=f"pat_success_001_{datetime.now().strftime('%Y%m%d')}",
                pattern_type="success",
                description="高置信度且低风险的决策具有高成功率",
                conditions={"confidence": ">=0.8", "risk_level": "low"},
                effects={"success_rate": success_rate},
                confidence=success_rate,
                occurrence_count=len(high_conf_low_risk),
                first_seen=min(r.created_at for r in high_conf_low_risk),
                last_seen=max(r.created_at for r in high_conf_low_risk),
                examples=[r.record_id for r in high_conf_low_risk[:5]],
            ))
        
        # 模式2: 特定交易所 + 特定时间窗口 → 高产出
        # 按交易所分组分析
        by_exchange = defaultdict(list)
        for r in success_records:
            if r.exchange_id:
                by_exchange[r.exchange_id].append(r)
        
        for exchange_id, ex_records in by_exchange.items():
            if len(ex_records) >= self.MIN_PATTERN_OCCURRENCE:
                avg_items = statistics.mean(
                    r.outcome_details.get("items_saved", 0) for r in ex_records
                )
                if avg_items > 20:  # 平均产出 > 20 条
                    patterns.append(Pattern(
                        pattern_id=f"pat_success_ex_{exchange_id}_{datetime.now().strftime('%Y%m%d')}",
                        pattern_type="success",
                        description=f"{exchange_id} 交易所在特定条件下具有高产出",
                        conditions={"exchange_id": exchange_id},
                        effects={"avg_items_saved": avg_items},
                        confidence=len(ex_records) / len(success_records),
                        occurrence_count=len(ex_records),
                        first_seen=min(r.created_at for r in ex_records),
                        last_seen=max(r.created_at for r in ex_records),
                        examples=[r.record_id for r in ex_records[:5]],
                    ))
        
        return patterns
    
    def _mine_failure_patterns(self, records: List[LearningRecord]) -> List[Pattern]:
        """挖掘失败模式"""
        failure_records = [r for r in records if r.outcome in ["failure", "partial"]]
        
        if len(failure_records) < self.MIN_PATTERN_OCCURRENCE:
            return []
        
        patterns = []
        
        # 模式: 低置信度 + 高队列深度 → 高失败率
        low_conf_high_queue = [
            r for r in failure_records
            if r.features.get("confidence", 1.0) < 0.5
        ]
        
        if len(low_conf_high_queue) >= self.MIN_PATTERN_OCCURRENCE:
            failure_rate = len(low_conf_high_queue) / len(failure_records)
            patterns.append(Pattern(
                pattern_id=f"pat_fail_001_{datetime.now().strftime('%Y%m%d')}",
                pattern_type="failure",
                description="低置信度决策更容易失败",
                conditions={"confidence": "<0.5"},
                effects={"failure_rate": failure_rate},
                confidence=failure_rate,
                occurrence_count=len(low_conf_high_queue),
                first_seen=min(r.created_at for r in low_conf_high_queue),
                last_seen=max(r.created_at for r in low_conf_high_queue),
                examples=[r.record_id for r in low_conf_high_queue[:5]],
            ))
        
        # 分析错误类型
        error_types = defaultdict(int)
        for r in failure_records:
            errors = r.outcome_details.get("errors", [])
            for error in errors:
                error_type = error.get("type", "unknown")
                error_types[error_type] += 1
        
        for error_type, count in error_types.items():
            if count >= self.MIN_PATTERN_OCCURRENCE:
                patterns.append(Pattern(
                    pattern_id=f"pat_fail_err_{error_type}_{datetime.now().strftime('%Y%m%d')}",
                    pattern_type="failure",
                    description=f"常见失败原因: {error_type}",
                    conditions={"error_type": error_type},
                    effects={"occurrence_rate": count / len(failure_records)},
                    confidence=count / len(failure_records),
                    occurrence_count=count,
                    first_seen=min(r.created_at for r in failure_records if error_type in str(r.outcome_details)),
                    last_seen=max(r.created_at for r in failure_records if error_type in str(r.outcome_details)),
                    examples=[r.record_id for r in failure_records[:5] if error_type in str(r.outcome_details)],
                ))
        
        return patterns
    
    def _mine_optimization_patterns(self, records: List[LearningRecord]) -> List[Pattern]:
        """挖掘优化机会"""
        patterns = []
        
        # 分析人工修改模式
        modified_records = [
            r for r in records
            if r.human_feedback and r.human_feedback.get("was_modified", False)
        ]
        
        if len(modified_records) >= self.MIN_PATTERN_OCCURRENCE:
            # 统计最常见的修改类型
            modification_types = defaultdict(int)
            for r in modified_records:
                mod_type = r.human_feedback.get("modification_type", "unknown")
                modification_types[mod_type] += 1
            
            for mod_type, count in modification_types.items():
                if count >= 3:  # 至少3次才认为是模式
                    patterns.append(Pattern(
                        pattern_id=f"pat_opt_{mod_type}_{datetime.now().strftime('%Y%m%d')}",
                        pattern_type="optimization",
                        description=f"人工经常修改: {mod_type}，建议优化自动策略",
                        conditions={"modification_type": mod_type},
                        effects={"modification_rate": count / len(modified_records)},
                        confidence=count / len(modified_records),
                        occurrence_count=count,
                        first_seen=min(r.created_at for r in modified_records if r.human_feedback.get("modification_type") == mod_type),
                        last_seen=max(r.created_at for r in modified_records if r.human_feedback.get("modification_type") == mod_type),
                        examples=[r.record_id for r in modified_records[:5] if r.human_feedback.get("modification_type") == mod_type],
                    ))
        
        return patterns
    
    def _save_pattern(self, pattern: Pattern):
        """保存模式到数据库"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT OR REPLACE INTO learning_patterns
            (pattern_id, pattern_type, description, conditions, effects,
             confidence, occurrence_count, first_seen, last_seen, examples)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (
            pattern.pattern_id, pattern.pattern_type, pattern.description,
            json.dumps(pattern.conditions, ensure_ascii=False),
            json.dumps(pattern.effects, ensure_ascii=False),
            pattern.confidence, pattern.occurrence_count,
            pattern.first_seen.isoformat(), pattern.last_seen.isoformat(),
            json.dumps(pattern.examples, ensure_ascii=False),
        ))
        conn.commit()
        conn.close()
    
    def _load_recent_records(self, days: int = 30) -> List[LearningRecord]:
        """加载最近的学习记录"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        
        since = (datetime.now() - timedelta(days=days)).isoformat()
        rows = conn.execute(
            "SELECT * FROM learning_records WHERE created_at >= ? ORDER BY created_at DESC",
            (since,)
        ).fetchall()
        conn.close()
        
        records = []
        for row in rows:
            records.append(LearningRecord(
                record_id=row["record_id"],
                decision_id=row["decision_id"],
                execution_id=row["execution_id"],
                decision_type=row["decision_type"],
                exchange_id=row["exchange_id"],
                outcome=row["outcome"],
                outcome_details=json.loads(row["outcome_details"]) if row["outcome_details"] else {},
                human_feedback=json.loads(row["human_feedback"]) if row["human_feedback"] else None,
                features=json.loads(row["features"]) if row["features"] else {},
                created_at=datetime.fromisoformat(row["created_at"]),
            ))
        
        return records
    
    def generate_strategy_recommendations(self) -> List[Dict[str, Any]]:
        """生成策略优化建议"""
        recommendations = []
        
        # 加载挖掘到的模式
        patterns = self._load_patterns()
        
        # 基于成功模式生成建议
        success_patterns = [p for p in patterns if p.pattern_type == "success"]
        for pattern in success_patterns:
            if pattern.confidence >= 0.8:
                recommendations.append({
                    "type": "reinforce",
                    "priority": "high",
                    "description": f"强化成功模式: {pattern.description}",
                    "action": f"在决策引擎中增加规则: {json.dumps(pattern.conditions)}",
                    "expected_improvement": f"成功率提升 {pattern.effects.get('success_rate', 0):.0%}",
                    "pattern_id": pattern.pattern_id,
                })
        
        # 基于失败模式生成建议
        failure_patterns = [p for p in patterns if p.pattern_type == "failure"]
        for pattern in failure_patterns:
            if pattern.confidence >= 0.7:
                recommendations.append({
                    "type": "mitigate",
                    "priority": "high",
                    "description": f"规避失败模式: {pattern.description}",
                    "action": f"在决策引擎中增加防护规则: {json.dumps(pattern.conditions)}",
                    "expected_improvement": f"失败率降低 {pattern.effects.get('failure_rate', 0):.0%}",
                    "pattern_id": pattern.pattern_id,
                })
        
        # 基于优化模式生成建议
        optimization_patterns = [p for p in patterns if p.pattern_type == "optimization"]
        for pattern in optimization_patterns:
            recommendations.append({
                "type": "optimize",
                "priority": "medium",
                "description": f"优化策略: {pattern.description}",
                "action": f"调整决策参数以减少人工修改需求",
                "expected_improvement": f"人工修改率降低 {pattern.effects.get('modification_rate', 0):.0%}",
                "pattern_id": pattern.pattern_id,
            })
        
        return sorted(recommendations, key=lambda x: 0 if x["priority"] == "high" else 1 if x["priority"] == "medium" else 2)
    
    def _load_patterns(self) -> List[Pattern]:
        """加载所有模式"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT * FROM learning_patterns ORDER BY last_seen DESC").fetchall()
        conn.close()
        
        patterns = []
        for row in rows:
            patterns.append(Pattern(
                pattern_id=row["pattern_id"],
                pattern_type=row["pattern_type"],
                description=row["description"],
                conditions=json.loads(row["conditions"]) if row["conditions"] else {},
                effects=json.loads(row["effects"]) if row["effects"] else {},
                confidence=row["confidence"],
                occurrence_count=row["occurrence_count"],
                first_seen=datetime.fromisoformat(row["first_seen"]),
                last_seen=datetime.fromisoformat(row["last_seen"]),
                examples=json.loads(row["examples"]) if row["examples"] else [],
            ))
        
        return patterns
    
    def create_ab_test(self, strategy_changes: Dict[str, Any], 
                       duration_days: int = 7) -> Dict[str, Any]:
        """创建 A/B 测试"""
        test_id = f"abtest_{datetime.now().strftime('%Y%m%d%H%M%S')}"
        
        # 保存 A/B 测试配置
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.execute("""
            INSERT INTO ab_tests
            (test_id, status, control_config, treatment_config,
             start_date, end_date, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (
            test_id,
            ABTestStatus.PLANNED.value,
            json.dumps(self._get_current_strategy(), ensure_ascii=False),
            json.dumps(strategy_changes, ensure_ascii=False),
            datetime.now().isoformat(),
            (datetime.now() + timedelta(days=duration_days)).isoformat(),
            datetime.now().isoformat(),
        ))
        conn.commit()
        conn.close()
        
        return {
            "test_id": test_id,
            "status": ABTestStatus.PLANNED.value,
            "duration_days": duration_days,
            "message": "A/B test created. Start it when ready.",
        }
    
    def _get_current_strategy(self) -> Dict[str, Any]:
        """获取当前策略配置"""
        # 从数据库加载当前激活的策略
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        row = conn.execute(
            "SELECT * FROM strategy_versions WHERE status = ? ORDER BY activated_at DESC LIMIT 1",
            (StrategyVersionStatus.ACTIVE.value,)
        ).fetchone()
        conn.close()
        
        if row:
            return json.loads(row["changes"]) if row["changes"] else {}
        
        # 返回默认策略
        return {
            "approval_threshold": 0.5,
            "review_threshold": 0.8,
            "auto_execute_threshold": 0.8,
            "risk_weights": IntelligentDecisionEngine.RISK_WEIGHTS,
        }
    
    def evaluate_ab_test(self, test_id: str) -> Dict[str, Any]:
        """评估 A/B 测试结果"""
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        
        test = conn.execute(
            "SELECT * FROM ab_tests WHERE test_id = ?",
            (test_id,)
        ).fetchone()
        
        if not test:
            return {"error": "A/B test not found"}
        
        # 统计对照组和实验组的表现
        control_results = self._get_test_results(conn, test_id, "control")
        treatment_results = self._get_test_results(conn, test_id, "treatment")
        
        conn.close()
        
        # 计算关键指标
        control_success_rate = control_results["success"] / control_results["total"] if control_results["total"] > 0 else 0
        treatment_success_rate = treatment_results["success"] / treatment_results["total"] if treatment_results["total"] > 0 else 0
        
        control_avg_items = control_results["total_items"] / control_results["total"] if control_results["total"] > 0 else 0
        treatment_avg_items = treatment_results["total_items"] / treatment_results["total"] if treatment_results["total"] > 0 else 0
        
        improvement = (treatment_success_rate - control_success_rate) / control_success_rate if control_success_rate > 0 else 0
        
        # 判断结果
        is_significant = treatment_results["total"] >= self.AB_TEST_MIN_SAMPLES
        is_better = treatment_success_rate > control_success_rate
        
        recommendation = "continue_test"
        if is_significant:
            if is_better and improvement > 0.1:
                recommendation = "promote"
            elif not is_better and improvement < -0.1:
                recommendation = "rollback"
            else:
                recommendation = "no_significant_difference"
        
        return {
            "test_id": test_id,
            "control": {
                "total_decisions": control_results["total"],
                "success_rate": round(control_success_rate, 3),
                "avg_items_per_decision": round(control_avg_items, 2),
            },
            "treatment": {
                "total_decisions": treatment_results["total"],
                "success_rate": round(treatment_success_rate, 3),
                "avg_items_per_decision": round(treatment_avg_items, 2),
            },
            "improvement": f"{improvement:+.1%}",
            "is_significant": is_significant,
            "recommendation": recommendation,
        }
    
    def _get_test_results(self, conn, test_id: str, group: str) -> Dict[str, int]:
        """获取 A/B 测试组的结果"""
        # 简化的实现，实际应该根据 test_id 和 group 关联决策记录
        rows = conn.execute("""
            SELECT outcome, COUNT(*) as cnt, SUM(COALESCE(
                JSON_EXTRACT(outcome_details, '$.items_saved'), 0
            )) as total_items
            FROM learning_records
            WHERE test_group = ?
            GROUP BY outcome
        """, (group,)).fetchall()
        
        results = {"total": 0, "success": 0, "failure": 0, "partial": 0, "total_items": 0}
        for row in rows:
            results["total"] += row["cnt"]
            results[row["outcome"]] = row["cnt"]
            results["total_items"] += row["total_items"] or 0
        
        return results
    
    def generate_learning_report(self, period_days: int = 7) -> Dict[str, Any]:
        """生成学习报告"""
        records = self._load_recent_records(days=period_days)
        
        if not records:
            return {"message": "No records in the specified period"}
        
        # 基础统计
        total = len(records)
        success = sum(1 for r in records if r.outcome == "success")
        failure = sum(1 for r in records if r.outcome == "failure")
        partial = sum(1 for r in records if r.outcome == "partial")
        
        success_rate = success / total if total > 0 else 0
        
        # 人工干预统计
        human_modified = sum(1 for r in records if r.human_feedback and r.human_feedback.get("was_modified"))
        human_intervention_rate = human_modified / total if total > 0 else 0
        
        # 平均满意度
        satisfactions = [
            r.human_feedback.get("satisfaction", 0)
            for r in records
            if r.human_feedback and r.human_feedback.get("satisfaction")
        ]
        avg_satisfaction = statistics.mean(satisfactions) if satisfactions else 0
        
        # 模式统计
        patterns = self._load_patterns()
        new_patterns = [p for p in patterns if p.last_seen >= datetime.now() - timedelta(days=period_days)]
        
        # 策略建议
        recommendations = self.generate_strategy_recommendations()
        
        return {
            "period_days": period_days,
            "generated_at": datetime.now().isoformat(),
            "summary": {
                "total_decisions": total,
                "success_rate": round(success_rate, 3),
                "failure_count": failure,
                "partial_count": partial,
                "human_intervention_rate": round(human_intervention_rate, 3),
                "avg_satisfaction": round(avg_satisfaction, 2),
            },
            "new_patterns": len(new_patterns),
            "patterns": [
                {
                    "id": p.pattern_id,
                    "type": p.pattern_type,
                    "description": p.description,
                    "confidence": p.confidence,
                    "occurrences": p.occurrence_count,
                }
                for p in new_patterns[:10]
            ],
            "recommendations": recommendations[:5],
            "trend": self._calculate_trend(records),
        }
    
    def _calculate_trend(self, records: List[LearningRecord]) -> Dict[str, Any]:
        """计算趋势"""
        # 按天分组
        by_day = defaultdict(lambda: {"total": 0, "success": 0})
        for r in records:
            day = r.created_at.strftime("%Y-%m-%d")
            by_day[day]["total"] += 1
            if r.outcome == "success":
                by_day[day]["success"] += 1
        
        days = sorted(by_day.keys())
        success_rates = [by_day[d]["success"] / by_day[d]["total"] if by_day[d]["total"] > 0 else 0 for d in days]
        
        if len(success_rates) >= 2:
            trend_direction = "improving" if success_rates[-1] > success_rates[0] else "declining" if success_rates[-1] < success_rates[0] else "stable"
        else:
            trend_direction = "insufficient_data"
        
        return {
            "direction": trend_direction,
            "daily_rates": [{"date": d, "rate": round(by_day[d]["success"] / by_day[d]["total"], 3) if by_day[d]["total"] > 0 else 0} for d in days],
        }
    
    def _trigger_pattern_mining(self):
        """触发模式挖掘（可配置为异步）"""
        # 简化的实现：每次记录后都尝试挖掘
        # 实际生产环境应该使用消息队列或定时任务
        pass  # 由定时任务调用 mine_patterns()
```

### 6.6 前端交互设计

#### 学习报告仪表盘

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  📚 策略学习报告                    周期: [最近7天 ▼]  [🔄 刷新]            │
├─────────────────────────────────────────────────────────────────────────────┤
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  关键指标                                                           │    │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐│    │
│  │  │ 总决策数    │  │ 成功率      │  │ 人工干预率  │  │ 平均满意度  ││    │
│  │  │    128     │  │   82.8%    │  │   15.6%    │  │   4.2/5    ││    │
│  │  │            │  │  ▲ +5.2%   │  │  ▼ -3.1%   │  │  ▲ +0.3   ││    │
│  │  └─────────────┘  └─────────────┘  └─────────────┘  └─────────────┘│    │
│  └─────────────────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────────────────┤
│  📈 成功率趋势                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  100% │                                                            │    │
│  │   80% │    ●──●                                                     │    │
│  │   60% │  ●      ●──●──●                                             │    │
│  │   40% │                              ●──●                           │    │
│  │   20% │                                                            │    │
│  │    0% └──────────────────────────────────────────────────────────   │    │
│  │       07-08  07-09  07-10  07-11  07-12  07-13  07-14             │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────────────────┤
│  🔍 新发现模式 (3)                                                          │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  ✅ [成功] 高置信度+低风险 → 成功率 95% (出现 23 次)                │    │
│  │  ⚠️ [失败] 低置信度决策 → 失败率 45% (出现 12 次)                   │    │
│  │  💡 [优化] 人工经常增加 max_pages → 建议调高默认值 (出现 8 次)      │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
├─────────────────────────────────────────────────────────────────────────────┤
│  💡 策略优化建议 (2)                                                        │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  🔴 高优先级                                                        │    │
│  │  强化成功模式: 高置信度且低风险的决策具有高成功率                     │    │
│  │  建议: 在决策引擎中增加规则: {"confidence": ">=0.8", "risk_level":  │    │
│  │        "low"}                                                        │    │
│  │  预期: 成功率提升 15%                                               │    │
│  │  [创建 A/B 测试]  [直接应用]                                        │    │
│  ├─────────────────────────────────────────────────────────────────────┤    │
│  │  🟡 中优先级                                                        │    │
│  │  优化策略: 人工经常修改 max_pages，建议调高默认值                     │    │
│  │  建议: 将默认 max_pages 从 5 调整为 10                              │    │
│  │  预期: 人工修改率降低 30%                                           │    │
│  │  [创建 A/B 测试]                                                    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 7. 数据流总图

### 7.1 端到端数据流

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         端到端数据流全景图                                   │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  阶段1: 感知 (Perception)                                                   │
│  ┌─────────┐    ┌─────────┐    ┌─────────┐    ┌─────────┐                  │
│  │ 交易所  │───→│ 价格监控│───→│ 新鲜度  │───→│ 队列状态│                  │
│  │ 状态    │    │ 服务    │    │ 检测    │    │ 监控    │                  │
│  └─────────┘    └─────────┘    └─────────┘    └────┬────┘                  │
│                                                     │                        │
│                                                     ▼                        │
│                                              ┌─────────┐                   │
│                                              │ 信号聚合│                   │
│                                              └────┬────┘                   │
│                                                   │                          │
│  阶段2: 决策 (Decision)                         ▼                          │
│                                              ┌─────────┐                   │
│                                              │ 智能决策 │                   │
│                                              │ 引擎     │                   │
│                                              └────┬────┘                   │
│                                                   │                          │
│                              ┌────────────────────┼────────────────────┐   │
│                              ▼                    ▼                    ▼   │   │
│                         ┌─────────┐        ┌─────────┐        ┌─────────┐│   │
│                         │ 低风险  │        │ 中风险  │        │ 高风险  ││   │
│                         │ 自动执行│        │ 待审核  │        │ 待审批  ││   │
│                         └────┬────┘        └────┬────┘        └────┬────┘│   │
│                              │                   │                   │    │   │
│  阶段3: 执行 (Execution)     ▼                   ▼                   ▼    │   │
│                         ┌─────────┐        ┌─────────┐        ┌─────────┐│   │
│                         │ 调度器  │        │ 审核人  │        │ 审批人  ││   │
│                         │ 执行   │        │ 确认   │        │ 审批   ││   │
│                         └────┬────┘        └────┬────┘        └────┬────┘│   │
│                              │                   │                   │    │   │
│                              └───────────────────┼───────────────────┘    │   │
│                                                  ▼                         │   │
│                                           ┌─────────┐                      │   │
│                                           │ 爬虫执行│                      │   │
│                                           └────┬────┘                      │   │
│                                                │                           │   │
│  阶段4: 验证 (Validation)                        ▼                           │   │
│                                           ┌─────────┐                      │   │
│                                           │ 质量预测│───→ 预测结果反馈      │   │
│                                           │ (爬前)  │                      │   │
│                                           └────┬────┘                      │   │
│                                                │                           │   │
│                                                ▼                           │   │
│                                           ┌─────────┐                      │   │
│                                           │ 质量验证│───→ 预测 vs 实际对比 │   │
│                                           │ (爬后)  │                      │   │
│                                           └────┬────┘                      │   │
│                                                │                           │   │
│  阶段5: 学习 (Learning)                        ▼                           │   │
│                                           ┌─────────┐                      │   │
│                                           │ 结果记录│                      │   │
│                                           └────┬────┘                      │   │
│                                                │                           │   │
│                                                ▼                           │   │
│                                           ┌─────────┐                      │   │
│                                           │ 模式挖掘│                      │   │
│                                           └────┬────┘                      │   │
│                                                │                           │   │
│                              ┌─────────────────┼─────────────────┐     │   │
│                              ▼                 ▼                 ▼     │   │   │
│                         ┌─────────┐      ┌─────────┐      ┌─────────┐│   │   │
│                         │ 成功模式│      │ 失败模式│      │ 优化机会││   │   │
│                         └────┬────┘      └────┬────┘      └────┬────┘│   │   │
│                              │                │                │     │   │   │
│                              └────────────────┼────────────────┘     │   │   │
│                                               ▼                      │   │   │
│                                         ┌─────────┐                  │   │   │
│                                         │ 策略优化│───→ 更新决策引擎  │   │   │
│                                         └─────────┘                  │   │   │
│                                                                      │   │   │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 8. 数据库 Schema 扩展

基于现有 `schema.sql`，新增以下表：

```sql
-- ============================================================
-- 人机协同审批工作流 - 数据库 Schema 扩展
-- ============================================================

-- 1. 决策记录表
CREATE TABLE IF NOT EXISTS decisions (
    decision_id TEXT PRIMARY KEY,
    decision_type TEXT NOT NULL,          -- crawl_timing, crawl_target, crawl_strategy
    exchange_id TEXT,
    status TEXT DEFAULT 'created',        -- created, pending_approval, pending_review, approved, reviewed, auto_execute, executing, completed, partial, failed, rejected, archived
    confidence REAL DEFAULT 0,
    risk_level TEXT DEFAULT 'low',        -- low, medium, high, critical
    requires_approval INTEGER DEFAULT 0,
    reasoning TEXT,
    reasoning_chain TEXT,                 -- JSON array
    actions TEXT,                         -- JSON array of actions
    estimated_cost TEXT,                  -- JSON
    expected_value TEXT,                  -- JSON
    executed_by TEXT,
    executed_at TEXT,
    results TEXT,                         -- JSON
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    expires_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_decisions_status ON decisions(status);
CREATE INDEX IF NOT EXISTS idx_decisions_exchange ON decisions(exchange_id);
CREATE INDEX IF NOT EXISTS idx_decisions_created ON decisions(created_at);

-- 2. 审批任务表
CREATE TABLE IF NOT EXISTS approval_tasks (
    task_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    flow_definition_id TEXT DEFAULT 'default',
    stage_id TEXT DEFAULT 'stage_1',
    status TEXT DEFAULT 'pending',        -- pending, claimed, assigned, auto_routed, in_review, approved, modified, pending_approval, rejected, escalated, executing, completed, partial, failed, archived
    assigned_to TEXT,
    claimed_by TEXT,
    claimed_at TEXT,
    started_at TEXT,
    completed_at TEXT,
    action_taken TEXT,
    comment TEXT,
    modified_actions TEXT,                -- JSON
    rejection_reason TEXT,
    escalation_level INTEGER DEFAULT 0,
    escalation_reason TEXT,
    deadline TEXT,
    priority INTEGER DEFAULT 5,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

CREATE INDEX IF NOT EXISTS idx_approval_tasks_status ON approval_tasks(status);
CREATE INDEX IF NOT EXISTS idx_approval_tasks_assigned ON approval_tasks(assigned_to);
CREATE INDEX IF NOT EXISTS idx_approval_tasks_decision ON approval_tasks(decision_id);

-- 3. 审批流定义表
CREATE TABLE IF NOT EXISTS approval_flow_definitions (
    flow_definition_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    trigger_conditions TEXT,              -- JSON
    stages TEXT,                          -- JSON array
    timeout_policy TEXT,                  -- JSON
    escalation_policy TEXT,               -- JSON
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 4. 质量预测表
CREATE TABLE IF NOT EXISTS quality_predictions (
    prediction_id TEXT PRIMARY KEY,
    exchange_id TEXT NOT NULL,
    target_type TEXT,
    predicted_scores TEXT,                -- JSON
    confidence_interval TEXT,             -- JSON
    confidence REAL DEFAULT 0,
    risk_flags TEXT,                      -- JSON array
    recommendations TEXT,                 -- JSON array
    estimated_success_rate REAL DEFAULT 0,
    used_in_decision_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    expires_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_quality_predictions_exchange ON quality_predictions(exchange_id);
CREATE INDEX IF NOT EXISTS idx_quality_predictions_decision ON quality_predictions(used_in_decision_id);

-- 5. 学习记录表
CREATE TABLE IF NOT EXISTS learning_records (
    record_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    execution_id TEXT,
    decision_type TEXT,
    exchange_id TEXT,
    outcome TEXT,                         -- success, partial, failure
    outcome_details TEXT,                 -- JSON
    human_feedback TEXT,                  -- JSON
    features TEXT,                        -- JSON (决策时特征快照)
    test_group TEXT,                      -- control, treatment (A/B 测试分组)
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (decision_id) REFERENCES decisions(decision_id)
);

CREATE INDEX IF NOT EXISTS idx_learning_records_decision ON learning_records(decision_id);
CREATE INDEX IF NOT EXISTS idx_learning_records_exchange ON learning_records(exchange_id);
CREATE INDEX IF NOT EXISTS idx_learning_records_outcome ON learning_records(outcome);
CREATE INDEX IF NOT EXISTS idx_learning_records_created ON learning_records(created_at);

-- 6. 学习模式表
CREATE TABLE IF NOT EXISTS learning_patterns (
    pattern_id TEXT PRIMARY KEY,
    pattern_type TEXT,                    -- success, failure, optimization
    description TEXT,
    conditions TEXT,                      -- JSON
    effects TEXT,                         -- JSON
    confidence REAL DEFAULT 0,
    occurrence_count INTEGER DEFAULT 0,
    first_seen TEXT,
    last_seen TEXT,
    examples TEXT,                        -- JSON array
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_learning_patterns_type ON learning_patterns(pattern_type);
CREATE INDEX IF NOT EXISTS idx_learning_patterns_confidence ON learning_patterns(confidence);

-- 7. 策略版本表
CREATE TABLE IF NOT EXISTS strategy_versions (
    version_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    description TEXT,
    status TEXT DEFAULT 'draft',          -- draft, testing, active, rejected, deprecated, archived
    changes TEXT,                         -- JSON (变更内容)
    change_type TEXT,                     -- threshold, weight, rule, model
    ab_test_id TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    activated_at TEXT,
    deprecated_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_strategy_versions_status ON strategy_versions(status);

-- 8. A/B 测试表
CREATE TABLE IF NOT EXISTS ab_tests (
    test_id TEXT PRIMARY KEY,
    status TEXT DEFAULT 'planned',        -- planned, running, completed, stopped, promoted, rolledback
    control_config TEXT,                  -- JSON
    treatment_config TEXT,                -- JSON
    start_date TEXT,
    end_date TEXT,
    results TEXT,                         -- JSON
    created_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE INDEX IF NOT EXISTS idx_ab_tests_status ON ab_tests(status);

-- 9. 审批历史表（审计日志）
CREATE TABLE IF NOT EXISTS approval_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id TEXT NOT NULL,
    decision_id TEXT NOT NULL,
    action TEXT,                          -- claim, start_review, approve, modify, reject, escalate, delegate
    performed_by TEXT,
    performed_at TEXT DEFAULT (datetime('now', 'localtime')),
    details TEXT,                         -- JSON
    FOREIGN KEY (task_id) REFERENCES approval_tasks(task_id)
);

CREATE INDEX IF NOT EXISTS idx_approval_history_task ON approval_history(task_id);
CREATE INDEX IF NOT EXISTS idx_approval_history_decision ON approval_history(decision_id);
CREATE INDEX IF NOT EXISTS idx_approval_history_performed ON approval_history(performed_at);
```

---

## 9. 部署与运维

### 9.1 服务架构

```
┌─────────────────────────────────────────────────────────────┐
│                      部署架构                                │
├─────────────────────────────────────────────────────────────┤
│                                                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  数据资产定价平台 (主服务)                            │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │   │
│  │  │ FastAPI │ │ 决策引擎 │ │ 审批中心│ │ 质量系统│   │   │
│  │  │ 网关    │ │ (IDE)   │ │ (HAC)   │ │ (QAS)   │   │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘   │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐               │   │
│  │  │ 学习引擎│ │ 调度器  │ │ 爬虫    │               │   │
│  │  │ (SLE)   │ │ (Sched) │ │ (Scraper)│              │   │
│  │  └─────────┘ └─────────┘ └─────────┘               │   │
│  └─────────────────────────────────────────────────────┘   │
│                          │                                   │
│                          ▼                                   │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  基础设施层                                          │   │
│  │  ┌─────────┐ ┌─────────┐ ┌─────────┐ ┌─────────┐   │   │
│  │  │ SQLite/ │ │ Redis   │ │ 日志    │ │ 监控    │   │   │
│  │  │ PostgreSQL│ (队列)  │ │ (ELK)   │ │ (Prom)  │   │   │
│  │  └─────────┘ └─────────┘ └─────────┘ └─────────┘   │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                              │
└─────────────────────────────────────────────────────────────┘
```

### 9.2 关键配置

```yaml
# config.yaml
intelligent_decision_engine:
  approval_threshold: 0.5
  review_threshold: 0.8
  auto_execute_threshold: 0.8
  decision_expiry_hours: 1
  max_concurrent_decisions: 10

approval_hub:
  default_timeout_minutes: 60
  reminder_interval_minutes: 15
  auto_escalation: true
  max_escalation_levels: 3

quality_aware_system:
  prediction_enabled: true
  prediction_expiry_hours: 24
  validation_depth: "standard"  # quick, standard, deep
  anomaly_threshold: 0.2

strategy_learning_engine:
  pattern_mining_interval_hours: 24
  min_pattern_occurrence: 5
  min_pattern_confidence: 0.7
  ab_test_min_samples: 50
  ab_test_significance_level: 0.05

notification:
  channels:
    - webhook
    - email
    - feishu
  default_channel: "webhook"
  urgent_channels: ["webhook", "feishu"]
```

### 9.3 监控指标

| 指标类别 | 指标名 | 说明 | 告警阈值 |
|---------|--------|------|---------|
| 决策 | decision_latency_ms | 决策生成延迟 | > 500ms |
| 决策 | decision_accuracy | 决策准确率 | < 80% |
| 审批 | approval_pending_count | 待审批任务数 | > 20 |
| 审批 | approval_avg_response_time | 平均审批响应时间 | > 30min |
| 质量 | quality_prediction_accuracy | 质量预测准确率 | < 75% |
| 质量 | quality_anomaly_count | 异常检出数 | 持续上升 |
| 学习 | pattern_discovery_rate | 模式发现率 | 连续 7 天为 0 |
| 学习 | ab_test_active_count | 活跃 A/B 测试数 | > 5 |
| 系统 | scheduler_queue_depth | 调度队列深度 | > 100 |
| 系统 | api_error_rate | API 错误率 | > 1% |

---

## 10. 附录：完整状态机定义

### 10.1 决策状态机（完整版）

```mermaid
stateDiagram-v2
    [*] --> CREATED: 决策生成
    CREATED --> PENDING_APPROVAL: 置信度 < 0.5 或 高风险
    CREATED --> PENDING_REVIEW: 0.5 <= 置信度 < 0.8
    CREATED --> AUTO_EXECUTE: 置信度 >= 0.8 且 低风险
    
    PENDING_APPROVAL --> APPROVED: 审批人通过
    PENDING_APPROVAL --> REJECTED: 审批人拒绝
    PENDING_APPROVAL --> ESCALATED: 超时/升级
    
    PENDING_REVIEW --> REVIEWED: 审核人确认
    PENDING_REVIEW --> REJECTED: 审核人拒绝
    PENDING_REVIEW --> ESCALATED: 超时/升级
    
    APPROVED --> EXECUTING: 开始执行
    REVIEWED --> EXECUTING: 开始执行
    AUTO_EXECUTE --> EXECUTING: 自动开始执行
    
    EXECUTING --> COMPLETED: 全部成功
    EXECUTING --> PARTIAL: 部分成功
    EXECUTING --> FAILED: 全部失败
    
    COMPLETED --> ARCHIVED: 归档
    PARTIAL --> ARCHIVED: 归档
    FAILED --> ARCHIVED: 归档
    REJECTED --> ARCHIVED: 归档
    
    ESCALATED --> PENDING_APPROVAL: 重新分配
```

### 10.2 审批任务状态机（完整版）

```mermaid
stateDiagram-v2
    [*] --> PENDING: 任务创建
    PENDING --> CLAIMED: 审批人认领
    PENDING --> ASSIGNED: 系统自动分配
    PENDING --> AUTO_ROUTED: 自动路由
    
    CLAIMED --> IN_REVIEW: 开始处理
    ASSIGNED --> IN_REVIEW: 开始处理
    AUTO_ROUTED --> IN_REVIEW: 开始处理
    
    IN_REVIEW --> APPROVED: 通过
    IN_REVIEW --> MODIFIED: 修改后通过
    IN_REVIEW --> REJECTED: 拒绝
    IN_REVIEW --> ESCALATED: 升级
    IN_REVIEW --> DELEGATED: 转交
    
    MODIFIED --> PENDING_APPROVAL: 需二次审批
    PENDING_APPROVAL --> APPROVED: 上级通过
    PENDING_APPROVAL --> REJECTED: 上级拒绝
    
    APPROVED --> EXECUTING: 触发执行
    DELEGATED --> ASSIGNED: 重新分配
    
    EXECUTING --> COMPLETED: 执行完成
    EXECUTING --> PARTIAL: 部分完成
    EXECUTING --> FAILED: 执行失败
    
    COMPLETED --> ARCHIVED: 归档
    PARTIAL --> ARCHIVED: 归档
    FAILED --> ARCHIVED: 归档
    REJECTED --> ARCHIVED: 归档
    
    PENDING --> ESCALATED: 超时
    CLAIMED --> ESCALATED: 超时
    ASSIGNED --> ESCALATED: 超时
    IN_REVIEW --> ESCALATED: 超时
```

### 10.3 策略版本状态机（完整版）

```mermaid
stateDiagram-v2
    [*] --> DRAFT: 创建策略
    DRAFT --> TESTING: 启动 A/B 测试
    
    TESTING --> ACTIVE: 测试通过，正式生效
    TESTING --> REJECTED: 测试失败
    TESTING --> STOPPED: 手动停止
    
    ACTIVE --> DEPRECATED: 新版本替代
    REJECTED --> ARCHIVED: 归档
    STOPPED --> ARCHIVED: 归档
    DEPRECATED --> ARCHIVED: 归档
```

### 10.4 A/B 测试状态机（完整版）

```mermaid
stateDiagram-v2
    [*] --> PLANNED: 创建测试
    PLANNED --> RUNNING: 启动测试
    
    RUNNING --> COMPLETED: 达到样本量
    RUNNING --> STOPPED: 手动停止
    
    COMPLETED --> PROMOTED: 实验组优于对照组
    COMPLETED --> ROLLEDBACK: 实验组劣于对照组
    COMPLETED --> STOPPED: 无显著差异
    
    STOPPED --> PLANNED: 重新设计
    PROMOTED --> ACTIVE: 策略生效
    ROLLEDBACK --> ACTIVE: 恢复旧策略
```

---

## 总结

本文档为数据资产定价平台设计了一套完整的**人机协同审批工作流**架构方案，包含四大核心模块：

1. **智能决策引擎（IDE）**：基于多维度信号自动决策"何时爬、爬什么、怎么爬"，每个决策附带可解释的推理链
2. **人机协同审批中心（HAC Hub）**：完整的审批流引擎，支持任务分配、冲突仲裁、超时升级
3. **质量感知系统（QAS）**：爬前预测 + 爬后验证 + 预测准确率反馈闭环
4. **策略学习引擎（SLE）**：模式挖掘、A/B 测试、策略参数自动调优

所有模块均提供了详细的架构图（文字描述）、数据流、API 设计、状态机、前端交互设计和代码示例，并完整定义了数据库 Schema 扩展，可直接与现有 `scheduler.py`、`app.py`、`quality_engine.py` 集成。
