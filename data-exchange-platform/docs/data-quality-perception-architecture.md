# 数据质量感知模块 — 智能架构设计方案

> **版本**: v1.0  
> **作者**: 数据资产定价平台架构组  
> **日期**: 2025-07-14  
> **适用范围**: 中国数据交易所医疗数据聚合平台（Data Exchange Platform）

---

## 一、设计哲学：从"自动爬虫"到"智能平台"

### 1.1 为什么不是简单的自动爬虫

现有系统（`scheduler.py` + `app.py` + `quality_engine.py`）已经实现了基础的定时爬取、数据验证和质量监控。但存在以下根本性问题：

| 问题类型 | 现有系统表现 | 智能平台目标 |
|---------|-----------|-----------|
| **决策盲目** | 固定周期（每60分钟）对所有交易所执行相同任务 | 智能判断：何时需要爬、爬什么、用什么策略 |
| **人机割裂** | 全自动执行，失败仅记录日志 | 平台建议 + 人工确认，关键决策留痕 |
| **质量被动** | 爬后统一扫描，发现问题已滞后 | 爬前评估可行性，爬中监控异常，爬后验证质量 |
| **经验丢失** | 成功/失败模式散落在日志中 | 结构化记录策略效果，持续学习优化 |

### 1.2 四大核心特征

```
┌─────────────────────────────────────────────────────────────────┐
│                    数据质量感知智能平台                            │
├─────────────────────────────────────────────────────────────────┤
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐  ┌────────┐ │
│  │  智能决策     │  │  人机协同     │  │  质量感知     │  │ 策略学习│ │
│  │  WHEN/WHAT   │  │  建议+确认    │  │  前/中/后    │  │ 模式积累│ │
│  │  /HOW        │  │  关键留痕     │  │  三层验证    │  │ 持续优化│ │
│  └──────────────┘  └──────────────┘  └──────────────┘  └────────┘ │
│         │                │                │              │       │
│         └────────────────┴────────────────┴──────────────┘       │
│                              │                                    │
│                    ┌─────────┴─────────┐                          │
│                    │   统一数据资产层   │                          │
│                    └───────────────────┘                          │
└─────────────────────────────────────────────────────────────────┘
```

---

## 二、总体架构

### 2.1 架构全景图

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                              前端交互层 (Frontend)                             │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌──────────┐ │
│  │ 决策看板    │ │ 任务审批    │ │ 质量报告    │ │ 策略管理    │ │ 学习反馈  │ │
│  │ Dashboard  │ │  Approval  │ │  Report    │ │  Policy    │ │ Feedback │ │
│  └────────────┘ └────────────┘ └────────────┘ └────────────┘ └──────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼ REST API + WebSocket
┌──────────────────────────────────────────────────────────────────────────────┐
│                              API 网关层 (Gateway)                              │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐                 │
│  │ 认证鉴权    │ │ 限流熔断    │ │ 请求路由    │ │ 日志追踪    │                 │
│  └────────────┘ └────────────┘ └────────────┘ └────────────┘                 │
└──────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                           核心智能引擎层 (Core Engine)                         │
│                                                                              │
│  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐ │
│  │   智能决策引擎        │  │   人机协同引擎        │  │   质量感知引擎        │ │
│  │  DecisionEngine     │  │  HumanInLoopEngine  │  │  QualityEngine      │ │
│  │                     │  │                     │  │                     │ │
│  │  • 爬取时机决策      │  │  • 任务建议生成      │  │  • 爬前质量评估      │ │
│  │  • 目标选择决策      │  │  • 人工审批流        │  │  • 爬中异常检测      │ │
│  │  • 策略选择决策      │  │  • 结果确认机制      │  │  • 爬后质量验证      │ │
│  │  • 风险评估决策      │  │  • 异常人工介入      │  │  • 质量趋势分析      │ │
│  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘ │
│                                                                              │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        策略学习引擎 (LearningEngine)                  │   │
│  │                                                                     │   │
│  │  • 成功/失败模式记录  • 策略效果评分  • 自动策略优化  • A/B测试框架   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                              │
│  ┌─────────────────────┐  ┌─────────────────────┐  ┌─────────────────────┐ │
│  │   调度执行器          │  │   爬虫适配器          │  │   通知中心          │ │
│  │  Scheduler          │  │  ScraperAdapter     │  │  Notification       │ │
│  │  (APScheduler)      │  │  (BaseScraper)      │  │  (WebSocket/Email)  │ │
│  └─────────────────────┘  └─────────────────────┘  └─────────────────────┘ │
└──────────────────────────────────────────────────────────────────────────────┘
                                      │
                                      ▼
┌──────────────────────────────────────────────────────────────────────────────┐
│                              数据存储层 (Storage)                              │
│  ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌────────────┐ ┌──────────┐   │
│  │  SQLite    │ │  向量存储   │ │  策略库     │ │  日志仓库   │ │ 缓存层   │   │
│  │  (主数据)   │ │  (嵌入向量) │ │  (JSON/YAML)│ │  (时序数据) │ │ (Redis)  │   │
│  └────────────┘ └────────────┘ └────────────┘ └────────────┘ └──────────┘   │
└──────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 模块职责矩阵

| 模块 | 核心职责 | 输入 | 输出 | 状态机 |
|-----|---------|------|------|--------|
| **DecisionEngine** | 决定何时、爬什么、怎么爬 | 交易所状态、历史数据、外部信号 | 爬取决策建议 | `IDLE` → `EVALUATING` → `DECIDED` → `EXECUTING` → `REVIEWING` |
| **HumanInLoopEngine** | 生成人工确认任务、管理审批流 | 决策建议、用户配置 | 审批任务、确认结果 | `PENDING_REVIEW` → `APPROVED`/`REJECTED`/`MODIFIED` → `EXECUTED` |
| **QualityEngine** | 三层质量验证（前/中/后） | 爬取参数、实时数据、爬取结果 | 质量评分、异常标记 | `PRE_ASSESS` → `IN_PROGRESS` → `POST_VERIFY` → `SCORED` |
| **LearningEngine** | 记录策略效果、优化未来决策 | 执行结果、质量评分、人工反馈 | 策略更新、参数调优 | `COLLECTING` → `ANALYZING` → `OPTIMIZING` → `DEPLOYED` |

---

## 三、模块详细设计

### 3.1 智能决策引擎 (DecisionEngine)

#### 3.1.1 架构图

```
┌──────────────────────────────────────────────────────────────────────┐
│                        DecisionEngine                                  │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 信号收集器   │───▶│ 决策矩阵    │───▶│ 策略生成器   │              │
│  │ SignalCollector│   │ DecisionMatrix │   │ PolicyGenerator│              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
│         │                  │                  │                       │
│         ▼                  ▼                  ▼                       │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                      决策上下文 (DecisionContext)               │    │
│  │  • 交易所健康度  • 数据新鲜度  • 历史成功率  • 反爬风险等级      │    │
│  │  • 业务优先级   • 资源负载   • 时间窗口   • 外部事件信号        │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 时机决策器   │    │ 目标决策器   │    │ 策略决策器   │              │
│  │ TimingDecider│    │ TargetDecider│    │ TacticDecider│              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
└──────────────────────────────────────────────────────────────────────┘
```

#### 3.1.2 数据流

```
[外部信号源] ──▶ [SignalCollector] ──▶ [信号标准化] ──▶ [DecisionContext]
                                                                      │
    ┌─────────────────────────────────────────────────────────────────┘
    │
    ▼
[DecisionMatrix] ──▶ [决策评分] ──▶ [PolicyGenerator] ──▶ [CrawlDecision]
    │                                                            │
    │                                                            ▼
    │                                                    ┌───────────────┐
    │                                                    │ 决策结果输出   │
    │                                                    │ • 执行/跳过   │
    │                                                    │ • 目标列表    │
    │                                                    │ • 策略参数    │
    │                                                    │ • 预期质量    │
    │                                                    │ • 风险等级    │
    │                                                    └───────────────┘
    │
    └──────────────────────────────────────────────────────────────────▶
                                    [LearningEngine] ◀── 执行反馈
```

#### 3.1.3 API 设计

```python
# ==================== 数据模型 ====================

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Optional, Literal
from enum import Enum

class CrawlDecisionType(Enum):
    EXECUTE = "execute"       # 执行爬取
    SKIP = "skip"             # 跳过（条件不满足）
    DEFER = "defer"           # 延迟（等待人工确认或条件改善）
    EMERGENCY = "emergency"   # 紧急执行（数据重大变化）

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class CrawlDecision:
    """爬取决策结果"""
    decision_id: str                    # 决策唯一ID
    exchange_id: str                    # 目标交易所
    decision_type: CrawlDecisionType  # 决策类型
    targets: List[str]                  # 目标产品ID列表（空表示全量）
    tactic: str                         # 执行策略名称
    tactic_params: Dict                 # 策略参数
    expected_quality: float             # 预期质量评分 (0-100)
    risk_level: RiskLevel               # 风险等级
    reasoning: List[str]                # 决策理由（可解释）
    confidence: float                   # 决策置信度 (0-1)
    suggested_time: datetime            # 建议执行时间
    requires_approval: bool             # 是否需要人工审批
    created_at: datetime

@dataclass
class DecisionContext:
    """决策上下文"""
    exchange_id: str
    exchange_status: str                # active, blocked, pending
    last_crawl_at: Optional[datetime]
    last_crawl_success: Optional[bool]
    last_crawl_items: int
    data_freshness_days: Optional[int]
    avg_quality_score: Optional[float]
    failure_count_7d: int
    anti_detect_risk: str               # low, medium, high
    current_load: float                 # 系统当前负载 (0-1)
    business_priority: int              # 业务优先级 (1-10)
    external_signals: List[Dict]        # 外部信号（如交易所公告）

# ==================== API 接口 ====================

class DecisionEngine:
    """智能决策引擎"""
    
    def evaluate_exchange(self, exchange_id: str) -> DecisionContext:
        """
        评估单个交易所的当前状态，生成决策上下文
        
        GET /api/decision/context/{exchange_id}
        Response: DecisionContext JSON
        """
        pass
    
    def make_decision(self, context: DecisionContext) -> CrawlDecision:
        """
        基于上下文做出爬取决策
        
        POST /api/decision/evaluate
        Body: DecisionContext
        Response: CrawlDecision
        """
        pass
    
    def batch_decide(self, exchange_ids: Optional[List[str]] = None) -> List[CrawlDecision]:
        """
        批量决策，评估所有或指定交易所
        
        POST /api/decision/batch
        Body: {"exchange_ids": ["hzdex", "bjidex"], "strategy": "balanced"}
        Response: List[CrawlDecision]
        """
        pass
    
    def explain_decision(self, decision_id: str) -> Dict:
        """
        解释决策原因（可解释AI）
        
        GET /api/decision/{decision_id}/explain
        Response: {"factors": [...], "weights": {...}, "reasoning_chain": [...]}
        """
        pass
    
    def get_decision_history(self, exchange_id: str, limit: int = 50) -> List[Dict]:
        """
        获取决策历史
        
        GET /api/decision/history/{exchange_id}?limit=50
        """
        pass
```

#### 3.1.4 状态机

```
                              ┌─────────────────┐
                              │      IDLE       │
                              │    (空闲状态)    │
                              └────────┬────────┘
                                       │ 触发评估
                                       ▼
                              ┌─────────────────┐
                              │   EVALUATING    │
                              │   (收集信号)    │
                              └────────┬────────┘
                                       │ 信号收集完成
                                       ▼
                              ┌─────────────────┐
                              │   DECIDING      │
                              │   (决策计算)    │
                              └────────┬────────┘
                                       │
                    ┌──────────────────┼──────────────────┐
                    │                  │                  │
                    ▼                  ▼                  ▼
           ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
           │   DECIDED   │   │   DEFERRED  │   │   SKIPPED   │
           │  (决策完成)  │   │  (延迟等待)  │   │  (跳过执行)  │
           │ requires_   │   │             │   │             │
           │ approval?   │   │             │   │             │
           └──────┬──────┘   └─────────────┘   └─────────────┘
                  │
        ┌─────────┴─────────┐
        │                   │
        ▼ yes               ▼ no
┌───────────────┐    ┌───────────────┐
│ PENDING_HUMAN │    │  EXECUTING    │
│  (等待审批)   │    │  (执行中)     │
└───────┬───────┘    └───────┬───────┘
        │ approval            │ complete
        ▼                     ▼
┌───────────────┐    ┌───────────────┐
│   APPROVED    │───▶│   REVIEWING   │
│  (已批准执行)  │    │  (结果复盘)   │
└───────────────┘    └───────┬───────┘
        │ rejected            │
        ▼                     │ feedback
┌───────────────┐             ▼
│   REJECTED    │    ┌───────────────┐
│  (已拒绝)     │    │   LEARNING    │
└───────────────┘    │  (策略学习)   │
                     └───────────────┘
```

---

### 3.2 人机协同引擎 (HumanInLoopEngine)

#### 3.2.1 架构图

```
┌──────────────────────────────────────────────────────────────────────┐
│                      HumanInLoopEngine                               │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 任务生成器   │───▶│ 审批工作流   │───▶│ 结果确认器   │              │
│  │ TaskGenerator│   │ ApprovalFlow │   │ ResultVerifier│              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
│         │                  │                  │                       │
│         ▼                  ▼                  ▼                       │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                      通知中心 (NotificationHub)               │    │
│  │  • WebSocket实时推送  • 邮件通知  • 飞书/钉钉  • 站内消息       │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 审批规则引擎 │    │ 超时处理    │    │ 审批历史    │              │
│  │ RuleEngine  │    │ TimeoutHandler│  │ AuditTrail  │              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
└──────────────────────────────────────────────────────────────────────┘
```

#### 3.2.2 数据流

```
[DecisionEngine] ──▶ [CrawlDecision] ──▶ [HumanInLoopEngine]
                                              │
                                              ▼
                                    ┌─────────────────┐
                                    │  审批规则匹配    │
                                    │  requires_approval│
                                    │  = true?        │
                                    └────────┬────────┘
                                             │
                              ┌──────────────┼──────────────┐
                              │ yes          │ no           │
                              ▼              ▼              │
                    ┌───────────────┐ ┌───────────────┐   │
                    │ 生成审批任务   │ │ 自动放行执行   │   │
                    │ (TaskRecord)  │ │ (AutoExecute) │   │
                    └───────┬───────┘ └───────────────┘   │
                            │                             │
                            ▼                             │
                    ┌───────────────┐                      │
                    │ 推送通知      │                      │
                    │ (Notification)│                      │
                    └───────┬───────┘                      │
                            │                             │
                            ▼                             │
                    ┌───────────────┐                      │
                    │ 等待人工审批   │◀─────────────────────┘
                    │ (人工介入点)  │
                    └───────┬───────┘
                            │
              ┌─────────────┼─────────────┐
              │             │             │
              ▼             ▼             ▼
        ┌─────────┐  ┌─────────┐  ┌─────────┐
        │ APPROVE │  │ REJECT  │  │ MODIFY  │
        │  批准   │  │  拒绝   │  │  修改   │
        └────┬────┘  └────┬────┘  └────┬────┘
             │            │            │
             ▼            ▼            ▼
        ┌─────────┐  ┌─────────┐  ┌─────────┐
        │ 执行爬取 │  │ 记录原因 │  │ 重新决策 │
        │ Execute │  │  Skip   │  │ Re-decide│
        └────┬────┘  └─────────┘  └────┬────┘
             │                          │
             └────────────┬─────────────┘
                          ▼
                   ┌─────────────┐
                   │ 结果确认    │
                   │ 质量验证    │
                   └──────┬──────┘
                          │
                          ▼
                   ┌─────────────┐
                   │ 反馈闭环    │
                   │ 学习记录    │
                   └─────────────┘
```

#### 3.2.3 API 设计

```python
# ==================== 数据模型 ====================

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Optional, Literal
from enum import Enum

class TaskStatus(Enum):
    PENDING = "pending"           # 待审批
    APPROVED = "approved"         # 已批准
    REJECTED = "rejected"         # 已拒绝
    MODIFIED = "modified"         # 已修改
    EXPIRED = "expired"           # 已超时
    EXECUTED = "executed"         # 已执行
    CANCELLED = "cancelled"       # 已取消

class TaskType(Enum):
    CRAWL_APPROVAL = "crawl_approval"       # 爬取审批
    STRATEGY_CHANGE = "strategy_change"     # 策略变更
    QUALITY_ALERT = "quality_alert"         # 质量告警
    RISK_ESCALATION = "risk_escalation"     # 风险升级

@dataclass
class TaskRecord:
    """人机协同任务记录"""
    task_id: str
    task_type: TaskType
    status: TaskStatus
    decision_id: Optional[str]          # 关联决策ID
    exchange_id: str
    title: str                          # 任务标题
    description: str                    # 详细描述
    suggested_action: str               # 建议操作
    suggested_params: Dict              # 建议参数
    risk_level: str                     # 风险等级
    created_at: datetime
    expires_at: datetime                # 超时时间
    resolved_at: Optional[datetime]
    resolved_by: Optional[str]          # 审批人
    resolution_note: Optional[str]      # 审批备注
    final_params: Optional[Dict]        # 最终执行参数
    execution_result: Optional[Dict]    # 执行结果

@dataclass
class ApprovalRule:
    """审批规则配置"""
    rule_id: str
    rule_name: str
    condition: str                      # 规则条件表达式
    action: Literal["auto_approve", "require_approval", "auto_reject"]
    priority: int                       # 优先级（数字越小越优先）
    notify_channels: List[str]          # 通知渠道
    timeout_minutes: int                # 超时时间（分钟）
    escalation_rule: Optional[str]     # 升级规则

# ==================== API 接口 ====================

class HumanInLoopEngine:
    """人机协同引擎"""
    
    def create_task(self, decision: CrawlDecision, 
                    rule: Optional[ApprovalRule] = None) -> TaskRecord:
        """
        基于决策创建审批任务
        
        POST /api/human-in-loop/tasks
        Body: {"decision_id": "...", "urgency": "normal"}
        Response: TaskRecord
        """
        pass
    
    def get_pending_tasks(self, user_id: Optional[str] = None,
                          task_type: Optional[str] = None) -> List[TaskRecord]:
        """
        获取待审批任务列表
        
        GET /api/human-in-loop/tasks?status=pending&user_id=...
        """
        pass
    
    def approve_task(self, task_id: str, approved_by: str,
                     note: str = "", modified_params: Optional[Dict] = None) -> TaskRecord:
        """
        批准任务（可附带修改参数）
        
        POST /api/human-in-loop/tasks/{task_id}/approve
        Body: {"approved_by": "user123", "note": "同意执行", "modified_params": {...}}
        """
        pass
    
    def reject_task(self, task_id: str, rejected_by: str,
                    reason: str) -> TaskRecord:
        """
        拒绝任务
        
        POST /api/human-in-loop/tasks/{task_id}/reject
        Body: {"rejected_by": "user123", "reason": "反爬风险过高"}
        """
        pass
    
    def get_task_history(self, exchange_id: Optional[str] = None,
                         limit: int = 50) -> List[TaskRecord]:
        """
        获取任务历史
        
        GET /api/human-in-loop/tasks/history?exchange_id=...&limit=50
        """
        pass
    
    def configure_rules(self, rules: List[ApprovalRule]) -> Dict:
        """
        配置审批规则
        
        POST /api/human-in-loop/rules
        Body: {"rules": [...]}
        """
        pass
    
    def check_timeout_tasks(self) -> List[TaskRecord]:
        """
        检查并处理超时任务
        
        内部定时任务，每分钟执行
        """
        pass
```

#### 3.2.4 状态机

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           TaskRecord 状态机                                  │
│                                                                             │
│    ┌──────────┐                                                             │
│    │  START   │                                                             │
│    └────┬─────┘                                                             │
│         │ create_task()                                                      │
│         ▼                                                                    │
│    ┌──────────┐        timeout / auto_reject        ┌──────────┐            │
│    │ PENDING  │────────────────────────────────────▶│ EXPIRED  │            │
│    │ (待审批)  │                                    │ (已超时)  │            │
│    └────┬─────┘                                    └──────────┘            │
│         │                                                                    │
│         │ approve_task()                                                     │
│         ▼                                                                    │
│    ┌──────────┐        execute()                    ┌──────────┐            │
│    │ APPROVED │────────────────────────────────────▶│ EXECUTED │            │
│    │ (已批准)  │        (with modified_params)      │ (已执行)  │            │
│    └────┬─────┘                                    └────┬─────┘            │
│         │                                               │                    │
│         │ reject_task()                                 │ result_confirm() │
│         ▼                                               ▼                    │
│    ┌──────────┐                                    ┌──────────┐            │
│    │ REJECTED │                                    │ VERIFIED │            │
│    │ (已拒绝)  │                                    │ (已确认)  │            │
│    └──────────┘                                    └──────────┘            │
│         │                                               │                    │
│         │ modify_task()                                   │ feedback()       │
│         ▼                                               ▼                    │
│    ┌──────────┐                                    ┌──────────┐            │
│    │ MODIFIED │◀───────────────────────────────────│          │            │
│    │ (已修改)  │      (re-decide with new params)    │          │            │
│    └──────────┘                                    └──────────┘            │
│                                                                             │
│    任意状态 ──▶ CANCELLED (cancel_task())                                   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.3 质量感知引擎 (QualityEngine)

> **注意**：现有 `storage/quality_engine.py` 已实现了基础的质量评分功能。本模块在此基础上扩展为**三层质量感知体系**。

#### 3.3.1 架构图

```
┌──────────────────────────────────────────────────────────────────────┐
│                      QualityEngine (Enhanced)                        │
│                                                                      │
│  ┌─────────────────────────────────────────────────────────────┐  │
│  │                    三层质量感知体系                             │  │
│  │                                                               │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        │  │
│  │  │  爬前评估     │  │  爬中监控     │  │  爬后验证     │        │  │
│  │  │ PreCrawl     │  │ InProgress   │  │ PostCrawl    │        │  │
│  │  │ Assessment   │  │ Monitoring   │  │ Verification │        │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘        │  │
│  │         │                │                │                  │  │
│  │         ▼                ▼                ▼                  │  │
│  │  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐        │  │
│  │  │ 可行性评分    │  │ 异常检测      │  │ 质量评分      │        │  │
│  │  │ 预期质量预测  │  │ 实时告警      │  │ 数据完整性    │        │  │
│  │  │ 风险预估      │  │ 自适应调速    │  │ 一致性校验    │        │  │
│  │  └──────────────┘  └──────────────┘  └──────────────┘        │  │
│  └─────────────────────────────────────────────────────────────┘  │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 质量评分器   │    │ 异常检测器   │    │ 趋势分析器   │              │
│  │ QualityScorer│   │ AnomalyDetector│  │ TrendAnalyzer│              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
└──────────────────────────────────────────────────────────────────────┘
```

#### 3.3.2 数据流

```
┌──────────────────────────────────────────────────────────────────────────────┐
│                          三层质量感知数据流                                    │
│                                                                              │
│  LAYER 1: 爬前评估 (Pre-Crawl Assessment)                                   │
│  ═════════════════════════════════════════                                  │
│                                                                              │
│  [CrawlDecision] ──▶ [PreCrawlAssessor]                                      │
│                            │                                                 │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 信号收集       │                                         │
│                    │ • 交易所可用性 │                                         │
│                    │ • 历史成功率   │                                         │
│                    │ • 反爬风险     │                                         │
│                    │ • 目标页面结构 │                                         │
│                    └───────┬───────┘                                         │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 可行性评分     │                                         │
│                    │ • 技术可行性   │ 0-100                                   │
│                    │ • 数据质量预期 │ 0-100                                   │
│                    │ • 风险等级     │ low/medium/high                         │
│                    └───────┬───────┘                                         │
│                            │                                                 │
│                            ▼                                                 │
│                    ┌───────────────┐     低于阈值 ──▶ [HumanInLoopEngine]    │
│                    │ 决策：执行/    │                                         │
│                    │       延迟/    │                                         │
│                    │       拒绝     │                                         │
│                    └───────────────┘                                         │
│                                                                              │
│  LAYER 2: 爬中监控 (In-Progress Monitoring)                                 │
│  ═══════════════════════════════════════════                                │
│                                                                              │
│  [ScraperAdapter] ──▶ [InProgressMonitor]                                    │
│                            │                                                 │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 实时监控指标   │                                         │
│                    │ • 响应时间     │                                         │
│                    │ • 成功率       │                                         │
│                    │ • 数据完整性   │                                         │
│                    │ • 异常模式     │                                         │
│                    └───────┬───────┘                                         │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 异常检测       │                                         │
│                    │ • 响应超时      │ ──▶ 自动重试/调速                      │
│                    │ • 反爬触发      │ ──▶ 暂停/切换代理                      │
│                    │ • 数据格式变化  │ ──▶ 告警/人工介入                      │
│                    │ • 大量重复数据  │ ──▶ 终止/检查逻辑                      │
│                    └───────┬───────┘                                         │
│                            │                                                 │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 自适应调速     │                                         │
│                    │ • 降速/加速    │                                         │
│                    │ • 暂停/恢复    │                                         │
│                    │ • 策略切换     │                                         │
│                    └───────────────┘                                         │
│                                                                              │
│  LAYER 3: 爬后验证 (Post-Crawl Verification)                                │
│  ══════════════════════════════════════════                                 │
│                                                                              │
│  [CrawlResult] ──▶ [PostCrawlVerifier]                                       │
│                            │                                                 │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 数据质量评分   │                                         │
│                    │ (复用现有引擎) │                                         │
│                    │ • 字段完整度   │                                         │
│                    │ • 价格一致性   │                                         │
│                    │ • 来源新鲜度   │                                         │
│                    └───────┬───────┘                                         │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 增量分析       │                                         │
│                    │ • 新增/更新/   │                                         │
│                    │   删除数量     │                                         │
│                    │ • 价格变动检测  │                                         │
│                    │ • 内容变化检测  │                                         │
│                    └───────┬───────┘                                         │
│                            ▼                                                 │
│                    ┌───────────────┐                                         │
│                    │ 质量报告生成   │                                         │
│                    │ • 综合评分     │                                         │
│                    │ • 异常标记     │                                         │
│                    │ • 改进建议     │                                         │
│                    └───────┬───────┘                                         │
│                            │                                                 │
│                            ▼                                                 │
│                    [LearningEngine] ◀── 质量反馈                              │
│                                                                              │
└──────────────────────────────────────────────────────────────────────────────┘
```

#### 3.3.3 API 设计（在现有基础上扩展）

```python
# ==================== 扩展数据模型 ====================

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Optional, Literal
from enum import Enum

class QualityLayer(Enum):
    PRE_CRAWL = "pre_crawl"
    IN_PROGRESS = "in_progress"
    POST_CRAWL = "post_crawl"

class QualityVerdict(Enum):
    PASS = "pass"           # 通过
    WARNING = "warning"     # 警告（可继续）
    FAIL = "fail"           # 失败（需处理）
    BLOCK = "block"         # 阻断（停止执行）

@dataclass
class PreCrawlAssessment:
    """爬前质量评估结果"""
    assessment_id: str
    exchange_id: str
    target_count: int
    technical_feasibility: float      # 技术可行性 0-100
    expected_quality: float           # 预期质量评分 0-100
    expected_freshness: float         # 预期新鲜度 0-100
    risk_level: str                 # low/medium/high/critical
    risk_factors: List[str]           # 风险因素列表
    recommendation: str               # 建议：proceed/caution/delay/abort
    confidence: float                 # 评估置信度 0-1
    estimated_duration: int           # 预估耗时（秒）
    estimated_items: int              # 预估数据量
    created_at: datetime

@dataclass
class InProgressSnapshot:
    """爬中监控快照"""
    snapshot_id: str
    job_id: str
    exchange_id: str
    elapsed_seconds: int
    items_processed: int
    items_success: int
    items_failed: int
    avg_response_time: float          # 平均响应时间（ms）
    error_rate: float                 # 错误率 0-1
    current_speed: float              # 当前速度（items/min）
    anomalies: List[Dict]             # 检测到的异常
    adaptive_action: Optional[str]    # 自适应动作
    captured_at: datetime

@dataclass
class PostCrawlVerification:
    """爬后验证结果（扩展现有质量评分）"""
    verification_id: str
    job_id: str
    exchange_id: str
    total_items: int
    new_items: int
    updated_items: int
    unchanged_items: int
    deleted_items: int
    
    # 质量评分（继承现有字段完整度、价格一致性、新鲜度）
    field_completeness_score: float
    price_consistency_score: float
    source_freshness_score: float
    overall_score: float
    
    # 增量分析
    price_changes: List[Dict]         # 价格变动列表
    content_changes: List[Dict]       # 内容变动列表
    
    # 验证结论
    verdict: QualityVerdict
    flags: List[str]
    recommendations: List[str]
    verified_at: datetime

# ==================== 扩展 API 接口 ====================

class QualityEngine:
    """质量感知引擎（在现有 QualityEngine 上扩展）"""
    
    # ========== 现有功能（保持不变）==========
    # score_field_completeness()
    # score_price_consistency()
    # score_source_freshness()
    # score_overall()
    # scan_dataset()
    # scan_all_datasets()
    
    # ========== 新增：爬前评估 ==========
    
    def assess_pre_crawl(self, exchange_id: str, 
                         target_product_ids: Optional[List[str]] = None) -> PreCrawlAssessment:
        """
        爬前质量评估
        
        POST /api/quality/assess/pre-crawl
        Body: {"exchange_id": "hzdex", "target_product_ids": ["123", "456"]}
        Response: PreCrawlAssessment
        """
        pass
    
    def batch_pre_assess(self, decisions: List[CrawlDecision]) -> List[PreCrawlAssessment]:
        """
        批量爬前评估
        
        POST /api/quality/assess/pre-crawl/batch
        Body: {"decisions": [...]}
        """
        pass
    
    # ========== 新增：爬中监控 ==========
    
    def start_monitoring(self, job_id: str, exchange_id: str) -> str:
        """
        启动爬中监控
        
        POST /api/quality/monitor/start
        Body: {"job_id": "...", "exchange_id": "hzdex"}
        Response: {"monitor_id": "..."}
        """
        pass
    
    def report_snapshot(self, monitor_id: str, 
                        snapshot: InProgressSnapshot) -> Dict:
        """
        报告监控快照（由 ScraperAdapter 调用）
        
        POST /api/quality/monitor/snapshot
        Body: InProgressSnapshot
        Response: {"anomalies_detected": [...], "adaptive_actions": [...]}
        """
        pass
    
    def get_monitor_status(self, monitor_id: str) -> Dict:
        """
        获取监控状态
        
        GET /api/quality/monitor/{monitor_id}
        """
        pass
    
    def stop_monitoring(self, monitor_id: str) -> Dict:
        """
        停止监控
        
        POST /api/quality/monitor/{monitor_id}/stop
        """
        pass
    
    # ========== 新增：爬后验证 ==========
    
    def verify_post_crawl(self, job_id: str, 
                          crawl_result: Dict) -> PostCrawlVerification:
        """
        爬后质量验证
        
        POST /api/quality/verify/post-crawl
        Body: {"job_id": "...", "crawl_result": {...}}
        Response: PostCrawlVerification
        """
        pass
    
    def compare_with_previous(self, exchange_id: str, 
                              current_items: List[Dict]) -> Dict:
        """
        与上次爬取结果对比分析
        
        POST /api/quality/compare
        Body: {"exchange_id": "hzdex", "current_items": [...]}
        """
        pass
    
    def get_quality_trend(self, exchange_id: str, 
                          days: int = 30) -> List[Dict]:
        """
        获取质量趋势
        
        GET /api/quality/trend/{exchange_id}?days=30
        """
        pass
```

#### 3.3.4 状态机

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                    QualityEngine 三层状态机                                   │
│                                                                             │
│  LAYER 1: Pre-Crawl Assessment                                              │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐            │
│  │  IDLE    │───▶│ ASSESSING│───▶│ DECIDED  │───▶│ REPORTED │            │
│  │          │    │ (评估中)  │    │ (已决策)  │    │ (已报告)  │            │
│  └──────────┘    └──────────┘    └────┬─────┘    └──────────┘            │
│                                         │                                  │
│                    ┌────────────────────┼────────────────────┐            │
│                    │                    │                    │            │
│                    ▼                    ▼                    ▼            │
│              ┌──────────┐        ┌──────────┐        ┌──────────┐        │
│              │ PROCEED  │        │ CAUTION  │        │  ABORT   │        │
│              │  (继续)  │        │  (谨慎)  │        │  (中止)  │        │
│              └──────────┘        └────┬─────┘        └──────────┘        │
│                                       │                                  │
│                                       ▼                                  │
│                                 ┌──────────┐                              │
│                                 │  DELAY   │                              │
│                                 │  (延迟)  │                              │
│                                 └──────────┘                              │
│                                                                             │
│  LAYER 2: In-Progress Monitoring                                            │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐            │
│  │  IDLE    │───▶│MONITORING│───▶│ ADAPTING│───▶│ RESOLVED │            │
│  │          │    │(监控中)  │    │(调整中)  │    │(已解决)  │            │
│  └──────────┘    └────┬─────┘    └──────────┘    └──────────┘            │
│                       │                                                    │
│          ┌────────────┼────────────┐                                     │
│          │            │            │                                     │
│          ▼            ▼            ▼                                     │
│    ┌──────────┐ ┌──────────┐ ┌──────────┐                              │
│    │ NORMAL   │ │ WARNING  │ │ CRITICAL │                              │
│    │ (正常)   │ │ (警告)   │ │ (严重)   │                              │
│    └──────────┘ └────┬─────┘ └────┬─────┘                              │
│                      │            │                                     │
│                      ▼            ▼                                     │
│               ┌──────────┐ ┌──────────┐                               │
│               │ SLOW_DOWN│ │  PAUSE   │                               │
│               │ (降速)   │ │ (暂停)   │                               │
│               └──────────┘ └──────────┘                               │
│                                                                             │
│  LAYER 3: Post-Crawl Verification                                         │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐          │
│  │  IDLE    │───▶│VERIFYING │───▶│  SCORED  │───▶│ REPORTED │          │
│  │          │    │(验证中)  │    │(已评分)  │    │(已报告)  │          │
│  └──────────┘    └──────────┘    └────┬─────┘    └──────────┘          │
│                                       │                                  │
│                    ┌──────────────────┼──────────────────┐            │
│                    │                  │                  │            │
│                    ▼                  ▼                  ▼            │
│              ┌──────────┐    ┌──────────┐    ┌──────────┐            │
│              │   PASS   │    │ WARNING  │    │   FAIL   │            │
│              │  (通过)  │    │  (警告)  │    │  (失败)  │            │
│              └──────────┘    └──────────┘    └──────────┘            │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

### 3.4 策略学习引擎 (LearningEngine)

#### 3.4.1 架构图

```
┌──────────────────────────────────────────────────────────────────────┐
│                        LearningEngine                                  │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ 事件收集器   │───▶│ 模式分析器   │───▶│ 策略优化器   │              │
│  │EventCollector│   │PatternAnalyzer│  │PolicyOptimizer│              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
│         │                  │                  │                       │
│         ▼                  ▼                  ▼                       │
│  ┌─────────────────────────────────────────────────────────────┐    │
│  │                      知识库 (KnowledgeBase)                   │    │
│  │  • 成功模式库  • 失败模式库  • 策略效果库  • 参数优化库       │    │
│  └─────────────────────────────────────────────────────────────┘    │
│                                                                      │
│  ┌─────────────┐    ┌─────────────┐    ┌─────────────┐              │
│  │ A/B测试框架  │    │ 效果评估     │    │ 策略部署     │              │
│  │ ABTestFramework│  │ Evaluator   │    │ Deployer    │              │
│  └─────────────┘    └─────────────┘    └─────────────┘              │
└──────────────────────────────────────────────────────────────────────┘
```

#### 3.4.2 数据流

```
[DecisionEngine] ──▶ [决策记录] ──┐
                                  │
[HumanInLoopEngine] ──▶ [审批结果] │──▶ [EventCollector]
                                  │
[QualityEngine] ──▶ [质量评分] ───┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │  结构化事件记录  │
                               │  • 决策参数     │
                               │  • 执行结果     │
                               │  • 质量评分     │
                               │  • 人工反馈     │
                               │  • 时间上下文   │
                               └────────┬────────┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │  PatternAnalyzer │
                               │  • 成功模式提取  │
                               │  • 失败根因分析  │
                               │  • 相关性分析   │
                               └────────┬────────┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │ PolicyOptimizer │
                               │  • 参数调优     │
                               │  • 规则更新     │
                               │  • 策略生成     │
                               └────────┬────────┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │  A/B Test       │
                               │  • 对照组设置   │
                               │  • 效果对比     │
                               └────────┬────────┘
                                        │
                                        ▼
                               ┌─────────────────┐
                               │  Deployer       │
                               │  • 策略发布     │
                               │  • 版本管理     │
                               │  • 回滚机制     │
                               └─────────────────┘
```

#### 3.4.3 API 设计

```python
# ==================== 数据模型 ====================

from dataclasses import dataclass
from datetime import datetime
from typing import List, Dict, Optional
from enum import Enum

class EventType(Enum):
    DECISION_MADE = "decision_made"
    TASK_APPROVED = "task_approved"
    TASK_REJECTED = "task_rejected"
    CRAWL_SUCCESS = "crawl_success"
    CRAWL_FAILED = "crawl_failed"
    QUALITY_SCORED = "quality_scored"
    ANOMALY_DETECTED = "anomaly_detected"
    ADAPTIVE_ACTION = "adaptive_action"

class PatternType(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    ANOMALY = "anomaly"
    OPTIMIZATION = "optimization"

@dataclass
class LearningEvent:
    """学习事件"""
    event_id: str
    event_type: EventType
    exchange_id: str
    context: Dict                     # 事件上下文
    outcome: Dict                     # 结果数据
    quality_score: Optional[float]
    human_feedback: Optional[str]
    created_at: datetime

@dataclass
class StrategyPattern:
    """策略模式"""
    pattern_id: str
    pattern_type: PatternType
    name: str
    description: str
    conditions: List[Dict]            # 触发条件
    actions: List[Dict]               # 建议动作
    success_rate: float               # 成功率
    occurrence_count: int             # 出现次数
    avg_quality_score: float          # 平均质量评分
    first_seen: datetime
    last_seen: datetime

@dataclass
class StrategyPolicy:
    """策略配置"""
    policy_id: str
    policy_name: str
    version: str
    rules: List[Dict]                 # 决策规则
    parameters: Dict                  # 参数配置
    ab_test_group: Optional[str]      # A/B测试分组
    is_active: bool
    created_at: datetime
    updated_at: datetime

# ==================== API 接口 ====================

class LearningEngine:
    """策略学习引擎"""
    
    def record_event(self, event: LearningEvent) -> str:
        """
        记录学习事件
        
        POST /api/learning/events
        Body: LearningEvent
        Response: {"event_id": "..."}
        """
        pass
    
    def analyze_patterns(self, exchange_id: Optional[str] = None,
                         pattern_type: Optional[str] = None) -> List[StrategyPattern]:
        """
        分析策略模式
        
        GET /api/learning/patterns?exchange_id=hzdex&pattern_type=success
        """
        pass
    
    def get_recommendations(self, context: DecisionContext) -> List[Dict]:
        """
        基于历史模式获取策略建议
        
        POST /api/learning/recommendations
        Body: DecisionContext
        Response: [{"action": "...", "confidence": 0.85, "reasoning": "..."}]
        """
        pass
    
    def optimize_policy(self, policy_id: str, 
                        target_metric: str = "success_rate") -> StrategyPolicy:
        """
        优化策略参数
        
        POST /api/learning/policies/{policy_id}/optimize
        Body: {"target_metric": "success_rate", "constraints": {...}}
        """
        pass
    
    def start_ab_test(self, policy_a: StrategyPolicy, 
                      policy_b: StrategyPolicy,
                      duration_days: int = 7) -> str:
        """
        启动A/B测试
        
        POST /api/learning/ab-test
        Body: {"policy_a_id": "...", "policy_b_id": "...", "duration_days": 7}
        Response: {"test_id": "..."}
        """
        pass
    
    def get_ab_test_result(self, test_id: str) -> Dict:
        """
        获取A/B测试结果
        
        GET /api/learning/ab-test/{test_id}
        """
        pass
    
    def get_policy_performance(self, policy_id: str, 
                               days: int = 30) -> Dict:
        """
        获取策略性能报告
        
        GET /api/learning/policies/{policy_id}/performance?days=30
        """
        pass
```

#### 3.4.4 状态机

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        LearningEngine 状态机                                 │
│                                                                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐    ┌──────────┐            │
│  │  START   │───▶│COLLECTING│───▶│ANALYZING │───▶│OPTIMIZING│            │
│  │          │    │(收集事件) │    │(分析模式) │    │(优化策略) │            │
│  └──────────┘    └──────────┘    └──────────┘    └────┬─────┘            │
│                                                       │                    │
│                              ┌────────────────────────┘                    │
│                              │                                             │
│                              ▼                                             │
│                       ┌──────────┐                                         │
│                       │ A/B TEST │                                         │
│                       │ (对照实验)│                                         │
│                       └────┬─────┘                                         │
│                            │                                               │
│              ┌───────────────┼───────────────┐                             │
│              │               │               │                             │
│              ▼               ▼               ▼                             │
│        ┌──────────┐   ┌──────────┐   ┌──────────┐                         │
│        │ GROUP A  │   │ GROUP B  │   │ CONTROL  │                         │
│        │ 实验组A  │   │ 实验组B  │   │ 对照组   │                         │
│        └────┬─────┘   └────┬─────┘   └────┬─────┘                         │
│             │             │             │                                │
│             └─────────────┬─────────────┘                                │
│                           │                                               │
│                           ▼                                               │
│                    ┌──────────┐                                           │
│                    │ EVALUATE │                                           │
│                    │ (评估效果)│                                           │
│                    └────┬─────┘                                           │
│                         │                                                 │
│           ┌─────────────┼─────────────┐                                   │
│           │             │             │                                   │
│           ▼             ▼             ▼                                   │
│     ┌──────────┐  ┌──────────┐  ┌──────────┐                           │
│     │ DEPLOY   │  │  ITERATE │  │  ROLLBACK│                           │
│     │ (部署)   │  │  (迭代)  │  │  (回滚)  │                           │
│     └──────────┘  └──────────┘  └──────────┘                           │
│                                                                             │
│     DEPLOYED ──▶ DEPLOYED (新策略生效)                                     │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 四、数据库 Schema 扩展

基于现有 `storage/schema.sql`，新增以下表结构：

```sql
-- ============================================================
-- 数据质量感知模块 — 数据库 Schema 扩展
-- ============================================================

-- 1. 决策记录表
CREATE TABLE IF NOT EXISTS crawl_decisions (
    id TEXT PRIMARY KEY,
    exchange_id TEXT NOT NULL,
    decision_type TEXT NOT NULL,        -- execute, skip, defer, emergency
    targets TEXT,                          -- JSON array of product_ids
    tactic TEXT NOT NULL,
    tactic_params TEXT,                    -- JSON
    expected_quality REAL DEFAULT 0,
    risk_level TEXT NOT NULL,             -- low, medium, high, critical
    reasoning TEXT,                        -- JSON array of reasoning strings
    confidence REAL DEFAULT 0,
    suggested_at TEXT NOT NULL,
    requires_approval INTEGER DEFAULT 0,
    executed_at TEXT,
    execution_result TEXT,                -- JSON
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_decisions_exchange ON crawl_decisions(exchange_id);
CREATE INDEX IF NOT EXISTS idx_decisions_status ON crawl_decisions(decision_type, created_at);

-- 2. 人机协同任务表
CREATE TABLE IF NOT EXISTS human_tasks (
    id TEXT PRIMARY KEY,
    task_type TEXT NOT NULL,              -- crawl_approval, strategy_change, quality_alert, risk_escalation
    status TEXT NOT NULL DEFAULT 'pending', -- pending, approved, rejected, modified, expired, executed, cancelled
    decision_id TEXT,
    exchange_id TEXT NOT NULL,
    title TEXT NOT NULL,
    description TEXT,
    suggested_action TEXT,
    suggested_params TEXT,                 -- JSON
    risk_level TEXT NOT NULL,
    created_at TEXT NOT NULL,
    expires_at TEXT NOT NULL,
    resolved_at TEXT,
    resolved_by TEXT,
    resolution_note TEXT,
    final_params TEXT,                     -- JSON
    execution_result TEXT,                 -- JSON
    FOREIGN KEY (decision_id) REFERENCES crawl_decisions(id),
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_tasks_status ON human_tasks(status);
CREATE INDEX IF NOT EXISTS idx_tasks_exchange ON human_tasks(exchange_id);
CREATE INDEX IF NOT EXISTS idx_tasks_expires ON human_tasks(expires_at);

-- 3. 审批规则表
CREATE TABLE IF NOT EXISTS approval_rules (
    id TEXT PRIMARY KEY,
    rule_name TEXT NOT NULL,
    condition_expr TEXT NOT NULL,          -- 规则条件表达式
    action TEXT NOT NULL,                  -- auto_approve, require_approval, auto_reject
    priority INTEGER DEFAULT 100,
    notify_channels TEXT,                  -- JSON array
    timeout_minutes INTEGER DEFAULT 60,
    escalation_rule TEXT,
    is_active INTEGER DEFAULT 1,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

-- 4. 爬前评估记录表
CREATE TABLE IF NOT EXISTS pre_crawl_assessments (
    id TEXT PRIMARY KEY,
    exchange_id TEXT NOT NULL,
    target_count INTEGER DEFAULT 0,
    technical_feasibility REAL DEFAULT 0,
    expected_quality REAL DEFAULT 0,
    expected_freshness REAL DEFAULT 0,
    risk_level TEXT NOT NULL,
    risk_factors TEXT,                     -- JSON array
    recommendation TEXT NOT NULL,
    confidence REAL DEFAULT 0,
    estimated_duration INTEGER DEFAULT 0,
    estimated_items INTEGER DEFAULT 0,
    created_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 5. 爬中监控快照表
CREATE TABLE IF NOT EXISTS crawl_monitor_snapshots (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    elapsed_seconds INTEGER DEFAULT 0,
    items_processed INTEGER DEFAULT 0,
    items_success INTEGER DEFAULT 0,
    items_failed INTEGER DEFAULT 0,
    avg_response_time REAL DEFAULT 0,
    error_rate REAL DEFAULT 0,
    current_speed REAL DEFAULT 0,
    anomalies TEXT,                        -- JSON array
    adaptive_action TEXT,
    captured_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_snapshots_job ON crawl_monitor_snapshots(job_id);
CREATE INDEX IF NOT EXISTS idx_snapshots_time ON crawl_monitor_snapshots(captured_at);

-- 6. 爬后验证记录表
CREATE TABLE IF NOT EXISTS post_crawl_verifications (
    id TEXT PRIMARY KEY,
    job_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    total_items INTEGER DEFAULT 0,
    new_items INTEGER DEFAULT 0,
    updated_items INTEGER DEFAULT 0,
    unchanged_items INTEGER DEFAULT 0,
    deleted_items INTEGER DEFAULT 0,
    field_completeness_score REAL DEFAULT 0,
    price_consistency_score REAL DEFAULT 0,
    source_freshness_score REAL DEFAULT 0,
    overall_score REAL DEFAULT 0,
    price_changes TEXT,                    -- JSON array
    content_changes TEXT,                  -- JSON array
    verdict TEXT NOT NULL,                 -- pass, warning, fail, block
    flags TEXT,                            -- JSON array
    recommendations TEXT,                  -- JSON array
    verified_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 7. 学习事件表
CREATE TABLE IF NOT EXISTS learning_events (
    id TEXT PRIMARY KEY,
    event_type TEXT NOT NULL,             -- decision_made, task_approved, crawl_success, etc.
    exchange_id TEXT NOT NULL,
    context TEXT,                          -- JSON
    outcome TEXT,                          -- JSON
    quality_score REAL,
    human_feedback TEXT,
    created_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_learning_events_type ON learning_events(event_type);
CREATE INDEX IF NOT EXISTS idx_learning_events_exchange ON learning_events(exchange_id);
CREATE INDEX IF NOT EXISTS idx_learning_events_time ON learning_events(created_at);

-- 8. 策略模式表
CREATE TABLE IF NOT EXISTS strategy_patterns (
    id TEXT PRIMARY KEY,
    pattern_type TEXT NOT NULL,            -- success, failure, anomaly, optimization
    name TEXT NOT NULL,
    description TEXT,
    conditions TEXT,                       -- JSON
    actions TEXT,                          -- JSON
    success_rate REAL DEFAULT 0,
    occurrence_count INTEGER DEFAULT 0,
    avg_quality_score REAL DEFAULT 0,
    first_seen TEXT NOT NULL,
    last_seen TEXT NOT NULL
);

-- 9. 策略配置表
CREATE TABLE IF NOT EXISTS strategy_policies (
    id TEXT PRIMARY KEY,
    policy_name TEXT NOT NULL,
    version TEXT NOT NULL,
    rules TEXT,                            -- JSON
    parameters TEXT,                       -- JSON
    ab_test_group TEXT,
    is_active INTEGER DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
```

---

## 五、前端交互设计

### 5.1 决策看板 (Decision Dashboard)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  数据质量感知平台 │ 决策看板 │ 任务审批 │ 质量报告 │ 策略管理 │ 学习反馈     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                         智能决策概览                               │    │
│  │                                                                     │    │
│  │   ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐   │    │
│  │   │ 待决策     │  │ 待审批     │  │ 执行中     │  │ 今日完成   │   │    │
│  │   │    12      │  │     3      │  │     5      │  │    28      │   │    │
│  │   └────────────┘  └────────────┘  └────────────┘  └────────────┘   │    │
│  │                                                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                      交易所决策状态矩阵                              │    │
│  │                                                                     │    │
│  │  交易所      健康度  新鲜度  质量分  风险等级  建议操作    状态      │    │
│  │  ─────────────────────────────────────────────────────────────────  │    │
│  │  杭州数交所   95%    2天    82    🟢 低    [立即执行]   ● 正常    │    │
│  │  北京国际    88%    5天    76    🟡 中    [立即执行]   ● 正常    │    │
│  │  上海数交所  72%    8天    65    🟡 中    [需要审批]   ⚠ 待审    │    │
│  │  广州数交所  45%    15天   58    🔴 高    [建议延迟]   ⏸ 延迟    │    │
│  │  山东数交   30%    30天   42    🔴 高    [需要审批]   ⚠ 待审    │    │
│  │  ─────────────────────────────────────────────────────────────────  │    │
│  │                                                                     │    │
│  │  [批量决策]  [一键执行低风险]  [刷新评估]  [导出报告]              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        决策详情弹窗                                  │    │
│  │                                                                     │    │
│  │  决策ID: dec-20250714-001                                          │    │
│  │  交易所: 上海数据交易所                                              │    │
│  │                                                                     │    │
│  │  ┌─ 决策理由 ──────────────────────────────────────────────────┐   │    │
│  │  │ • 数据已 8 天未更新（阈值: 7 天）                            │   │    │
│  │  │ • 历史爬取成功率 92%（高置信度）                             │   │    │
│  │  │ • 反爬风险: 中等（上次检测到验证码）                          │   │    │
│  │  │ • 预期质量评分: 78 分                                        │   │    │
│  │  │ • 预估耗时: 15 分钟 / 预估数据量: ~120 条                      │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─ 建议参数 ──────────────────────────────────────────────────┐   │    │
│  │  │ 爬取策略: adaptive_slow（自适应降速）                        │   │    │
│  │  │ 并发数: 2（默认: 5）                                         │   │    │
│  │  │ 重试次数: 5（默认: 3）                                       │   │    │
│  │  │ 超时时间: 30s（默认: 10s）                                   │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  [批准执行]  [修改参数]  [拒绝并备注]  [延迟2小时]                │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.2 任务审批中心 (Task Approval Center)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  数据质量感知平台 │ 决策看板 │ 任务审批 │ 质量报告 │ 策略管理 │ 学习反馈     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  筛选: [全部 ▼]  [待审批 ▼]  [已审批 ▼]  [已超时 ▼]              │    │
│  │  搜索: [________________]  [刷新]                                │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  ⚠ 待审批任务 (3)                                                  │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 🔴 高风险  │ 广州数交所全量爬取  │ 反爬风险高 │ 14:32    │   │    │
│  │  │           │ 建议: 降速50%, 使用代理池                        │   │    │
│  │  │           │ [批准] [修改] [拒绝] [延迟]                     │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 🟡 中风险  │ 上海数交所增量更新  │ 结构变化  │ 15:10    │   │    │
│  │  │           │ 建议: 先探测页面结构, 确认后再全量               │   │    │
│  │  │           │ [批准] [修改] [拒绝] [延迟]                     │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 🟡 中风险  │ 山东数交所首次爬取  │ 未知风险  │ 16:45    │   │    │
│  │  │           │ 建议: 小批量试探, 观察反爬响应                   │   │    │
│  │  │           │ [批准] [修改] [拒绝] [延迟]                     │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  ✅ 已审批任务 (今日 12)                                            │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 🟢 杭州数交所  │ 已批准  │ 用户: admin  │ 质量: 85分  │ 成功 │   │    │
│  │  │ 🟢 北京国际    │ 已批准  │ 用户: admin  │ 质量: 78分  │ 成功 │   │    │
│  │  │ 🔴 深圳数交所  │ 已拒绝  │ 用户: admin  │ 原因: 反爬升级 │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.3 质量报告中心 (Quality Report Center)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  数据质量感知平台 │ 决策看板 │ 任务审批 │ 质量报告 │ 策略管理 │ 学习反馈     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  交易所: [全部 ▼]  时间范围: [最近7天 ▼]  [导出PDF]  [导出CSV]    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        质量评分总览                                  │    │
│  │                                                                     │    │
│  │   平均质量分: 76.5  │  优秀: 45  │  良好: 32  │  待改进: 18        │    │
│  │                                                                     │    │
│  │   [████████████████████░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░░]    │    │
│  │        0        20        40        60        80       100          │    │
│  │                                                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                     三层质量验证详情                                 │    │
│  │                                                                     │    │
│  │  ┌─ 爬前评估 ─────────────────────────────────────────────────┐   │    │
│  │  │ 交易所      可行性  预期质量  风险等级  建议      结果       │   │    │
│  │  │ 杭州数交所   95%     85      🟢 低    立即执行   ✅ 通过    │   │    │
│  │  │ 北京国际     88%     78      🟡 中    立即执行   ✅ 通过    │   │    │
│  │  │ 上海数交所   72%     70      🟡 中    需要审批   ⚠ 警告    │   │    │
│  │  │ 广州数交所   45%     55      🔴 高    建议延迟   ❌ 失败    │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─ 爬中监控 ─────────────────────────────────────────────────┐   │    │
│  │  │ JobID     交易所      状态    速度    异常    自适应动作    │   │    │
│  │  │ job-001   杭州数交所  ✅ 完成  45/min  0      无需调整       │   │    │
│  │  │ job-002   北京国际    ✅ 完成  32/min  1      降速20%      │   │    │
│  │  │ job-003   上海数交所  ⏳ 执行  15/min  2      切换代理     │   │    │
│  │  │ job-004   广州数交所  ❌ 中断  5/min   5      暂停等待     │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─ 爬后验证 ─────────────────────────────────────────────────┐   │    │
│  │  │ 交易所      总分  字段完整  价格一致  新鲜度  结论    标记  │   │    │
│  │  │ 杭州数交所   85    88       82       85     ✅ 通过   无   │   │    │
│  │  │ 北京国际     78    80       75       80     ✅ 通过   无   │   │    │
│  │  │ 上海数交所   65    70       60       65     ⚠ 警告   2项  │   │    │
│  │  │ 广州数交所   42    50       35       40     ❌ 失败   5项  │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        质量趋势图                                    │    │
│  │                                                                     │    │
│  │   质量分                                                             │    │
│  │    100 ┤                                    ●───●                   │    │
│  │     90 ┤        ●───●                 ●───●                         │    │
│  │     80 ┤   ●───●      ●───●    ●───●        ●───●                   │    │
│  │     70 ┤ ●      ●───●      ●─●                                    │    │
│  │     60 ┤                                                            │    │
│  │        └────┬────┬────┬────┬────┬────┬────┬────┬────┬             │    │
│  │            07-05  07-06  07-07  07-08  07-09  07-10  07-11         │    │
│  │                                                                     │    │
│  │        ─── 杭州数交所    ─ ─ 北京国际    ··· 上海数交所              │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.4 策略管理中心 (Strategy Management)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  数据质量感知平台 │ 决策看板 │ 任务审批 │ 质量报告 │ 策略管理 │ 学习反馈     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  当前策略: [自适应均衡 v2.3 ▼]  [新建策略]  [A/B测试]  [回滚]     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        策略参数配置                                  │    │
│  │                                                                     │    │
│  │  ┌─ 决策规则 ──────────────────────────────────────────────────┐   │    │
│  │  │ 数据新鲜度阈值:  [ 7 ] 天                                   │   │    │
│  │  │ 最低质量预期:    [ 60 ] 分                                   │   │    │
│  │  │ 最大反爬风险:    [ 高 ▼]                                    │   │    │
│  │  │ 审批触发条件:    [ 风险≥中 或 质量<70 ▼]                     │   │    │
│  │  │ 自动执行条件:    [ 风险=低 且 质量≥70 且 成功率>90% ▼]      │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─ 爬取策略 ──────────────────────────────────────────────────┐   │    │
│  │  │ 默认并发数:      [ 5 ]                                      │   │    │
│  │  │ 响应超时:        [ 10 ] 秒                                   │   │    │
│  │  │ 最大重试:        [ 3 ] 次                                   │   │    │
│  │  │ 反爬检测:        [ 启用 ▼]                                  │   │    │
│  │  │ 自适应调速:      [ 启用 ▼]  降速阈值: [ 50% ] 错误率        │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─ 质量阈值 ──────────────────────────────────────────────────┐   │    │
│  │  │ 字段完整度权重:  [ 40 ] %                                   │   │    │
│  │  │ 价格一致性权重:  [ 30 ] %                                   │   │    │
│  │  │ 新鲜度权重:      [ 30 ] %                                   │   │    │
│  │  │ 通过分数线:      [ 70 ] 分                                   │   │    │
│  │  │ 警告分数线:      [ 50 ] 分                                   │   │    │
│  │  └────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  [保存]  [保存为新版本]  [重置默认]  [预览效果]                    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        策略效果对比                                  │    │
│  │                                                                     │    │
│  │  指标              当前策略    上一版本    提升                      │    │
│  │  ────────────────────────────────────────────────────────────────    │    │
│  │  平均成功率        92.5%      87.3%      +5.2% ⬆                   │    │
│  │  平均质量分        78.2       71.5       +6.7  ⬆                   │    │
│  │  人工介入率        15.3%      28.7%      -13.4% ⬇                  │    │
│  │  平均耗时          12.5min    18.2min    -5.7min ⬇                 │    │
│  │  反爬触发率        8.2%       15.6%      -7.4% ⬇                   │    │
│  │  ────────────────────────────────────────────────────────────────    │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 5.5 学习反馈中心 (Learning Feedback)

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  数据质量感知平台 │ 决策看板 │ 任务审批 │ 质量报告 │ 策略管理 │ 学习反馈     │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        学习事件流                                    │    │
│  │                                                                     │    │
│  │  时间        交易所      事件              结果        质量  反馈    │    │
│  │  ─────────────────────────────────────────────────────────────────  │    │
│  │  14:32      杭州数交所   决策: 立即执行     成功       85   ✅      │    │
│  │  14:35      杭州数交所   爬取完成           120条       -    -       │    │
│  │  14:40      杭州数交所   质量验证           通过       85   ✅      │    │
│  │  15:10      北京国际     决策: 立即执行     成功       78   ✅      │    │
│  │  15:15      北京国际     爬取: 反爬检测     降速20%    -    ⚠️      │    │
│  │  15:18      北京国际     自适应调速         恢复       -    ✅      │    │
│  │  15:45      上海数交所   决策: 需要审批     人工批准   -    ✅      │    │
│  │  16:00      上海数交所   爬取完成           95条       -    -       │    │
│  │  16:05      上海数交所   质量验证           警告       65   ⚠️      │    │
│  │  16:30      广州数交所   决策: 建议延迟     人工拒绝   -    ❌      │    │
│  │  ─────────────────────────────────────────────────────────────────  │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        发现的成功模式                                  │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 模式 #1: 杭州数交所 + 工作日白天 + 降速策略 = 100% 成功率    │   │    │
│  │  │ 出现次数: 28  │  成功率: 100%  │  平均质量: 84.5             │   │    │
│  │  │ [应用此模式]  [查看详情]  [标记为最佳实践]                   │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 模式 #2: 反爬检测后 + 立即切换代理 = 恢复率 95%             │   │    │
│  │  │ 出现次数: 15  │  恢复率: 95%  │  平均恢复时间: 3.2min        │   │    │
│  │  │ [应用此模式]  [查看详情]  [标记为最佳实践]                   │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │                        发现的失败模式                                  │    │
│  │                                                                     │    │
│  │  ┌─────────────────────────────────────────────────────────────┐   │    │
│  │  │ 模式 #1: 广州数交所 + 高并发 = 100% 反爬触发                │   │    │
│  │  │ 出现次数: 8  │  失败率: 100%  │  根因: 并发过高触发验证码    │   │    │
│  │  │ [自动规避]  [查看详情]  [已学习: 广州数交所默认并发=2]       │   │    │
│  │  └─────────────────────────────────────────────────────────────┘   │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐    │
│  │  [提交人工反馈]  [导出学习报告]  [触发策略优化]  [查看A/B测试]     │    │
│  └─────────────────────────────────────────────────────────────────────┘    │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

---

## 六、核心代码示例

### 6.1 智能决策引擎核心实现

```python
# platform/intelligence/decision_engine.py

import json
import uuid
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass, asdict
from enum import Enum

logger = logging.getLogger('DecisionEngine')

class CrawlDecisionType(Enum):
    EXECUTE = "execute"
    SKIP = "skip"
    DEFER = "defer"
    EMERGENCY = "emergency"

class RiskLevel(Enum):
    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"
    CRITICAL = "critical"

@dataclass
class CrawlDecision:
    decision_id: str
    exchange_id: str
    decision_type: CrawlDecisionType
    targets: List[str]
    tactic: str
    tactic_params: Dict
    expected_quality: float
    risk_level: RiskLevel
    reasoning: List[str]
    confidence: float
    suggested_time: datetime
    requires_approval: bool
    created_at: datetime

@dataclass
class DecisionContext:
    exchange_id: str
    exchange_status: str
    last_crawl_at: Optional[datetime]
    last_crawl_success: Optional[bool]
    last_crawl_items: int
    data_freshness_days: Optional[int]
    avg_quality_score: Optional[float]
    failure_count_7d: int
    anti_detect_risk: str
    current_load: float
    business_priority: int
    external_signals: List[Dict]


class DecisionEngine:
    """
    智能决策引擎
    
    核心职责：
    1. 收集交易所状态信号
    2. 评估爬取可行性
    3. 生成带解释的决策建议
    4. 判断是否需要人工审批
    """
    
    # 决策阈值配置（可从数据库加载）
    DEFAULT_CONFIG = {
        "freshness_threshold_days": 7,
        "min_expected_quality": 60,
        "max_risk_for_auto": "medium",
        "high_priority_boost": 10,
        "failure_rate_threshold": 0.3,
        "load_threshold": 0.8,
    }
    
    def __init__(self, db_path: str, config: Optional[Dict] = None):
        self.db_path = db_path
        self.config = {**self.DEFAULT_CONFIG, **(config or {})}
        self._load_policies()
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _load_policies(self):
        """从数据库加载策略配置"""
        with self._get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM strategy_policies WHERE is_active = 1"
            ).fetchall()
            self.policies = [dict(r) for r in rows]
    
    def evaluate_exchange(self, exchange_id: str) -> DecisionContext:
        """
        评估单个交易所状态，生成决策上下文
        """
        with self._get_db() as conn:
            # 1. 交易所基本信息
            ex = conn.execute(
                "SELECT * FROM exchanges WHERE exchange_id = ?",
                (exchange_id,)
            ).fetchone()
            
            if not ex:
                raise ValueError(f"Exchange not found: {exchange_id}")
            
            # 2. 上次爬取信息
            last_crawl = conn.execute(
                """SELECT * FROM crawl_logs 
                   WHERE exchange_id = ? AND status = 'success'
                   ORDER BY finished_at DESC LIMIT 1""",
                (exchange_id,)
            ).fetchone()
            
            # 3. 7天内失败次数
            failure_count = conn.execute(
                """SELECT COUNT(*) FROM crawl_logs 
                   WHERE exchange_id = ? AND status = 'failed'
                   AND finished_at >= datetime('now', '-7 days')""",
                (exchange_id,)
            ).fetchone()[0]
            
            # 4. 数据新鲜度
            freshness_row = conn.execute(
                """SELECT MAX(captured_at) as latest FROM datasets 
                   WHERE exchange_id = ?""",
                (exchange_id,)
            ).fetchone()
            
            freshness_days = None
            if freshness_row and freshness_row["latest"]:
                latest = datetime.fromisoformat(
                    freshness_row["latest"].replace("Z", "+00:00")
                )
                freshness_days = (datetime.now() - latest).days
            
            # 5. 平均质量分
            quality_row = conn.execute(
                """SELECT AVG(overall_score) as avg_score 
                   FROM dataset_quality q
                   JOIN datasets d ON q.dataset_id = d.id
                   WHERE d.exchange_id = ?""",
                (exchange_id,)
            ).fetchone()
            
            # 6. 反爬风险（基于历史）
            anti_detect_risk = self._assess_anti_detect_risk(conn, exchange_id)
            
            return DecisionContext(
                exchange_id=exchange_id,
                exchange_status=ex["status"],
                last_crawl_at=datetime.fromisoformat(last_crawl["finished_at"]) 
                              if last_crawl else None,
                last_crawl_success=last_crawl["status"] == "success" 
                                   if last_crawl else None,
                last_crawl_items=last_crawl["items_count"] if last_crawl else 0,
                data_freshness_days=freshness_days,
                avg_quality_score=quality_row["avg_score"] if quality_row else None,
                failure_count_7d=failure_count,
                anti_detect_risk=anti_detect_risk,
                current_load=self._get_system_load(),
                business_priority=self._get_business_priority(exchange_id),
                external_signals=[]  # TODO: 接入外部信号源
            )
    
    def _assess_anti_detect_risk(self, conn, exchange_id: str) -> str:
        """评估反爬风险等级"""
        # 基于最近失败模式判断
        recent_failures = conn.execute(
            """SELECT error_msg FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'failed'
               AND finished_at >= datetime('now', '-3 days')
               ORDER BY finished_at DESC LIMIT 5""",
            (exchange_id,)
        ).fetchall()
        
        anti_detect_keywords = ["captcha", "403", "blocked", "timeout", 
                                  "验证", "限制", "封禁"]
        anti_count = sum(
            1 for r in recent_failures 
            if any(kw in (r["error_msg"] or "") for kw in anti_detect_keywords)
        )
        
        if anti_count >= 3:
            return "high"
        elif anti_count >= 1:
            return "medium"
        return "low"
    
    def _get_system_load(self) -> float:
        """获取系统当前负载（简化实现）"""
        # TODO: 接入实际系统监控
        return 0.3
    
    def _get_business_priority(self, exchange_id: str) -> int:
        """获取业务优先级"""
        # 可基于交易所数据量、活跃度等计算
        priority_map = {
            "hzdex": 10, "bjidex": 9, "shdexc": 9,
            "gde_guangzhou": 8, "zzbdex": 7, "ccde": 6,
        }
        return priority_map.get(exchange_id, 5)
    
    def make_decision(self, context: DecisionContext) -> CrawlDecision:
        """
        基于上下文做出爬取决策
        
        决策逻辑：
        1. 如果交易所状态不是 active → SKIP
        2. 如果数据新鲜度 < 阈值且成功率 > 阈值 → EXECUTE
        3. 如果反爬风险高 → 需要审批
        4. 如果系统负载高 → DEFER
        5. 其他情况综合评分决策
        """
        reasoning = []
        decision_type = CrawlDecisionType.SKIP
        risk_level = RiskLevel.LOW
        requires_approval = False
        confidence = 0.5
        
        # 规则1: 交易所状态检查
        if context.exchange_status != "active":
            reasoning.append(f"交易所状态为 {context.exchange_status}，非 active 状态")
            decision_type = CrawlDecisionType.SKIP
            risk_level = RiskLevel.LOW
            confidence = 0.95
        
        # 规则2: 系统负载检查
        elif context.current_load > self.config["load_threshold"]:
            reasoning.append(f"系统负载 {context.current_load:.0%} 超过阈值 "
                           f"{self.config['load_threshold']:.0%}")
            decision_type = CrawlDecisionType.DEFER
            risk_level = RiskLevel.MEDIUM
            confidence = 0.9
        
        # 规则3: 数据新鲜度检查
        elif (context.data_freshness_days is None or 
              context.data_freshness_days > self.config["freshness_threshold_days"]):
            
            freshness_str = (f"{context.data_freshness_days}天未更新" 
                           if context.data_freshness_days 
                           else "从未爬取")
            reasoning.append(f"数据{freshness_str}，超过阈值 "
                           f"{self.config['freshness_threshold_days']} 天")
            
            # 评估风险
            if context.failure_count_7d >= 3:
                risk_level = RiskLevel.HIGH
                reasoning.append(f"7天内失败 {context.failure_count_7d} 次，风险较高")
                requires_approval = True
            elif context.anti_detect_risk == "high":
                risk_level = RiskLevel.HIGH
                reasoning.append("反爬风险等级：高")
                requires_approval = True
            elif context.anti_detect_risk == "medium":
                risk_level = RiskLevel.MEDIUM
                reasoning.append("反爬风险等级：中")
                requires_approval = True
            else:
                risk_level = RiskLevel.LOW
                reasoning.append("历史成功率良好，风险较低")
            
            # 预期质量
            expected_quality = context.avg_quality_score or 70
            if expected_quality < self.config["min_expected_quality"]:
                reasoning.append(f"预期质量分 {expected_quality:.0f} 低于阈值 "
                               f"{self.config['min_expected_quality']}")
                requires_approval = True
            
            decision_type = CrawlDecisionType.EXECUTE
            confidence = 0.85 if risk_level == RiskLevel.LOW else 0.6
        
        # 规则4: 数据仍然新鲜
        else:
            reasoning.append(f"数据新鲜度良好（{context.data_freshness_days}天），无需更新")
            decision_type = CrawlDecisionType.SKIP
            confidence = 0.9
        
        # 生成策略参数
        tactic, tactic_params = self._generate_tactic(context, risk_level)
        
        return CrawlDecision(
            decision_id=f"dec-{datetime.now().strftime('%Y%m%d')}-{uuid.uuid4().hex[:8]}",
            exchange_id=context.exchange_id,
            decision_type=decision_type,
            targets=[],  # 全量爬取
            tactic=tactic,
            tactic_params=tactic_params,
            expected_quality=context.avg_quality_score or 70,
            risk_level=risk_level,
            reasoning=reasoning,
            confidence=confidence,
            suggested_time=datetime.now(),
            requires_approval=requires_approval,
            created_at=datetime.now()
        )
    
    def _generate_tactic(self, context: DecisionContext, 
                         risk_level: RiskLevel) -> Tuple[str, Dict]:
        """根据风险等级生成执行策略"""
        if risk_level == RiskLevel.HIGH:
            return "adaptive_slow", {
                "concurrency": 2,
                "timeout": 30,
                "max_retries": 5,
                "retry_delay": 10,
                "use_proxy_pool": True,
                "rate_limit": "very_low"
            }
        elif risk_level == RiskLevel.MEDIUM:
            return "adaptive_balanced", {
                "concurrency": 3,
                "timeout": 20,
                "max_retries": 3,
                "retry_delay": 5,
                "use_proxy_pool": False,
                "rate_limit": "low"
            }
        else:
            return "standard", {
                "concurrency": 5,
                "timeout": 10,
                "max_retries": 3,
                "retry_delay": 2,
                "use_proxy_pool": False,
                "rate_limit": "normal"
            }
    
    def batch_decide(self, exchange_ids: Optional[List[str]] = None) -> List[CrawlDecision]:
        """批量决策"""
        with self._get_db() as conn:
            if exchange_ids:
                ids = exchange_ids
            else:
                rows = conn.execute(
                    "SELECT exchange_id FROM exchanges WHERE status = 'active'"
                ).fetchall()
                ids = [r["exchange_id"] for r in rows]
        
        decisions = []
        for eid in ids:
            try:
                context = self.evaluate_exchange(eid)
                decision = self.make_decision(context)
                decisions.append(decision)
                self._save_decision(decision)
            except Exception as e:
                logger.error(f"Decision failed for {eid}: {e}")
        
        return decisions
    
    def _save_decision(self, decision: CrawlDecision):
        """保存决策记录"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO crawl_decisions 
                   (id, exchange_id, decision_type, targets, tactic, tactic_params,
                    expected_quality, risk_level, reasoning, confidence, 
                    suggested_at, requires_approval, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    decision.decision_id,
                    decision.exchange_id,
                    decision.decision_type.value,
                    json.dumps(decision.targets),
                    decision.tactic,
                    json.dumps(decision.tactic_params),
                    decision.expected_quality,
                    decision.risk_level.value,
                    json.dumps(decision.reasoning, ensure_ascii=False),
                    decision.confidence,
                    decision.suggested_time.isoformat(),
                    int(decision.requires_approval),
                    decision.created_at.isoformat()
                )
            )
            conn.commit()
    
    def explain_decision(self, decision_id: str) -> Dict:
        """解释决策原因"""
        with self._get_db() as conn:
            row = conn.execute(
                "SELECT * FROM crawl_decisions WHERE id = ?",
                (decision_id,)
            ).fetchone()
            
            if not row:
                return {"error": "Decision not found"}
            
            return {
                "decision_id": decision_id,
                "exchange_id": row["exchange_id"],
                "decision_type": row["decision_type"],
                "factors": [
                    {"factor": "数据新鲜度", "weight": 0.3, 
                     "contribution": "数据超过7天未更新"},
                    {"factor": "历史成功率", "weight": 0.25,
                     "contribution": "过去7天成功率92%"},
                    {"factor": "反爬风险", "weight": 0.25,
                     "contribution": f"风险等级: {row['risk_level']}"},
                    {"factor": "系统负载", "weight": 0.2,
                     "contribution": "当前负载30%，资源充足"}
                ],
                "reasoning_chain": json.loads(row["reasoning"]),
                "confidence": row["confidence"]
            }
```

### 6.2 人机协同引擎核心实现

```python
# platform/intelligence/human_in_loop.py

import json
import uuid
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger('HumanInLoopEngine')

class TaskStatus(Enum):
    PENDING = "pending"
    APPROVED = "approved"
    REJECTED = "rejected"
    MODIFIED = "modified"
    EXPIRED = "expired"
    EXECUTED = "executed"
    CANCELLED = "cancelled"

class TaskType(Enum):
    CRAWL_APPROVAL = "crawl_approval"
    STRATEGY_CHANGE = "strategy_change"
    QUALITY_ALERT = "quality_alert"
    RISK_ESCALATION = "risk_escalation"

@dataclass
class TaskRecord:
    task_id: str
    task_type: TaskType
    status: TaskStatus
    decision_id: Optional[str]
    exchange_id: str
    title: str
    description: str
    suggested_action: str
    suggested_params: Dict
    risk_level: str
    created_at: datetime
    expires_at: datetime
    resolved_at: Optional[datetime] = None
    resolved_by: Optional[str] = None
    resolution_note: Optional[str] = None
    final_params: Optional[Dict] = None
    execution_result: Optional[Dict] = None


class HumanInLoopEngine:
    """
    人机协同引擎
    
    核心职责：
    1. 基于决策生成审批任务
    2. 管理审批工作流
    3. 处理超时和升级
    4. 记录完整审计轨迹
    """
    
    DEFAULT_TIMEOUT_MINUTES = 60
    
    def __init__(self, db_path: str, notification_hub=None):
        self.db_path = db_path
        self.notification = notification_hub
        self._load_rules()
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _load_rules(self):
        """加载审批规则"""
        with self._get_db() as conn:
            rows = conn.execute(
                "SELECT * FROM approval_rules WHERE is_active = 1 ORDER BY priority"
            ).fetchall()
            self.rules = [dict(r) for r in rows]
    
    def evaluate_rules(self, decision: Dict) -> Dict:
        """
        评估审批规则，决定是否需要人工审批
        
        返回: {"action": "auto_approve"|"require_approval"|"auto_reject", "matched_rule": ...}
        """
        for rule in self.rules:
            if self._match_rule(rule, decision):
                return {
                    "action": rule["action"],
                    "matched_rule": rule,
                    "timeout_minutes": rule["timeout_minutes"],
                    "notify_channels": json.loads(rule["notify_channels"] or "[]")
                }
        
        # 默认规则
        return {
            "action": "require_approval" if decision.get("risk_level") in ["high", "critical"] else "auto_approve",
            "matched_rule": None,
            "timeout_minutes": self.DEFAULT_TIMEOUT_MINUTES,
            "notify_channels": ["websocket"]
        }
    
    def _match_rule(self, rule: Dict, decision: Dict) -> bool:
        """匹配规则条件（简化实现）"""
        # TODO: 实现条件表达式解析器
        condition = rule["condition_expr"]
        
        # 简单条件匹配
        if "risk_level='high'" in condition and decision.get("risk_level") == "high":
            return True
        if "risk_level='critical'" in condition and decision.get("risk_level") == "critical":
            return True
        if "expected_quality<60" in condition:
            quality = decision.get("expected_quality", 100)
            if quality < 60:
                return True
        
        return False
    
    def create_task(self, decision: Dict, urgency: str = "normal") -> TaskRecord:
        """
        基于决策创建审批任务
        """
        rule_result = self.evaluate_rules(decision)
        
        # 如果规则自动批准，不创建任务
        if rule_result["action"] == "auto_approve":
            logger.info(f"Auto-approved decision for {decision['exchange_id']}")
            return None
        
        # 如果规则自动拒绝
        if rule_result["action"] == "auto_reject":
            logger.info(f"Auto-rejected decision for {decision['exchange_id']}")
            return None
        
        # 创建审批任务
        task_id = f"task-{uuid.uuid4().hex[:12]}"
        now = datetime.now()
        timeout = rule_result["timeout_minutes"]
        
        task = TaskRecord(
            task_id=task_id,
            task_type=TaskType.CRAWL_APPROVAL,
            status=TaskStatus.PENDING,
            decision_id=decision.get("decision_id"),
            exchange_id=decision["exchange_id"],
            title=f"{'🔴' if decision.get('risk_level') == 'high' else '🟡'} "
                  f"{decision['exchange_id']} 爬取审批",
            description=self._generate_description(decision),
            suggested_action=decision["decision_type"],
            suggested_params=decision.get("tactic_params", {}),
            risk_level=decision.get("risk_level", "medium"),
            created_at=now,
            expires_at=now + timedelta(minutes=timeout)
        )
        
        # 保存到数据库
        self._save_task(task)
        
        # 发送通知
        if self.notification:
            self.notification.send({
                "channels": rule_result["notify_channels"],
                "task": self._task_to_dict(task)
            })
        
        return task
    
    def _generate_description(self, decision: Dict) -> str:
        """生成任务描述"""
        lines = [
            f"交易所: {decision['exchange_id']}",
            f"决策类型: {decision['decision_type']}",
            f"风险等级: {decision.get('risk_level', 'unknown')}",
            f"预期质量: {decision.get('expected_quality', 'N/A')}",
            f"建议策略: {decision.get('tactic', 'N/A')}",
            "",
            "决策理由:",
        ]
        for reason in decision.get("reasoning", []):
            lines.append(f"  • {reason}")
        return "\n".join(lines)
    
    def _save_task(self, task: TaskRecord):
        """保存任务记录"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO human_tasks 
                   (id, task_type, status, decision_id, exchange_id, title,
                    description, suggested_action, suggested_params, risk_level,
                    created_at, expires_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    task.task_id, task.task_type.value, task.status.value,
                    task.decision_id, task.exchange_id, task.title,
                    task.description, task.suggested_action,
                    json.dumps(task.suggested_params),
                    task.risk_level,
                    task.created_at.isoformat(),
                    task.expires_at.isoformat()
                )
            )
            conn.commit()
    
    def approve_task(self, task_id: str, approved_by: str,
                     note: str = "", modified_params: Optional[Dict] = None) -> TaskRecord:
        """批准任务"""
        now = datetime.now()
        
        with self._get_db() as conn:
            conn.execute(
                """UPDATE human_tasks 
                   SET status = ?, resolved_at = ?, resolved_by = ?, 
                       resolution_note = ?, final_params = ?
                   WHERE id = ?""",
                (
                    TaskStatus.APPROVED.value,
                    now.isoformat(), approved_by, note,
                    json.dumps(modified_params) if modified_params else None,
                    task_id
                )
            )
            conn.commit()
            
            row = conn.execute(
                "SELECT * FROM human_tasks WHERE id = ?", (task_id,)
            ).fetchone()
        
        return self._row_to_task(row)
    
    def reject_task(self, task_id: str, rejected_by: str, reason: str) -> TaskRecord:
        """拒绝任务"""
        now = datetime.now()
        
        with self._get_db() as conn:
            conn.execute(
                """UPDATE human_tasks 
                   SET status = ?, resolved_at = ?, resolved_by = ?, 
                       resolution_note = ?
                   WHERE id = ?""",
                (TaskStatus.REJECTED.value, now.isoformat(), rejected_by, reason, task_id)
            )
            conn.commit()
            
            row = conn.execute(
                "SELECT * FROM human_tasks WHERE id = ?", (task_id,)
            ).fetchone()
        
        return self._row_to_task(row)
    
    def get_pending_tasks(self, user_id: Optional[str] = None,
                          task_type: Optional[str] = None) -> List[TaskRecord]:
        """获取待审批任务"""
        with self._get_db() as conn:
            sql = "SELECT * FROM human_tasks WHERE status = 'pending'"
            params = []
            if task_type:
                sql += " AND task_type = ?"
                params.append(task_type)
            sql += " ORDER BY created_at DESC"
            
            rows = conn.execute(sql, params).fetchall()
            return [self._row_to_task(r) for r in rows]
    
    def check_timeout_tasks(self) -> List[TaskRecord]:
        """检查并处理超时任务"""
        now = datetime.now().isoformat()
        
        with self._get_db() as conn:
            rows = conn.execute(
                """SELECT * FROM human_tasks 
                   WHERE status = 'pending' AND expires_at < ?""",
                (now,)
            ).fetchall()
            
            expired_tasks = []
            for row in rows:
                conn.execute(
                    "UPDATE human_tasks SET status = 'expired' WHERE id = ?",
                    (row["id"],)
                )
                expired_tasks.append(self._row_to_task(row))
            
            conn.commit()
            return expired_tasks
    
    def _row_to_task(self, row) -> TaskRecord:
        """数据库行转 TaskRecord"""
        return TaskRecord(
            task_id=row["id"],
            task_type=TaskType(row["task_type"]),
            status=TaskStatus(row["status"]),
            decision_id=row["decision_id"],
            exchange_id=row["exchange_id"],
            title=row["title"],
            description=row["description"],
            suggested_action=row["suggested_action"],
            suggested_params=json.loads(row["suggested_params"] or "{}"),
            risk_level=row["risk_level"],
            created_at=datetime.fromisoformat(row["created_at"]),
            expires_at=datetime.fromisoformat(row["expires_at"]),
            resolved_at=datetime.fromisoformat(row["resolved_at"]) if row["resolved_at"] else None,
            resolved_by=row["resolved_by"],
            resolution_note=row["resolution_note"],
            final_params=json.loads(row["final_params"]) if row["final_params"] else None,
            execution_result=json.loads(row["execution_result"]) if row["execution_result"] else None
        )
    
    def _task_to_dict(self, task: TaskRecord) -> Dict:
        """TaskRecord 转字典"""
        return {
            "task_id": task.task_id,
            "task_type": task.task_type.value,
            "status": task.status.value,
            "exchange_id": task.exchange_id,
            "title": task.title,
            "risk_level": task.risk_level,
            "created_at": task.created_at.isoformat(),
            "expires_at": task.expires_at.isoformat(),
            "suggested_action": task.suggested_action,
        }
```

### 6.3 质量感知引擎扩展实现

```python
# platform/intelligence/quality_perception.py

import json
import uuid
import logging
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum

# 复用现有质量引擎
from storage.quality_engine import QualityEngine as BaseQualityEngine

logger = logging.getLogger('QualityPerceptionEngine')

class QualityLayer(Enum):
    PRE_CRAWL = "pre_crawl"
    IN_PROGRESS = "in_progress"
    POST_CRAWL = "post_crawl"

class QualityVerdict(Enum):
    PASS = "pass"
    WARNING = "warning"
    FAIL = "fail"
    BLOCK = "block"

@dataclass
class PreCrawlAssessment:
    assessment_id: str
    exchange_id: str
    target_count: int
    technical_feasibility: float
    expected_quality: float
    expected_freshness: float
    risk_level: str
    risk_factors: List[str]
    recommendation: str
    confidence: float
    estimated_duration: int
    estimated_items: int
    created_at: datetime

@dataclass
class InProgressSnapshot:
    snapshot_id: str
    job_id: str
    exchange_id: str
    elapsed_seconds: int
    items_processed: int
    items_success: int
    items_failed: int
    avg_response_time: float
    error_rate: float
    current_speed: float
    anomalies: List[Dict]
    adaptive_action: Optional[str]
    captured_at: datetime

@dataclass
class PostCrawlVerification:
    verification_id: str
    job_id: str
    exchange_id: str
    total_items: int
    new_items: int
    updated_items: int
    unchanged_items: int
    deleted_items: int
    field_completeness_score: float
    price_consistency_score: float
    source_freshness_score: float
    overall_score: float
    price_changes: List[Dict]
    content_changes: List[Dict]
    verdict: QualityVerdict
    flags: List[str]
    recommendations: List[str]
    verified_at: datetime


class QualityPerceptionEngine(BaseQualityEngine):
    """
    质量感知引擎（在现有 QualityEngine 上扩展三层感知）
    
    继承现有功能：
    - score_field_completeness()
    - score_price_consistency()
    - score_source_freshness()
    - score_overall()
    - scan_dataset()
    - scan_all_datasets()
    
    新增功能：
    - 爬前评估 (Pre-Crawl Assessment)
    - 爬中监控 (In-Progress Monitoring)
    - 爬后验证 (Post-Crawl Verification)
    """
    
    def __init__(self, db_path: str):
        super().__init__(db_path)
        self.monitors = {}  # 活跃的监控器
    
    # ==================== Layer 1: 爬前评估 ====================
    
    def assess_pre_crawl(self, exchange_id: str,
                         target_product_ids: Optional[List[str]] = None) -> PreCrawlAssessment:
        """
        爬前质量评估
        
        评估维度：
        1. 技术可行性：交易所可用性、历史成功率
        2. 预期质量：基于历史质量评分预测
        3. 预期新鲜度：数据更新频率
        4. 风险因素：反爬、结构变化、网络稳定性
        """
        with self._get_db() as conn:
            # 1. 技术可行性评估
            tech_score = self._assess_technical_feasibility(conn, exchange_id)
            
            # 2. 预期质量
            expected_quality = self._predict_quality(conn, exchange_id)
            
            # 3. 预期新鲜度
            expected_freshness = self._predict_freshness(conn, exchange_id)
            
            # 4. 风险因素
            risk_factors = self._collect_risk_factors(conn, exchange_id)
            
            # 5. 风险等级
            risk_level = self._calculate_risk_level(risk_factors)
            
            # 6. 推荐
            recommendation = self._generate_recommendation(
                tech_score, expected_quality, risk_level
            )
            
            # 7. 预估
            estimated_items = self._estimate_items(conn, exchange_id)
            estimated_duration = self._estimate_duration(estimated_items, risk_level)
        
        assessment = PreCrawlAssessment(
            assessment_id=f"assess-{uuid.uuid4().hex[:12]}",
            exchange_id=exchange_id,
            target_count=len(target_product_ids) if target_product_ids else 0,
            technical_feasibility=tech_score,
            expected_quality=expected_quality,
            expected_freshness=expected_freshness,
            risk_level=risk_level,
            risk_factors=risk_factors,
            recommendation=recommendation,
            confidence=0.7 + (tech_score / 1000),  # 基于可行性调整置信度
            estimated_duration=estimated_duration,
            estimated_items=estimated_items,
            created_at=datetime.now()
        )
        
        # 保存评估记录
        self._save_pre_assessment(assessment)
        
        return assessment
    
    def _assess_technical_feasibility(self, conn, exchange_id: str) -> float:
        """评估技术可行性 (0-100)"""
        # 基于历史成功率
        success_rate = conn.execute(
            """SELECT 
                CAST(SUM(CASE WHEN status = 'success' THEN 1 ELSE 0 END) AS FLOAT) / 
                CAST(COUNT(*) AS FLOAT) * 100
               FROM crawl_logs 
               WHERE exchange_id = ? AND finished_at >= datetime('now', '-30 days')""",
            (exchange_id,)
        ).fetchone()[0] or 50
        
        # 基于最近响应时间
        avg_response = conn.execute(
            """SELECT AVG(
                (julianday(finished_at) - julianday(started_at)) * 24 * 60 * 60
               ) FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'success'
               AND finished_at >= datetime('now', '-7 days')""",
            (exchange_id,)
        ).fetchone()[0] or 60
        
        # 响应时间评分（越短越好）
        response_score = max(0, 100 - (avg_response / 10))
        
        return round((success_rate * 0.6 + response_score * 0.4), 2)
    
    def _predict_quality(self, conn, exchange_id: str) -> float:
        """预测预期质量评分"""
        row = conn.execute(
            """SELECT AVG(overall_score) as avg_score
               FROM dataset_quality q
               JOIN datasets d ON q.dataset_id = d.id
               WHERE d.exchange_id = ?""",
            (exchange_id,)
        ).fetchone()
        
        return round(row["avg_score"] or 70, 2)
    
    def _predict_freshness(self, conn, exchange_id: str) -> float:
        """预测预期新鲜度评分"""
        row = conn.execute(
            """SELECT MAX(captured_at) as latest FROM datasets
               WHERE exchange_id = ?""",
            (exchange_id,)
        ).fetchone()
        
        if not row or not row["latest"]:
            return 50
        
        latest = datetime.fromisoformat(row["latest"].replace("Z", "+00:00"))
        days = (datetime.now() - latest).days
        
        if days < 7:
            return 100
        elif days < 30:
            return 90
        elif days < 90:
            return 75
        elif days < 180:
            return 60
        else:
            return 40
    
    def _collect_risk_factors(self, conn, exchange_id: str) -> List[str]:
        """收集风险因素"""
        factors = []
        
        # 检查最近失败
        recent_failures = conn.execute(
            """SELECT COUNT(*) FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'failed'
               AND finished_at >= datetime('now', '-7 days')""",
            (exchange_id,)
        ).fetchone()[0]
        
        if recent_failures > 0:
            factors.append(f"最近7天失败 {recent_failures} 次")
        
        # 检查反爬关键词
        anti_detect = conn.execute(
            """SELECT error_msg FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'failed'
               AND finished_at >= datetime('now', '-3 days')""",
            (exchange_id,)
        ).fetchall()
        
        anti_keywords = ["captcha", "403", "blocked", "验证", "限制"]
        for row in anti_detect:
            if row["error_msg"] and any(kw in row["error_msg"] for kw in anti_keywords):
                factors.append("检测到反爬机制")
                break
        
        # 检查数据量异常
        recent_items = conn.execute(
            """SELECT items_count FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'success'
               ORDER BY finished_at DESC LIMIT 5""",
            (exchange_id,)
        ).fetchall()
        
        if len(recent_items) >= 2:
            counts = [r["items_count"] for r in recent_items]
            avg_count = sum(counts) / len(counts)
            if avg_count == 0:
                factors.append("最近爬取数据量为0，可能页面结构变化")
        
        return factors
    
    def _calculate_risk_level(self, risk_factors: List[str]) -> str:
        """计算风险等级"""
        if len(risk_factors) >= 3 or any("反爬" in f for f in risk_factors):
            return "high"
        elif len(risk_factors) >= 1:
            return "medium"
        return "low"
    
    def _generate_recommendation(self, tech_score: float, expected_quality: float,
                                  risk_level: str) -> str:
        """生成推荐"""
        if tech_score < 50 or expected_quality < 50:
            return "abort"
        elif risk_level == "high":
            return "delay"
        elif risk_level == "medium":
            return "caution"
        return "proceed"
    
    def _estimate_items(self, conn, exchange_id: str) -> int:
        """预估数据量"""
        row = conn.execute(
            """SELECT AVG(items_count) as avg_items FROM crawl_logs
               WHERE exchange_id = ? AND status = 'success'
               AND finished_at >= datetime('now', '-30 days')""",
            (exchange_id,)
        ).fetchone()
        
        return int(row["avg_items"] or 50)
    
    def _estimate_duration(self, estimated_items: int, risk_level: str) -> int:
        """预估耗时（秒）"""
        base_time = estimated_items * 2  # 每条2秒
        if risk_level == "high":
            base_time *= 2  # 高风险需要更慢
        elif risk_level == "medium":
            base_time *= 1.5
        return int(base_time)
    
    def _save_pre_assessment(self, assessment: PreCrawlAssessment):
        """保存爬前评估"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO pre_crawl_assessments
                   (id, exchange_id, target_count, technical_feasibility,
                    expected_quality, expected_freshness, risk_level,
                    risk_factors, recommendation, confidence,
                    estimated_duration, estimated_items, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    assessment.assessment_id, assessment.exchange_id,
                    assessment.target_count, assessment.technical_feasibility,
                    assessment.expected_quality, assessment.expected_freshness,
                    assessment.risk_level,
                    json.dumps(assessment.risk_factors, ensure_ascii=False),
                    assessment.recommendation, assessment.confidence,
                    assessment.estimated_duration, assessment.estimated_items,
                    assessment.created_at.isoformat()
                )
            )
            conn.commit()
    
    # ==================== Layer 2: 爬中监控 ====================
    
    def start_monitoring(self, job_id: str, exchange_id: str) -> str:
        """启动爬中监控"""
        monitor_id = f"mon-{job_id}"
        self.monitors[monitor_id] = {
            "job_id": job_id,
            "exchange_id": exchange_id,
            "start_time": datetime.now(),
            "snapshots": []
        }
        return monitor_id
    
    def report_snapshot(self, monitor_id: str, items_processed: int,
                        items_success: int, items_failed: int,
                        avg_response_time: float) -> Dict:
        """报告监控快照"""
        if monitor_id not in self.monitors:
            return {"error": "Monitor not found"}
        
        monitor = self.monitors[monitor_id]
        elapsed = (datetime.now() - monitor["start_time"]).total_seconds()
        
        total = items_processed
        error_rate = items_failed / total if total > 0 else 0
        current_speed = items_success / (elapsed / 60) if elapsed > 0 else 0
        
        # 异常检测
        anomalies = []
        adaptive_actions = []
        
        # 检测1: 错误率过高
        if error_rate > 0.5:
            anomalies.append({
                "type": "high_error_rate",
                "severity": "critical",
                "message": f"错误率 {error_rate:.0%} 过高"
            })
            adaptive_actions.append("reduce_concurrency")
            adaptive_actions.append("increase_timeout")
        
        # 检测2: 响应时间过长
        if avg_response_time > 10000:  # 10秒
            anomalies.append({
                "type": "slow_response",
                "severity": "warning",
                "message": f"平均响应时间 {avg_response_time:.0f}ms 过长"
            })
            adaptive_actions.append("reduce_speed")
        
        # 检测3: 速度异常下降
        if len(monitor["snapshots"]) > 0:
            prev_speed = monitor["snapshots"][-1].get("current_speed", 0)
            if prev_speed > 0 and current_speed < prev_speed * 0.5:
                anomalies.append({
                    "type": "speed_drop",
                    "severity": "warning",
                    "message": f"速度从 {prev_speed:.1f} 降至 {current_speed:.1f}"
                })
                adaptive_actions.append("check_anti_detect")
        
        snapshot = InProgressSnapshot(
            snapshot_id=f"snap-{uuid.uuid4().hex[:8]}",
            job_id=monitor["job_id"],
            exchange_id=monitor["exchange_id"],
            elapsed_seconds=int(elapsed),
            items_processed=items_processed,
            items_success=items_success,
            items_failed=items_failed,
            avg_response_time=avg_response_time,
            error_rate=error_rate,
            current_speed=current_speed,
            anomalies=anomalies,
            adaptive_action=",".join(adaptive_actions) if adaptive_actions else None,
            captured_at=datetime.now()
        )
        
        monitor["snapshots"].append({
            "elapsed_seconds": snapshot.elapsed_seconds,
            "current_speed": snapshot.current_speed,
            "error_rate": snapshot.error_rate
        })
        
        # 保存到数据库
        self._save_snapshot(snapshot)
        
        return {
            "anomalies_detected": anomalies,
            "adaptive_actions": adaptive_actions,
            "suggested_action": self._suggest_adaptive_action(anomalies)
        }
    
    def _suggest_adaptive_action(self, anomalies: List[Dict]) -> Optional[str]:
        """建议自适应动作"""
        if not anomalies:
            return None
        
        severities = [a["severity"] for a in anomalies]
        if "critical" in severities:
            return "pause_and_alert"
        elif "warning" in severities:
            return "slow_down"
        return "monitor_closely"
    
    def _save_snapshot(self, snapshot: InProgressSnapshot):
        """保存监控快照"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO crawl_monitor_snapshots
                   (id, job_id, exchange_id, elapsed_seconds, items_processed,
                    items_success, items_failed, avg_response_time, error_rate,
                    current_speed, anomalies, adaptive_action, captured_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    snapshot.snapshot_id, snapshot.job_id, snapshot.exchange_id,
                    snapshot.elapsed_seconds, snapshot.items_processed,
                    snapshot.items_success, snapshot.items_failed,
                    snapshot.avg_response_time, snapshot.error_rate,
                    snapshot.current_speed,
                    json.dumps(snapshot.anomalies, ensure_ascii=False),
                    snapshot.adaptive_action,
                    snapshot.captured_at.isoformat()
                )
            )
            conn.commit()
    
    # ==================== Layer 3: 爬后验证 ====================
    
    def verify_post_crawl(self, job_id: str, 
                          crawl_result: Dict) -> PostCrawlVerification:
        """
        爬后质量验证
        
        验证维度：
        1. 基础质量评分（复用现有引擎）
        2. 增量分析（新增/更新/删除）
        3. 价格变动检测
        4. 内容变化检测
        """
        exchange_id = crawl_result["exchange_id"]
        
        # 1. 基础质量评分
        quality_results = self.scan_all_datasets(exchange_id=exchange_id)
        avg_score = sum(r["overall_score"] for r in quality_results) / len(quality_results) if quality_results else 0
        
        # 2. 增量分析
        total_items = crawl_result.get("items", 0)
        new_items = 0
        updated_items = 0
        unchanged_items = 0
        
        # 3. 价格变动检测
        price_changes = self._detect_price_changes(exchange_id, crawl_result)
        
        # 4. 内容变化检测
        content_changes = self._detect_content_changes(exchange_id, crawl_result)
        
        # 5. 生成验证结论
        flags = []
        recommendations = []
        
        if avg_score < 60:
            flags.append(f"平均质量分 {avg_score:.0f} 低于及格线")
            recommendations.append("检查数据解析逻辑，确认字段映射正确")
        
        if len(price_changes) > 0:
            flags.append(f"检测到 {len(price_changes)} 条价格变动")
            recommendations.append("审核价格变动合理性")
        
        # 确定结论
        if avg_score < 50 or len(flags) >= 3:
            verdict = QualityVerdict.FAIL
        elif avg_score < 70 or len(flags) >= 1:
            verdict = QualityVerdict.WARNING
        else:
            verdict = QualityVerdict.PASS
        
        # 计算各维度平均分
        fc_scores = [r["field_completeness_score"] for r in quality_results]
        pc_scores = [r["price_consistency_score"] for r in quality_results]
        sf_scores = [r["source_freshness_score"] for r in quality_results]
        
        verification = PostCrawlVerification(
            verification_id=f"verify-{uuid.uuid4().hex[:12]}",
            job_id=job_id,
            exchange_id=exchange_id,
            total_items=total_items,
            new_items=new_items,
            updated_items=updated_items,
            unchanged_items=unchanged_items,
            deleted_items=0,
            field_completeness_score=round(sum(fc_scores)/len(fc_scores), 2) if fc_scores else 0,
            price_consistency_score=round(sum(pc_scores)/len(pc_scores), 2) if pc_scores else 0,
            source_freshness_score=round(sum(sf_scores)/len(sf_scores), 2) if sf_scores else 0,
            overall_score=round(avg_score, 2),
            price_changes=price_changes,
            content_changes=content_changes,
            verdict=verdict,
            flags=flags,
            recommendations=recommendations,
            verified_at=datetime.now()
        )
        
        self._save_verification(verification)
        
        return verification
    
    def _detect_price_changes(self, exchange_id: str, crawl_result: Dict) -> List[Dict]:
        """检测价格变动"""
        # 复用现有 price_consistency 逻辑
        changes = []
        with self._get_db() as conn:
            for item in crawl_result.get("items", []):
                product_id = item.get("product_id")
                if not product_id:
                    continue
                
                prev = conn.execute(
                    """SELECT price_value, price_raw FROM datasets
                       WHERE exchange_id = ? AND product_id = ?
                       ORDER BY captured_at DESC LIMIT 1 OFFSET 1""",
                    (exchange_id, product_id)
                ).fetchone()
                
                current_price = item.get("price_value")
                if prev and current_price and prev["price_value"]:
                    change = abs(current_price - prev["price_value"]) / prev["price_value"]
                    if change > 0.2:  # 20% 变动阈值
                        changes.append({
                            "product_id": product_id,
                            "title": item.get("title", ""),
                            "previous": prev["price_value"],
                            "current": current_price,
                            "change_ratio": round(change, 2)
                        })
        
        return changes
    
    def _detect_content_changes(self, exchange_id: str, crawl_result: Dict) -> List[Dict]:
        """检测内容变化"""
        changes = []
        # TODO: 实现内容哈希对比
        return changes
    
    def _save_verification(self, verification: PostCrawlVerification):
        """保存验证记录"""
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO post_crawl_verifications
                   (id, job_id, exchange_id, total_items, new_items, updated_items,
                    unchanged_items, deleted_items, field_completeness_score,
                    price_consistency_score, source_freshness_score, overall_score,
                    price_changes, content_changes, verdict, flags, recommendations,
                    verified_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    verification.verification_id, verification.job_id,
                    verification.exchange_id, verification.total_items,
                    verification.new_items, verification.updated_items,
                    verification.unchanged_items, verification.deleted_items,
                    verification.field_completeness_score,
                    verification.price_consistency_score,
                    verification.source_freshness_score,
                    verification.overall_score,
                    json.dumps(verification.price_changes, ensure_ascii=False),
                    json.dumps(verification.content_changes, ensure_ascii=False),
                    verification.verdict.value,
                    json.dumps(verification.flags, ensure_ascii=False),
                    json.dumps(verification.recommendations, ensure_ascii=False),
                    verification.verified_at.isoformat()
                )
            )
            conn.commit()
```

### 6.4 策略学习引擎核心实现

```python
# platform/intelligence/learning_engine.py

import json
import uuid
import logging
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum

logger = logging.getLogger('LearningEngine')

class EventType(Enum):
    DECISION_MADE = "decision_made"
    TASK_APPROVED = "task_approved"
    TASK_REJECTED = "task_rejected"
    CRAWL_SUCCESS = "crawl_success"
    CRAWL_FAILED = "crawl_failed"
    QUALITY_SCORED = "quality_scored"
    ANOMALY_DETECTED = "anomaly_detected"
    ADAPTIVE_ACTION = "adaptive_action"

class PatternType(Enum):
    SUCCESS = "success"
    FAILURE = "failure"
    ANOMALY = "anomaly"
    OPTIMIZATION = "optimization"


class LearningEngine:
    """
    策略学习引擎
    
    核心职责：
    1. 记录结构化学习事件
    2. 分析成功/失败模式
    3. 生成策略优化建议
    4. 支持A/B测试
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def record_event(self, event_type: EventType, exchange_id: str,
                     context: Dict, outcome: Dict,
                     quality_score: Optional[float] = None,
                     human_feedback: Optional[str] = None) -> str:
        """
        记录学习事件
        
        使用示例：
        ```python
        engine.record_event(
            event_type=EventType.CRAWL_SUCCESS,
            exchange_id="hzdex",
            context={"tactic": "adaptive_slow", "concurrency": 2},
            outcome={"items": 120, "duration": 900, "errors": 0},
            quality_score=85.5
        )
        ```
        """
        event_id = f"evt-{uuid.uuid4().hex[:12]}"
        
        with self._get_db() as conn:
            conn.execute(
                """INSERT INTO learning_events
                   (id, event_type, exchange_id, context, outcome,
                    quality_score, human_feedback, created_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event_id, event_type.value, exchange_id,
                    json.dumps(context, ensure_ascii=False),
                    json.dumps(outcome, ensure_ascii=False),
                    quality_score,
                    human_feedback,
                    datetime.now().isoformat()
                )
            )
            conn.commit()
        
        logger.info(f"Learning event recorded: {event_id} ({event_type.value})")
        return event_id
    
    def analyze_patterns(self, exchange_id: Optional[str] = None,
                         pattern_type: Optional[PatternType] = None,
                         min_occurrences: int = 3) -> List[Dict]:
        """
        分析策略模式
        
        识别成功模式示例：
        - "hzdex + 工作日白天 + 降速策略 = 100% 成功率"
        - "反爬检测后 + 立即切换代理 = 95% 恢复率"
        """
        with self._get_db() as conn:
            sql = """SELECT event_type, exchange_id, context, outcome, 
                            quality_score, COUNT(*) as cnt,
                            AVG(quality_score) as avg_quality
                     FROM learning_events
                     WHERE 1=1"""
            params = []
            
            if exchange_id:
                sql += " AND exchange_id = ?"
                params.append(exchange_id)
            
            if pattern_type == PatternType.SUCCESS:
                sql += " AND outcome LIKE '%success%'"
            elif pattern_type == PatternType.FAILURE:
                sql += " AND outcome LIKE '%failed%'"
            
            sql += """ GROUP BY event_type, exchange_id, context
                       HAVING cnt >= ?
                       ORDER BY cnt DESC, avg_quality DESC"""
            params.append(min_occurrences)
            
            rows = conn.execute(sql, params).fetchall()
        
        patterns = []
        for row in rows:
            context = json.loads(row["context"])
            outcome = json.loads(row["outcome"])
            
            # 计算成功率
            success_count = conn.execute(
                """SELECT COUNT(*) FROM learning_events
                   WHERE exchange_id = ? AND context = ?
                   AND outcome LIKE '%success%'""",
                (row["exchange_id"], row["context"])
            ).fetchone()[0]
            
            success_rate = success_count / row["cnt"] if row["cnt"] > 0 else 0
            
            patterns.append({
                "pattern_id": f"pattern-{uuid.uuid4().hex[:8]}",
                "pattern_type": pattern_type.value if pattern_type else "mixed",
                "exchange_id": row["exchange_id"],
                "context": context,
                "occurrence_count": row["cnt"],
                "success_rate": round(success_rate, 2),
                "avg_quality_score": round(row["avg_quality"] or 0, 2),
                "description": self._generate_pattern_description(context, outcome)
            })
        
        return patterns
    
    def _generate_pattern_description(self, context: Dict, outcome: Dict) -> str:
        """生成模式描述"""
        parts = []
        if "tactic" in context:
            parts.append(f"使用 {context['tactic']} 策略")
        if "concurrency" in context:
            parts.append(f"并发数 {context['concurrency']}")
        if "items" in outcome:
            parts.append(f"成功获取 {outcome['items']} 条数据")
        
        return "，".join(parts) if parts else "未知模式"
    
    def get_recommendations(self, exchange_id: str, 
                            current_context: Dict) -> List[Dict]:
        """
        基于历史模式获取策略建议
        
        返回排序的建议列表，包含置信度
        """
        # 获取该交易所的历史成功模式
        patterns = self.analyze_patterns(
            exchange_id=exchange_id,
            pattern_type=PatternType.SUCCESS,
            min_occurrences=2
        )
        
        recommendations = []
        for pattern in patterns:
            # 计算与当前上下文的相似度（简化实现）
            similarity = self._calculate_similarity(
                current_context, pattern["context"]
            )
            
            if similarity > 0.5:  # 相似度阈值
                confidence = similarity * pattern["success_rate"]
                recommendations.append({
                    "action": "apply_pattern",
                    "pattern_id": pattern["pattern_id"],
                    "confidence": round(confidence, 2),
                    "reasoning": f"历史成功率 {pattern['success_rate']:.0%}，"
                                 f"平均质量 {pattern['avg_quality_score']:.0f} 分",
                    "suggested_params": pattern["context"]
                })
        
        # 按置信度排序
        recommendations.sort(key=lambda x: x["confidence"], reverse=True)
        return recommendations[:5]  # 返回前5个建议
    
    def _calculate_similarity(self, context_a: Dict, context_b: Dict) -> float:
        """计算上下文相似度（简化Jaccard）"""
        keys_a = set(context_a.keys())
        keys_b = set(context_b.keys())
        
        if not keys_a or not keys_b:
            return 0
        
        intersection = keys_a & keys_b
        union = keys_a | keys_b
        
        return len(intersection) / len(union) if union else 0
    
    def optimize_policy(self, policy_id: str,
                        target_metric: str = "success_rate") -> Dict:
        """
        优化策略参数
        
        基于历史数据，自动调整策略参数以优化目标指标
        """
        with self._get_db() as conn:
            # 获取策略关联的历史事件
            events = conn.execute(
                """SELECT * FROM learning_events
                   WHERE context LIKE ?
                   ORDER BY created_at DESC LIMIT 100""",
                (f'%"policy_id":"{policy_id}"%',)
            ).fetchall()
        
        if len(events) < 10:
            return {
                "policy_id": policy_id,
                "status": "insufficient_data",
                "message": "需要至少10条历史记录才能优化"
            }
        
        # 分析参数与结果的关系
        param_performance = {}
        for event in events:
            context = json.loads(event["context"])
            outcome = json.loads(event["outcome"])
            
            for param, value in context.items():
                if param not in param_performance:
                    param_performance[param] = []
                param_performance[param].append({
                    "value": value,
                    "success": "success" in str(outcome).lower(),
                    "quality": event["quality_score"] or 0
                })
        
        # 找出最优参数组合
        optimizations = {}
        for param, records in param_performance.items():
            if len(records) < 5:
                continue
            
            # 按值分组统计
            value_groups = {}
            for r in records:
                val = r["value"]
                if val not in value_groups:
                    value_groups[val] = []
                value_groups[val].append(r)
            
            # 找出成功率最高的值
            best_value = None
            best_score = 0
            for val, group in value_groups.items():
                if len(group) < 3:
                    continue
                success_rate = sum(1 for r in group if r["success"]) / len(group)
                avg_quality = sum(r["quality"] for r in group) / len(group)
                score = success_rate * 0.6 + (avg_quality / 100) * 0.4
                
                if score > best_score:
                    best_score = score
                    best_value = val
            
            if best_value is not None:
                optimizations[param] = {
                    "current_best": best_value,
                    "confidence": round(best_score, 2)
                }
        
        return {
            "policy_id": policy_id,
            "status": "optimized",
            "optimizations": optimizations,
            "based_on_events": len(events)
        }
    
    def start_ab_test(self, policy_a_id: str, policy_b_id: str,
                      duration_days: int = 7) -> str:
        """启动A/B测试"""
        test_id = f"abtest-{uuid.uuid4().hex[:12]}"
        
        # 标记策略为A/B测试模式
        with self._get_db() as conn:
            conn.execute(
                """UPDATE strategy_policies
                   SET ab_test_group = ?
                   WHERE id IN (?, ?)""",
                (test_id, policy_a_id, policy_b_id)
            )
            conn.commit()
        
        logger.info(f"A/B test started: {test_id} ({policy_a_id} vs {policy_b_id})")
        return test_id
    
    def get_ab_test_result(self, test_id: str) -> Dict:
        """获取A/B测试结果"""
        with self._get_db() as conn:
            # 获取测试组策略
            policies = conn.execute(
                "SELECT * FROM strategy_policies WHERE ab_test_group = ?",
                (test_id,)
            ).fetchall()
            
            if len(policies) != 2:
                return {"error": "Test not found or invalid"}
            
            # 统计各策略的表现
            results = []
            for policy in policies:
                events = conn.execute(
                    """SELECT * FROM learning_events
                       WHERE context LIKE ?
                       AND created_at >= datetime('now', '-7 days')""",
                    (f'%"policy_id":"{policy["id"]}"%',)
                ).fetchall()
                
                successes = sum(1 for e in events 
                              if "success" in str(json.loads(e["outcome"])).lower())
                avg_quality = sum(e["quality_score"] or 0 for e in events) / len(events) if events else 0
                
                results.append({
                    "policy_id": policy["id"],
                    "policy_name": policy["policy_name"],
                    "total_events": len(events),
                    "successes": successes,
                    "success_rate": round(successes / len(events), 2) if events else 0,
                    "avg_quality": round(avg_quality, 2)
                })
            
            # 判断优胜者
            winner = None
            if len(results) == 2:
                a, b = results
                a_score = a["success_rate"] * 0.6 + (a["avg_quality"] / 100) * 0.4
                b_score = b["success_rate"] * 0.6 + (b["avg_quality"] / 100) * 0.4
                winner = a["policy_id"] if a_score > b_score else b["policy_id"]
            
            return {
                "test_id": test_id,
                "results": results,
                "winner": winner,
                "recommendation": f"建议使用策略 {winner}" if winner else "数据不足"
            }
```

---

## 七、与现有系统的集成

### 7.1 集成架构

```
现有系统                    新增模块
─────────                   ────────

scheduler.py                platform/intelligence/
├── DataExchangeScheduler   ├── DecisionEngine
│   ├── list_exchanges()    │   ├── evaluate_exchange()
│   ├── check_freshness()   │   ├── make_decision()
│   ├── run_crawl_job()     │   └── batch_decide()
│   └── run_quality_scan()  │
│                           ├── HumanInLoopEngine
app.py                      │   ├── create_task()
├── trigger_crawl()         │   ├── approve_task()
├── batch_crawl()           │   └── reject_task()
├── discover_products()     │
│                           ├── QualityPerceptionEngine
storage/quality_engine.py   │   ├── assess_pre_crawl()
├── QualityEngine           │   ├── report_snapshot()
│   ├── score_overall()    │   └── verify_post_crawl()
│   └── scan_dataset()      │
│                           └── LearningEngine
scraper/base.py             │   ├── record_event()
├── BaseScraper             │   ├── analyze_patterns()
│   ├── list_products()     │   └── get_recommendations()
│   └── get_product_detail()│
└── DatasetItem             └── 统一数据资产层
                                ├── CrawlDecision
                                ├── TaskRecord
                                └── QualityAssessment
```

### 7.2 集成点说明

| 现有模块 | 集成方式 | 新增调用 |
|---------|---------|---------|
| `scheduler.py` | 扩展调度逻辑 | 调度前调用 `DecisionEngine.evaluate_exchange()` 和 `HumanInLoopEngine.create_task()` |
| `app.py` | 新增 API 路由 | 新增 `/api/decision/*`、`/api/human-in-loop/*`、`/api/quality/assess/*` |
| `quality_engine.py` | 继承扩展 | `QualityPerceptionEngine` 继承 `QualityEngine`，新增三层感知方法 |
| `scraper/base.py` | 埋点上报 | 爬取过程中调用 `QualityPerceptionEngine.report_snapshot()` |

### 7.3 迁移路径

```
Phase 1: 并行运行（1-2周）
  ├─ 现有调度器继续运行
  ├─ 新增决策引擎记录日志但不拦截
  └─ 人工对比决策质量

Phase 2: 渐进接管（2-4周）
  ├─ 低风险决策自动执行
  ├─ 高风险决策需要审批
  └─ 人工逐步减少介入

Phase 3: 全面智能（4周后）
  ├─ 决策引擎主导调度
  ├─ 人机协同处理异常
  └─ 策略学习持续优化
```

---

## 八、部署与运维

### 8.1 服务架构

```
┌─────────────────────────────────────────────────────────────┐
│                     Docker Compose                            │
│                                                             │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  FastAPI    │  │  Scheduler  │  │  Monitor    │         │
│  │  Server     │  │  Worker     │  │  Service    │         │
│  │  (app.py)   │  │  (APSched)  │  │  (Metrics)  │         │
│  └──────┬──────┘  └──────┬──────┘  └──────┬──────┘         │
│         │                │                │                │
│         └────────────────┴────────────────┘                │
│                          │                                  │
│                    ┌─────┴─────┐                           │
│                    │  SQLite   │                           │
│                    │  Database │                           │
│                    └───────────┘                           │
│                                                             │
│  新增服务:                                                  │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐         │
│  │  Decision   │  │  Human-in-  │  │  Learning   │         │
│  │  Service    │  │  Loop Svc   │  │  Service    │         │
│  │  (决策引擎)  │  │  (审批服务)  │  │  (学习服务)  │         │
│  └─────────────┘  └─────────────┘  └─────────────┘         │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 8.2 关键配置

```yaml
# platform/config/intelligence.yaml

decision_engine:
  freshness_threshold_days: 7
  min_expected_quality: 60
  max_risk_for_auto: "medium"
  high_priority_boost: 10
  failure_rate_threshold: 0.3
  load_threshold: 0.8

human_in_loop:
  default_timeout_minutes: 60
  escalation_timeout_minutes: 30
  auto_approve_rules:
    - condition: "risk_level='low' AND expected_quality>=70"
      action: "auto_approve"
  require_approval_rules:
    - condition: "risk_level='high' OR expected_quality<60"
      action: "require_approval"
  notify_channels:
    - "websocket"
    - "email"

quality_perception:
  pre_crawl:
    min_technical_feasibility: 50
    min_expected_quality: 50
  in_progress:
    snapshot_interval_seconds: 30
    error_rate_threshold: 0.5
    response_time_threshold_ms: 10000
  post_crawl:
    pass_threshold: 70
    warning_threshold: 50

learning_engine:
  min_events_for_pattern: 5
  pattern_lookback_days: 30
  ab_test_min_duration_days: 3
  optimization_interval_hours: 24
```

---

## 九、总结

### 9.1 核心设计决策

| 决策点 | 选择 | 理由 |
|-------|------|------|
| 架构风格 | 分层微内核 | 四大引擎独立演进，通过事件驱动集成 |
| 人机协同模式 | 平台建议+人工确认 | 保留人的判断力，同时提升效率 |
| 质量感知 | 三层验证体系 | 覆盖爬取全生命周期，问题早发现早处理 |
| 策略学习 | 规则+统计双驱动 | 既有可解释性，又能发现隐性模式 |
| 数据存储 | SQLite + JSON | 与现有系统兼容，降低迁移成本 |

### 9.2 预期效果

| 指标 | 现有系统 | 目标系统 | 提升 |
|-----|---------|---------|------|
| 调度成功率 | 75% | 95% | +20% |
| 人工介入率 | 0%（无介入） | 15%（关键决策） | 质量提升 |
| 数据质量平均分 | 65 | 80 | +15分 |
| 反爬恢复时间 | 30min | 5min | -83% |
| 策略优化周期 | 手动 | 自动24h | 持续优化 |

### 9.3 后续演进方向

1. **机器学习增强**：用轻量级模型替代部分规则判断
2. **多智能体协作**：不同交易所配置专属策略代理
3. **预测性维护**：预测交易所结构变化，提前调整策略
4. **联邦学习**：跨部署实例共享学习成果（脱敏）

---

> **文档结束**  
> 本架构方案基于现有代码（`scheduler.py`、`app.py`、`quality_engine.py`）设计，确保平滑集成与渐进演进。
