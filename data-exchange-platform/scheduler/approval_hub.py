"""
人机协同审批中心 (Human-AI Approval Hub)
核心能力：平台给出建议，人工确认后执行，所有决策留痕
"""
import sqlite3
import json
import uuid
from datetime import datetime
from typing import List, Dict, Optional
from dataclasses import dataclass
from enum import Enum

class ApprovalStatus(Enum):
    PENDING = "pending"     # 待审批
    APPROVED = "approved"   # 已批准
    REJECTED = "rejected"   # 已拒绝
    MODIFIED = "modified"   # 已修改后批准
    EXPIRED = "expired"     # 已过期

@dataclass
class ApprovalTask:
    """审批任务"""
    task_id: str
    exchange_id: str
    decision_type: str      # auto/recommend/manual
    confidence: float
    reason: str
    suggested_action: str
    status: ApprovalStatus
    created_by: str         # "system"
    reviewed_by: Optional[str]  # 审批人
    review_comment: Optional[str]
    review_time: Optional[str]
    executed: bool
    executed_time: Optional[str]

class ApprovalHub:
    """人机协同审批中心"""
    
    def __init__(self, db_path: str):
        self.db_path = db_path
        self._init_table()
    
    def _init_table(self):
        """初始化审批任务表"""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                CREATE TABLE IF NOT EXISTS approval_tasks (
                    task_id TEXT PRIMARY KEY,
                    exchange_id TEXT NOT NULL,
                    decision_type TEXT,
                    confidence REAL,
                    reason TEXT,
                    suggested_action TEXT,
                    status TEXT DEFAULT 'pending',
                    created_by TEXT DEFAULT 'system',
                    reviewed_by TEXT,
                    review_comment TEXT,
                    review_time TEXT,
                    executed INTEGER DEFAULT 0,
                    executed_time TEXT,
                    created_at TEXT DEFAULT (datetime('now'))
                )
            """)
            conn.commit()
    
    def create_task(self, exchange_id: str, decision_type: str, 
                    confidence: float, reason: str, suggested_action: str) -> str:
        """创建审批任务"""
        task_id = str(uuid.uuid4())[:8]
        
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("""
                INSERT INTO approval_tasks (task_id, exchange_id, decision_type, 
                    confidence, reason, suggested_action, status)
                VALUES (?, ?, ?, ?, ?, ?, 'pending')
            """, (task_id, exchange_id, decision_type, confidence, reason, suggested_action))
            conn.commit()
        
        return task_id
    
    def review_task(self, task_id: str, reviewer: str, action: str, 
                    comment: str = "") -> bool:
        """审批任务
        action: approve / reject / modify
        """
        status_map = {
            "approve": "approved",
            "reject": "rejected", 
            "modify": "modified"
        }
        
        status = status_map.get(action, "pending")
        
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                UPDATE approval_tasks 
                SET status = ?, reviewed_by = ?, review_comment = ?, review_time = datetime('now')
                WHERE task_id = ? AND status = 'pending'
            """, (status, reviewer, comment, task_id))
            conn.commit()
            return cursor.rowcount > 0
    
    def execute_task(self, task_id: str) -> bool:
        """标记任务为已执行"""
        with sqlite3.connect(self.db_path) as conn:
            cursor = conn.execute("""
                UPDATE approval_tasks 
                SET executed = 1, executed_time = datetime('now')
                WHERE task_id = ? AND status IN ('approved', 'modified')
            """, (task_id,))
            conn.commit()
            return cursor.rowcount > 0
    
    def list_pending_tasks(self, limit: int = 20) -> List[Dict]:
        """列出待审批任务"""
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT t.*, e.name as exchange_name, e.province, e.contact_phone
                FROM approval_tasks t
                JOIN exchanges e ON t.exchange_id = e.exchange_id
                WHERE t.status = 'pending'
                ORDER BY t.confidence DESC
                LIMIT ?
            """, (limit,)).fetchall()
            return [dict(r) for r in rows]
    
    def get_task_stats(self) -> Dict:
        """获取审批统计"""
        with sqlite3.connect(self.db_path) as conn:
            stats = conn.execute("""
                SELECT status, COUNT(*) as cnt FROM approval_tasks GROUP BY status
            """).fetchall()
            return {r["status"]: r["cnt"] for r in stats}


if __name__ == "__main__":
    hub = ApprovalHub(r"E:/1work/data-exchange-platform/storage/data_exchange.db")
    print("Approval Hub initialized")
    print(f"Pending tasks: {len(hub.list_pending_tasks())}")
