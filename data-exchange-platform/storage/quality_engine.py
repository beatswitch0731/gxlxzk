"""实时数据质量评分引擎

功能：
1. 字段完整度评分（对照 EMR 9 表 schema）
2. 价格一致性检查（两次抓取间价格变化 >50% 则 flagged）
3. 来源新鲜度评分（captured_at 距今越久分数越低）
4. 综合质量评分与质量报告生成
"""

import json
import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any

from pricing.emr_schema import EMR_TABLES, check_field_completeness


class QualityEngine:
    """数据质量评分引擎"""

    def __init__(self, db_path: str):
        self.db_path = db_path

    def _get_db(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # ===================== 评分维度 =====================

    def score_field_completeness(self, dataset: Dict[str, Any]) -> tuple[float, List[str]]:
        """字段完整度评分 (0-100)"""
        flags = []
        # 从 dataset 的 fields 字段解析
        fields_raw = dataset.get("fields", "")
        available_fields = []
        if fields_raw:
            try:
                parsed = json.loads(fields_raw)
                if isinstance(parsed, list):
                    available_fields = [str(f) for f in parsed]
                elif isinstance(parsed, dict):
                    available_fields = list(parsed.keys())
            except json.JSONDecodeError:
                available_fields = [f.strip() for f in fields_raw.split(",") if f.strip()]

        # 使用 covered_tables 推断
        covered_tables = []
        description = dataset.get("description", "")
        title = dataset.get("title", "")
        for table_name in EMR_TABLES:
            if table_name in description or table_name in title:
                covered_tables.append(table_name)

        fc = check_field_completeness(
            available_fields=available_fields if available_fields else None,
            covered_tables=covered_tables if covered_tables else None,
            has_lab_quantitative="检验" in description or "lab" in description.lower(),
        )

        score = fc["score"] * 100 / 1.3  # 归一化到 0-100
        covered = fc.get("covered_tables", [])
        if len(covered) < 3:
            flags.append(f"字段覆盖不足：仅覆盖 {len(covered)}/9 表")
        if "检验记录" not in covered:
            flags.append("缺少检验记录（结构化价值最高）")

        return round(score, 2), flags

    def score_price_consistency(self, dataset: Dict[str, Any]) -> tuple[float, List[str]]:
        """价格一致性评分 (0-100)"""
        flags = []
        conn = self._get_db()
        cur = conn.cursor()

        exchange_id = dataset.get("exchange_id", "")
        product_id = dataset.get("product_id", "")

        # 查询历史价格记录
        cur.execute(
            """SELECT price_value, price_raw, captured_at FROM datasets
               WHERE exchange_id = ? AND product_id = ?
               ORDER BY captured_at DESC LIMIT 5""",
            (exchange_id, product_id),
        )
        rows = cur.fetchall()
        conn.close()

        if len(rows) < 2:
            # 只有一次记录，无法判断一致性，默认满分
            return 100.0, flags

        prices = [r["price_value"] for r in rows if r["price_value"] is not None]
        if len(prices) < 2:
            return 100.0, flags

        latest = prices[0]
        previous = prices[1]
        if previous == 0:
            previous = 0.001

        change_ratio = abs(latest - previous) / previous
        if change_ratio > 0.5:
            score = max(0, 100 - change_ratio * 100)
            flags.append(f"价格变动过大：{change_ratio:.0%} ({previous} -> {latest})")
        elif change_ratio > 0.2:
            score = 80
            flags.append(f"价格变动明显：{change_ratio:.0%}")
        else:
            score = 100

        return round(score, 2), flags

    def score_source_freshness(self, dataset: Dict[str, Any]) -> tuple[float, List[str]]:
        """来源新鲜度评分 (0-100)"""
        flags = []
        captured_at = dataset.get("captured_at", "")
        if not captured_at:
            return 50.0, ["无采集时间记录"]

        try:
            # 处理 ISO 格式
            cap_time = datetime.fromisoformat(captured_at.replace("Z", "+00:00"))
        except Exception:
            return 50.0, ["采集时间格式无法解析"]

        now = datetime.now(cap_time.tzinfo) if cap_time.tzinfo else datetime.now()
        age_days = (now - cap_time).days

        if age_days < 7:
            score = 100
        elif age_days < 30:
            score = 90
        elif age_days < 90:
            score = 75
        elif age_days < 180:
            score = 60
            flags.append(f"数据较旧：{age_days} 天前采集")
        else:
            score = 40
            flags.append(f"数据陈旧：{age_days} 天前采集，建议重新抓取")

        return round(score, 2), flags

    def score_overall(self, dataset: Dict[str, Any]) -> Dict[str, Any]:
        """综合质量评分"""
        fc_score, fc_flags = self.score_field_completeness(dataset)
        pc_score, pc_flags = self.score_price_consistency(dataset)
        sf_score, sf_flags = self.score_source_freshness(dataset)

        # 加权综合：字段完整度 40%，价格一致性 30%，新鲜度 30%
        overall = fc_score * 0.4 + pc_score * 0.3 + sf_score * 0.3
        all_flags = fc_flags + pc_flags + sf_flags

        result = {
            "dataset_id": dataset.get("id", ""),
            "title": dataset.get("title", ""),
            "field_completeness_score": fc_score,
            "price_consistency_score": pc_score,
            "source_freshness_score": sf_score,
            "overall_score": round(overall, 2),
            "flags": all_flags,
            "details": {
                "field_completeness": {"score": fc_score, "flags": fc_flags},
                "price_consistency": {"score": pc_score, "flags": pc_flags},
                "source_freshness": {"score": sf_score, "flags": sf_flags},
            },
        }
        return result

    # ===================== 批量扫描 =====================

    def scan_dataset(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        """扫描单个数据集并返回质量报告"""
        conn = self._get_db()
        cur = conn.cursor()
        cur.execute("SELECT * FROM datasets WHERE id = ?", (dataset_id,))
        row = cur.fetchone()
        conn.close()

        if not row:
            return None

        dataset = dict(row)
        result = self.score_overall(dataset)
        self._save_quality_record(result, dataset_id)
        return result

    def scan_all_datasets(self, exchange_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """扫描所有数据集，返回质量报告列表"""
        conn = self._get_db()
        cur = conn.cursor()
        if exchange_id:
            cur.execute("SELECT * FROM datasets WHERE exchange_id = ? AND is_medical = 1", (exchange_id,))
        else:
            cur.execute("SELECT * FROM datasets WHERE is_medical = 1")
        rows = cur.fetchall()
        conn.close()

        results = []
        for row in rows:
            dataset = dict(row)
            result = self.score_overall(dataset)
            self._save_quality_record(result, dataset["id"])
            results.append(result)

        # 排序：overall_score 降序
        results.sort(key=lambda x: x["overall_score"], reverse=True)
        return results

    def _save_quality_record(self, result: Dict[str, Any], dataset_id: str):
        """保存质量评分记录到数据库"""
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        now = datetime.now().isoformat()
        # 先删除同一dataset_id的旧记录，避免UNIQUE约束冲突
        cur.execute("DELETE FROM dataset_quality WHERE dataset_id = ?", (dataset_id,))
        cur.execute(
            """INSERT INTO dataset_quality
               (dataset_id, scanned_at, field_completeness_score, price_consistency_score,
                source_freshness_score, overall_score, flags, details)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
            (
                dataset_id,
                now,
                result["field_completeness_score"],
                result["price_consistency_score"],
                result["source_freshness_score"],
                result["overall_score"],
                json.dumps(result["flags"], ensure_ascii=False),
                json.dumps(result["details"], ensure_ascii=False),
            ),
        )
        conn.commit()
        conn.close()

    def get_quality_history(self, dataset_id: str, limit: int = 10) -> List[Dict[str, Any]]:
        """获取数据集的历史质量评分"""
        conn = self._get_db()
        cur = conn.cursor()
        cur.execute(
            """SELECT * FROM dataset_quality WHERE dataset_id = ?
               ORDER BY scanned_at DESC LIMIT ?""",
            (dataset_id, limit),
        )
        rows = cur.fetchall()
        conn.close()
        return [dict(r) for r in rows]

    def get_quality_report(self, dataset_id: str) -> Optional[Dict[str, Any]]:
        """获取已保存的质量评分（最新一条）"""
        conn = self._get_db()
        cur = conn.cursor()
        cur.execute(
            """SELECT * FROM dataset_quality WHERE dataset_id = ? ORDER BY scanned_at DESC LIMIT 1""",
            (dataset_id,),
        )
        row = cur.fetchone()
        conn.close()
        if not row:
            return None
        return dict(row)

    def scan_all(self, exchange_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """扫描所有数据集并返回质量报告（兼容 app.py 接口）"""
        return self.scan_all_datasets(exchange_id)

    def get_exchange_quality_summary(self, exchange_id: str) -> Dict[str, Any]:
        """获取交易所质量汇总"""
        conn = self._get_db()
        cur = conn.cursor()
        cur.execute(
            """SELECT AVG(overall_score) as avg_score,
                      COUNT(*) as total,
                      SUM(CASE WHEN overall_score >= 80 THEN 1 ELSE 0 END) as excellent,
                      SUM(CASE WHEN overall_score >= 60 AND overall_score < 80 THEN 1 ELSE 0 END) as good,
                      SUM(CASE WHEN overall_score < 60 THEN 1 ELSE 0 END) as poor
               FROM dataset_quality
               WHERE dataset_id LIKE ?""",
            (f"{exchange_id}:%",),
        )
        row = cur.fetchone()
        conn.close()

        if row:
            return {
                "exchange_id": exchange_id,
                "average_score": round(row["avg_score"] or 0, 2),
                "total_datasets": row["total"],
                "excellent": row["excellent"],
                "good": row["good"],
                "poor": row["poor"],
            }
        return {"exchange_id": exchange_id, "average_score": 0, "total_datasets": 0, "excellent": 0, "good": 0, "poor": 0}


def get_quality_badge(score: float) -> str:
    """根据分数返回质量徽章等级"""
    if score >= 90:
        return "A+"
    elif score >= 80:
        return "A"
    elif score >= 70:
        return "B+"
    elif score >= 60:
        return "B"
    elif score >= 50:
        return "C"
    else:
        return "D"


def get_quality_color(score: float) -> str:
    """根据分数返回颜色"""
    if score >= 80:
        return "green"
    elif score >= 60:
        return "yellow"
    else:
        return "red"


def run_quality_scan(db_path: str, exchange_id: Optional[str] = None) -> Dict[str, Any]:
    """运行质量扫描并返回汇总报告"""
    engine = QualityEngine(db_path)
    results = engine.scan_all_datasets(exchange_id=exchange_id)

    if not results:
        return {
            "total_scanned": 0,
            "average_score": 0,
            "grade_distribution": {},
            "flag_distribution": {},
            "datasets": [],
        }

    avg_score = sum(r["overall_score"] for r in results) / len(results)
    grade_dist = {}
    flag_dist = {}
    for r in results:
        badge = get_quality_badge(r["overall_score"])
        grade_dist[badge] = grade_dist.get(badge, 0) + 1
        for f in r.get("flags", []):
            flag_dist[f] = flag_dist.get(f, 0) + 1

    return {
        "total_scanned": len(results),
        "average_score": round(avg_score, 2),
        "grade_distribution": grade_dist,
        "flag_distribution": flag_dist,
        "datasets": [
            {
                "dataset_id": r.get("dataset_id", ""),
                "title": r.get("title", ""),
                "overall_score": r.get("overall_score", 0),
                "grade": get_quality_badge(r.get("overall_score", 0)),
                "field_completeness_score": r.get("field_completeness_score", 0),
                "price_consistency_score": r.get("price_consistency_score", 0),
                "freshness_score": r.get("source_freshness_score", 0),
                "flags": r.get("flags", []),
            }
            for r in results
        ],
    }


if __name__ == "__main__":
    import os
    import sys
    sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
    from storage.init_db import DB_PATH

    engine = QualityEngine(DB_PATH)
    # 测试扫描所有
    print("扫描所有数据集质量...")
    results = engine.scan_all_datasets()
    print(f"共扫描 {len(results)} 条")
    for r in results[:5]:
        badge = get_quality_badge(r["overall_score"])
        print(f"  [{badge}] {r['title'][:30]}... 总分={r['overall_score']} 字段={r['field_completeness_score']} 价格={r['price_consistency_score']} 新鲜={r['source_freshness_score']}")
        if r["flags"]:
            for f in r["flags"]:
                print(f"      ! {f}")
