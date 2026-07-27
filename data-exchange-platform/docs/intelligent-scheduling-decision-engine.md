# 智能调度决策引擎 (Intelligent Scheduling Decision Engine, ISDE)

## 架构设计文档 v1.0

**文档编号**: ISDE-ARCH-001  
**版本**: 1.0  
**状态**: 草案 → 评审  
**作者**: 数据资产定价平台架构组  
**适用范围**: 数据交易所聚合平台 (Data Exchange Platform, DXP)

---

## 目录

1. [概述](#1-概述)
2. [架构总览](#2-架构总览)
3. [核心模块设计](#3-核心模块设计)
4. [数据流设计](#4-数据流设计)
5. [API 设计](#5-api-设计)
6. [状态机设计](#6-状态机设计)
7. [前端交互设计](#7-前端交互设计)
8. [数据模型与存储](#8-数据模型与存储)
9. [策略学习机制](#9-策略学习机制)
10. [部署与运维](#10-部署与运维)
11. [附录](#11-附录)

---

## 1. 概述

### 1.1 设计背景

现有数据交易所聚合平台（`scheduler.py`）采用**定时轮询**模式：固定间隔检查所有交易所状态，对 "stale" 或 "never_crawled" 的交易所执行统一爬取。这种模式存在以下问题：

| 问题 | 影响 |
|------|------|
| **无差别调度** | 高价值交易所与低价值交易所同等频率爬取，浪费资源 |
| **缺乏预判** | 仅在数据变旧后才触发，无法预测交易所更新规律 |
| **无质量感知** | 爬取前不评估目标质量，爬取后不做验证 |
| **无学习机制** | 每次失败都从头再来，不积累成功/失败模式 |
| **无人机协同** | 所有操作自动执行，无人工确认环节 |

### 1.2 设计目标

将现有"定时爬虫"升级为 **"智能调度决策引擎"**，实现四大核心特征：

```
┌─────────────────────────────────────────────────────────────┐
│                    智能调度决策引擎 (ISDE)                    │
│                                                             │
│  ┌──────────────┐  ┌──────────────┐  ┌──────────────┐    │
│  │  智能决策    │  │  人机协同    │  │  质量感知    │    │
│  │  When/What/  │  │  平台建议    │  │  爬前评估    │    │
│  │  How to Crawl│  │  + 人工确认  │  │  + 爬后验证  │    │
│  └──────────────┘  └──────────────┘  └──────────────┘    │
│                                                             │
│  ┌──────────────────────────────────────────────────────┐  │
│  │                  策略学习                              │  │
│  │  记录成功/失败模式 → 优化决策模型 → 持续提升效率       │  │
│  └──────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

### 1.3 核心特征定义

| 特征 | 定义 | 关键能力 |
|------|------|----------|
| **智能决策** | 基于多维度信号动态决定何时爬、爬什么、怎么爬 | 优先级排序、时机预测、策略选择 |
| **人机协同** | 平台生成建议，人工确认或修正 | 建议卡片、审批流、置信度阈值 |
| **质量感知** | 爬取前评估目标价值，爬取后验证数据质量 | 预评估模型、质量评分、异常检测 |
| **策略学习** | 记录每次操作的上下文和结果，持续优化 | 特征向量、反馈回路、模型更新 |

### 1.4 与现有系统的关系

```
现有系统架构：
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  scheduler  │────▶│   scraper   │────▶│  storage    │
│  (定时轮询) │     │  (统一爬取) │     │  (质量引擎) │
└─────────────┘     └─────────────┘     └─────────────┘
       │                                        │
       └────────────────────────────────────────┘
                    (固定间隔，无反馈)

升级后架构：
┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   ISDE      │────▶│   scraper   │────▶│  storage    │
│(智能决策引擎)│     │ (策略化爬取)│     │  (质量引擎) │
└─────────────┘     └─────────────┘     └─────────────┘
       │                                        │
       └────────────────────────────────────────┘
              (决策反馈 ← 质量信号 ← 学习回路)
```

---

## 2. 架构总览

### 2.1 系统架构图（文字描述）

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              智能调度决策引擎 (ISDE)                          │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │                        决策协调层 (Decision Orchestrator)           │   │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐    │   │
│  │  │  时机决策  │  │  目标决策  │  │  策略决策  │  │  人机协同  │    │   │
│  │  │  (When)    │  │  (What)    │  │  (How)     │  │  (Confirm) │    │   │
│  │  └────────────┘  └────────────┘  └────────────┘  └────────────┘    │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│  ┌───────────────────────────┼─────────────────────────────────────────┐   │
│  │                           ▼                                         │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │                    智能分析层 (Intelligence Layer)             │   │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐           │   │   │
│  │  │  │  价值评估  │  │  时机预测  │  │  策略推荐  │           │   │   │
│  │  │  │  Engine    │  │  Engine    │  │  Engine    │           │   │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘           │   │   │
│  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐           │   │   │
│  │  │  │  质量预检  │  │  异常检测  │  │  模式识别  │           │   │   │
│  │  │  │  Engine    │  │  Engine    │  │  Engine    │           │   │   │
│  │  │  └────────────┘  └────────────┘  └────────────┘           │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                              │                                      │   │
│  │  ┌───────────────────────────┼─────────────────────────────────┐  │   │
│  │  │                           ▼                                 │  │   │
│  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │
│  │  │  │                策略学习层 (Learning Layer)             │  │  │   │
│  │  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐      │  │  │   │
│  │  │  │  │  特征存储  │  │  反馈收集  │  │  模型优化  │      │  │  │   │
│  │  │  │  │  Feature   │  │  Feedback  │  │  Optimizer │      │  │  │   │
│  │  │  │  │  Store     │  │  Collector │  │            │      │  │  │   │
│  │  │  │  └────────────┘  └────────────┘  └────────────┘      │  │  │   │
│  │  │  └─────────────────────────────────────────────────────┘  │  │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                              │                                      │   │
│  │  ┌───────────────────────────┼─────────────────────────────────┐  │   │
│  │  │                           ▼                                 │  │   │
│  │  │  ┌─────────────────────────────────────────────────────┐  │  │   │
│  │  │  │                执行层 (Execution Layer)                │  │  │   │
│  │  │  │  ┌────────────┐  ┌────────────┐  ┌────────────┐      │  │  │   │
│  │  │  │  │  任务队列  │  │  资源调度  │  │  执行器    │      │  │  │   │
│  │  │  │  │  Queue     │  │  Scheduler │  │  Executor  │      │  │  │   │
│  │  │  │  └────────────┘  └────────────┘  └────────────┘      │  │  │   │
│  │  │  └─────────────────────────────────────────────────────┘  │  │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                              │                                              │
│  ┌───────────────────────────┼─────────────────────────────────────────┐   │
│  │                           ▼                                         │   │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐  ┌────────────┐   │   │
│  │  │  数据库    │  │  缓存层    │  │  消息队列  │  │  外部API   │   │   │
│  │  │  SQLite    │  │  Redis     │  │  RabbitMQ  │  │  交易所    │   │   │
│  │  └────────────┘  └────────────┘  └────────────┘  └────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 2.2 模块职责矩阵

| 模块 | 职责 | 对应现有代码 | 升级方式 |
|------|------|-------------|----------|
| **Decision Orchestrator** | 协调所有决策流程，生成最终调度指令 | `scheduler.py` | 重写，增加决策逻辑 |
| **Value Assessment Engine** | 评估交易所/数据集的价值得分 | 新增 | 全新模块 |
| **Timing Prediction Engine** | 预测最佳爬取时机 | 新增 | 全新模块 |
| **Strategy Recommendation Engine** | 推荐爬取策略（频率、深度、方式） | 新增 | 全新模块 |
| **Quality Pre-check Engine** | 爬取前质量评估 | `quality_engine.py` | 扩展为双阶段 |
| **Anomaly Detection Engine** | 检测异常模式和反爬策略变化 | 新增 | 全新模块 |
| **Pattern Recognition Engine** | 识别交易所更新规律 | 新增 | 全新模块 |
| **Learning Layer** | 策略学习、模型优化 | 新增 | 全新模块 |
| **Execution Layer** | 任务队列、资源调度、执行器 | `scheduler.py` + `app.py` | 重构 |
| **Human-in-the-Loop** | 人机协同界面 | 新增 | 全新模块 |

---

## 3. 核心模块设计

### 3.1 决策协调层 (Decision Orchestrator)

#### 3.1.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                  Decision Orchestrator                      │
│                                                             │
│  Input: 多维度信号                                          │
│  ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐ ┌────────┐  │
│  │ 时间   │ │ 价值   │ │ 质量   │ │ 历史   │ │ 人工   │  │
│  │ 信号   │ │ 信号   │ │ 信号   │ │ 信号   │ │ 信号   │  │
│  └────┬───┘ └────┬───┘ └────┬───┘ └────┬───┘ └────┬───┘  │
│       │          │          │          │          │        │
│       └──────────┴────┬─────┴──────────┴──────────┘        │
│                       ▼                                     │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              决策融合引擎 (Decision Fusion)           │  │
│  │  规则引擎 + 机器学习模型 + 人工策略                    │  │
│  │  输出：带置信度的决策建议                              │  │
│  └─────────────────────────────────────────────────────┘  │
│                       │                                     │
│                       ▼                                     │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              人机协同网关 (Human Gateway)              │  │
│  │  置信度 >= 阈值 → 自动执行                             │  │
│  │  置信度 < 阈值  → 生成建议卡片 → 等待人工确认          │  │
│  └─────────────────────────────────────────────────────┘  │
│                       │                                     │
│                       ▼                                     │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              执行指令生成器 (Command Generator)        │  │
│  │  输出结构化执行指令：                                  │  │
│  │  { exchange_id, strategy, priority, max_retries,     │  │
│  │    quality_threshold, human_approved, ... }           │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.1.2 核心类设计

```python
# scheduler/intelligent_orchestrator.py

from dataclasses import dataclass, field
from typing import List, Dict, Optional, Callable
from enum import Enum, auto
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger("ISDE.Orchestrator")


class DecisionConfidence(Enum):
    """决策置信度等级"""
    HIGH = auto()      # >= 0.85: 自动执行
    MEDIUM = auto()    # 0.60 - 0.85: 快速确认（30秒超时自动执行）
    LOW = auto()       # 0.30 - 0.60: 需要人工确认
    REJECT = auto()    # < 0.30: 拒绝执行，记录原因


class ExecutionStrategy(Enum):
    """执行策略类型"""
    FULL_CRAWL = auto()        # 完整爬取：列表+详情
    LIST_ONLY = auto()          # 仅列表页
    INCREMENTAL = auto()       # 增量更新（基于上次结果）
    DEEP_CRAWL = auto()        # 深度爬取（多页、全字段）
    QUICK_CHECK = auto()       # 快速检查（仅验证可用性）
    ADAPTIVE = auto()           # 自适应（根据历史调整）


@dataclass
class DecisionSignal:
    """决策信号 - 来自各分析引擎的输入"""
    source: str                          # 信号来源：timing/value/quality/history/human
    signal_type: str                     # 信号类型
    value: float                         # 信号值 (0-1)
    weight: float = 1.0                # 权重
    metadata: Dict = field(default_factory=dict)
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class CrawlDecision:
    """爬取决策结果"""
    exchange_id: str
    decision_id: str                   # 唯一决策ID
    should_crawl: bool
    confidence: DecisionConfidence
    confidence_score: float             # 0-1
    strategy: ExecutionStrategy
    priority: int                       # 1-10
    recommended_time: Optional[datetime] = None
    reason: str = ""                    # 决策理由（可展示给人工）
    risk_flags: List[str] = field(default_factory=list)
    estimated_cost: Dict = field(default_factory=dict)  # {tokens: int, time_sec: int}
    requires_approval: bool = False
    approval_timeout_sec: int = 30     # 人工确认超时时间
    
    def to_dict(self) -> Dict:
        return {
            "exchange_id": self.exchange_id,
            "decision_id": self.decision_id,
            "should_crawl": self.should_crawl,
            "confidence": self.confidence.name,
            "confidence_score": round(self.confidence_score, 3),
            "strategy": self.strategy.name,
            "priority": self.priority,
            "recommended_time": self.recommended_time.isoformat() if self.recommended_time else None,
            "reason": self.reason,
            "risk_flags": self.risk_flags,
            "estimated_cost": self.estimated_cost,
            "requires_approval": self.requires_approval,
        }


class DecisionOrchestrator:
    """
    决策协调器 - 核心调度大脑
    
    职责：
    1. 收集所有分析引擎的信号
    2. 融合信号生成决策
    3. 根据置信度决定自动执行或人工确认
    4. 生成结构化执行指令
    """
    
    # 置信度阈值配置
    CONFIDENCE_THRESHOLDS = {
        "auto_execute": 0.85,      # 自动执行阈值
        "quick_confirm": 0.60,     # 快速确认阈值
        "min_execute": 0.30,     # 最低执行阈值
    }
    
    # 策略权重配置（可动态调整）
    DEFAULT_WEIGHTS = {
        "timing": 0.25,            # 时机信号权重
        "value": 0.30,             # 价值信号权重
        "quality": 0.20,           # 质量信号权重
        "history": 0.15,           # 历史信号权重
        "human": 0.10,             # 人工信号权重
    }
    
    def __init__(self, db_path: str, learning_layer=None):
        self.db_path = db_path
        self.learning_layer = learning_layer
        self.signal_collectors: List[Callable] = []
        self.decision_history: List[CrawlDecision] = []
        self._load_weights()
    
    def _load_weights(self):
        """从学习层加载动态权重"""
        if self.learning_layer:
            learned_weights = self.learning_layer.get_optimal_weights()
            if learned_weights:
                self.DEFAULT_WEIGHTS.update(learned_weights)
                logger.info(f"Loaded learned weights: {learned_weights}")
    
    def register_signal_collector(self, collector: Callable):
        """注册信号收集器"""
        self.signal_collectors.append(collector)
        logger.info(f"Registered signal collector: {collector.__name__}")
    
    def collect_signals(self, exchange_id: str) -> List[DecisionSignal]:
        """收集所有信号"""
        signals = []
        for collector in self.signal_collectors:
            try:
                signal = collector(exchange_id)
                if signal:
                    signals.append(signal)
            except Exception as e:
                logger.error(f"Signal collector {collector.__name__} failed: {e}")
        return signals
    
    def fuse_signals(self, signals: List[DecisionSignal]) -> tuple[float, str, List[str]]:
        """
        信号融合 - 加权平均 + 规则修正
        
        返回: (综合得分, 决策理由, 风险标记)
        """
        if not signals:
            return 0.0, "无可用信号", ["NO_SIGNALS"]
        
        weighted_sum = 0.0
        total_weight = 0.0
        reasons = []
        risk_flags = []
        
        for signal in signals:
            weight = self.DEFAULT_WEIGHTS.get(signal.source, 0.1) * signal.weight
            weighted_sum += signal.value * weight
            total_weight += weight
            
            reasons.append(f"{signal.source}: {signal.signal_type}={signal.value:.2f}")
            
            # 风险标记规则
            if signal.source == "quality" and signal.value < 0.3:
                risk_flags.append(f"LOW_QUALITY_SIGNAL: {signal.metadata.get('reason', '')}")
            if signal.source == "history" and signal.value < 0.2:
                risk_flags.append(f"POOR_HISTORY: {signal.metadata.get('fail_rate', 0):.0%} failure rate")
        
        score = weighted_sum / total_weight if total_weight > 0 else 0.0
        reason = " | ".join(reasons)
        
        return score, reason, risk_flags
    
    def determine_strategy(self, signals: List[DecisionSignal], score: float) -> ExecutionStrategy:
        """根据信号和得分确定执行策略"""
        
        # 检查是否有增量信号
        incremental_signals = [s for s in signals if s.signal_type == "incremental_opportunity"]
        if incremental_signals and any(s.value > 0.7 for s in incremental_signals):
            return ExecutionStrategy.INCREMENTAL
        
        # 检查是否有深度爬取需求
        deep_signals = [s for s in signals if s.signal_type == "deep_crawl_needed"]
        if deep_signals and any(s.value > 0.8 for s in deep_signals):
            return ExecutionStrategy.DEEP_CRAWL
        
        # 根据得分选择策略
        if score >= 0.9:
            return ExecutionStrategy.FULL_CRAWL
        elif score >= 0.7:
            return ExecutionStrategy.ADAPTIVE
        elif score >= 0.5:
            return ExecutionStrategy.LIST_ONLY
        else:
            return ExecutionStrategy.QUICK_CHECK
    
    def make_decision(self, exchange_id: str) -> CrawlDecision:
        """
        核心决策方法
        
        流程：
        1. 收集信号
        2. 融合信号计算得分
        3. 确定策略
        4. 评估置信度
        5. 决定是否需要人工确认
        6. 生成决策对象
        """
        import uuid
        
        signals = self.collect_signals(exchange_id)
        score, reason, risk_flags = self.fuse_signals(signals)
        
        # 确定置信度等级
        if score >= self.CONFIDENCE_THRESHOLDS["auto_execute"]:
            confidence = DecisionConfidence.HIGH
            requires_approval = False
        elif score >= self.CONFIDENCE_THRESHOLDS["quick_confirm"]:
            confidence = DecisionConfidence.MEDIUM
            requires_approval = False  # 快速确认，超时自动执行
        elif score >= self.CONFIDENCE_THRESHOLDS["min_execute"]:
            confidence = DecisionConfidence.LOW
            requires_approval = True
        else:
            confidence = DecisionConfidence.REJECT
            requires_approval = False
        
        # 确定策略
        strategy = self.determine_strategy(signals, score)
        
        # 计算优先级（基于价值得分和紧急度）
        value_signal = next((s for s in signals if s.source == "value"), None)
        timing_signal = next((s for s in signals if s.source == "timing"), None)
        priority = int((value_signal.value if value_signal else 0.5) * 10)
        if timing_signal and timing_signal.value > 0.8:
            priority = min(10, priority + 2)  # 紧急任务提升优先级
        
        # 估算成本
        estimated_cost = self._estimate_cost(strategy, exchange_id)
        
        decision = CrawlDecision(
            exchange_id=exchange_id,
            decision_id=str(uuid.uuid4()),
            should_crawl=confidence != DecisionConfidence.REJECT,
            confidence=confidence,
            confidence_score=score,
            strategy=strategy,
            priority=priority,
            reason=reason,
            risk_flags=risk_flags,
            estimated_cost=estimated_cost,
            requires_approval=requires_approval,
        )
        
        # 记录决策历史
        self.decision_history.append(decision)
        
        logger.info(
            f"Decision for {exchange_id}: {confidence.name} "
            f"(score={score:.3f}, strategy={strategy.name}, priority={priority})"
        )
        
        return decision
    
    def _estimate_cost(self, strategy: ExecutionStrategy, exchange_id: str) -> Dict:
        """估算执行成本"""
        base_costs = {
            ExecutionStrategy.FULL_CRAWL: {"tokens": 5000, "time_sec": 300},
            ExecutionStrategy.LIST_ONLY: {"tokens": 1000, "time_sec": 60},
            ExecutionStrategy.INCREMENTAL: {"tokens": 2000, "time_sec": 120},
            ExecutionStrategy.DEEP_CRAWL: {"tokens": 10000, "time_sec": 600},
            ExecutionStrategy.QUICK_CHECK: {"tokens": 500, "time_sec": 30},
            ExecutionStrategy.ADAPTIVE: {"tokens": 3000, "time_sec": 180},
        }
        return base_costs.get(strategy, {"tokens": 3000, "time_sec": 180})
    
    def batch_decide(self, exchange_ids: List[str]) -> List[CrawlDecision]:
        """批量决策"""
        decisions = []
        for eid in exchange_ids:
            try:
                decision = self.make_decision(eid)
                decisions.append(decision)
            except Exception as e:
                logger.error(f"Decision failed for {eid}: {e}")
                decisions.append(CrawlDecision(
                    exchange_id=eid,
                    decision_id="error",
                    should_crawl=False,
                    confidence=DecisionConfidence.REJECT,
                    confidence_score=0.0,
                    strategy=ExecutionStrategy.QUICK_CHECK,
                    priority=0,
                    reason=f"Decision error: {str(e)}",
                    risk_flags=["DECISION_ERROR"],
                ))
        
        # 按优先级排序
        decisions.sort(key=lambda d: d.priority, reverse=True)
        return decisions
```

---

### 3.2 价值评估引擎 (Value Assessment Engine)

#### 3.2.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│               Value Assessment Engine                       │
│                                                             │
│  输入：交易所 / 数据集                                       │
│                                                             │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐          │
│  │  静态价值  │  │  动态价值  │  │  市场价值  │          │
│  │  评估器    │  │  评估器    │  │  评估器    │          │
│  └─────┬──────┘  └─────┬──────┘  └─────┬──────┘          │
│        │               │               │                   │
│        └───────────────┼───────────────┘                   │
│                        ▼                                    │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              价值融合计算器                           │   │
│  │  综合价值 = 静态×0.3 + 动态×0.4 + 市场×0.3         │   │
│  └─────────────────────────────────────────────────────┘   │
│                        │                                    │
│                        ▼                                    │
│  输出: 价值得分 (0-1) + 价值标签 + 价值维度拆解              │
└─────────────────────────────────────────────────────────────┘
```

#### 3.2.2 核心类设计

```python
# scheduler/value_engine.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger("ISDE.ValueEngine")


@dataclass
class ValueDimensions:
    """价值维度评分"""
    static_score: float = 0.0       # 静态价值（交易所规模、覆盖范围）
    dynamic_score: float = 0.0      # 动态价值（更新频率、数据增长）
    market_score: float = 0.0       # 市场价值（价格数据、交易活跃度）
    medical_relevance: float = 0.0  # 医疗相关性
    data_richness: float = 0.0      # 数据丰富度
    
    @property
    def overall(self) -> float:
        return (self.static_score * 0.3 + 
                self.dynamic_score * 0.4 + 
                self.market_score * 0.3)


class ValueAssessmentEngine:
    """
    价值评估引擎
    
    评估维度：
    1. 静态价值：交易所属性（省份、级别、类型）
    2. 动态价值：数据更新频率、增长趋势
    3. 市场价值：价格数据质量、交易活跃度
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def assess_exchange(self, exchange_id: str) -> ValueDimensions:
        """评估交易所综合价值"""
        dimensions = ValueDimensions()
        
        # 1. 静态价值评估
        dimensions.static_score = self._assess_static_value(exchange_id)
        
        # 2. 动态价值评估
        dimensions.dynamic_score = self._assess_dynamic_value(exchange_id)
        
        # 3. 市场价值评估
        dimensions.market_score = self._assess_market_value(exchange_id)
        
        # 4. 医疗相关性
        dimensions.medical_relevance = self._assess_medical_relevance(exchange_id)
        
        # 5. 数据丰富度
        dimensions.data_richness = self._assess_data_richness(exchange_id)
        
        logger.info(
            f"Value assessment for {exchange_id}: "
            f"static={dimensions.static_score:.2f}, "
            f"dynamic={dimensions.dynamic_score:.2f}, "
            f"market={dimensions.market_score:.2f}, "
            f"overall={dimensions.overall:.2f}"
        )
        
        return dimensions
    
    def _assess_static_value(self, exchange_id: str) -> float:
        """静态价值：基于交易所属性"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute("SELECT * FROM exchanges WHERE exchange_id = ?", (exchange_id,))
        row = cur.fetchone()
        conn.close()
        
        if not row:
            return 0.0
        
        exchange = dict(row)
        score = 0.5  # 基础分
        
        # 省份权重（经济发达省份权重更高）
        tier1_provinces = {"广东", "北京", "上海", "浙江", "江苏", "山东"}
        tier2_provinces = {"四川", "湖北", "福建", "湖南", "河南", "安徽"}
        
        province = exchange.get("province", "")
        if province in tier1_provinces:
            score += 0.2
        elif province in tier2_provinces:
            score += 0.1
        
        # 交易所级别
        level = exchange.get("level", "")
        if "国家级" in level or "national" in level.lower():
            score += 0.15
        elif "省级" in level:
            score += 0.1
        
        # 类型
        exchange_type = exchange.get("type", "")
        if "综合" in exchange_type:
            score += 0.1
        elif "医疗" in exchange_type or "health" in exchange_type.lower():
            score += 0.15  # 医疗专业交易所加分
        
        return min(1.0, score)
    
    def _assess_dynamic_value(self, exchange_id: str) -> float:
        """动态价值：基于数据更新频率和增长趋势"""
        conn = self._get_db()
        cur = conn.cursor()
        
        # 获取最近30天的数据集变化
        cur.execute(
            """SELECT COUNT(*) as total,
                      COUNT(DISTINCT date(captured_at)) as active_days,
                      MAX(captured_at) as latest
               FROM datasets 
               WHERE exchange_id = ? 
               AND captured_at >= date('now', '-30 days')""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row or row["total"] == 0:
            return 0.3  # 无数据但有记录，给基础分
        
        total = row["total"]
        active_days = row["active_days"] or 0
        
        score = 0.3  # 基础分
        
        # 数据量加分
        if total > 100:
            score += 0.2
        elif total > 50:
            score += 0.1
        
        # 活跃度加分（活跃天数/30）
        activity_ratio = active_days / 30
        score += activity_ratio * 0.3
        
        # 最近更新加分
        if row["latest"]:
            latest = datetime.fromisoformat(row["latest"].replace("Z", "+00:00"))
            days_since = (datetime.now() - latest).days
            if days_since < 7:
                score += 0.2
            elif days_since < 30:
                score += 0.1
        
        return min(1.0, score)
    
    def _assess_market_value(self, exchange_id: str) -> float:
        """市场价值：基于价格数据质量和交易活跃度"""
        conn = self._get_db()
        cur = conn.cursor()
        
        # 价格数据统计
        cur.execute(
            """SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN price_type = 'fixed' THEN 1 ELSE 0 END) as fixed_price_count,
                AVG(price_value) as avg_price,
                COUNT(DISTINCT provider) as provider_count
               FROM datasets 
               WHERE exchange_id = ? AND is_medical = 1""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row or row["total"] == 0:
            return 0.0
        
        score = 0.3
        
        # 固定价格比例（越高越有价值，说明定价透明）
        fixed_ratio = row["fixed_price_count"] / row["total"] if row["total"] > 0 else 0
        score += fixed_ratio * 0.3
        
        # 供应商多样性
        provider_count = row["provider_count"] or 0
        if provider_count > 10:
            score += 0.2
        elif provider_count > 5:
            score += 0.1
        
        # 平均价格（有价格数据说明有实际交易）
        if row["avg_price"] and row["avg_price"] > 0:
            score += 0.2
        
        return min(1.0, score)
    
    def _assess_medical_relevance(self, exchange_id: str) -> float:
        """评估医疗数据相关性"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """SELECT COUNT(*) as total,
                      SUM(CASE WHEN is_medical = 1 THEN 1 ELSE 0 END) as medical_count
               FROM datasets WHERE exchange_id = ?""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row or row["total"] == 0:
            return 0.5  # 未知，给中等分
        
        ratio = row["medical_count"] / row["total"] if row["total"] > 0 else 0
        return ratio
    
    def _assess_data_richness(self, exchange_id: str) -> float:
        """评估数据丰富度（字段覆盖、描述完整度）"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """SELECT 
                AVG(CASE WHEN description IS NOT NULL AND length(description) > 50 THEN 1 ELSE 0 END) as desc_ratio,
                AVG(CASE WHEN fields IS NOT NULL AND length(fields) > 10 THEN 1 ELSE 0 END) as fields_ratio,
                AVG(CASE WHEN data_count IS NOT NULL THEN 1 ELSE 0 END) as count_ratio
               FROM datasets WHERE exchange_id = ? AND is_medical = 1""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row:
            return 0.0
        
        desc_ratio = row["desc_ratio"] or 0
        fields_ratio = row["fields_ratio"] or 0
        count_ratio = row["count_ratio"] or 0
        
        return (desc_ratio * 0.4 + fields_ratio * 0.4 + count_ratio * 0.2)
    
    def get_value_signal(self, exchange_id: str) -> "DecisionSignal":
        """生成决策信号"""
        from scheduler.intelligent_orchestrator import DecisionSignal
        
        dimensions = self.assess_exchange(exchange_id)
        
        return DecisionSignal(
            source="value",
            signal_type="overall_value",
            value=dimensions.overall,
            weight=1.0,
            metadata={
                "static_score": dimensions.static_score,
                "dynamic_score": dimensions.dynamic_score,
                "market_score": dimensions.market_score,
                "medical_relevance": dimensions.medical_relevance,
                "data_richness": dimensions.data_richness,
            }
        )
```

---

### 3.3 时机预测引擎 (Timing Prediction Engine)

#### 3.3.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│               Timing Prediction Engine                        │
│                                                             │
│  输入：交易所历史爬取记录                                    │
│                                                             │
│  ┌────────────┐  ┌────────────┐  ┌────────────┐          │
│  │  更新模式  │  │  时间序列  │  │  外部事件  │          │
│  │  识别器    │  │  预测器    │  │  检测器    │          │
│  └─────┬──────┘  └─────┬──────┘  └─────┬──────┘          │
│        │               │               │                   │
│        └───────────────┼───────────────┘                   │
│                        ▼                                    │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              时机融合计算器                           │   │
│  │  最佳时机 = argmax(更新概率 × 价值权重)              │   │
│  └─────────────────────────────────────────────────────┘   │
│                        │                                    │
│                        ▼                                    │
│  输出: 最佳爬取时间 + 紧急度 + 置信度                        │
└─────────────────────────────────────────────────────────────┘
```

#### 3.3.2 核心类设计

```python
# scheduler/timing_engine.py

from dataclasses import dataclass
from typing import Dict, List, Optional, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import statistics
import logging

logger = logging.getLogger("ISDE.TimingEngine")


@dataclass
class TimingPrediction:
    """时机预测结果"""
    exchange_id: str
    optimal_time: datetime           # 预测最佳爬取时间
    urgency_score: float              # 紧急度 (0-1)
    confidence: float                 # 预测置信度 (0-1)
    predicted_new_items: int         # 预测新增数据量
    pattern_type: str                 # 检测到的模式类型
    pattern_description: str          # 模式描述


class TimingPredictionEngine:
    """
    时机预测引擎
    
    预测每个交易所的最佳爬取时机，基于：
    1. 历史更新模式识别（周期性、随机、事件驱动）
    2. 时间序列分析（趋势、季节性）
    3. 外部事件关联（工作日、节假日、行业事件）
    """
    
    # 更新模式类型
    PATTERNS = {
        "daily": "每日更新",
        "weekly": "每周更新",
        "biweekly": "每两周更新",
        "monthly": "每月更新",
        "irregular": "不定期更新",
        "event_driven": "事件驱动更新",
        "unknown": "模式未知",
    }
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.pattern_cache: Dict[str, Dict] = {}  # 缓存已识别的模式
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def analyze_update_pattern(self, exchange_id: str) -> Dict:
        """
        分析交易所的更新模式
        
        返回模式信息：
        {
            "pattern_type": "daily|weekly|...",
            "avg_interval_hours": float,
            "regularity_score": float,  # 规律性得分 (0-1)
            "typical_update_times": [hour],  # 典型更新小时
            "last_update": datetime,
            "next_predicted": datetime,
        }
        """
        conn = self._get_db()
        cur = conn.cursor()
        
        # 获取历史爬取记录（按时间排序）
        cur.execute(
            """SELECT finished_at, items_count, status
               FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'success'
               ORDER BY finished_at ASC""",
            (exchange_id,)
        )
        rows = cur.fetchall()
        conn.close()
        
        if len(rows) < 3:
            return {
                "pattern_type": "unknown",
                "avg_interval_hours": None,
                "regularity_score": 0.0,
                "typical_update_times": [],
                "last_update": None,
                "next_predicted": None,
            }
        
        # 计算爬取间隔
        intervals = []
        update_hours = defaultdict(int)
        
        for i in range(1, len(rows)):
            t1 = datetime.fromisoformat(rows[i-1]["finished_at"].replace("Z", "+00:00"))
            t2 = datetime.fromisoformat(rows[i]["finished_at"].replace("Z", "+00:00"))
            interval_hours = (t2 - t1).total_seconds() / 3600
            intervals.append(interval_hours)
            update_hours[t2.hour] += 1
        
        if not intervals:
            return {"pattern_type": "unknown", "regularity_score": 0.0}
        
        avg_interval = statistics.mean(intervals)
        std_interval = statistics.stdev(intervals) if len(intervals) > 1 else 0
        
        # 规律性得分：标准差越小越规律
        regularity = max(0, 1 - std_interval / (avg_interval + 1))
        
        # 识别模式类型
        pattern_type = self._classify_pattern(avg_interval, regularity)
        
        # 典型更新小时（取频率最高的3个）
        typical_hours = sorted(update_hours.keys(), 
                               key=lambda h: update_hours[h], 
                               reverse=True)[:3]
        
        last_update = datetime.fromisoformat(
            rows[-1]["finished_at"].replace("Z", "+00:00")
        )
        
        # 预测下次更新时间
        next_predicted = last_update + timedelta(hours=avg_interval)
        
        pattern = {
            "pattern_type": pattern_type,
            "avg_interval_hours": round(avg_interval, 1),
            "regularity_score": round(regularity, 3),
            "typical_update_times": typical_hours,
            "last_update": last_update,
            "next_predicted": next_predicted,
        }
        
        self.pattern_cache[exchange_id] = pattern
        return pattern
    
    def _classify_pattern(self, avg_interval: float, regularity: float) -> str:
        """根据平均间隔和规律性分类模式"""
        if regularity < 0.3:
            return "irregular"
        
        if avg_interval < 30:
            return "daily"
        elif avg_interval < 80:
            return "weekly"
        elif avg_interval < 150:
            return "biweekly"
        elif avg_interval < 400:
            return "monthly"
        else:
            return "event_driven"
    
    def predict_optimal_time(self, exchange_id: str) -> TimingPrediction:
        """预测最佳爬取时机"""
        pattern = self.analyze_update_pattern(exchange_id)
        
        now = datetime.now()
        last_update = pattern.get("last_update")
        next_predicted = pattern.get("next_predicted")
        
        # 计算紧急度
        urgency = 0.0
        if last_update:
            hours_since = (now - last_update).total_seconds() / 3600
            avg_interval = pattern.get("avg_interval_hours", 168)  # 默认一周
            
            if avg_interval > 0:
                urgency = min(1.0, hours_since / avg_interval)
        
        # 确定最佳时间
        if next_predicted and next_predicted > now:
            optimal = next_predicted
        else:
            # 如果预测时间已过或无法预测，建议立即执行
            optimal = now + timedelta(minutes=5)
            urgency = min(1.0, urgency + 0.2)
        
        # 预测置信度
        confidence = pattern.get("regularity_score", 0.3)
        if pattern["pattern_type"] == "unknown":
            confidence *= 0.5
        
        # 预测新增数据量（基于历史平均）
        predicted_new = self._estimate_new_items(exchange_id)
        
        return TimingPrediction(
            exchange_id=exchange_id,
            optimal_time=optimal,
            urgency_score=round(urgency, 3),
            confidence=round(confidence, 3),
            predicted_new_items=predicted_new,
            pattern_type=pattern["pattern_type"],
            pattern_description=self.PATTERNS.get(pattern["pattern_type"], "未知"),
        )
    
    def _estimate_new_items(self, exchange_id: str) -> int:
        """估算可能新增的数据量"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """SELECT AVG(items_count) as avg_items
               FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'success'
               AND finished_at >= date('now', '-90 days')""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        return int(row["avg_items"] or 0) if row else 0
    
    def get_timing_signal(self, exchange_id: str) -> "DecisionSignal":
        """生成决策信号"""
        from scheduler.intelligent_orchestrator import DecisionSignal
        
        prediction = self.predict_optimal_time(exchange_id)
        
        # 信号值：紧急度 × 置信度
        signal_value = prediction.urgency_score * prediction.confidence
        
        return DecisionSignal(
            source="timing",
            signal_type="optimal_crawl_time",
            value=signal_value,
            weight=1.0,
            metadata={
                "optimal_time": prediction.optimal_time.isoformat(),
                "urgency": prediction.urgency_score,
                "confidence": prediction.confidence,
                "pattern": prediction.pattern_type,
                "predicted_new_items": prediction.predicted_new_items,
            }
        )
```

---

### 3.4 质量预检与验证引擎 (Quality Pre-check & Validation Engine)

#### 3.4.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│        Quality Pre-check & Validation Engine                │
│                                                             │
│  ┌─────────────────────────┐  ┌─────────────────────────┐  │
│  │      爬前质量预检        │  │      爬后质量验证        │  │
│  │  (Pre-crawl Assessment)   │  │  (Post-crawl Validation)│  │
│  ├─────────────────────────┤  ├─────────────────────────┤  │
│  │  1. 目标可用性检测       │  │  1. 数据完整性检查       │  │
│  │     - HTTP 可达性        │  │     - 字段缺失率         │  │
│  │     - 反爬策略检测       │  │     - 价格数据有效性     │  │
│  │     - 响应时间评估       │  │     - 重复数据检测       │  │
│  │                          │  │                          │  │
│  │  2. 历史质量评估         │  │  2. 质量评分计算         │  │
│  │     - 上次爬取质量       │  │     - 字段完整度         │  │
│  │     - 失败率统计         │  │     - 价格一致性         │  │
│  │     - 数据变化率         │  │     - 来源新鲜度         │  │
│  │                          │  │                          │  │
│  │  3. 预期质量预测         │  │  3. 异常检测与标记       │  │
│  │     - 基于历史预测质量   │  │     - 价格突变           │  │
│  │     - 风险标记           │  │     - 数据格式异常       │  │
│  │                          │  │     - 反爬触发标记       │  │
│  └─────────────────────────┘  └─────────────────────────┘  │
│              │                            │                │
│              └────────────┬───────────────┘                │
│                           ▼                                 │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              质量决策融合器                            │   │
│  │  综合质量信号 = 预检得分 × 0.4 + 验证得分 × 0.6       │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

#### 3.4.2 核心类设计

```python
# scheduler/quality_prepost_engine.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
import logging
import requests

logger = logging.getLogger("ISDE.QualityEngine")


@dataclass
class PreCrawlAssessment:
    """爬前质量评估结果"""
    exchange_id: str
    accessibility_score: float         # 可达性得分 (0-1)
    anti_detection_risk: float        # 反爬风险 (0-1, 越高越危险)
    response_time_ms: int             # 响应时间
    last_quality_score: float         # 上次质量评分
    historical_fail_rate: float       # 历史失败率
    risk_flags: List[str] = field(default_factory=list)
    recommendation: str = ""          # 建议


@dataclass
class PostCrawlValidation:
    """爬后质量验证结果"""
    exchange_id: str
    job_id: str
    completeness_score: float        # 完整性得分
    consistency_score: float         # 一致性得分
    freshness_score: float           # 新鲜度得分
    anomaly_flags: List[str] = field(default_factory=list)
    validation_passed: bool = False
    details: Dict = field(default_factory=dict)


class QualityPrePostEngine:
    """
    质量预检与验证引擎
    
    双阶段质量保障：
    1. 爬前预检：评估目标可用性和预期质量
    2. 爬后验证：验证爬取结果的质量
    """
    
    def __init__(self, db_path: str, quality_engine=None):
        self.db_path = db_path
        self.quality_engine = quality_engine  # 复用现有 QualityEngine
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    # ==================== 爬前预检 ====================
    
    def pre_crawl_assess(self, exchange_id: str) -> PreCrawlAssessment:
        """爬前质量评估"""
        assessment = PreCrawlAssessment(exchange_id=exchange_id)
        
        # 1. 可达性检测
        accessibility, response_time, access_flags = self._check_accessibility(exchange_id)
        assessment.accessibility_score = accessibility
        assessment.response_time_ms = response_time
        assessment.risk_flags.extend(access_flags)
        
        # 2. 反爬风险检测
        anti_risk, anti_flags = self._detect_anti_scraping_risk(exchange_id)
        assessment.anti_detection_risk = anti_risk
        assessment.risk_flags.extend(anti_flags)
        
        # 3. 历史质量评估
        last_quality, fail_rate, hist_flags = self._assess_historical_quality(exchange_id)
        assessment.last_quality_score = last_quality
        assessment.historical_fail_rate = fail_rate
        assessment.risk_flags.extend(hist_flags)
        
        # 生成建议
        assessment.recommendation = self._generate_pre_recommendation(assessment)
        
        logger.info(
            f"Pre-crawl assessment for {exchange_id}: "
            f"accessibility={accessibility:.2f}, "
            f"anti_risk={anti_risk:.2f}, "
            f"fail_rate={fail_rate:.2f}"
        )
        
        return assessment
    
    def _check_accessibility(self, exchange_id: str) -> tuple[float, int, List[str]]:
        """检测目标可达性"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute("SELECT url FROM exchanges WHERE exchange_id = ?", (exchange_id,))
        row = cur.fetchone()
        conn.close()
        
        if not row or not row["url"]:
            return 0.0, 0, ["NO_URL_CONFIGURED"]
        
        url = row["url"]
        flags = []
        
        try:
            import time
            start = time.time()
            response = requests.get(url, timeout=10, headers={
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            })
            elapsed_ms = int((time.time() - start) * 1000)
            
            if response.status_code == 200:
                score = 1.0
                if elapsed_ms > 5000:
                    score = 0.7
                    flags.append(f"SLOW_RESPONSE: {elapsed_ms}ms")
            elif response.status_code in (403, 429):
                score = 0.3
                flags.append(f"ACCESS_RESTRICTED: HTTP {response.status_code}")
            else:
                score = 0.5
                flags.append(f"HTTP_ERROR: {response.status_code}")
            
            return score, elapsed_ms, flags
            
        except requests.Timeout:
            return 0.2, 10000, ["TIMEOUT"]
        except Exception as e:
            return 0.0, 0, [f"ACCESS_ERROR: {str(e)}"]
    
    def _detect_anti_scraping_risk(self, exchange_id: str) -> tuple[float, List[str]]:
        """检测反爬风险"""
        conn = self._get_db()
        cur = conn.cursor()
        
        # 检查最近失败记录中是否有反爬相关错误
        cur.execute(
            """SELECT error_msg, COUNT(*) as cnt
               FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'failed'
               AND finished_at >= date('now', '-30 days')
               GROUP BY error_msg""",
            (exchange_id,)
        )
        rows = cur.fetchall()
        conn.close()
        
        anti_keywords = ["403", "429", "captcha", "blocked", "ban", "denied", "forbidden"]
        anti_count = 0
        total_failed = 0
        flags = []
        
        for row in rows:
            error_msg = (row["error_msg"] or "").lower()
            count = row["cnt"]
            total_failed += count
            
            if any(kw in error_msg for kw in anti_keywords):
                anti_count += count
                flags.append(f"ANTI_SCRAPING_DETECTED: {error_msg[:100]}")
        
        if total_failed == 0:
            return 0.0, []
        
        risk = anti_count / total_failed
        return risk, flags
    
    def _assess_historical_quality(self, exchange_id: str) -> tuple[float, float, List[str]]:
        """评估历史质量"""
        conn = self._get_db()
        cur = conn.cursor()
        
        # 最近质量评分
        cur.execute(
            """SELECT AVG(overall_score) as avg_quality
               FROM dataset_quality q
               JOIN datasets d ON q.dataset_id = d.id
               WHERE d.exchange_id = ?""",
            (exchange_id,)
        )
        quality_row = cur.fetchone()
        last_quality = quality_row["avg_quality"] or 50.0  # 默认中等
        
        # 历史失败率
        cur.execute(
            """SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
               FROM crawl_logs 
               WHERE exchange_id = ?
               AND finished_at >= date('now', '-90 days')""",
            (exchange_id,)
        )
        fail_row = cur.fetchone()
        fail_rate = (fail_row["failed"] / fail_row["total"] 
                     if fail_row and fail_row["total"] > 0 else 0.0)
        
        conn.close()
        
        flags = []
        if fail_rate > 0.3:
            flags.append(f"HIGH_FAILURE_RATE: {fail_rate:.0%}")
        if last_quality < 50:
            flags.append(f"LOW_QUALITY_HISTORY: {last_quality:.1f}")
        
        return last_quality / 100, fail_rate, flags
    
    def _generate_pre_recommendation(self, assessment: PreCrawlAssessment) -> str:
        """生成预检建议"""
        if assessment.accessibility_score < 0.3:
            return "目标不可达，建议延后执行或检查网络配置"
        if assessment.anti_detection_risk > 0.5:
            return "反爬风险高，建议使用代理或降低频率"
        if assessment.historical_fail_rate > 0.3:
            return "历史失败率高，建议检查爬虫配置"
        if assessment.accessibility_score > 0.8 and assessment.anti_detection_risk < 0.2:
            return "条件良好，建议正常执行"
        return "条件一般，建议谨慎执行"
    
    # ==================== 爬后验证 ====================
    
    def post_crawl_validate(self, exchange_id: str, job_id: str) -> PostCrawlValidation:
        """爬后质量验证"""
        validation = PostCrawlValidation(
            exchange_id=exchange_id,
            job_id=job_id,
        )
        
        # 1. 完整性检查
        completeness, comp_details = self._check_completeness(exchange_id, job_id)
        validation.completeness_score = completeness
        validation.details["completeness"] = comp_details
        
        # 2. 一致性检查
        consistency, cons_details = self._check_consistency(exchange_id, job_id)
        validation.consistency_score = consistency
        validation.details["consistency"] = cons_details
        
        # 3. 新鲜度检查
        freshness, fresh_details = self._check_freshness(exchange_id, job_id)
        validation.freshness_score = freshness
        validation.details["freshness"] = fresh_details
        
        # 4. 异常检测
        anomalies = self._detect_anomalies(exchange_id, job_id)
        validation.anomaly_flags = anomalies
        
        # 综合判断
        overall = (completeness * 0.4 + consistency * 0.3 + freshness * 0.3)
        validation.validation_passed = overall >= 0.6 and len(anomalies) < 3
        
        logger.info(
            f"Post-crawl validation for {exchange_id}: "
            f"completeness={completeness:.2f}, "
            f"consistency={consistency:.2f}, "
            f"freshness={freshness:.2f}, "
            f"passed={validation.validation_passed}"
        )
        
        return validation
    
    def _check_completeness(self, exchange_id: str, job_id: str) -> tuple[float, Dict]:
        """检查数据完整性"""
        conn = self._get_db()
        cur = conn.cursor()
        
        # 获取本次爬取的数据集
        cur.execute(
            """SELECT * FROM datasets 
               WHERE exchange_id = ? 
               AND captured_at >= (
                   SELECT started_at FROM crawl_jobs WHERE id = ?
               )""",
            (exchange_id, job_id)
        )
        rows = cur.fetchall()
        conn.close()
        
        if not rows:
            return 0.0, {"total": 0, "missing_fields": 0}
        
        total = len(rows)
        missing_title = sum(1 for r in rows if not r["title"])
        missing_price = sum(1 for r in rows if not r["price_raw"])
        missing_desc = sum(1 for r in rows if not r["description"])
        
        # 完整性得分
        score = 1.0 - (missing_title + missing_price + missing_desc) / (total * 3)
        
        return max(0, score), {
            "total": total,
            "missing_title": missing_title,
            "missing_price": missing_price,
            "missing_description": missing_desc,
        }
    
    def _check_consistency(self, exchange_id: str, job_id: str) -> tuple[float, Dict]:
        """检查数据一致性"""
        # 复用现有 QualityEngine 的价格一致性检查
        if self.quality_engine:
            # 对本次爬取的数据集进行质量扫描
            conn = self._get_db()
            cur = conn.cursor()
            cur.execute(
                "SELECT id FROM datasets WHERE exchange_id = ? ORDER BY captured_at DESC LIMIT 5",
                (exchange_id,)
            )
            rows = cur.fetchall()
            conn.close()
            
            scores = []
            for row in rows:
                result = self.quality_engine.scan_dataset(row["id"])
                if result:
                    scores.append(result.get("price_consistency_score", 100))
            
            avg_score = sum(scores) / len(scores) if scores else 100
            return avg_score / 100, {"sampled": len(scores), "avg_price_score": avg_score}
        
        return 1.0, {"method": "fallback"}
    
    def _check_freshness(self, exchange_id: str, job_id: str) -> tuple[float, Dict]:
        """检查数据新鲜度"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """SELECT MAX(captured_at) as latest FROM datasets WHERE exchange_id = ?""",
            (exchange_id,)
        )
        row = cur.fetchone()
        conn.close()
        
        if not row or not row["latest"]:
            return 0.5, {"status": "unknown"}
        
        latest = datetime.fromisoformat(row["latest"].replace("Z", "+00:00"))
        age_days = (datetime.now() - latest).days
        
        if age_days < 1:
            return 1.0, {"age_days": age_days, "status": "very_fresh"}
        elif age_days < 7:
            return 0.9, {"age_days": age_days, "status": "fresh"}
        elif age_days < 30:
            return 0.7, {"age_days": age_days, "status": "moderate"}
        else:
            return 0.4, {"age_days": age_days, "status": "stale"}
    
    def _detect_anomalies(self, exchange_id: str, job_id: str) -> List[str]:
        """检测异常"""
        flags = []
        conn = self._get_db()
        cur = conn.cursor()
        
        # 1. 价格突变检测
        cur.execute(
            """SELECT price_value, captured_at FROM datasets 
               WHERE exchange_id = ? AND price_type = 'fixed'
               ORDER BY captured_at DESC LIMIT 10""",
            (exchange_id,)
        )
        price_rows = cur.fetchall()
        
        prices = [r["price_value"] for r in price_rows if r["price_value"]]
        if len(prices) >= 2:
            latest = prices[0]
            previous = prices[1]
            if previous > 0:
                change = abs(latest - previous) / previous
                if change > 0.5:
                    flags.append(f"PRICE_SPIKE: {change:.0%} change ({previous} -> {latest})")
        
        # 2. 数据量突变检测
        cur.execute(
            """SELECT items_count FROM crawl_logs 
               WHERE exchange_id = ? AND status = 'success'
               ORDER BY finished_at DESC LIMIT 5""",
            (exchange_id,)
        )
        count_rows = cur.fetchall()
        
        counts = [r["items_count"] for r in count_rows if r["items_count"]]
        if len(counts) >= 2:
            avg_count = sum(counts[1:]) / len(counts[1:])
            if avg_count > 0 and counts[0] < avg_count * 0.3:
                flags.append(f"DATA_DROP: {counts[0]} vs avg {avg_count:.0f}")
        
        conn.close()
        return flags
    
    def get_quality_signal(self, exchange_id: str) -> "DecisionSignal":
        """生成质量决策信号"""
        from scheduler.intelligent_orchestrator import DecisionSignal
        
        assessment = self.pre_crawl_assess(exchange_id)
        
        # 质量信号 = 可达性 × (1 - 反爬风险) × (1 - 失败率) × 历史质量
        signal_value = (
            assessment.accessibility_score * 
            (1 - assessment.anti_detection_risk) * 
            (1 - assessment.historical_fail_rate) * 
            (assessment.last_quality_score / 100)
        )
        
        return DecisionSignal(
            source="quality",
            signal_type="pre_crawl_quality",
            value=signal_value,
            weight=1.0,
            metadata={
                "accessibility": assessment.accessibility_score,
                "anti_risk": assessment.anti_detection_risk,
                "fail_rate": assessment.historical_fail_rate,
                "last_quality": assessment.last_quality_score,
                "risk_flags": assessment.risk_flags,
            }
        )
```

---

### 3.5 人机协同模块 (Human-in-the-Loop)

#### 3.5.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                  Human-in-the-Loop Module                 │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              决策建议生成器 (Suggestion Generator)      │  │
│  │  输入：CrawlDecision                                    │  │
│  │  输出：结构化建议卡片                                     │  │
│  │  {                                                     │  │
│  │    "title": "建议爬取：北京国际大数据交易所",            │  │
│  │    "priority": 9,                                      │  │
│  │    "confidence": "HIGH",                               │  │
│  │    "reason": "价值高(0.85) + 数据已过期7天",           │  │
│  │    "strategy": "FULL_CRAWL",                            │  │
│  │    "estimated_cost": {"tokens": 5000, "time": "5min"},  │  │
│  │    "risk_flags": [],                                    │  │
│  │    "actions": ["approve", "modify", "reject", "snooze"]│  │
│  │  }                                                     │  │
│  └─────────────────────────────────────────────────────┘  │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              审批流引擎 (Approval Engine)               │  │
│  │                                                         │  │
│  │  置信度 HIGH (>=0.85) ──▶ 自动执行                       │  │
│  │  置信度 MEDIUM (0.60-0.85) ──▶ 快速确认（30秒超时自动）  │  │
│  │  置信度 LOW (0.30-0.60) ──▶ 人工确认（等待审批）         │  │
│  │  置信度 REJECT (<0.30) ──▶ 记录原因，跳过               │  │
│  │                                                         │  │
│  │  审批状态：pending → approved → executing → completed    │  │
│  │            pending → rejected → archived                 │  │
│  │            pending → modified → re-evaluate → ...        │  │
│  └─────────────────────────────────────────────────────┘  │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐  │
│  │              反馈收集器 (Feedback Collector)            │  │
│  │  收集人工干预的上下文和结果，用于策略学习                 │  │
│  │  {                                                     │  │
│  │    "decision_id": "...",                               │  │
│  │    "human_action": "approved|rejected|modified",       │  │
│  │    "human_reason": "...",                              │  │
│  │    "modification": {...},                              │  │
│  │    "outcome": "success|failure",                       │  │
│  │    "timestamp": "..."                                  │  │
│  │  }                                                     │  │
│  └─────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

#### 3.5.2 核心类设计

```python
# scheduler/human_in_the_loop.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable
from datetime import datetime, timedelta
from enum import Enum, auto
import asyncio
import logging
import uuid

logger = logging.getLogger("ISDE.HITL")


class ApprovalStatus(Enum):
    """审批状态"""
    PENDING = auto()
    APPROVED = auto()
    REJECTED = auto()
    MODIFIED = auto()
    TIMEOUT_AUTO = auto()  # 超时自动执行
    EXPIRED = auto()       # 过期未处理


class HumanAction(Enum):
    """人工操作类型"""
    APPROVE = auto()
    REJECT = auto()
    MODIFY = auto()        # 修改参数后执行
    SNOOZE = auto()       # 延后处理
    DELEGATE = auto()     # 转交他人


@dataclass
class SuggestionCard:
    """建议卡片 - 展示给人工的决策建议"""
    decision_id: str
    exchange_id: str
    exchange_name: str
    title: str
    priority: int
    confidence_level: str       # HIGH / MEDIUM / LOW
    confidence_score: float
    reason: str
    strategy: str
    estimated_cost: Dict
    risk_flags: List[str]
    available_actions: List[str]
    created_at: datetime
    expires_at: datetime        # 过期时间
    
    def to_dict(self) -> Dict:
        return {
            "decision_id": self.decision_id,
            "exchange_id": self.exchange_id,
            "exchange_name": self.exchange_name,
            "title": self.title,
            "priority": self.priority,
            "confidence_level": self.confidence_level,
            "confidence_score": round(self.confidence_score, 3),
            "reason": self.reason,
            "strategy": self.strategy,
            "estimated_cost": self.estimated_cost,
            "risk_flags": self.risk_flags,
            "available_actions": self.available_actions,
            "created_at": self.created_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "time_remaining_sec": max(0, (self.expires_at - datetime.now()).seconds),
        }


@dataclass
class ApprovalRecord:
    """审批记录"""
    record_id: str
    decision_id: str
    exchange_id: str
    status: ApprovalStatus
    suggested_action: str
    human_action: Optional[HumanAction] = None
    human_reason: str = ""
    modification: Optional[Dict] = None
    created_at: datetime = field(default_factory=datetime.now)
    decided_at: Optional[datetime] = None
    executed_at: Optional[datetime] = None
    outcome: Optional[str] = None


class HumanInTheLoop:
    """
    人机协同模块
    
    职责：
    1. 将决策转换为人类可读的建议卡片
    2. 管理审批流程
    3. 处理人工反馈
    4. 超时自动处理
    """
    
    # 超时配置（秒）
    TIMEOUTS = {
        "HIGH": 0,           # 高置信度：立即执行，无需等待
        "MEDIUM": 30,        # 中置信度：30秒快速确认
        "LOW": 3600,         # 低置信度：1小时等待人工
    }
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.pending_approvals: Dict[str, ApprovalRecord] = {}
        self.approval_callbacks: Dict[str, Callable] = {}
        self._load_exchange_names()
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _load_exchange_names(self):
        """加载交易所名称映射"""
        self.exchange_names = {}
        try:
            conn = self._get_db()
            cur = conn.cursor()
            cur.execute("SELECT exchange_id, name FROM exchanges")
            for row in cur.fetchall():
                self.exchange_names[row["exchange_id"]] = row["name"]
            conn.close()
        except Exception as e:
            logger.warning(f"Failed to load exchange names: {e}")
    
    def generate_suggestion(self, decision) -> SuggestionCard:
        """生成建议卡片"""
        from scheduler.intelligent_orchestrator import DecisionConfidence
        
        confidence_level = decision.confidence.name
        
        # 生成标题
        action_map = {
            "FULL_CRAWL": "完整爬取",
            "LIST_ONLY": "列表页爬取",
            "INCREMENTAL": "增量更新",
            "DEEP_CRAWL": "深度爬取",
            "QUICK_CHECK": "快速检查",
            "ADAPTIVE": "自适应爬取",
        }
        strategy_name = action_map.get(decision.strategy.name, decision.strategy.name)
        
        title = f"建议{strategy_name}：{self.exchange_names.get(decision.exchange_id, decision.exchange_id)}"
        
        # 可用操作
        if confidence_level == "HIGH":
            available_actions = ["approve", "modify", "reject"]
        elif confidence_level == "MEDIUM":
            available_actions = ["approve", "modify", "reject", "snooze"]
        else:
            available_actions = ["approve", "modify", "reject", "snooze", "delegate"]
        
        # 计算过期时间
        timeout = self.TIMEOUTS.get(confidence_level, 3600)
        expires_at = datetime.now() + timedelta(seconds=timeout)
        
        return SuggestionCard(
            decision_id=decision.decision_id,
            exchange_id=decision.exchange_id,
            exchange_name=self.exchange_names.get(decision.exchange_id, decision.exchange_id),
            title=title,
            priority=decision.priority,
            confidence_level=confidence_level,
            confidence_score=decision.confidence_score,
            reason=decision.reason,
            strategy=decision.strategy.name,
            estimated_cost=decision.estimated_cost,
            risk_flags=decision.risk_flags,
            available_actions=available_actions,
            created_at=datetime.now(),
            expires_at=expires_at,
        )
    
    async def request_approval(self, decision, on_approved: Callable, on_rejected: Callable) -> ApprovalRecord:
        """
        请求人工审批
        
        流程：
        1. 生成建议卡片
        2. 根据置信度决定处理方式
        3. 高置信度：直接回调 on_approved
        4. 中置信度：启动超时计时器，超时自动执行
        5. 低置信度：等待人工确认
        """
        from scheduler.intelligent_orchestrator import DecisionConfidence
        
        record = ApprovalRecord(
            record_id=str(uuid.uuid4()),
            decision_id=decision.decision_id,
            exchange_id=decision.exchange_id,
            status=ApprovalStatus.PENDING,
            suggested_action=decision.strategy.name,
        )
        
        self.pending_approvals[record.record_id] = record
        self.approval_callbacks[record.record_id] = {
            "approved": on_approved,
            "rejected": on_rejected,
        }
        
        # 根据置信度处理
        if decision.confidence == DecisionConfidence.HIGH:
            # 高置信度：自动执行
            logger.info(f"Auto-approving HIGH confidence decision: {decision.exchange_id}")
            record.status = ApprovalStatus.APPROVED
            record.decided_at = datetime.now()
            await self._execute_approved(record)
            
        elif decision.confidence == DecisionConfidence.MEDIUM:
            # 中置信度：快速确认，超时自动执行
            logger.info(f"MEDIUM confidence decision queued: {decision.exchange_id}")
            asyncio.create_task(self._auto_timeout(record, timeout=30))
            
        elif decision.confidence == DecisionConfidence.LOW:
            # 低置信度：等待人工确认
            logger.info(f"LOW confidence decision awaiting approval: {decision.exchange_id}")
            asyncio.create_task(self._auto_timeout(record, timeout=3600))
            
        else:
            # REJECT：直接拒绝
            record.status = ApprovalStatus.REJECTED
            record.human_reason = "Confidence below threshold"
            logger.info(f"REJECTED decision: {decision.exchange_id}")
        
        return record
    
    async def _auto_timeout(self, record: ApprovalRecord, timeout: int):
        """自动超时处理"""
        await asyncio.sleep(timeout)
        
        if record.status == ApprovalStatus.PENDING:
            # 超时自动执行
            record.status = ApprovalStatus.TIMEOUT_AUTO
            record.decided_at = datetime.now()
            logger.info(f"Auto-executed after timeout: {record.exchange_id}")
            await self._execute_approved(record)
    
    async def _execute_approved(self, record: ApprovalRecord):
        """执行已批准的决策"""
        record.executed_at = datetime.now()
        callbacks = self.approval_callbacks.get(record.record_id, {})
        on_approved = callbacks.get("approved")
        
        if on_approved:
            try:
                result = await on_approved(record)
                record.outcome = "success" if result else "failure"
            except Exception as e:
                logger.error(f"Execution failed: {e}")
                record.outcome = f"error: {str(e)}"
        
        # 保存记录
        self._save_approval_record(record)
    
    def human_approve(self, record_id: str, reason: str = "") -> ApprovalRecord:
        """人工批准"""
        record = self.pending_approvals.get(record_id)
        if not record or record.status != ApprovalStatus.PENDING:
            raise ValueError(f"Record not found or not pending: {record_id}")
        
        record.status = ApprovalStatus.APPROVED
        record.human_action = HumanAction.APPROVE
        record.human_reason = reason
        record.decided_at = datetime.now()
        
        logger.info(f"Human approved: {record.exchange_id}, reason: {reason}")
        
        # 触发执行
        asyncio.create_task(self._execute_approved(record))
        
        return record
    
    def human_reject(self, record_id: str, reason: str = "") -> ApprovalRecord:
        """人工拒绝"""
        record = self.pending_approvals.get(record_id)
        if not record or record.status != ApprovalStatus.PENDING:
            raise ValueError(f"Record not found or not pending: {record_id}")
        
        record.status = ApprovalStatus.REJECTED
        record.human_action = HumanAction.REJECT
        record.human_reason = reason
        record.decided_at = datetime.now()
        
        logger.info(f"Human rejected: {record.exchange_id}, reason: {reason}")
        
        # 触发拒绝回调
        callbacks = self.approval_callbacks.get(record_id, {})
        on_rejected = callbacks.get("rejected")
        if on_rejected:
            asyncio.create_task(on_rejected(record))
        
        self._save_approval_record(record)
        return record
    
    def human_modify(self, record_id: str, modifications: Dict, reason: str = "") -> ApprovalRecord:
        """人工修改后执行"""
        record = self.pending_approvals.get(record_id)
        if not record or record.status != ApprovalStatus.PENDING:
            raise ValueError(f"Record not found or not pending: {record_id}")
        
        record.status = ApprovalStatus.MODIFIED
        record.human_action = HumanAction.MODIFY
        record.human_reason = reason
        record.modification = modifications
        record.decided_at = datetime.now()
        
        logger.info(f"Human modified: {record.exchange_id}, modifications: {modifications}")
        
        # 修改后按批准处理（使用修改后的参数）
        asyncio.create_task(self._execute_approved(record))
        
        return record
    
    def _save_approval_record(self, record: ApprovalRecord):
        """保存审批记录到数据库"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """INSERT INTO approval_records 
               (record_id, decision_id, exchange_id, status, suggested_action,
                human_action, human_reason, modification, created_at, 
                decided_at, executed_at, outcome)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                record.record_id,
                record.decision_id,
                record.exchange_id,
                record.status.name,
                record.suggested_action,
                record.human_action.name if record.human_action else None,
                record.human_reason,
                json.dumps(record.modification) if record.modification else None,
                record.created_at.isoformat(),
                record.decided_at.isoformat() if record.decided_at else None,
                record.executed_at.isoformat() if record.executed_at else None,
                record.outcome,
            )
        )
        conn.commit()
        conn.close()
    
    def get_pending_suggestions(self) -> List[SuggestionCard]:
        """获取所有待处理建议"""
        suggestions = []
        for record_id, record in self.pending_approvals.items():
            if record.status == ApprovalStatus.PENDING:
                # 从原始决策重建建议卡片
                # 实际实现中应该缓存建议卡片
                pass
        return suggestions
    
    def get_approval_history(self, exchange_id: Optional[str] = None, limit: int = 50) -> List[Dict]:
        """获取审批历史"""
        conn = self._get_db()
        cur = conn.cursor()
        
        if exchange_id:
            cur.execute(
                """SELECT * FROM approval_records 
                   WHERE exchange_id = ? 
                   ORDER BY created_at DESC LIMIT ?""",
                (exchange_id, limit)
            )
        else:
            cur.execute(
                "SELECT * FROM approval_records ORDER BY created_at DESC LIMIT ?",
                (limit,)
            )
        
        rows = cur.fetchall()
        conn.close()
        
        return [dict(r) for r in rows]
```

---

### 3.6 策略学习模块 (Strategy Learning)

#### 3.6.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                  Strategy Learning Module                   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              特征向量构建器 (Feature Builder)           │   │
│  │  将每次决策的上下文转换为特征向量                       │   │
│  │  特征维度：                                             │   │
│  │  - 交易所属性（省份、级别、类型）                       │   │
│  │  - 时间特征（小时、星期、节假日）                       │   │
│  │  - 历史特征（失败率、平均质量、更新频率）               │   │
│  │  - 信号特征（各引擎的原始信号值）                       │   │
│  │  - 决策特征（策略类型、优先级）                         │   │
│  └─────────────────────────────────────────────────────┘   │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              反馈收集器 (Feedback Collector)            │   │
│  │  收集执行结果和人工反馈                                 │   │
│  │  反馈类型：                                             │   │
│  │  - 执行成功/失败                                        │   │
│  │  - 爬取数据量                                           │   │
│  │  - 质量评分                                             │   │
│  │  - 人工干预类型（批准/拒绝/修改）                       │   │
│  │  - 人工干预原因                                         │   │
│  └─────────────────────────────────────────────────────┘   │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              成功/失败模式库 (Pattern Library)          │   │
│  │  存储成功和失败的特征模式                               │   │
│  │  {                                                     │   │
│  │    "success_patterns": [                               │   │
│  │      {"features": [...], "context": {...}, "count": n}│   │
│  │    ],                                                  │   │
│  │    "failure_patterns": [                               │   │
│  │      {"features": [...], "context": {...}, "count": n}│   │
│  │    ]                                                   │   │
│  │  }                                                     │   │
│  └─────────────────────────────────────────────────────┘   │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              模型优化器 (Model Optimizer)               │   │
│  │  基于反馈优化决策权重和策略                             │   │
│  │  优化目标：                                            │   │
│  │  - 最大化成功率                                        │   │
│  │  - 最小化人工干预率                                    │   │
│  │  - 最大化数据质量                                      │   │
│  │  - 最小化资源消耗                                      │   │
│  └─────────────────────────────────────────────────────┘   │
│                              │                              │
│                              ▼                              │
│  ┌─────────────────────────────────────────────────────┐   │
│  │              权重更新器 (Weight Updater)                │   │
│  │  将优化后的权重应用到决策引擎                           │   │
│  │  更新：信号权重、置信度阈值、策略选择规则               │   │
│  └─────────────────────────────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

#### 3.6.2 核心类设计

```python
# scheduler/learning_engine.py

from dataclasses import dataclass, field
from typing import Dict, List, Optional, Any, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
import json
import logging
import statistics

logger = logging.getLogger("ISDE.Learning")


@dataclass
class DecisionFeatureVector:
    """决策特征向量"""
    exchange_id: str
    decision_id: str
    
    # 交易所属性特征
    province_tier: int          # 1=一线, 2=二线, 3=其他
    exchange_level: int         # 1=国家级, 2=省级, 3=市级
    exchange_type: int        # 1=综合, 2=医疗, 3=行业
    
    # 时间特征
    hour_of_day: int
    day_of_week: int
    is_weekend: bool
    is_holiday: bool
    
    # 历史特征
    historical_fail_rate: float
    avg_quality_score: float
    avg_update_interval_hours: float
    total_crawl_count: int
    
    # 信号特征
    timing_signal: float
    value_signal: float
    quality_signal: float
    
    # 决策特征
    chosen_strategy: int        # 策略编码
    priority: int
    confidence_score: float
    
    # 结果（训练时填充）
    outcome: Optional[str] = None      # success / failure
    data_count: int = 0
    quality_score: float = 0.0
    human_intervened: bool = False
    
    def to_array(self) -> List[float]:
        """转换为数值数组（用于机器学习）"""
        return [
            self.province_tier,
            self.exchange_level,
            self.exchange_type,
            self.hour_of_day / 24,
            self.day_of_week / 7,
            float(self.is_weekend),
            float(self.is_holiday),
            self.historical_fail_rate,
            self.avg_quality_score / 100,
            self.avg_update_interval_hours / 168,  # 归一化到周
            min(self.total_crawl_count / 100, 1.0),
            self.timing_signal,
            self.value_signal,
            self.quality_signal,
            self.chosen_strategy / 6,  # 假设6种策略
            self.priority / 10,
            self.confidence_score,
        ]


@dataclass
class Pattern:
    """成功/失败模式"""
    pattern_id: str
    pattern_type: str           # "success" / "failure"
    feature_signature: str      # 特征签名（用于匹配）
    feature_ranges: Dict        # 特征范围
    context: Dict               # 上下文信息
    occurrence_count: int = 0
    success_count: int = 0
    last_seen: datetime = field(default_factory=datetime.now)
    
    def match_score(self, features: DecisionFeatureVector) -> float:
        """计算与特征向量的匹配度"""
        # 简化实现：基于特征签名匹配
        return 0.0  # 实际实现需要更复杂的匹配逻辑


class StrategyLearningEngine:
    """
    策略学习引擎
    
    学习机制：
    1. 记录每次决策的完整上下文和结果
    2. 识别成功/失败模式
    3. 优化决策权重
    4. 更新策略选择规则
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.pattern_library: Dict[str, List[Pattern]] = {
            "success": [],
            "failure": [],
        }
        self.feature_history: List[DecisionFeatureVector] = []
        self.optimal_weights: Dict[str, float] = {}
        self._load_patterns()
    
    def _get_db(self):
        import sqlite3
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def _load_patterns(self):
        """从数据库加载已学习的模式"""
        try:
            conn = self._get_db()
            cur = conn.cursor()
            cur.execute("SELECT * FROM learned_patterns")
            for row in cur.fetchall():
                pattern = Pattern(
                    pattern_id=row["pattern_id"],
                    pattern_type=row["pattern_type"],
                    feature_signature=row["feature_signature"],
                    feature_ranges=json.loads(row["feature_ranges"]),
                    context=json.loads(row["context"]) if row["context"] else {},
                    occurrence_count=row["occurrence_count"],
                    success_count=row["success_count"],
                    last_seen=datetime.fromisoformat(row["last_seen"]),
                )
                self.pattern_library[row["pattern_type"]].append(pattern)
            conn.close()
            logger.info(f"Loaded {len(self.pattern_library['success'])} success patterns, "
                       f"{len(self.pattern_library['failure'])} failure patterns")
        except Exception as e:
            logger.warning(f"Failed to load patterns: {e}")
    
    def build_feature_vector(self, decision, exchange_info: Dict) -> DecisionFeatureVector:
        """构建决策特征向量"""
        now = datetime.now()
        
        # 省份分级
        tier1 = {"广东", "北京", "上海", "浙江", "江苏", "山东"}
        tier2 = {"四川", "湖北", "福建", "湖南", "河南", "安徽"}
        province = exchange_info.get("province", "")
        province_tier = 1 if province in tier1 else (2 if province in tier2 else 3)
        
        # 交易所级别
        level = exchange_info.get("level", "")
        exchange_level = 1 if "国家" in level else (2 if "省" in level else 3)
        
        # 交易所类型
        ex_type = exchange_info.get("type", "")
        exchange_type = 2 if "医疗" in ex_type else (1 if "综合" in ex_type else 3)
        
        # 历史统计
        conn = self._get_db()
        cur = conn.cursor()
        
        # 失败率
        cur.execute(
            """SELECT 
                COUNT(*) as total,
                SUM(CASE WHEN status = 'failed' THEN 1 ELSE 0 END) as failed
               FROM crawl_logs WHERE exchange_id = ?""",
            (decision.exchange_id,)
        )
        fail_row = cur.fetchone()
        fail_rate = (fail_row["failed"] / fail_row["total"] 
                     if fail_row and fail_row["total"] > 0 else 0.0)
        
        # 平均质量
        cur.execute(
            """SELECT AVG(overall_score) as avg_q
               FROM dataset_quality q
               JOIN datasets d ON q.dataset_id = d.id
               WHERE d.exchange_id = ?""",
            (decision.exchange_id,)
        )
        quality_row = cur.fetchone()
        avg_quality = quality_row["avg_q"] or 50.0
        
        # 总爬取次数
        total_crawls = fail_row["total"] if fail_row else 0
        
        conn.close()
        
        # 策略编码
        strategy_map = {
            "FULL_CRAWL": 1, "LIST_ONLY": 2, "INCREMENTAL": 3,
            "DEEP_CRAWL": 4, "QUICK_CHECK": 5, "ADAPTIVE": 6,
        }
        
        return DecisionFeatureVector(
            exchange_id=decision.exchange_id,
            decision_id=decision.decision_id,
            province_tier=province_tier,
            exchange_level=exchange_level,
            exchange_type=exchange_type,
            hour_of_day=now.hour,
            day_of_week=now.weekday(),
            is_weekend=now.weekday() >= 5,
            is_holiday=False,  # 需要节假日库
            historical_fail_rate=fail_rate,
            avg_quality_score=avg_quality,
            avg_update_interval_hours=168,  # 默认一周
            total_crawl_count=total_crawls,
            timing_signal=0.5,  # 从决策中提取
            value_signal=0.5,
            quality_signal=0.5,
            chosen_strategy=strategy_map.get(decision.strategy.name, 6),
            priority=decision.priority,
            confidence_score=decision.confidence_score,
        )
    
    def record_outcome(self, feature_vector: DecisionFeatureVector, 
                       outcome: str, data_count: int = 0, 
                       quality_score: float = 0.0,
                       human_intervened: bool = False):
        """记录决策结果"""
        feature_vector.outcome = outcome
        feature_vector.data_count = data_count
        feature_vector.quality_score = quality_score
        feature_vector.human_intervened = human_intervened
        
        self.feature_history.append(feature_vector)
        
        # 更新模式库
        self._update_patterns(feature_vector)
        
        # 保存到数据库
        self._save_feature_vector(feature_vector)
        
        logger.info(
            f"Recorded outcome for {feature_vector.exchange_id}: "
            f"{outcome}, quality={quality_score:.1f}, "
            f"human_intervened={human_intervened}"
        )
    
    def _update_patterns(self, feature_vector: DecisionFeatureVector):
        """更新模式库"""
        pattern_type = "success" if feature_vector.outcome == "success" else "failure"
        
        # 生成特征签名（简化：基于关键特征的组合）
        signature = (
            f"p{feature_vector.province_tier}_"
            f"l{feature_vector.exchange_level}_"
            f"s{feature_vector.chosen_strategy}_"
            f"h{feature_vector.hour_of_day}"
        )
        
        # 查找或创建模式
        existing = None
        for p in self.pattern_library[pattern_type]:
            if p.feature_signature == signature:
                existing = p
                break
        
        if existing:
            existing.occurrence_count += 1
            if feature_vector.outcome == "success":
                existing.success_count += 1
            existing.last_seen = datetime.now()
        else:
            new_pattern = Pattern(
                pattern_id=f"{pattern_type}_{signature}_{datetime.now().timestamp()}",
                pattern_type=pattern_type,
                feature_signature=signature,
                feature_ranges={"signature": signature},
                context={"exchange_id": feature_vector.exchange_id},
                occurrence_count=1,
                success_count=1 if feature_vector.outcome == "success" else 0,
            )
            self.pattern_library[pattern_type].append(new_pattern)
    
    def optimize_weights(self) -> Dict[str, float]:
        """
        优化决策权重
        
        基于历史数据，使用简单的梯度下降思想优化权重
        """
        if len(self.feature_history) < 10:
            logger.info("Not enough data for weight optimization")
            return {}
        
        # 分析不同权重组合的成功率
        # 简化实现：基于信号值与结果的相关性调整权重
        
        timing_correlation = self._calculate_correlation("timing_signal")
        value_correlation = self._calculate_correlation("value_signal")
        quality_correlation = self._calculate_correlation("quality_signal")
        
        # 归一化权重
        total = timing_correlation + value_correlation + quality_correlation
        if total == 0:
            return {}
        
        new_weights = {
            "timing": timing_correlation / total,
            "value": value_correlation / total,
            "quality": quality_correlation / total,
        }
        
        # 平滑更新（避免剧烈变化）
        smoothing = 0.7  # 保留70%旧权重
        for key in new_weights:
            old_weight = self.optimal_weights.get(key, 0.33)
            new_weights[key] = old_weight * smoothing + new_weights[key] * (1 - smoothing)
        
        self.optimal_weights = new_weights
        
        logger.info(f"Optimized weights: {new_weights}")
        return new_weights
    
    def _calculate_correlation(self, signal_name: str) -> float:
        """计算信号与成功率的相关性"""
        # 简化实现：计算信号值在成功/失败中的均值差异
        success_signals = []
        failure_signals = []
        
        for fv in self.feature_history:
            signal_value = getattr(fv, signal_name, 0.5)
            if fv.outcome == "success":
                success_signals.append(signal_value)
            else:
                failure_signals.append(signal_value)
        
        if not success_signals or not failure_signals:
            return 0.5
        
        success_mean = statistics.mean(success_signals)
        failure_mean = statistics.mean(failure_signals)
        
        # 差异越大，相关性越强
        correlation = abs(success_mean - failure_mean)
        return max(0.1, correlation)  # 最小0.1避免除零
    
    def get_optimal_weights(self) -> Dict[str, float]:
        """获取当前最优权重"""
        if not self.optimal_weights:
            self.optimize_weights()
        return self.optimal_weights
    
    def predict_success_probability(self, feature_vector: DecisionFeatureVector) -> float:
        """预测决策成功概率"""
        # 基于模式匹配预测
        success_matches = 0
        failure_matches = 0
        
        for pattern in self.pattern_library["success"]:
            score = pattern.match_score(feature_vector)
            success_matches += score * pattern.occurrence_count
        
        for pattern in self.pattern_library["failure"]:
            score = pattern.match_score(feature_vector)
            failure_matches += score * pattern.occurrence_count
        
        total = success_matches + failure_matches
        if total == 0:
            return 0.5  # 未知，给中等概率
        
        return success_matches / total
    
    def _save_feature_vector(self, feature_vector: DecisionFeatureVector):
        """保存特征向量到数据库"""
        conn = self._get_db()
        cur = conn.cursor()
        
        cur.execute(
            """INSERT INTO decision_features
               (decision_id, exchange_id, features_json, outcome, 
                data_count, quality_score, human_intervened, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                feature_vector.decision_id,
                feature_vector.exchange_id,
                json.dumps(feature_vector.to_array()),
                feature_vector.outcome,
                feature_vector.data_count,
                feature_vector.quality_score,
                feature_vector.human_intervened,
                datetime.now().isoformat(),
            )
        )
        conn.commit()
        conn.close()
    
    def get_learning_report(self) -> Dict:
        """生成学习报告"""
        total = len(self.feature_history)
        if total == 0:
            return {"status": "no_data"}
        
        success_count = sum(1 for fv in self.feature_history if fv.outcome == "success")
        human_intervention_count = sum(1 for fv in self.feature_history if fv.human_intervened)
        
        return {
            "total_decisions": total,
            "success_rate": round(success_count / total, 3),
            "human_intervention_rate": round(human_intervention_count / total, 3),
            "success_patterns": len(self.pattern_library["success"]),
            "failure_patterns": len(self.pattern_library["failure"]),
            "current_weights": self.optimal_weights,
            "recommendations": self._generate_recommendations(),
        }
    
    def _generate_recommendations(self) -> List[str]:
        """生成优化建议"""
        recommendations = []
        
        # 分析失败模式
        failure_patterns = self.pattern_library["failure"]
        if failure_patterns:
            most_common = max(failure_patterns, key=lambda p: p.occurrence_count)
            recommendations.append(
                f"常见失败模式: {most_common.feature_signature} "
                f"(发生{most_common.occurrence_count}次)"
            )
        
        # 分析人工干预率
        if self.feature_history:
            human_rate = sum(1 for fv in self.feature_history if fv.human_intervened) / len(self.feature_history)
            if human_rate > 0.3:
                recommendations.append(f"人工干预率较高({human_rate:.0%})，建议调整置信度阈值")
        
        return recommendations
```

---

## 4. 数据流设计

### 4.1 主调度流程数据流

```
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│   触发源    │────▶│  信号收集   │────▶│  决策融合   │────▶│  人机协同   │
│             │     │             │     │             │     │             │
│ - 定时触发  │     │ 各引擎输出  │     │ 加权计算    │     │ 置信度判断  │
│ - 事件触发  │     │ 信号向量    │     │ 规则修正    │     │ 审批流      │
│ - 手动触发  │     │             │     │             │     │             │
└─────────────┘     └─────────────┘     └─────────────┘     └──────┬──────┘
                                                                   │
                                                                   ▼
┌─────────────┐     ┌─────────────┐     ┌─────────────┐     ┌─────────────┐
│  策略学习   │◀────│  结果反馈   │◀────│  质量验证   │◀────│  执行爬取   │
│             │     │             │     │             │     │             │
│ - 记录特征  │     │ - 执行结果  │     │ - 完整性    │     │ - 任务队列  │
│ - 更新权重  │     │ - 人工反馈  │     │ - 一致性    │     │ - 资源调度  │
│ - 优化模型  │     │ - 质量评分  │     │ - 异常检测  │     │ - 执行器    │
└─────────────┘     └─────────────┘     └─────────────┘     └─────────────┘
```

### 4.2 详细数据流图

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              数据流详细设计                                  │
└─────────────────────────────────────────────────────────────────────────────┘

[触发阶段]
  │
  ├─▶ 定时触发器 (Cron Trigger)
  │    输入: 调度配置 (interval, cron expression)
  │    输出: 触发事件 {type: "scheduled", timestamp}
  │
  ├─▶ 事件触发器 (Event Trigger)
  │    输入: 外部事件 (交易所公告、数据更新通知)
  │    输出: 触发事件 {type: "event", source, payload}
  │
  └─▶ 手动触发器 (Manual Trigger)
       输入: 用户请求 {exchange_id, strategy, priority}
       输出: 触发事件 {type: "manual", user_id, params}

[信号收集阶段]
  │
  ├─▶ 价值评估引擎
  │    输入: exchange_id, 交易所属性, 历史数据
  │    输出: 价值信号 {source: "value", value, weight, metadata}
  │    数据查询: exchanges表, datasets表, crawl_logs表
  │
  ├─▶ 时机预测引擎
  │    输入: exchange_id, 历史爬取时间序列
  │    输出: 时机信号 {source: "timing", value, weight, metadata}
  │    数据查询: crawl_logs表 (时间序列分析)
  │
  ├─▶ 质量预检引擎
  │    输入: exchange_id, URL, 历史质量记录
  │    输出: 质量信号 {source: "quality", value, weight, metadata}
  │    数据查询: exchanges表, dataset_quality表, crawl_logs表
  │    外部请求: HTTP HEAD 请求检测可达性
  │
  └─▶ 历史信号引擎
       输入: exchange_id, 历史成功/失败记录
       输出: 历史信号 {source: "history", value, weight, metadata}
       数据查询: crawl_logs表, approval_records表

[决策融合阶段]
  │
  ├─▶ 信号加权融合
  │    输入: [信号1, 信号2, ...], 权重配置
  │    输出: 综合得分, 决策理由, 风险标记
  │    计算: score = Σ(signal.value × weight) / Σ(weight)
  │
  ├─▶ 策略选择
  │    输入: 综合得分, 信号详情
  │    输出: 执行策略 (FULL_CRAWL / LIST_ONLY / ...)
  │    规则: 基于得分区间和信号类型选择策略
  │
  ├─▶ 置信度评估
  │    输入: 综合得分, 信号一致性, 历史成功率
  │    输出: 置信度等级 (HIGH / MEDIUM / LOW / REJECT)
  │    计算: confidence = score × signal_consistency × historical_success_rate
  │
  └─▶ 决策生成
       输入: 所有中间结果
       输出: CrawlDecision 对象
       存储: decision_history (内存), decision_records (数据库)

[人机协同阶段]
  │
  ├─▶ 建议卡片生成
  │    输入: CrawlDecision
  │    输出: SuggestionCard (人类可读格式)
  │    转换: 技术参数 → 业务语言
  │
  ├─▶ 审批流路由
  │    输入: 置信度等级, 建议卡片
  │    输出: 审批记录, 处理方式
  │    路由规则:
  │      HIGH → 自动执行
  │      MEDIUM → 快速确认 (30s超时自动)
  │      LOW → 人工确认 (1h等待)
  │      REJECT → 记录并跳过
  │
  └─▶ 审批状态管理
       输入: 人工操作 (approve/reject/modify/snooze)
       输出: 更新后的审批记录
       状态转换: PENDING → APPROVED/REJECTED/MODIFIED/TIMEOUT_AUTO

[执行阶段]
  │
  ├─▶ 任务入队
  │    输入: 已批准的决策
  │    输出: 任务对象 {task_id, priority, params}
  │    队列: 优先级队列 (按 priority 排序)
  │
  ├─▶ 资源调度
  │    输入: 任务队列, 资源状态
  │    输出: 执行计划 {task_id, executor, start_time}
  │    约束: 并发数限制, 资源配额, 交易所访问频率限制
  │
  ├─▶ 执行器执行
  │    输入: 执行计划, 爬虫配置
  │    输出: 爬取结果 {items, raw_data, metadata}
  │    外部交互: HTTP请求 → 交易所网站
  │
  └─▶ 结果存储
       输入: 爬取结果
       输出: 数据库记录 (datasets表, crawl_logs表)
       处理: 数据清洗, 去重, 格式转换

[质量验证阶段]
  │
  ├─▶ 完整性检查
  │    输入: 爬取结果, 预期字段列表
  │    输出: 完整度得分, 缺失字段列表
  │
  ├─▶ 一致性检查
  │    输入: 新数据, 历史数据
  │    输出: 一致度得分, 价格变化标记
  │
  ├─▶ 异常检测
  │    输入: 爬取结果, 历史统计
  │    输出: 异常标记列表
  │    检测: 价格突变, 数据量突变, 格式异常
  │
  └─▶ 质量评分
       输入: 各维度检查结果
       输出: 综合质量评分, 质量报告
       存储: dataset_quality表

[反馈学习阶段]
  │
  ├─▶ 特征向量构建
  │    输入: 决策上下文, 执行结果
  │    输出: DecisionFeatureVector
  │
  ├─▶ 结果记录
  │    输入: 特征向量, 结果
  │    输出: 训练样本
  │    存储: decision_features表
  │
  ├─▶ 模式识别
  │    输入: 训练样本集合
  │    输出: 成功/失败模式
  │    存储: learned_patterns表
  │
  └─▶ 权重优化
       输入: 历史样本, 当前权重
       输出: 优化后的权重配置
       更新: 决策引擎权重配置
```

### 4.3 数据流代码示例

```python
# scheduler/dataflow.py

"""
数据流编排器 - 将各模块串联成完整流程
"""

import asyncio
from typing import List, Dict, Optional
from datetime import datetime
import logging

logger = logging.getLogger("ISDE.DataFlow")


class SchedulingDataFlow:
    """
    调度数据流编排器
    
    将信号收集 → 决策融合 → 人机协同 → 执行 → 验证 → 学习
    串联成完整流程
    """
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        
        # 初始化各引擎
        from scheduler.intelligent_orchestrator import DecisionOrchestrator
        from scheduler.value_engine import ValueAssessmentEngine
        from scheduler.timing_engine import TimingPredictionEngine
        from scheduler.quality_prepost_engine import QualityPrePostEngine
        from scheduler.human_in_the_loop import HumanInTheLoop
        from scheduler.learning_engine import StrategyLearningEngine
        
        self.learning_engine = StrategyLearningEngine(db_path)
        self.orchestrator = DecisionOrchestrator(db_path, self.learning_engine)
        self.value_engine = ValueAssessmentEngine(db_path)
        self.timing_engine = TimingPredictionEngine(db_path)
        
        # 质量引擎需要延迟初始化（依赖现有 QualityEngine）
        self.quality_engine = None
        self.quality_prepost = None
        
        self.human_loop = HumanInTheLoop(db_path)
        
        # 注册信号收集器
        self._register_signal_collectors()
    
    def _init_quality_engine(self):
        """延迟初始化质量引擎"""
        if self.quality_engine is None:
            from storage.quality_engine import QualityEngine
            self.quality_engine = QualityEngine(self.db_path)
            self.quality_prepost = QualityPrePostEngine(self.db_path, self.quality_engine)
            
            # 重新注册质量信号收集器
            self.orchestrator.register_signal_collector(
                self.quality_prepost.get_quality_signal
            )
    
    def _register_signal_collectors(self):
        """注册所有信号收集器到决策协调器"""
        self.orchestrator.register_signal_collector(
            self.value_engine.get_value_signal
        )
        self.orchestrator.register_signal_collector(
            self.timing_engine.get_timing_signal
        )
        # 质量信号在 _init_quality_engine 中注册
    
    async def run_single_decision_flow(self, exchange_id: str) -> Dict:
        """
        运行单个交易所的完整决策流程
        
        返回流程执行结果
        """
        self._init_quality_engine()
        
        flow_result = {
            "exchange_id": exchange_id,
            "started_at": datetime.now().isoformat(),
            "steps": [],
        }
        
        try:
            # Step 1: 收集信号
            logger.info(f"[Flow] Step 1: Collecting signals for {exchange_id}")
            signals = self.orchestrator.collect_signals(exchange_id)
            flow_result["steps"].append({
                "step": "signal_collection",
                "signals": [{"source": s.source, "value": s.value} for s in signals],
                "status": "success",
            })
            
            # Step 2: 生成决策
            logger.info(f"[Flow] Step 2: Making decision for {exchange_id}")
            decision = self.orchestrator.make_decision(exchange_id)
            flow_result["steps"].append({
                "step": "decision",
                "decision": decision.to_dict(),
                "status": "success",
            })
            
            # Step 3: 人机协同
            logger.info(f"[Flow] Step 3: Human-in-the-loop for {exchange_id}")
            
            # 定义执行回调
            async def on_approved(record):
                return await self._execute_crawl(decision, record)
            
            async def on_rejected(record):
                logger.info(f"Crawl rejected for {exchange_id}")
                return False
            
            approval_record = await self.human_loop.request_approval(
                decision, on_approved, on_rejected
            )
            flow_result["steps"].append({
                "step": "human_in_the_loop",
                "approval_status": approval_record.status.name,
                "status": "success",
            })
            
            # 如果已执行（高置信度自动执行），结果已在回调中
            # 如果等待人工确认，流程在这里返回 pending 状态
            
            flow_result["status"] = approval_record.status.name
            
        except Exception as e:
            logger.error(f"[Flow] Error in decision flow for {exchange_id}: {e}")
            flow_result["steps"].append({
                "step": "error",
                "error": str(e),
                "status": "failed",
            })
            flow_result["status"] = "error"
        
        flow_result["finished_at"] = datetime.now().isoformat()
        return flow_result
    
    async def _execute_crawl(self, decision, approval_record) -> bool:
        """执行爬取（被回调调用）"""
        from scheduler import get_scheduler
        
        exchange_id = decision.exchange_id
        strategy = decision.strategy
        
        logger.info(f"[Flow] Executing crawl for {exchange_id} with strategy {strategy.name}")
        
        try:
            # 根据策略选择执行方式
            if strategy.name == "LIST_ONLY":
                job_type = "list"
            elif strategy.name == "FULL_CRAWL":
                job_type = "full"
            elif strategy.name == "INCREMENTAL":
                job_type = "list"  # 增量也先列列表
            else:
                job_type = "list"
            
            # 执行爬取
            scheduler = get_scheduler()
            result = scheduler.run_crawl_job(exchange_id, job_type)
            
            # 爬后验证
            if self.quality_prepost:
                validation = self.quality_prepost.post_crawl_validate(
                    exchange_id, 
                    approval_record.record_id
                )
                
                # 记录学习样本
                exchange_info = self._get_exchange_info(exchange_id)
                feature_vector = self.learning_engine.build_feature_vector(
                    decision, exchange_info
                )
                
                self.learning_engine.record_outcome(
                    feature_vector,
                    outcome="success" if result.get("success") else "failure",
                    data_count=result.get("items", 0),
                    quality_score=validation.completeness_score * 100,
                    human_intervened=approval_record.human_action is not None,
                )
            
            return result.get("success", False)
            
        except Exception as e:
            logger.error(f"[Flow] Crawl execution failed: {e}")
            
            # 记录失败
            if self.learning_engine:
                exchange_info = self._get_exchange_info(exchange_id)
                feature_vector = self.learning_engine.build_feature_vector(
                    decision, exchange_info
                )
                self.learning_engine.record_outcome(
                    feature_vector,
                    outcome="failure",
                    human_intervened=approval_record.human_action is not None,
                )
            
            return False
    
    def _get_exchange_info(self, exchange_id: str) -> Dict:
        """获取交易所信息"""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT * FROM exchanges WHERE exchange_id = ?", (exchange_id,))
        row = cur.fetchone()
        conn.close()
        return dict(row) if row else {}
    
    async def run_batch_decision_flow(self, exchange_ids: List[str]) -> List[Dict]:
        """批量运行决策流程"""
        results = []
        for eid in exchange_ids:
            result = await self.run_single_decision_flow(eid)
            results.append(result)
            # 间隔避免并发过高
            await asyncio.sleep(1)
        return results
    
    async def run_scheduled_cycle(self):
        """运行一个完整的调度周期"""
        logger.info("[Flow] Starting scheduled cycle")
        
        # 1. 获取所有活跃交易所
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        cur = conn.cursor()
        cur.execute("SELECT exchange_id FROM exchanges WHERE status = 'active'")
        exchange_ids = [r["exchange_id"] for r in cur.fetchall()]
        conn.close()
        
        logger.info(f"[Flow] Found {len(exchange_ids)} active exchanges")
        
        # 2. 批量决策
        decisions = self.orchestrator.batch_decide(exchange_ids)
        
        # 3. 过滤出需要执行的决策
        executable = [d for d in decisions if d.should_crawl]
        logger.info(f"[Flow] {len(executable)}/{len(decisions)} decisions approved for execution")
        
        # 4. 逐个执行（或按优先级批量）
        results = []
        for decision in executable[:10]:  # 每周期最多10个
            result = await self.run_single_decision_flow(decision.exchange_id)
            results.append(result)
        
        # 5. 触发权重优化（每10次周期）
        if len(self.learning_engine.feature_history) % 10 == 0:
            self.learning_engine.optimize_weights()
        
        logger.info(f"[Flow] Scheduled cycle completed, {len(results)} flows executed")
        return results
```

---

## 5. API 设计

### 5.1 RESTful API 规范

#### 5.1.1 决策 API

```
POST /api/isde/decisions/single
请求体:
{
  "exchange_id": "beijing_data_exchange",
  "force_decision": false,       // 是否强制生成决策（忽略缓存）
  "context": {}                   // 额外上下文
}

响应:
{
  "decision_id": "uuid",
  "exchange_id": "beijing_data_exchange",
  "should_crawl": true,
  "confidence": "HIGH",
  "confidence_score": 0.92,
  "strategy": "FULL_CRAWL",
  "priority": 9,
  "reason": "value: 0.85 | timing: 0.78 | quality: 0.95",
  "risk_flags": [],
  "estimated_cost": {
    "tokens": 5000,
    "time_sec": 300
  },
  "requires_approval": false,
  "suggestion_card": {
    "title": "建议完整爬取：北京国际大数据交易所",
    "priority": 9,
    "confidence_level": "HIGH",
    "reason": "价值高(0.85) + 数据已过期7天 + 质量良好",
    "actions": ["approve", "modify", "reject"]
  }
}
```

```
POST /api/isde/decisions/batch
请求体:
{
  "exchange_ids": ["beijing", "shanghai", "guangdong"],
  "max_decisions": 10,
  "min_confidence": 0.3
}

响应:
{
  "total": 3,
  "decisions": [
    { /* 单个决策结果 */ },
    { /* ... */ }
  ],
  "summary": {
    "auto_execute": 2,
    "need_approval": 0,
    "rejected": 1
  }
}
```

#### 5.1.2 审批 API

```
GET /api/isde/approvals/pending
查询参数:
  - limit: 20 (默认)
  - offset: 0

响应:
{
  "total": 5,
  "items": [
    {
      "record_id": "uuid",
      "decision_id": "uuid",
      "exchange_id": "shanghai_data_exchange",
      "exchange_name": "上海数据交易所",
      "status": "PENDING",
      "suggested_action": "FULL_CRAWL",
      "priority": 8,
      "confidence_score": 0.72,
      "reason": "价值高 + 时机合适",
      "created_at": "2024-01-15T10:00:00Z",
      "expires_at": "2024-01-15T11:00:00Z",
      "time_remaining_sec": 1800
    }
  ]
}
```

```
POST /api/isde/approvals/{record_id}/approve
请求体:
{
  "reason": "确认执行",  // 可选
  "modifications": {}     // 可选，修改参数
}

响应:
{
  "record_id": "uuid",
  "status": "APPROVED",
  "executed_at": "2024-01-15T10:05:00Z",
  "job_id": "uuid"        // 执行任务的ID
}
```

```
POST /api/isde/approvals/{record_id}/reject
请求体:
{
  "reason": "当前不需要爬取"
}

响应:
{
  "record_id": "uuid",
  "status": "REJECTED",
  "human_reason": "当前不需要爬取"
}
```

```
POST /api/isde/approvals/{record_id}/modify
请求体:
{
  "modifications": {
    "strategy": "LIST_ONLY",    // 修改策略
    "priority": 5,              // 修改优先级
    "max_pages": 3              // 修改页数限制
  },
  "reason": "只需要列表页"
}

响应:
{
  "record_id": "uuid",
  "status": "MODIFIED",
  "modifications": {
    "strategy": "LIST_ONLY",
    "priority": 5,
    "max_pages": 3
  },
  "job_id": "uuid"
}
```

#### 5.1.3 信号 API

```
GET /api/isde/signals/{exchange_id}
响应:
{
  "exchange_id": "beijing_data_exchange",
  "signals": [
    {
      "source": "value",
      "type": "overall_value",
      "value": 0.85,
      "weight": 0.3,
      "metadata": {
        "static_score": 0.8,
        "dynamic_score": 0.9,
        "market_score": 0.85
      }
    },
    {
      "source": "timing",
      "type": "optimal_crawl_time",
      "value": 0.78,
      "weight": 0.25,
      "metadata": {
        "optimal_time": "2024-01-15T14:00:00Z",
        "urgency": 0.8,
        "pattern": "daily"
      }
    },
    {
      "source": "quality",
      "type": "pre_crawl_quality",
      "value": 0.95,
      "weight": 0.2,
      "metadata": {
        "accessibility": 1.0,
        "anti_risk": 0.0,
        "fail_rate": 0.05
      }
    }
  ],
  "fused_score": 0.85,
  "fused_reason": "value: 0.85 | timing: 0.78 | quality: 0.95"
}
```

#### 5.1.4 质量预检 API

```
GET /api/isde/quality/precheck/{exchange_id}
响应:
{
  "exchange_id": "beijing_data_exchange",
  "accessibility_score": 1.0,
  "response_time_ms": 1200,
  "anti_detection_risk": 0.0,
  "last_quality_score": 85.5,
  "historical_fail_rate": 0.05,
  "risk_flags": [],
  "recommendation": "条件良好，建议正常执行",
  "checks": {
    "accessibility": {
      "status": "pass",
      "details": "HTTP 200, 1200ms"
    },
    "anti_scraping": {
      "status": "pass",
      "details": "No anti-scraping detected"
    },
    "historical_quality": {
      "status": "pass",
      "details": "Avg quality: 85.5, Fail rate: 5%"
    }
  }
}
```

```
GET /api/isde/quality/postcheck/{exchange_id}?job_id=xxx
响应:
{
  "exchange_id": "beijing_data_exchange",
  "job_id": "uuid",
  "completeness_score": 0.92,
  "consistency_score": 0.88,
  "freshness_score": 1.0,
  "validation_passed": true,
  "anomaly_flags": [],
  "details": {
    "completeness": {
      "total": 50,
      "missing_title": 2,
      "missing_price": 5,
      "missing_description": 3
    },
    "consistency": {
      "sampled": 5,
      "avg_price_score": 88.0
    },
    "freshness": {
      "age_days": 0,
      "status": "very_fresh"
    }
  }
}
```

#### 5.1.5 学习报告 API

```
GET /api/isde/learning/report
响应:
{
  "total_decisions": 156,
  "success_rate": 0.87,
  "human_intervention_rate": 0.12,
  "success_patterns": 23,
  "failure_patterns": 8,
  "current_weights": {
    "timing": 0.28,
    "value": 0.35,
    "quality": 0.22,
    "history": 0.15
  },
  "recommendations": [
    "常见失败模式: p1_l1_s1_h3 (发生12次)",
    "人工干预率较低(12%)，系统运行良好"
  ],
  "recent_improvements": [
    {
      "date": "2024-01-10",
      "metric": "success_rate",
      "before": 0.82,
      "after": 0.87
    }
  ]
}
```

```
GET /api/isde/learning/patterns
查询参数:
  - type: success | failure
  - limit: 20

响应:
{
  "patterns": [
    {
      "pattern_id": "success_p1_l2_s1_h9_1705312800",
      "type": "success",
      "signature": "p1_l2_s1_h9",
      "occurrence_count": 15,
      "success_rate": 0.93,
      "context": {
        "province_tier": 1,
        "exchange_level": 2,
        "strategy": "FULL_CRAWL",
        "hour": 9
      }
    }
  ]
}
```

### 5.2 WebSocket API（实时推送）

```
WebSocket /ws/isde

// 连接后订阅
{
  "action": "subscribe",
  "channels": ["decisions", "approvals", "executions"]
}

// 实时推送 - 新决策生成
{
  "type": "new_decision",
  "data": {
    "decision_id": "uuid",
    "exchange_id": "beijing_data_exchange",
    "confidence": "MEDIUM",
    "requires_approval": true
  }
}

// 实时推送 - 审批状态变更
{
  "type": "approval_status_change",
  "data": {
    "record_id": "uuid",
    "old_status": "PENDING",
    "new_status": "APPROVED",
    "actor": "user_123",
    "timestamp": "2024-01-15T10:05:00Z"
  }
}

// 实时推送 - 执行进度
{
  "type": "execution_progress",
  "data": {
    "job_id": "uuid",
    "exchange_id": "beijing_data_exchange",
    "progress": 0.65,
    "items_processed": 65,
    "items_total": 100,
    "status": "running"
  }
}

// 实时推送 - 质量验证结果
{
  "type": "quality_validation",
  "data": {
    "exchange_id": "beijing_data_exchange",
    "job_id": "uuid",
    "overall_score": 92.5,
    "passed": true,
    "flags": []
  }
}
```

### 5.3 API 实现代码

```python
# server/isde_api.py

"""
ISDE API 路由 - 集成到现有 FastAPI 应用
"""

from fastapi import APIRouter, HTTPException, WebSocket, WebSocketDisconnect
from pydantic import BaseModel, Field
from typing import List, Optional, Dict
import json
import asyncio

router = APIRouter(prefix="/api/isde", tags=["ISDE - 智能调度决策引擎"])


# ============= 请求/响应模型 =============

class SingleDecisionRequest(BaseModel):
    exchange_id: str
    force_decision: bool = False
    context: Dict = Field(default_factory=dict)


class BatchDecisionRequest(BaseModel):
    exchange_ids: List[str]
    max_decisions: int = 10
    min_confidence: float = 0.3


class ApprovalActionRequest(BaseModel):
    reason: Optional[str] = None
    modifications: Optional[Dict] = None


class ModifyApprovalRequest(BaseModel):
    modifications: Dict
    reason: Optional[str] = None


# ============= 决策 API =============

@router.post("/decisions/single")
async def single_decision(req: SingleDecisionRequest):
    """为单个交易所生成智能调度决策"""
    from scheduler.dataflow import SchedulingDataFlow
    
    flow = SchedulingDataFlow(DB_PATH)
    result = await flow.run_single_decision_flow(req.exchange_id)
    
    if result.get("status") == "error":
        raise HTTPException(status_code=500, detail=result)
    
    return result


@router.post("/decisions/batch")
async def batch_decision(req: BatchDecisionRequest):
    """批量生成智能调度决策"""
    from scheduler.intelligent_orchestrator import DecisionOrchestrator
    
    orchestrator = DecisionOrchestrator(DB_PATH)
    decisions = orchestrator.batch_decide(req.exchange_ids)
    
    # 过滤
    filtered = [d for d in decisions if d.confidence_score >= req.min_confidence]
    filtered = filtered[:req.max_decisions]
    
    return {
        "total": len(req.exchange_ids),
        "decisions": [d.to_dict() for d in filtered],
        "summary": {
            "auto_execute": sum(1 for d in filtered if d.confidence.name == "HIGH"),
            "need_approval": sum(1 for d in filtered if d.requires_approval),
            "rejected": sum(1 for d in filtered if d.confidence.name == "REJECT"),
        }
    }


# ============= 审批 API =============

@router.get("/approvals/pending")
def get_pending_approvals(limit: int = 20, offset: int = 0):
    """获取待处理的审批请求"""
    from scheduler.human_in_the_loop import HumanInTheLoop
    
    hitl = HumanInTheLoop(DB_PATH)
    
    # 从数据库查询待处理记录
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    cur = conn.cursor()
    cur.execute(
        """SELECT * FROM approval_records 
           WHERE status = 'PENDING'
           ORDER BY created_at DESC LIMIT ? OFFSET ?""",
        (limit, offset)
    )
    rows = cur.fetchall()
    
    # 获取总数
    cur.execute("SELECT COUNT(*) FROM approval_records WHERE status = 'PENDING'")
    total = cur.fetchone()[0]
    conn.close()
    
    return {
        "total": total,
        "items": [dict(r) for r in rows]
    }


@router.post("/approvals/{record_id}/approve")
def approve_decision(record_id: str, req: ApprovalActionRequest):
    """批准决策"""
    from scheduler.human_in_the_loop import HumanInTheLoop
    
    hitl = HumanInTheLoop(DB_PATH)
    
    try:
        record = hitl.human_approve(record_id, req.reason or "")
        return {
            "record_id": record.record_id,
            "status": record.status.name,
            "executed_at": record.executed_at.isoformat() if record.executed_at else None,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/approvals/{record_id}/reject")
def reject_decision(record_id: str, req: ApprovalActionRequest):
    """拒绝决策"""
    from scheduler.human_in_the_loop import HumanInTheLoop
    
    hitl = HumanInTheLoop(DB_PATH)
    
    try:
        record = hitl.human_reject(record_id, req.reason or "")
        return {
            "record_id": record.record_id,
            "status": record.status.name,
            "human_reason": record.human_reason,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


@router.post("/approvals/{record_id}/modify")
def modify_decision(record_id: str, req: ModifyApprovalRequest):
    """修改并执行决策"""
    from scheduler.human_in_the_loop import HumanInTheLoop
    
    hitl = HumanInTheLoop(DB_PATH)
    
    try:
        record = hitl.human_modify(record_id, req.modifications, req.reason or "")
        return {
            "record_id": record.record_id,
            "status": record.status.name,
            "modifications": record.modification,
        }
    except ValueError as e:
        raise HTTPException(status_code=400, detail=str(e))


# ============= 信号 API =============

@router.get("/signals/{exchange_id}")
def get_signals(exchange_id: str):
    """获取交易所的决策信号"""
    from scheduler.value_engine import ValueAssessmentEngine
    from scheduler.timing_engine import TimingPredictionEngine
    from scheduler.quality_prepost_engine import QualityPrePostEngine
    from storage.quality_engine import QualityEngine
    
    db_path = DB_PATH
    
    # 收集各引擎信号
    value_engine = ValueAssessmentEngine(db_path)
    timing_engine = TimingPredictionEngine(db_path)
    quality_engine = QualityEngine(db_path)
    quality_prepost = QualityPrePostEngine(db_path, quality_engine)
    
    value_signal = value_engine.get_value_signal(exchange_id)
    timing_signal = timing_engine.get_timing_signal(exchange_id)
    quality_signal = quality_prepost.get_quality_signal(exchange_id)
    
    signals = [value_signal, timing_signal, quality_signal]
    
    # 计算融合得分
    total_weight = sum(
        {"value": 0.3, "timing": 0.25, "quality": 0.2}.get(s.source, 0.1) * s.weight
        for s in signals
    )
    weighted_sum = sum(
        s.value * {"value": 0.3, "timing": 0.25, "quality": 0.2}.get(s.source, 0.1) * s.weight
        for s in signals
    )
    fused_score = weighted_sum / total_weight if total_weight > 0 else 0
    
    return {
        "exchange_id": exchange_id,
        "signals": [
            {
                "source": s.source,
                "type": s.signal_type,
                "value": round(s.value, 3),
                "weight": s.weight,
                "metadata": s.metadata,
            }
            for s in signals
        ],
        "fused_score": round(fused_score, 3),
        "fused_reason": " | ".join(f"{s.source}: {s.value:.2f}" for s in signals),
    }


# ============= 质量预检 API =============

@router.get("/quality/precheck/{exchange_id}")
def precheck_quality(exchange_id: str):
    """爬前质量预检"""
    from scheduler.quality_prepost_engine import QualityPrePostEngine
    from storage.quality_engine import QualityEngine
    
    quality_engine = QualityEngine(DB_PATH)
    prepost = QualityPrePostEngine(DB_PATH, quality_engine)
    
    assessment = prepost.pre_crawl_assess(exchange_id)
    
    return {
        "exchange_id": exchange_id,
        "accessibility_score": round(assessment.accessibility_score, 3),
        "response_time_ms": assessment.response_time_ms,
        "anti_detection_risk": round(assessment.anti_detection_risk, 3),
        "last_quality_score": round(assessment.last_quality_score, 2),
        "historical_fail_rate": round(assessment.historical_fail_rate, 3),
        "risk_flags": assessment.risk_flags,
        "recommendation": assessment.recommendation,
    }


@router.get("/quality/postcheck/{exchange_id}")
def postcheck_quality(exchange_id: str, job_id: str):
    """爬后质量验证"""
    from scheduler.quality_prepost_engine import QualityPrePostEngine
    from storage.quality_engine import QualityEngine
    
    quality_engine = QualityEngine(DB_PATH)
    prepost = QualityPrePostEngine(DB_PATH, quality_engine)
    
    validation = prepost.post_crawl_validate(exchange_id, job_id)
    
    return {
        "exchange_id": exchange_id,
        "job_id": job_id,
        "completeness_score": round(validation.completeness_score, 3),
        "consistency_score": round(validation.consistency_score, 3),
        "freshness_score": round(validation.freshness_score, 3),
        "validation_passed": validation.validation_passed,
        "anomaly_flags": validation.anomaly_flags,
        "details": validation.details,
    }


# ============= 学习报告 API =============

@router.get("/learning/report")
def get_learning_report():
    """获取策略学习报告"""
    from scheduler.learning_engine import StrategyLearningEngine
    
    engine = StrategyLearningEngine(DB_PATH)
    return engine.get_learning_report()


@router.get("/learning/patterns")
def get_learned_patterns(type: Optional[str] = None, limit: int = 20):
    """获取学习到的模式"""
    from scheduler.learning_engine import StrategyLearningEngine
    
    engine = StrategyLearningEngine(DB_PATH)
    
    patterns = []
    if type is None or type == "success":
        patterns.extend(engine.pattern_library.get("success", []))
    if type is None or type == "failure":
        patterns.extend(engine.pattern_library.get("failure", []))
    
    patterns = sorted(patterns, key=lambda p: p.occurrence_count, reverse=True)[:limit]
    
    return {
        "patterns": [
            {
                "pattern_id": p.pattern_id,
                "type": p.pattern_type,
                "signature": p.feature_signature,
                "occurrence_count": p.occurrence_count,
                "success_rate": round(p.success_count / p.occurrence_count, 3) if p.occurrence_count > 0 else 0,
            }
            for p in patterns
        ]
    }


# ============= WebSocket =============

class ConnectionManager:
    """WebSocket 连接管理器"""
    
    def __init__(self):
        self.active_connections: List[WebSocket] = []
    
    async def connect(self, websocket: WebSocket):
        await websocket.accept()
        self.active_connections.append(websocket)
    
    def disconnect(self, websocket: WebSocket):
        self.active_connections.remove(websocket)
    
    async def broadcast(self, message: Dict):
        for connection in self.active_connections:
            await connection.send_json(message)


manager = ConnectionManager()


@router.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """WebSocket 实时推送"""
    await manager.connect(websocket)
    try:
        while True:
            data = await websocket.receive_json()
            action = data.get("action")
            
            if action == "subscribe":
                channels = data.get("channels", [])
                await websocket.send_json({
                    "type": "subscribed",
                    "channels": channels
                })
            elif action == "ping":
                await websocket.send_json({"type": "pong"})
                
    except WebSocketDisconnect:
        manager.disconnect(websocket)
```

---

## 6. 状态机设计

### 6.1 决策状态机

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         决策生命周期状态机                                   │
└─────────────────────────────────────────────────────────────────────────────┘

状态定义:
┌─────────────────┬──────────────────────────────────────────────────────────┐
│ 状态            │ 说明                                                      │
├─────────────────┼──────────────────────────────────────────────────────────┤
│ INITIATED       │ 决策流程已初始化，开始收集信号                            │
│ SIGNALS_COLLECTED│ 信号收集完成，等待融合决策                                │
│ DECIDED         │ 决策已生成，等待置信度评估                                │
│ AUTO_APPROVED   │ 高置信度，自动批准，准备执行                              │
│ PENDING_APPROVAL│ 等待人工审批                                              │
│ APPROVED        │ 人工批准，准备执行                                        │
│ MODIFIED        │ 人工修改参数后批准                                        │
│ REJECTED        │ 被拒绝（人工或系统）                                      │
│ EXECUTING       │ 正在执行爬取任务                                          │
│ EXECUTED        │ 执行完成，等待质量验证                                    │
│ VALIDATING      │ 正在进行质量验证                                          │
│ VALIDATED       │ 质量验证完成                                              │
│ COMPLETED       │ 流程完成，结果已记录                                      │
│ FAILED          │ 流程失败（执行失败或验证失败）                            │
│ ARCHIVED        │ 已归档（历史记录）                                        │
└─────────────────┴──────────────────────────────────────────────────────────┘

状态转换图:

                    ┌─────────────┐
         ┌─────────▶│  INITIATED  │◀────────┐
         │          └──────┬──────┘         │
         │                 │ collect_signals │
         │                 ▼                 │
         │          ┌─────────────┐         │
         │          │SIGNALS_COLLECTED        │
         │          └──────┬──────┘         │
         │                 │ fuse_signals    │
         │                 ▼                 │
         │          ┌─────────────┐         │
         │          │   DECIDED   │         │
         │          └──────┬──────┘         │
         │                 │                 │
         │    ┌────────────┼────────────┐   │
         │    │            │            │   │
         │    ▼            ▼            ▼   │
         │ ┌────────┐  ┌────────┐  ┌────────┐│
         │ │AUTO_   │  │PENDING │  │REJECTED││
         │ │APPROVED│  │APPROVAL│  │        ││
         │ └───┬────┘  └───┬────┘  └───┬────┘│
         │     │           │            │     │
         │     │    ┌──────┴──────┐     │     │
         │     │    │             │     │     │
         │     │    ▼             ▼     │     │
         │     │ ┌────────┐   ┌────────┐ │     │
         │     │ │APPROVED│   │REJECTED│─┘     │
         │     │ └───┬────┘   └────┬───┘       │
         │     │     │             │            │
         │     │     │    ┌────────┘            │
         │     │     │    │                      │
         │     │     │    ▼                      │
         │     │     │ ┌────────┐                  │
         │     │     │ │MODIFIED│                  │
         │     │     │ └───┬────┘                  │
         │     │     │     │                       │
         │     └─────┼─────┘                       │
         │           │                             │
         │           ▼                             │
         │    ┌─────────────┐                      │
         └───▶│  EXECUTING  │                      │
                └──────┬──────┘                      │
                       │ execute                     │
                       ▼                             │
                ┌─────────────┐                      │
                │   EXECUTED  │                      │
                └──────┬──────┘                      │
                       │ validate                    │
                       ▼                             │
                ┌─────────────┐                      │
                │  VALIDATING │                      │
                └──────┬──────┘                      │
                       │                             │
              ┌────────┴────────┐                     │
              │                 │                     │
              ▼                 ▼                     │
        ┌──────────┐     ┌──────────┐                │
        │VALIDATED │     │  FAILED  │────────────────┘
        └────┬─────┘     └──────────┘
             │ validate_passed
             ▼
        ┌──────────┐
        │ COMPLETED│
        └────┬─────┘
             │ archive
             ▼
        ┌──────────┐
        │ ARCHIVED │
        └──────────┘

状态转换条件:
┌──────────────┬──────────────────┬──────────────────────────────────────┐
│ 从状态        │ 到状态            │ 转换条件                              │
├──────────────┼──────────────────┼──────────────────────────────────────┤
│ INITIATED    │ SIGNALS_COLLECTED│ 所有信号收集器完成                    │
│ SIGNALS_COLLECTED│ DECIDED      │ 信号融合完成                          │
│ DECIDED      │ AUTO_APPROVED    │ confidence >= 0.85                    │
│ DECIDED      │ PENDING_APPROVAL │ 0.30 <= confidence < 0.85             │
│ DECIDED      │ REJECTED         │ confidence < 0.30                     │
│ PENDING_APPROVAL│ APPROVED      │ 人工点击"批准"                        │
│ PENDING_APPROVAL│ REJECTED      │ 人工点击"拒绝" 或 超时                │
│ PENDING_APPROVAL│ MODIFIED      │ 人工点击"修改"                        │
│ PENDING_APPROVAL│ AUTO_APPROVED  │ 中置信度超时(30s) 自动执行           │
│ AUTO_APPROVED  │ EXECUTING      │ 自动触发执行                          │
│ APPROVED       │ EXECUTING      │ 触发执行                              │
│ MODIFIED       │ EXECUTING      │ 使用修改后的参数触发执行              │
│ EXECUTING      │ EXECUTED       │ 爬取任务完成                          │
│ EXECUTING      │ FAILED         │ 爬取任务失败                          │
│ EXECUTED       │ VALIDATING     │ 启动质量验证                          │
│ VALIDATING     │ VALIDATED      │ 验证通过                              │
│ VALIDATING     │ FAILED         │ 验证失败（质量不达标）                │
│ VALIDATED      │ COMPLETED      │ 结果记录完成                          │
│ COMPLETED      │ ARCHIVED       │ 归档周期到达（7天后）                 │
│ FAILED         │ ARCHIVED       │ 错误记录后归档                        │
│ REJECTED       │ ARCHIVED       │ 拒绝记录后归档                        │
└──────────────┴──────────────────┴──────────────────────────────────────┘

事件触发:
┌────────────────────┬────────────────────────────────────────────────────┐
│ 事件               │ 触发动作                                            │
├────────────────────┼────────────────────────────────────────────────────┤
│ signal_collected   │ 检查是否所有信号已收集，若是则触发 fuse_signals     │
│ confidence_evaluated│ 根据置信度路由到不同状态                           │
│ human_approved     │ 更新状态为 APPROVED，触发执行                       │
│ human_rejected     │ 更新状态为 REJECTED，记录反馈                       │
│ human_modified     │ 更新状态为 MODIFIED，保存修改，触发执行             │
│ timeout_reached    │ 中置信度超时，自动触发执行                          │
│ crawl_completed    │ 更新状态为 EXECUTED，触发验证                       │
│ crawl_failed       │ 更新状态为 FAILED，记录错误，触发学习               │
│ validation_passed  │ 更新状态为 VALIDATED，触发完成                      │
│ validation_failed  │ 更新状态为 FAILED，记录原因，触发学习               │
│ archive_scheduled  │ 更新状态为 ARCHIVED，迁移历史数据                   │
└────────────────────┴────────────────────────────────────────────────────┘
```

### 6.2 审批状态机

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                         审批状态机                                           │
└─────────────────────────────────────────────────────────────────────────────┘

                    ┌─────────────┐
                    │   PENDING   │
                    └──────┬──────┘
                           │
           ┌───────────────┼───────────────┬───────────────┐
           │               │               │               │
           ▼               ▼               ▼               ▼
     ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
     │ APPROVED │   │ REJECTED │   │ MODIFIED │   │TIMEOUT_  │
     │          │   │          │   │          │   │ AUTO     │
     └────┬─────┘   └────┬─────┘   └────┬─────┘   └────┬─────┘
          │              │              │              │
          │              │              │              │
          ▼              ▼              ▼              ▼
     ┌──────────┐   ┌──────────┐   ┌──────────┐   ┌──────────┐
     │EXECUTING │   │ ARCHIVED │   │EXECUTING │   │EXECUTING │
     │(via      │   │          │   │(modified │   │(auto     │
     │callback) │   │          │   │params)   │   │execute)  │
     └──────────┘   └──────────┘   └──────────┘   └──────────┘

状态属性:
┌─────────────┬─────────────────────────────────────────────────────────────┐
│ 状态        │ 属性                                                        │
├─────────────┼─────────────────────────────────────────────────────────────┤
│ PENDING     │ created_at, expires_at, suggested_action, confidence       │
│ APPROVED    │ decided_at, human_action, human_reason                      │
│ REJECTED    │ decided_at, human_action, human_reason                      │
│ MODIFIED    │ decided_at, human_action, modification, human_reason         │
│ TIMEOUT_AUTO│ decided_at, timeout_duration                                │
│ ARCHIVED    │ archived_at, retention_until                                │
└─────────────┴─────────────────────────────────────────────────────────────┘
```

### 6.3 状态机代码实现

```python
# scheduler/state_machine.py

"""
决策状态机 - 管理决策生命周期
"""

from enum import Enum, auto
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Callable, Set
from datetime import datetime, timedelta
import json
import logging

logger = logging.getLogger("ISDE.StateMachine")


class DecisionState(Enum):
    """决策状态枚举"""
    INITIATED = "initiated"
    SIGNALS_COLLECTED = "signals_collected"
    DECIDED = "decided"
    AUTO_APPROVED = "auto_approved"
    PENDING_APPROVAL = "pending_approval"
    APPROVED = "approved"
    MODIFIED = "modified"
    REJECTED = "rejected"
    EXECUTING = "executing"
    EXECUTED = "executed"
    VALIDATING = "validating"
    VALIDATED = "validated"
    COMPLETED = "completed"
    FAILED = "failed"
    ARCHIVED = "archived"


class DecisionEvent(Enum):
    """决策事件枚举"""
    SIGNALS_COLLECTED = "signals_collected"
    CONFIDENCE_EVALUATED = "confidence_evaluated"
    HUMAN_APPROVED = "human_approved"
    HUMAN_REJECTED = "human_rejected"
    HUMAN_MODIFIED = "human_modified"
    TIMEOUT_REACHED = "timeout_reached"
    CRAWL_COMPLETED = "crawl_completed"
    CRAWL_FAILED = "crawl_failed"
    VALIDATION_PASSED = "validation_passed"
    VALIDATION_FAILED = "validation_failed"
    ARCHIVE_SCHEDULED = "archive_scheduled"


@dataclass
class StateTransition:
    """状态转换定义"""
    from_state: DecisionState
    to_state: DecisionState
    event: DecisionEvent
    condition: Optional[Callable] = None
    action: Optional[Callable] = None


class DecisionStateMachine:
    """
    决策状态机
    
    管理单个决策的完整生命周期
    """
    
    # 有效的状态转换规则
    TRANSITIONS: List[StateTransition] = [
        # 初始化 → 信号收集完成
        StateTransition(DecisionState.INITIATED, DecisionState.SIGNALS_COLLECTED, 
                       DecisionEvent.SIGNALS_COLLECTED),
        
        # 信号收集完成 → 决策完成
        StateTransition(DecisionState.SIGNALS_COLLECTED, DecisionState.DECIDED, 
                       DecisionEvent.CONFIDENCE_EVALUATED),
        
        # 决策完成 → 自动批准 (高置信度)
        StateTransition(DecisionState.DECIDED, DecisionState.AUTO_APPROVED, 
                       DecisionEvent.CONFIDENCE_EVALUATED,
                       condition=lambda ctx: ctx.get("confidence_score", 0) >= 0.85),
        
        # 决策完成 → 等待审批 (中置信度)
        StateTransition(DecisionState.DECIDED, DecisionState.PENDING_APPROVAL, 
                       DecisionEvent.CONFIDENCE_EVALUATED,
                       condition=lambda ctx: 0.30 <= ctx.get("confidence_score", 0) < 0.85),
        
        # 决策完成 → 拒绝 (低置信度)
        StateTransition(DecisionState.DECIDED, DecisionState.REJECTED, 
                       DecisionEvent.CONFIDENCE_EVALUATED,
                       condition=lambda ctx: ctx.get("confidence_score", 0) < 0.30),
        
        # 等待审批 → 批准
        StateTransition(DecisionState.PENDING_APPROVAL, DecisionState.APPROVED, 
                       DecisionEvent.HUMAN_APPROVED),
        
        # 等待审批 → 拒绝
        StateTransition(DecisionState.PENDING_APPROVAL, DecisionState.REJECTED, 
                       DecisionEvent.HUMAN_REJECTED),
        
        # 等待审批 → 修改
        StateTransition(DecisionState.PENDING_APPROVAL, DecisionState.MODIFIED, 
                       DecisionEvent.HUMAN_MODIFIED),
        
        # 等待审批 → 超时自动执行 (中置信度)
        StateTransition(DecisionState.PENDING_APPROVAL, DecisionState.AUTO_APPROVED, 
                       DecisionEvent.TIMEOUT_REACHED,
                       condition=lambda ctx: ctx.get("confidence_level") == "MEDIUM"),
        
        # 自动批准 → 执行中
        StateTransition(DecisionState.AUTO_APPROVED, DecisionState.EXECUTING, 
                       DecisionEvent.CRAWL_COMPLETED),
        
        # 批准 → 执行中
        StateTransition(DecisionState.APPROVED, DecisionState.EXECUTING, 
                       DecisionEvent.CRAWL_COMPLETED),
        
        # 修改 → 执行中
        StateTransition(DecisionState.MODIFIED, DecisionState.EXECUTING, 
                       DecisionEvent.CRAWL_COMPLETED),
        
        # 执行中 → 执行完成
        StateTransition(DecisionState.EXECUTING, DecisionState.EXECUTED, 
                       DecisionEvent.CRAWL_COMPLETED),
        
        # 执行中 → 失败
        StateTransition(DecisionState.EXECUTING, DecisionState.FAILED, 
                       DecisionEvent.CRAWL_FAILED),
        
        # 执行完成 → 验证中
        StateTransition(DecisionState.EXECUTED, DecisionState.VALIDATING, 
                       DecisionEvent.VALIDATION_PASSED),
        
        # 验证中 → 验证通过
        StateTransition(DecisionState.VALIDATING, DecisionState.VALIDATED, 
                       DecisionEvent.VALIDATION_PASSED),
        
        # 验证中 → 失败
        StateTransition(DecisionState.VALIDATING, DecisionState.FAILED, 
                       DecisionEvent.VALIDATION_FAILED),
        
        # 验证通过 → 完成
        StateTransition(DecisionState.VALIDATED, DecisionState.COMPLETED, 
                       DecisionEvent.VALIDATION_PASSED),
        
        # 完成 → 归档
        StateTransition(DecisionState.COMPLETED, DecisionState.ARCHIVED, 
                       DecisionEvent.ARCHIVE_SCHEDULED),
        
        # 失败 → 归档
        StateTransition(DecisionState.FAILED, DecisionState.ARCHIVED, 
                       DecisionEvent.ARCHIVE_SCHEDULED),
        
        # 拒绝 → 归档
        StateTransition(DecisionState.REJECTED, DecisionState.ARCHIVED, 
                       DecisionEvent.ARCHIVE_SCHEDULED),
    ]
    
    def __init__(self, decision_id: str, exchange_id: str):
        self.decision_id = decision_id
        self.exchange_id = exchange_id
        self.state = DecisionState.INITIATED
        self.state_history: List[Dict] = []
        self.context: Dict = {}
        self._record_state_change(None, DecisionState.INITIATED, "initialized")
    
    def _record_state_change(self, from_state: Optional[DecisionState], 
                            to_state: DecisionState, reason: str):
        """记录状态变更"""
        entry = {
            "from": from_state.value if from_state else None,
            "to": to_state.value,
            "timestamp": datetime.now().isoformat(),
            "reason": reason,
        }
        self.state_history.append(entry)
        logger.info(f"Decision {self.decision_id}: {from_state.value if from_state else 'None'} -> {to_state.value} ({reason})")
    
    def can_transition(self, event: DecisionEvent, context: Dict = None) -> bool:
        """检查是否可以执行状态转换"""
        ctx = context or {}
        
        for transition in self.TRANSITIONS:
            if (transition.from_state == self.state and 
                transition.event == event):
                # 检查条件
                if transition.condition:
                    return transition.condition(ctx)
                return True
        return False
    
    def transition(self, event: DecisionEvent, context: Dict = None) -> DecisionState:
        """执行状态转换"""
        ctx = context or {}
        
        for transition in self.TRANSITIONS:
            if (transition.from_state == self.state and 
                transition.event == event):
                # 检查条件
                if transition.condition and not transition.condition(ctx):
                    continue
                
                # 执行转换
                old_state = self.state
                self.state = transition.to_state
                self.context.update(ctx)
                
                self._record_state_change(old_state, self.state, event.value)
                
                # 执行动作
                if transition.action:
                    transition.action(self)
                
                return self.state
        
        raise ValueError(
            f"Invalid transition: {self.state.value} -> {event.value} "
            f"with context {ctx}"
        )
    
    def get_valid_events(self) -> List[DecisionEvent]:
        """获取当前状态下有效的事件"""
        events = []
        for transition in self.TRANSITIONS:
            if transition.from_state == self.state:
                events.append(transition.event)
        return events
    
    def get_state_summary(self) -> Dict:
        """获取状态摘要"""
        return {
            "decision_id": self.decision_id,
            "exchange_id": self.exchange_id,
            "current_state": self.state.value,
            "state_history": self.state_history,
            "valid_next_events": [e.value for e in self.get_valid_events()],
            "context": self.context,
        }


# 全局状态机管理器
class StateMachineManager:
    """管理所有决策的状态机"""
    
    def __init__(self):
        self.machines: Dict[str, DecisionStateMachine] = {}
    
    def create_machine(self, decision_id: str, exchange_id: str) -> DecisionStateMachine:
        """创建新的状态机"""
        machine = DecisionStateMachine(decision_id, exchange_id)
        self.machines[decision_id] = machine
        return machine
    
    def get_machine(self, decision_id: str) -> Optional[DecisionStateMachine]:
        """获取状态机"""
        return self.machines.get(decision_id)
    
    def get_machines_by_state(self, state: DecisionState) -> List[DecisionStateMachine]:
        """按状态获取状态机"""
        return [m for m in self.machines.values() if m.state == state]
    
    def get_statistics(self) -> Dict:
        """获取状态统计"""
        state_counts = {}
        for machine in self.machines.values():
            state = machine.state.value
            state_counts[state] = state_counts.get(state, 0) + 1
        
        return {
            "total": len(self.machines),
            "by_state": state_counts,
        }


# 全局实例
_state_machine_manager = StateMachineManager()

def get_state_machine_manager() -> StateMachineManager:
    return _state_machine_manager
```

---

## 7. 前端交互设计

### 7.1 页面布局

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  ISDE 智能调度决策引擎 - 控制台                                              │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  顶部导航栏                                                         │   │
│  │  [仪表盘] [决策队列] [审批中心] [质量监控] [学习报告] [设置]          │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌────────────────────┐  ┌──────────────────────────────────────────┐   │
│  │                    │  │                                          │   │
│  │  左侧：决策概览    │  │  右侧：主内容区                          │   │
│  │                    │  │                                          │   │
│  │  ┌──────────────┐  │  │  ┌────────────────────────────────────┐  │   │
│  │  │ 今日统计     │  │  │  │  决策队列（实时更新）                │  │   │
│  │  │ ───────────  │  │  │  │                                    │  │   │
│  │  │ 总决策: 24   │  │  │  │  ┌──────────────────────────────┐  │  │   │
│  │  │ 自动执行: 18 │  │  │  │  │ 🔴 高优先级                    │  │   │
│  │  │ 待审批: 3    │  │  │  │  │ 北京国际大数据交易所           │  │   │
│  │  │ 已完成: 15   │  │  │  │  │ 置信度: HIGH (0.92)            │  │   │
│  │  │ 失败: 1      │  │  │  │  │ 策略: 完整爬取 | 优先级: 9      │  │   │
│  │  └──────────────┘  │  │  │  │ [自动执行中...]                │  │   │
│  │                    │  │  │  └──────────────────────────────┘  │  │   │
│  │  ┌──────────────┐  │  │  │                                    │  │   │
│  │  │ 系统健康     │  │  │  │  ┌──────────────────────────────┐  │  │   │
│  │  │ ───────────  │  │  │  │  │ 🟡 中优先级                    │  │   │
│  │  │ 成功率: 94% │  │  │  │  │ 上海数据交易所                 │  │   │
│  │  │ 人工干预: 8% │  │  │  │  │ 置信度: MEDIUM (0.72)          │  │   │
│  │  │ 学习模式: 23 │  │  │  │  │ 策略: 列表爬取 | 优先级: 7      │  │   │
│  │  └──────────────┘  │  │  │  │ [30秒后自动执行] [立即批准] [修改]│  │   │
│  │                    │  │  │  └──────────────────────────────┘  │  │   │
│  │  ┌──────────────┐  │  │  │                                    │  │   │
│  │  │ 快捷操作     │  │  │  │  ┌──────────────────────────────┐  │  │   │
│  │  │ [手动触发]   │  │  │  │  │ 🟢 低优先级                    │  │   │
│  │  │ [批量决策]   │  │  │  │  │ 贵州数据交易所                 │  │   │
│  │  │ [暂停调度]   │  │  │  │  │ 置信度: LOW (0.45)            │  │   │
│  │  │ [查看日志]   │  │  │  │  │ 策略: 快速检查 | 优先级: 4      │  │   │
│  │  └──────────────┘  │  │  │  │ [需要人工确认] [批准] [拒绝] [修改]│  │   │
│  │                    │  │  │  └──────────────────────────────┘  │  │   │
│  └────────────────────┘  │  └────────────────────────────────────┘  │   │
│                          │                                          │   │
└──────────────────────────┴──────────────────────────────────────────┘
```

### 7.2 建议卡片设计

```
┌─────────────────────────────────────────────────────────────┐
│  建议卡片 - 决策详情                                          │
├─────────────────────────────────────────────────────────────┤
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  优先级徽章    交易所名称                            │   │
│  │  ┌──┐        北京国际大数据交易所                    │   │
│  │  │P9│        ─────────────────────                 │   │
│  │  └──┘        建议：完整爬取 (FULL_CRAWL)             │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  置信度指示器                                        │   │
│  │  ████████████████████░░░░  92% (HIGH)               │   │
│  │  自动执行 - 无需人工确认                              │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  决策理由                                            │   │
│  │  • 价值评估: 高 (0.85) - 国家级交易所，数据丰富      │   │
│  │  • 时机预测: 良好 (0.78) - 预计今日14:00更新         │   │
│  │  • 质量预检: 优秀 (0.95) - 可达性好，无反爬风险      │   │
│  │  • 历史记录: 良好 (0.88) - 成功率95%                 │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  预估成本                                            │   │
│  │  ⏱️ 预计耗时: 5分钟    💰 Token消耗: 5,000           │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  风险标记                                            │   │
│  │  ✅ 无风险标记                                        │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  操作按钮                                            │   │
│  │  [✓ 批准执行]  [⚙ 修改参数]  [✗ 拒绝]  [⏸ 延后]    │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
│  ┌─────────────────────────────────────────────────────┐   │
│  │  信号详情（可展开）                                   │   │
│  │  ▶ 价值信号  ▶ 时机信号  ▶ 质量信号  ▶ 历史信号      │   │
│  └─────────────────────────────────────────────────────┘   │
│                                                             │
└─────────────────────────────────────────────────────────────┘
```

### 7.3 审批中心页面

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  审批中心                                                    [刷新] [筛选] │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  筛选: [全部 ▼] [按优先级 ▼] [按置信度 ▼] [按时间 ▼]                       │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 待处理 (3)                                                          │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                     │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ 🔴 P9  北京国际大数据交易所    置信度: HIGH    剩余: 自动执行 │   │   │
│  │  │      策略: FULL_CRAWL | 预估: 5min | 5000 tokens             │   │   │
│  │  │      [查看详情]                                              │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                                                                     │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ 🟡 P7  上海数据交易所          置信度: MEDIUM  剩余: 25秒    │   │   │
│  │  │      策略: LIST_ONLY | 预估: 1min | 1000 tokens             │   │   │
│  │  │      [立即批准] [修改] [拒绝] [查看详情]                     │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                                                                     │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ 🟢 P4  贵州数据交易所          置信度: LOW     剩余: 58分钟  │   │   │
│  │  │      策略: QUICK_CHECK | 预估: 30sec | 500 tokens            │   │   │
│  │  │      [批准] [拒绝] [修改] [查看详情]                         │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │ 已处理 (今日 15)                                                    │   │
│  ├─────────────────────────────────────────────────────────────────────┤   │
│  │                                                                     │   │
│  │  ✓ 北京国际大数据交易所  FULL_CRAWL  成功  10:05  自动执行          │   │
│  │  ✓ 上海数据交易所      LIST_ONLY   成功  09:30  人工批准          │   │
│  │  ✗ 广东数据交易所      FULL_CRAWL  拒绝  09:15  人工拒绝          │   │
│  │  ✓ 深圳数据交易所      INCREMENTAL 成功  08:45  自动执行          │   │
│  │  ...                                                                │   │
│  │                                                                     │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 7.4 质量监控页面

```
┌─────────────────────────────────────────────────────────────────────────────┐
│  质量监控                                                    [刷新] [导出] │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  质量概览                                                            │   │
│  │  ┌──────────┐  ┌──────────┐  ┌──────────┐  ┌──────────┐           │   │
│  │  │ 平均质量 │  │ 优秀(A+) │  │ 良好(A)  │  │ 需关注   │           │   │
│  │  │  82.5    │  │   12     │  │   28     │  │    5     │           │   │
│  │  └──────────┘  └──────────┘  └──────────┘  └──────────┘           │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  预检结果                                                            │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ 交易所          │ 可达性 │ 反爬风险 │ 历史质量 │ 建议       │   │   │
│  │  ├─────────────────────────────────────────────────────────────┤   │   │
│  │  │ 北京国际大数据  │ 100%   │ 0%       │ 85.5     │ 正常执行   │   │   │
│  │  │ 上海数据交易所  │ 95%    │ 5%       │ 78.2     │ 正常执行   │   │   │
│  │  │ 广东数据交易所  │ 60%    │ 30%      │ 65.0     │ 谨慎执行   │   │   │
│  │  │ 贵州数据交易所  │ 40%    │ 50%      │ 45.0     │ 建议延后   │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
│  ┌─────────────────────────────────────────────────────────────────────┐   │
│  │  验证结果                                                            │   │
│  │  ┌─────────────────────────────────────────────────────────────┐   │   │
│  │  │ 任务ID    │ 交易所      │ 完整度 │ 一致性 │ 新鲜度 │ 状态  │   │   │
│  │  ├─────────────────────────────────────────────────────────────┤   │   │
│  │  │ job-001   │ 北京国际    │ 92%    │ 88%    │ 100%   │ ✓通过 │   │   │
│  │  │ job-002   │ 上海数据    │ 85%    │ 95%    │ 100%   │ ✓通过 │   │   │
│  │  │ job-003   │ 广东数据    │ 70%    │ 60%    │ 90%    │ ⚠警告 │   │   │
│  │  │ job-004   │ 贵州数据    │ 50%    │ 45%    │ 80%    │ ✗失败 │   │   │
│  │  └─────────────────────────────────────────────────────────────┘   │   │
│  └─────────────────────────────────────────────────────────────────────┘   │
│                                                                             │
└─────────────────────────────────────────────────────────────────────────────┘
```

### 7.5 前端交互代码示例

```javascript
// frontend/isde-dashboard.js

/**
 * ISDE 前端交互控制器
 */

class ISDEDashboard {
    constructor() {
        this.ws = null;
        this.pendingApprovals = [];
        this.decisionQueue = [];
        this.init();
    }

    init() {
        this.connectWebSocket();
        this.loadPendingApprovals();
        this.startAutoRefresh();
    }

    // WebSocket 连接
    connectWebSocket() {
        this.ws = new WebSocket('ws://localhost:8000/api/isde/ws');
        
        this.ws.onopen = () => {
            console.log('ISDE WebSocket connected');
            this.ws.send(JSON.stringify({
                action: 'subscribe',
                channels: ['decisions', 'approvals', 'executions', 'quality']
            }));
        };
        
        this.ws.onmessage = (event) => {
            const msg = JSON.parse(event.data);
            this.handleWebSocketMessage(msg);
        };
        
        this.ws.onclose = () => {
            console.log('WebSocket disconnected, retrying...');
            setTimeout(() => this.connectWebSocket(), 5000);
        };
    }

    handleWebSocketMessage(msg) {
        switch(msg.type) {
            case 'new_decision':
                this.addDecisionToQueue(msg.data);
                break;
            case 'approval_status_change':
                this.updateApprovalStatus(msg.data);
                break;
            case 'execution_progress':
                this.updateExecutionProgress(msg.data);
                break;
            case 'quality_validation':
                this.showQualityResult(msg.data);
                break;
        }
    }

    // 加载待处理审批
    async loadPendingApprovals() {
        const response = await fetch('/api/isde/approvals/pending');
        const data = await response.json();
        this.pendingApprovals = data.items;
        this.renderApprovalList();
    }

    // 渲染审批列表
    renderApprovalList() {
        const container = document.getElementById('approval-list');
        container.innerHTML = this.pendingApprovals.map(approval => `
            <div class="approval-card priority-${approval.priority >= 8 ? 'high' : approval.priority >= 5 ? 'medium' : 'low'}"
                 data-record-id="${approval.record_id}">
                <div class="approval-header">
                    <span class="priority-badge">P${approval.priority}</span>
                    <span class="exchange-name">${approval.exchange_name}</span>
                    <span class="confidence-badge confidence-${approval.confidence_score >= 0.85 ? 'high' : approval.confidence_score >= 0.6 ? 'medium' : 'low'}">
                        ${approval.confidence_score >= 0.85 ? 'HIGH' : approval.confidence_score >= 0.6 ? 'MEDIUM' : 'LOW'}
                        (${(approval.confidence_score * 100).toFixed(0)}%)
                    </span>
                </div>
                <div class="approval-details">
                    <div>策略: ${approval.suggested_action}</div>
                    <div>预估: ${approval.estimated_cost?.time_sec || 'N/A'}秒 | ${approval.estimated_cost?.tokens || 'N/A'} tokens</div>
                    <div class="countdown" data-expires="${approval.expires_at}">
                        ${this.getCountdownText(approval.expires_at, approval.confidence_score)}
                    </div>
                </div>
                <div class="approval-actions">
                    ${this.renderActionButtons(approval)}
                </div>
            </div>
        `).join('');
        
        // 绑定按钮事件
        this.bindApprovalActions();
    }

    // 渲染操作按钮
    renderActionButtons(approval) {
        if (approval.confidence_score >= 0.85) {
            return '<span class="auto-execute">自动执行中...</span>';
        }
        
        const buttons = [];
        if (approval.confidence_score >= 0.6) {
            buttons.push('<button class="btn-approve" onclick="approve(\'' + approval.record_id + '\')">立即批准</button>');
        } else {
            buttons.push('<button class="btn-approve" onclick="approve(\'' + approval.record_id + '\')">批准</button>');
        }
        
        buttons.push('<button class="btn-modify" onclick="showModifyModal(\'' + approval.record_id + '\')">修改</button>');
        buttons.push('<button class="btn-reject" onclick="reject(\'' + approval.record_id + '\')">拒绝</button>');
        
        if (approval.confidence_score < 0.6) {
            buttons.push('<button class="btn-snooze" onclick="snooze(\'' + approval.record_id + '\')">延后</button>');
        }
        
        return buttons.join('');
    }

    // 获取倒计时文本
    getCountdownText(expiresAt, confidenceScore) {
        if (confidenceScore >= 0.85) return '';
        
        const expires = new Date(expiresAt);
        const now = new Date();
        const diff = Math.max(0, expires - now);
        const seconds = Math.floor(diff / 1000);
        
        if (confidenceScore >= 0.6) {
            return `⏱️ ${seconds}秒后自动执行`;
        }
        return `⏱️ ${Math.floor(seconds / 60)}分钟后过期`;
    }

    // 批准操作
    async approve(recordId) {
        const response = await fetch(`/api/isde/approvals/${recordId}/approve`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason: '人工批准' })
        });
        
        if (response.ok) {
            this.showToast('已批准', 'success');
            this.loadPendingApprovals();
        } else {
            this.showToast('批准失败', 'error');
        }
    }

    // 拒绝操作
    async reject(recordId) {
        const reason = prompt('请输入拒绝原因:');
        if (!reason) return;
        
        const response = await fetch(`/api/isde/approvals/${recordId}/reject`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ reason })
        });
        
        if (response.ok) {
            this.showToast('已拒绝', 'info');
            this.loadPendingApprovals();
        }
    }

    // 显示修改模态框
    showModifyModal(recordId) {
        const modal = document.getElementById('modify-modal');
        modal.querySelector('.record-id').value = recordId;
        modal.style.display = 'block';
    }

    // 显示质量验证结果
    showQualityResult(data) {
        const toast = document.createElement('div');
        toast.className = `quality-toast ${data.passed ? 'success' : 'warning'}`;
        toast.innerHTML = `
            <div>质量验证: ${data.exchange_id}</div>
            <div>得分: ${data.overall_score} ${data.passed ? '✓' : '⚠'}</div>
        `;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 5000);
    }

    // 显示提示
    showToast(message, type) {
        const toast = document.createElement('div');
        toast.className = `toast toast-${type}`;
        toast.textContent = message;
        document.body.appendChild(toast);
        setTimeout(() => toast.remove(), 3000);
    }

    // 自动刷新
    startAutoRefresh() {
        setInterval(() => {
            this.loadPendingApprovals();
            this.updateCountdowns();
        }, 10000);
    }

    // 更新倒计时
    updateCountdowns() {
        document.querySelectorAll('.countdown').forEach(el => {
            const expiresAt = el.dataset.expires;
            // 更新倒计时显示
        });
    }
}

// 初始化
document.addEventListener('DOMContentLoaded', () => {
    window.isdeDashboard = new ISDEDashboard();
});
```

---

## 8. 数据模型与存储

### 8.1 新增数据表

```sql
-- 决策记录表
CREATE TABLE IF NOT EXISTS decision_records (
    decision_id TEXT PRIMARY KEY,
    exchange_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'initiated',
    confidence_score REAL,
    confidence_level TEXT,
    strategy TEXT,
    priority INTEGER DEFAULT 5,
    reason TEXT,
    risk_flags TEXT,  -- JSON array
    estimated_cost TEXT,  -- JSON
    requires_approval BOOLEAN DEFAULT FALSE,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    executed_at TEXT,
    completed_at TEXT,
    outcome TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 审批记录表
CREATE TABLE IF NOT EXISTS approval_records (
    record_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    suggested_action TEXT,
    human_action TEXT,
    human_reason TEXT,
    modification TEXT,  -- JSON
    created_at TEXT NOT NULL,
    decided_at TEXT,
    executed_at TEXT,
    outcome TEXT,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 决策特征向量表（用于策略学习）
CREATE TABLE IF NOT EXISTS decision_features (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    features_json TEXT NOT NULL,  -- 特征向量 JSON
    outcome TEXT,  -- success / failure
    data_count INTEGER DEFAULT 0,
    quality_score REAL DEFAULT 0,
    human_intervened BOOLEAN DEFAULT FALSE,
    created_at TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 学习到的模式表
CREATE TABLE IF NOT EXISTS learned_patterns (
    pattern_id TEXT PRIMARY KEY,
    pattern_type TEXT NOT NULL,  -- success / failure
    feature_signature TEXT NOT NULL,
    feature_ranges TEXT,  -- JSON
    context TEXT,  -- JSON
    occurrence_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    last_seen TEXT NOT NULL
);

-- 信号历史表
CREATE TABLE IF NOT EXISTS signal_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    source TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    value REAL NOT NULL,
    weight REAL DEFAULT 1.0,
    metadata TEXT,  -- JSON
    timestamp TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 状态转换历史表
CREATE TABLE IF NOT EXISTS state_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL,
    event TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    reason TEXT,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 质量预检记录表
CREATE TABLE IF NOT EXISTS quality_prechecks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    accessibility_score REAL,
    response_time_ms INTEGER,
    anti_detection_risk REAL,
    last_quality_score REAL,
    historical_fail_rate REAL,
    risk_flags TEXT,  -- JSON array
    recommendation TEXT,
    checked_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 质量验证记录表
CREATE TABLE IF NOT EXISTS quality_validations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    completeness_score REAL,
    consistency_score REAL,
    freshness_score REAL,
    validation_passed BOOLEAN,
    anomaly_flags TEXT,  -- JSON array
    details TEXT,  -- JSON
    validated_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 创建索引
CREATE INDEX IF NOT EXISTS idx_decisions_exchange ON decision_records(exchange_id);
CREATE INDEX IF NOT EXISTS idx_decisions_status ON decision_records(status);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approval_records(status);
CREATE INDEX IF NOT EXISTS idx_features_exchange ON decision_features(exchange_id);
CREATE INDEX IF NOT EXISTS idx_features_outcome ON decision_features(outcome);
CREATE INDEX IF NOT EXISTS idx_patterns_type ON learned_patterns(pattern_type);
CREATE INDEX IF NOT EXISTS idx_transitions_decision ON state_transitions(decision_id);
```

### 8.2 数据库初始化代码

```python
# scheduler/init_isde_db.py

"""
ISDE 数据库初始化脚本
在现有数据库基础上新增 ISDE 所需表
"""

import sqlite3
import os

DB_PATH = r"E:/1work/data-exchange-platform/storage/data_exchange.db"

ISDE_TABLES = """
-- 决策记录表
CREATE TABLE IF NOT EXISTS decision_records (
    decision_id TEXT PRIMARY KEY,
    exchange_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'initiated',
    confidence_score REAL,
    confidence_level TEXT,
    strategy TEXT,
    priority INTEGER DEFAULT 5,
    reason TEXT,
    risk_flags TEXT,
    estimated_cost TEXT,
    requires_approval BOOLEAN DEFAULT FALSE,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    executed_at TEXT,
    completed_at TEXT,
    outcome TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 审批记录表
CREATE TABLE IF NOT EXISTS approval_records (
    record_id TEXT PRIMARY KEY,
    decision_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING',
    suggested_action TEXT,
    human_action TEXT,
    human_reason TEXT,
    modification TEXT,
    created_at TEXT NOT NULL,
    decided_at TEXT,
    executed_at TEXT,
    outcome TEXT,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 决策特征向量表
CREATE TABLE IF NOT EXISTS decision_features (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    features_json TEXT NOT NULL,
    outcome TEXT,
    data_count INTEGER DEFAULT 0,
    quality_score REAL DEFAULT 0,
    human_intervened BOOLEAN DEFAULT FALSE,
    created_at TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 学习到的模式表
CREATE TABLE IF NOT EXISTS learned_patterns (
    pattern_id TEXT PRIMARY KEY,
    pattern_type TEXT NOT NULL,
    feature_signature TEXT NOT NULL,
    feature_ranges TEXT,
    context TEXT,
    occurrence_count INTEGER DEFAULT 0,
    success_count INTEGER DEFAULT 0,
    last_seen TEXT NOT NULL
);

-- 信号历史表
CREATE TABLE IF NOT EXISTS signal_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    source TEXT NOT NULL,
    signal_type TEXT NOT NULL,
    value REAL NOT NULL,
    weight REAL DEFAULT 1.0,
    metadata TEXT,
    timestamp TEXT NOT NULL,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 状态转换历史表
CREATE TABLE IF NOT EXISTS state_transitions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    decision_id TEXT NOT NULL,
    from_state TEXT,
    to_state TEXT NOT NULL,
    event TEXT NOT NULL,
    timestamp TEXT NOT NULL,
    reason TEXT,
    FOREIGN KEY (decision_id) REFERENCES decision_records(decision_id)
);

-- 质量预检记录表
CREATE TABLE IF NOT EXISTS quality_prechecks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    accessibility_score REAL,
    response_time_ms INTEGER,
    anti_detection_risk REAL,
    last_quality_score REAL,
    historical_fail_rate REAL,
    risk_flags TEXT,
    recommendation TEXT,
    checked_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 质量验证记录表
CREATE TABLE IF NOT EXISTS quality_validations (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    job_id TEXT NOT NULL,
    completeness_score REAL,
    consistency_score REAL,
    freshness_score REAL,
    validation_passed BOOLEAN,
    anomaly_flags TEXT,
    details TEXT,
    validated_at TEXT NOT NULL,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_decisions_exchange ON decision_records(exchange_id);
CREATE INDEX IF NOT EXISTS idx_decisions_status ON decision_records(status);
CREATE INDEX IF NOT EXISTS idx_approvals_status ON approval_records(status);
CREATE INDEX IF NOT EXISTS idx_features_exchange ON decision_features(exchange_id);
CREATE INDEX IF NOT EXISTS idx_features_outcome ON decision_features(outcome);
CREATE INDEX IF NOT EXISTS idx_patterns_type ON learned_patterns(pattern_type);
CREATE INDEX IF NOT EXISTS idx_transitions_decision ON state_transitions(decision_id);
"""


def init_isde_tables():
    """初始化 ISDE 数据库表"""
    conn = sqlite3.connect(DB_PATH)
    
    # 执行建表语句
    conn.executescript(ISDE_TABLES)
    conn.commit()
    
    # 验证表创建
    cur = conn.cursor()
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE 'decision%'")
    tables = [r[0] for r in cur.fetchall()]
    
    print(f"ISDE tables initialized. Created tables: {tables}")
    conn.close()


if __name__ == "__main__":
    init_isde_tables()
```

---

## 9. 策略学习机制

### 9.1 学习闭环设计

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           策略学习闭环                                       │
└─────────────────────────────────────────────────────────────────────────────┘

     ┌─────────────┐
     │   决策执行  │
     └──────┬──────┘
            │
            ▼
     ┌─────────────┐
     │  结果观测   │
     │  - 成功/失败 │
     │  - 数据量   │
     │  - 质量评分 │
     │  - 人工干预 │
     └──────┬──────┘
            │
            ▼
     ┌─────────────┐
     │  特征记录   │
     │  决策上下文 │
     │  + 结果    │
     │  → 训练样本 │
     └──────┬──────┘
            │
            ▼
     ┌─────────────┐
     │  模式挖掘   │
     │  成功模式   │
     │  失败模式   │
     └──────┬──────┘
            │
            ▼
     ┌─────────────┐
     │  权重优化   │
     │  梯度下降   │
     │  参数调整   │
     └──────┬──────┘
            │
            ▼
     ┌─────────────┐
     │  模型更新   │
     │  新权重    │
     │  新阈值    │
     │  新规则    │
     └──────┬──────┘
            │
            └──────────────▶ 影响下次决策
```

### 9.2 学习触发条件

| 触发条件 | 动作 | 频率 |
|----------|------|------|
| 每10次决策后 | 权重优化 | 定期 |
| 成功率下降5% | 紧急优化 | 事件触发 |
| 人工干预率超过30% | 阈值调整 | 事件触发 |
| 每日凌晨 | 全量模式挖掘 | 定时 |
| 新交易所加入 | 冷启动学习 | 事件触发 |

### 9.3 学习效果评估指标

| 指标 | 目标 | 测量方式 |
|------|------|----------|
| 决策成功率 | > 90% | 成功决策 / 总决策 |
| 人工干预率 | < 15% | 人工干预 / 总决策 |
| 平均质量评分 | > 80 | 质量评分总和 / 验证次数 |
| 资源利用率 | > 70% | 实际使用 / 预估成本 |
| 模式识别准确率 | > 75% | 模式匹配成功 / 模式应用 |

---

## 10. 部署与运维

### 10.1 部署架构

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                              部署架构                                        │
└─────────────────────────────────────────────────────────────────────────────┘

  ┌─────────────┐
  │   用户      │
  └──────┬──────┘
         │ HTTP / WebSocket
         ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │                         Nginx (反向代理)                           │
  └─────────────────────────────────────────────────────────────────────┘
         │
         ▼
  ┌─────────────────────────────────────────────────────────────────────┐
  │                    FastAPI 应用服务器                                │
  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
  │  │  现有 API   │  │  ISDE API   │  │  WebSocket  │              │
  │  │  /api/...   │  │/api/isde/...│  │  /ws        │              │
  │  └─────────────┘  └─────────────┘  └─────────────┘              │
  └─────────────────────────────────────────────────────────────────────┘
         │
         ├──────────────────┬──────────────────┐
         ▼                  ▼                  ▼
  ┌─────────────┐   ┌─────────────┐   ┌─────────────┐
  │  SQLite DB  │   │  文件存储   │   │  Redis缓存  │
  │ (主数据库)  │   │ (日志/导出) │   │ (会话/缓存) │
  └─────────────┘   └─────────────┘   └─────────────┘

  ┌─────────────────────────────────────────────────────────────────────┐
  │                    后台调度进程 (独立进程)                            │
  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │
  │  │  定时触发器 │  │  ISDE引擎   │  │  任务执行器 │              │
  │  │  APScheduler│  │  决策+学习  │  │  爬虫调度   │              │
  │  └─────────────┘  └─────────────┘  └─────────────┘              │
  └─────────────────────────────────────────────────────────────────────┘
```

### 10.2 配置文件

```yaml
# config/isde.yaml

isde:
  # 决策引擎配置
  decision:
    confidence_thresholds:
      auto_execute: 0.85
      quick_confirm: 0.60
      min_execute: 0.30
    
    default_weights:
      timing: 0.25
      value: 0.30
      quality: 0.20
      history: 0.15
      human: 0.10
    
    max_batch_size: 10
    decision_interval_minutes: 60
  
  # 人机协同配置
  human_in_the_loop:
    timeouts:
      high: 0        # 立即执行
      medium: 30     # 30秒快速确认
      low: 3600      # 1小时等待
    
    notification:
      enabled: true
      channels: ["web", "email"]
      email_recipients: ["admin@example.com"]
  
  # 质量引擎配置
  quality:
    precheck:
      enabled: true
      timeout_seconds: 10
      max_retries: 3
    
    validation:
      completeness_threshold: 0.6
      consistency_threshold: 0.6
      freshness_threshold: 0.6
  
  # 学习引擎配置
  learning:
    enabled: true
    optimize_interval: 10          # 每10次决策优化一次
    min_samples_for_optimization: 10
    weight_smoothing: 0.7        # 权重平滑系数
    pattern_match_threshold: 0.8
  
  # 执行引擎配置
  execution:
    max_concurrent_tasks: 5
    task_timeout_seconds: 600
    retry_policy:
      max_retries: 3
      backoff_factor: 2
  
  # 监控配置
  monitoring:
    metrics_enabled: true
    log_level: INFO
    alert_thresholds:
      failure_rate: 0.20
      human_intervention_rate: 0.30
      avg_quality_score: 60
```

### 10.3 运维检查清单

| 检查项 | 频率 | 工具 |
|--------|------|------|
| 决策成功率 | 每日 | 学习报告 API |
| 人工干预率 | 每日 | 审批历史 API |
| 数据库大小 | 每周 | SQLite 命令 |
| 模式库增长 | 每周 | 模式查询 API |
| 权重合理性 | 每月 | 权重对比报告 |
| 全量质量扫描 | 每周 | 质量批量 API |

---

## 11. 附录

### 11.1 术语表

| 术语 | 英文 | 说明 |
|------|------|------|
| ISDE | Intelligent Scheduling Decision Engine | 智能调度决策引擎 |
| HITL | Human-in-the-Loop | 人机协同 |
| 信号 | Signal | 来自分析引擎的输入值 |
| 置信度 | Confidence | 决策的可信程度 |
| 策略 | Strategy | 爬取执行方式 |
| 模式 | Pattern | 成功/失败的特征组合 |
| 融合 | Fusion | 多信号加权组合 |
| 预检 | Pre-check | 爬取前的质量评估 |
| 验证 | Validation | 爬取后的质量检查 |

### 11.2 文件清单

| 文件路径 | 说明 |
|----------|------|
| `scheduler/intelligent_orchestrator.py` | 决策协调器 |
| `scheduler/value_engine.py` | 价值评估引擎 |
| `scheduler/timing_engine.py` | 时机预测引擎 |
| `scheduler/quality_prepost_engine.py` | 质量预检验证引擎 |
| `scheduler/human_in_the_loop.py` | 人机协同模块 |
| `scheduler/learning_engine.py` | 策略学习引擎 |
| `scheduler/dataflow.py` | 数据流编排器 |
| `scheduler/state_machine.py` | 状态机管理 |
| `scheduler/init_isde_db.py` | 数据库初始化 |
| `server/isde_api.py` | ISDE API 路由 |
| `config/isde.yaml` | 配置文件 |
| `frontend/isde-dashboard.js` | 前端交互代码 |

### 11.3 与现有代码的集成点

| 现有代码 | 集成方式 | ISDE 模块 |
|----------|----------|-----------|
| `scheduler.py` | 扩展/替换 | `intelligent_orchestrator.py` |
| `server/app.py` | 新增路由 | `server/isde_api.py` |
| `storage/quality_engine.py` | 复用/扩展 | `quality_prepost_engine.py` |
| `storage/data_exchange.db` | 新增表 | `init_isde_db.py` |

---

**文档结束**

*本文档由数据资产定价平台架构组编写，用于指导智能调度决策引擎的设计与实现。*
