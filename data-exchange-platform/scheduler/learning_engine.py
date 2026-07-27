"""
策略学习引擎 (Strategy Learning Engine)
核心能力：记录每次爬取的成功/失败模式，自动优化策略
"""
import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass

@dataclass
class CrawlPattern:
    """爬取模式记录"""
    exchange_id: str
    strategy: str           # 使用的策略
    success: bool
    items_count: int
    duration: float         # 耗时秒
    error_type: Optional[str]
    features: Dict          # 特征向量

class StrategyLearningEngine:
    """策略学习引擎"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_table()
    
    def _init_table(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS crawl_patterns (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    exchange_id TEXT,
                    strategy TEXT,
                    success INTEGER,
                    items_count INTEGER,
                    duration REAL,
                    error_type TEXT,
                    features TEXT,  -- JSON
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.commit()
    
    def record_pattern(self, pattern: CrawlPattern):
        """记录一次爬取模式"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO crawl_patterns (exchange_id, strategy, success, 
                    items_count, duration, error_type, features)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (pattern.exchange_id, pattern.strategy, int(pattern.success),
                  pattern.items_count, pattern.duration, pattern.error_type,
                  json.dumps(pattern.features, ensure_ascii=False)))
            conn.commit()
    
    def analyze_patterns(self, exchange_id: str) -> Dict:
        """分析某个交易所的成功/失败模式"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            
            # 总体统计
            total = conn.execute(
                "SELECT COUNT(*) as cnt, AVG(success) as rate FROM crawl_patterns WHERE exchange_id = ?",
                (exchange_id,)
            ).fetchone()
            
            # 策略对比
            strategies = conn.execute("""
                SELECT strategy, COUNT(*) as cnt, AVG(success) as rate, AVG(items_count) as avg_items
                FROM crawl_patterns WHERE exchange_id = ?
                GROUP BY strategy
            """, (exchange_id,)).fetchall()
            
            # 错误类型
            errors = conn.execute("""
                SELECT error_type, COUNT(*) as cnt
                FROM crawl_patterns WHERE exchange_id = ? AND success = 0 AND error_type IS NOT NULL
                GROUP BY error_type
            """, (exchange_id,)).fetchall()
            
            return {
                "total_attempts": total["cnt"],
                "success_rate": total["rate"] or 0,
                "strategies": [
                    {"name": r["strategy"], "count": r["cnt"], 
                     "success_rate": r["rate"], "avg_items": r["avg_items"]}
                    for r in strategies
                ],
                "common_errors": [
                    {"type": r["error_type"], "count": r["cnt"]} for r in errors
                ]
            }
    
    def recommend_strategy(self, exchange_id: str) -> Dict:
        """推荐最优策略"""
        analysis = self.analyze_patterns(exchange_id)
        
        if not analysis["strategies"]:
            return {
                "recommended": "playwright_default",
                "confidence": 0.5,
                "reason": "无历史数据，使用默认策略"
            }
        
        # 选择成功率最高的策略
        best = max(analysis["strategies"], key=lambda x: x["success_rate"] or 0)
        
        return {
            "recommended": best["name"],
            "confidence": best["success_rate"],
            "reason": f"历史成功率{best['success_rate']:.1%}，平均抓取{best['avg_items']:.0f}条",
            "alternative": analysis["strategies"][1]["name"] if len(analysis["strategies"]) > 1 else None
        }


if __name__ == "__main__":
    engine = StrategyLearningEngine(r"E:/1work/data-exchange-platform/storage/data_exchange.db")
    print("Strategy Learning Engine initialized")
