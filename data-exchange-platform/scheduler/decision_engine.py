"""
智能调度决策引擎 (Intelligent Scheduling Decision Engine)
核心能力：不是无脑自动爬，而是智能判断"何时爬、爬什么、怎么爬"
"""
import sqlite3
import json
import time
from datetime import datetime, timedelta
from typing import List, Dict, Optional, Tuple
from dataclasses import dataclass
from enum import Enum

class DecisionType(Enum):
    AUTO = "auto"           # 低风险，自动执行
    RECOMMEND = "recommend" # 中风险，推荐人工确认
    MANUAL = "manual"       # 高风险，必须人工审批
    SKIP = "skip"           # 跳过，条件不满足

@dataclass
class CrawlDecision:
    """爬取决策包"""
    exchange_id: str
    decision: DecisionType
    confidence: float       # 0-1
    reason: str             # 决策理由（自然语言）
    signals: Dict           # 决策信号详情
    estimated_items: int    # 预估可抓取数量
    estimated_time: int     # 预估耗时（秒）
    risk_level: str         # low/medium/high
    suggested_action: str   # 建议操作

class IntelligentDecisionEngine:
    """智能决策引擎"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.signal_weights = {
            "freshness": 0.25,      # 数据新鲜度
            "coverage_gap": 0.20,   # 覆盖率缺口
            "historical_success": 0.20,  # 历史成功率
            "anti_crawl_risk": 0.15,   # 反爬风险
            "business_value": 0.15,      # 业务价值
            "system_load": 0.05,         # 系统负载
        }
    
    def get_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn
    
    def collect_signals(self, exchange_id: str) -> Dict:
        """收集决策信号"""
        signals = {}
        
        with self.get_db() as conn:
            # 1. 数据新鲜度信号
            row = conn.execute(
                "SELECT MAX(captured_at) as latest, COUNT(*) as cnt FROM datasets WHERE exchange_id = ?",
                (exchange_id,)
            ).fetchone()
            
            latest = row["latest"]
            if latest:
                latest_dt = datetime.fromisoformat(latest.replace('Z', '+00:00'))
                days_old = (datetime.now() - latest_dt).days
                signals["freshness"] = {
                    "score": max(0, 1 - days_old / 30),  # 30天满分衰减
                    "days_old": days_old,
                    "raw": latest
                }
            else:
                signals["freshness"] = {"score": 0, "days_old": None, "raw": None}
            
            # 2. 覆盖率缺口
            signals["coverage_gap"] = {
                "score": min(1, row["cnt"] / 100),  # 假设100条为基准
                "current": row["cnt"],
                "expected": 100
            }
            
            # 3. 历史成功率
            crawl_logs = conn.execute(
                "SELECT status, COUNT(*) as cnt FROM crawl_logs WHERE exchange_id = ? GROUP BY status",
                (exchange_id,)
            ).fetchall()
            
            success = sum(r["cnt"] for r in crawl_logs if r["status"] == "success")
            total = sum(r["cnt"] for r in crawl_logs)
            signals["historical_success"] = {
                "score": success / total if total > 0 else 0.5,
                "success": success,
                "total": total
            }
            
            # 4. 反爬风险（基于最近爬取结果）
            recent = conn.execute(
                "SELECT status, error_msg FROM crawl_logs WHERE exchange_id = ? ORDER BY finished_at DESC LIMIT 5",
                (exchange_id,)
            ).fetchall()
            
            anti_crawl_count = sum(1 for r in recent if r["error_msg"] and any(k in r["error_msg"] for k in ["403", "captcha", "blocked", "timeout"]))
            signals["anti_crawl_risk"] = {
                "score": max(0, 1 - anti_crawl_count / 5),
                "recent_failures": anti_crawl_count,
                "recent_total": len(recent)
            }
            
            # 5. 业务价值（医疗数据优先级）
            medical = conn.execute(
                "SELECT COUNT(*) FROM datasets WHERE exchange_id = ? AND is_medical = 1",
                (exchange_id,)
            ).fetchone()[0]
            signals["business_value"] = {
                "score": min(1, medical / 10),
                "medical_count": medical
            }
            
            # 6. 系统负载（简化：基于当前时间）
            hour = datetime.now().hour
            signals["system_load"] = {
                "score": 0.8 if 9 <= hour <= 18 else 1.0,  # 工作时间负载高
                "hour": hour
            }
        
        return signals
    
    def make_decision(self, exchange_id: str) -> CrawlDecision:
        """做出智能决策"""
        signals = self.collect_signals(exchange_id)
        
        # 加权评分
        total_score = 0
        for signal_name, weight in self.signal_weights.items():
            score = signals[signal_name]["score"]
            total_score += score * weight
        
        # 根据分数决定决策类型
        if total_score >= 0.7:
            decision = DecisionType.AUTO
            reason = f"综合评分{total_score:.2f}，数据新鲜度高、历史成功率好，建议自动执行"
            risk = "low"
        elif total_score >= 0.4:
            decision = DecisionType.RECOMMEND
            reason = f"综合评分{total_score:.2f}，存在一定风险或数据缺口，建议人工确认后执行"
            risk = "medium"
        elif total_score > 0:
            decision = DecisionType.MANUAL
            reason = f"综合评分{total_score:.2f}，反爬风险高或数据极旧，必须人工审批"
            risk = "high"
        else:
            decision = DecisionType.SKIP
            reason = "综合评分过低，条件不满足，建议跳过"
            risk = "high"
        
        return CrawlDecision(
            exchange_id=exchange_id,
            decision=decision,
            confidence=total_score,
            reason=reason,
            signals=signals,
            estimated_items=signals["coverage_gap"]["expected"] - signals["coverage_gap"]["current"],
            estimated_time=300,  # 5分钟预估
            risk_level=risk,
            suggested_action=self._get_suggested_action(decision, signals)
        )
    
    def _get_suggested_action(self, decision: DecisionType, signals: Dict) -> str:
        if decision == DecisionType.AUTO:
            return "立即执行自动爬取"
        elif decision == DecisionType.RECOMMEND:
            if signals["anti_crawl_risk"]["score"] < 0.5:
                return "建议降低爬取频率，使用StealthClient绕过反爬"
            else:
                return "建议正常执行爬取，但需监控异常"
        elif decision == DecisionType.MANUAL:
            return "需人工确认：检查反爬状态、确认目标页面可访问、评估业务优先级"
        else:
            return "跳过本次爬取，等待条件改善"
    
    def generate_decisions_for_all(self) -> List[CrawlDecision]:
        """为所有交易所生成决策"""
        with self.get_db() as conn:
            exchanges = conn.execute("SELECT exchange_id FROM exchanges WHERE status = 'active'").fetchall()
        
        decisions = []
        for ex in exchanges:
            try:
                d = self.make_decision(ex["exchange_id"])
                decisions.append(d)
            except Exception as e:
                print(f"Error making decision for {ex['exchange_id']}: {e}")
        
        # 按置信度排序
        decisions.sort(key=lambda x: x.confidence, reverse=True)
        return decisions


if __name__ == "__main__":
    engine = IntelligentDecisionEngine(r"E:/1work/data-exchange-platform/storage/data_exchange.db")
    decisions = engine.generate_decisions_for_all()
    
    print(f"Generated {len(decisions)} decisions")
    for d in decisions[:5]:
        print(f"  {d.exchange_id}: {d.decision.value} (confidence={d.confidence:.2f}) - {d.reason[:50]}...")
