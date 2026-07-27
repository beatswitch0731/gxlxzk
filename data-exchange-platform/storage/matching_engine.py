# -*- coding: utf-8 -*-
"""
买方需求匹配引擎 (Buyer Demand Matching Engine)
基于多维度评分算法，将买方需求与平台数据集进行智能匹配

匹配维度：
1. 关键词匹配 (30%) - 标题、描述、字段的关键词重叠度
2. 价格匹配 (20%) - 预算区间与数据集价格的匹配度
3. 类型匹配 (20%) - 数据类型、细分类型、模态的匹配度
4. 字段匹配 (15%) - 必需字段的覆盖度
5. 质量匹配 (15%) - 数据集质量评分的加权

作者: AI Assistant
编码: UTF-8
"""

import json
import sqlite3
import re
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, field


@dataclass
class MatchResult:
    """单个数据集的匹配结果"""
    dataset_id: str
    match_score: float = 0.0
    keyword_score: float = 0.0
    price_score: float = 0.0
    type_score: float = 0.0
    field_score: float = 0.0
    quality_score: float = 0.0
    match_reasons: List[str] = field(default_factory=list)
    mismatch_reasons: List[str] = field(default_factory=list)


@dataclass
class DemandSpec:
    """买方需求规格"""
    id: str = ""
    title: str = ""
    description: str = ""
    data_type: str = ""
    subcategory: str = ""
    modality: str = ""
    specialty: str = ""
    target_scenario: str = ""
    min_price: Optional[float] = None
    max_price: Optional[float] = None
    patient_count: int = 0
    record_count: int = 0
    storage_gb: float = 0.0
    followup_duration: str = ""
    desensitization: str = ""
    annotation: str = ""
    required_fields: List[str] = field(default_factory=list)
    covered_tables: List[str] = field(default_factory=list)
    exchange_id: str = ""


class DemandMatchingEngine:
    """需求匹配引擎"""

    # 权重配置
    WEIGHTS = {
        "keyword": 0.30,
        "price": 0.20,
        "type": 0.20,
        "field": 0.15,
        "quality": 0.15,
    }

    def __init__(self, db_path: str):
        self.db_path = db_path

    def _get_conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _tokenize(self, text: str) -> set:
        """中文分词（简单实现：按非字母数字字符切分 + 常见医疗关键词）"""
        if not text:
            return set()
        # 保留中文字符、英文字母、数字
        tokens = re.findall(r'[\u4e00-\u9fff]+|[a-zA-Z]+|[0-9]+', text.lower())
        # 过滤单字和常见停用词
        stopwords = {"的", "了", "在", "是", "和", "与", "或", "等", "及", "用于", "基于", "数据", "医疗"}
        result = set()
        for t in tokens:
            if len(t) > 1 and t not in stopwords:
                result.add(t)
        return result

    def _calc_keyword_score(self, demand: DemandSpec, dataset: dict) -> tuple:
        """计算关键词匹配分数"""
        demand_text = f"{demand.title} {demand.description} {demand.specialty} {demand.target_scenario}"
        dataset_text = f"{dataset.get('title', '')} {dataset.get('description', '')} {dataset.get('application', '')}"

        demand_tokens = self._tokenize(demand_text)
        dataset_tokens = self._tokenize(dataset_text)

        if not demand_tokens:
            return 50.0, ["需求无关键词"]

        overlap = demand_tokens & dataset_tokens
        score = min(100.0, len(overlap) / len(demand_tokens) * 100 * 2)

        reasons = []
        if overlap:
            reasons.append(f"关键词重叠: {', '.join(list(overlap)[:5])}")
        else:
            reasons.append("无明显关键词重叠")

        return score, reasons

    def _calc_price_score(self, demand: DemandSpec, dataset: dict) -> tuple:
        """计算价格匹配分数"""
        price = dataset.get("price_value")
        price_type = dataset.get("price_type")

        if price_type == "free":
            return 100.0, ["数据集免费"]

        if price is None:
            return 60.0, ["价格面议，需进一步沟通"]

        min_p = demand.min_price
        max_p = demand.max_price

        if min_p is None and max_p is None:
            return 70.0, ["需求未指定预算"]

        # 确定有效区间
        effective_min = min_p if min_p is not None else 0
        effective_max = max_p if max_p is not None else price * 3

        if effective_min <= price <= effective_max:
            # 价格在预算内，计算偏离度
            mid = (effective_min + effective_max) / 2 if max_p else effective_min * 1.5
            deviation = abs(price - mid) / max(mid, 1)
            score = max(80.0, 100.0 - deviation * 20)
            return score, [f"价格 {price:.0f}元 在预算范围内"]
        elif price < effective_min:
            # 价格低于预算（好事）
            ratio = price / max(effective_min, 1)
            score = max(60.0, 90.0 - (1 - ratio) * 30)
            return score, [f"价格 {price:.0f}元 低于预算下限"]
        else:
            # 价格超出预算
            ratio = effective_max / max(price, 1)
            score = max(20.0, ratio * 60)
            return score, [f"价格 {price:.0f}元 超出预算上限"]

    def _calc_type_score(self, demand: DemandSpec, dataset: dict) -> tuple:
        """计算数据类型匹配分数"""
        score = 0.0
        reasons = []
        mismatches = []

        # 细分类型匹配 (权重最高)
        if demand.subcategory and dataset.get("subcategory"):
            if demand.subcategory == dataset["subcategory"]:
                score += 40.0
                reasons.append(f"细分类型完全匹配: {demand.subcategory}")
            elif demand.subcategory in dataset["subcategory"] or dataset["subcategory"] in demand.subcategory:
                score += 25.0
                reasons.append(f"细分类型部分匹配")
            else:
                mismatches.append(f"细分类型不匹配: 需求{demand.subcategory} vs 供应{dataset['subcategory']}")

        # 模态匹配
        if demand.modality and dataset.get("modality"):
            if demand.modality == dataset["modality"]:
                score += 30.0
                reasons.append(f"模态匹配: {demand.modality}")
            elif demand.modality in dataset["modality"] or dataset["modality"] in demand.modality:
                score += 15.0
                reasons.append("模态部分匹配")

        # 应用场景匹配
        if demand.target_scenario and dataset.get("application"):
            app_text = dataset["application"]
            if demand.target_scenario in app_text or any(kw in app_text for kw in self._tokenize(demand.target_scenario)):
                score += 20.0
                reasons.append("应用场景匹配")

        # 专科匹配
        if demand.specialty and dataset.get("description"):
            if demand.specialty in dataset["description"]:
                score += 10.0
                reasons.append(f"专科相关: {demand.specialty}")

        # 保底分
        score = max(score, 20.0)
        return min(score, 100.0), reasons, mismatches

    def _calc_field_score(self, demand: DemandSpec, dataset: dict) -> tuple:
        """计算字段匹配分数"""
        if not demand.required_fields:
            return 70.0, ["需求未指定必需字段"]

        dataset_fields = []
        try:
            fields_raw = dataset.get("fields", "")
            if fields_raw:
                parsed = json.loads(fields_raw)
                if isinstance(parsed, list):
                    dataset_fields = [str(f).lower() for f in parsed]
                elif isinstance(parsed, dict):
                    dataset_fields = [str(k).lower() for k in parsed.keys()]
        except Exception:
            pass

        if not dataset_fields:
            return 40.0, ["数据集字段信息缺失"]

        required = [f.lower() for f in demand.required_fields]
        matched = [f for f in required if any(f in df or df in f for df in dataset_fields)]

        score = len(matched) / len(required) * 100 if required else 70.0

        reasons = []
        if matched:
            reasons.append(f"字段覆盖 {len(matched)}/{len(required)}: {', '.join(matched[:5])}")
        else:
            reasons.append("无必需字段匹配")

        return score, reasons

    def _calc_quality_score(self, dataset: dict) -> tuple:
        """基于数据集质量评分"""
        dataset_id = dataset.get("id")
        try:
            conn = self._get_conn()
            row = conn.execute(
                "SELECT overall_score FROM dataset_quality WHERE dataset_id = ? ORDER BY scanned_at DESC LIMIT 1",
                (dataset_id,)
            ).fetchone()
            conn.close()
            if row and row["overall_score"]:
                score = float(row["overall_score"])
                return score, [f"质量评分: {score:.1f}"]
        except Exception:
            pass

        # 无质量评分时，基于字段完整度估算
        completeness = 0
        for field in ["title", "description", "price_value", "provider", "fields"]:
            if dataset.get(field):
                completeness += 20
        return float(completeness), ["基于字段完整度估算"]

    def match_single(self, demand: DemandSpec, dataset: dict) -> MatchResult:
        """对单个数据集执行匹配"""
        result = MatchResult(dataset_id=dataset.get("id", ""))

        # 1. 关键词匹配
        result.keyword_score, kw_reasons = self._calc_keyword_score(demand, dataset)
        result.match_reasons.extend(kw_reasons)

        # 2. 价格匹配
        result.price_score, price_reasons = self._calc_price_score(demand, dataset)
        result.match_reasons.extend(price_reasons)

        # 3. 类型匹配
        result.type_score, type_reasons, type_mismatches = self._calc_type_score(demand, dataset)
        result.match_reasons.extend(type_reasons)
        result.mismatch_reasons.extend(type_mismatches)

        # 4. 字段匹配
        result.field_score, field_reasons = self._calc_field_score(demand, dataset)
        result.match_reasons.extend(field_reasons)

        # 5. 质量匹配
        result.quality_score, quality_reasons = self._calc_quality_score(dataset)
        result.match_reasons.extend(quality_reasons)

        # 综合分数
        result.match_score = (
            result.keyword_score * self.WEIGHTS["keyword"] +
            result.price_score * self.WEIGHTS["price"] +
            result.type_score * self.WEIGHTS["type"] +
            result.field_score * self.WEIGHTS["field"] +
            result.quality_score * self.WEIGHTS["quality"]
        )

        return result

    def match_all(self, demand: DemandSpec, top_k: int = 20) -> List[MatchResult]:
        """对所有数据集执行匹配，返回Top-K结果"""
        conn = self._get_conn()

        # 构建查询条件
        where = ["is_medical = 1"]
        params = []

        if demand.exchange_id:
            where.append("exchange_id = ?")
            params.append(demand.exchange_id)

        if demand.subcategory:
            where.append("(subcategory = ? OR subcategory IS NULL)")
            params.append(demand.subcategory)

        where_sql = " AND ".join(where)
        rows = conn.execute(f"SELECT * FROM datasets WHERE {where_sql}", params).fetchall()
        conn.close()

        results = []
        for row in rows:
            dataset = dict(row)
            match = self.match_single(demand, dataset)
            if match.match_score > 20:  # 过滤低分结果
                results.append(match)

        # 按匹配分数降序排序
        results.sort(key=lambda x: x.match_score, reverse=True)
        return results[:top_k]

    def save_matches(self, demand_id: str, matches: List[MatchResult]) -> int:
        """保存匹配结果到数据库"""
        import datetime as dt
        conn = self._get_conn()
        cur = conn.cursor()
        now = dt.datetime.now().isoformat()

        count = 0
        for m in matches:
            cur.execute("""
                INSERT OR REPLACE INTO demand_matches
                (demand_id, dataset_id, match_score, keyword_score, price_score, type_score,
                 field_score, quality_score, match_reasons, mismatch_reasons, status, created_at, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'pending', ?, ?)
            """, (
                demand_id, m.dataset_id, round(m.match_score, 2), round(m.keyword_score, 2),
                round(m.price_score, 2), round(m.type_score, 2), round(m.field_score, 2),
                round(m.quality_score, 2),
                json.dumps(m.match_reasons, ensure_ascii=False),
                json.dumps(m.mismatch_reasons, ensure_ascii=False),
                now, now
            ))
            count += 1

        # 更新需求状态
        cur.execute("UPDATE buyer_demands SET status = 'matched', updated_at = ? WHERE id = ?",
                    (now, demand_id))

        conn.commit()
        conn.close()
        return count

    def get_matches(self, demand_id: str, min_score: float = 0) -> List[dict]:
        """获取已保存的匹配结果"""
        conn = self._get_conn()
        rows = conn.execute("""
            SELECT m.*, d.title as dataset_title, d.exchange_id, d.provider,
                   d.price_value, d.price_raw, d.subcategory, d.source_url
            FROM demand_matches m
            JOIN datasets d ON m.dataset_id = d.id
            WHERE m.demand_id = ? AND m.match_score >= ?
            ORDER BY m.match_score DESC
        """, (demand_id, min_score)).fetchall()
        conn.close()
        return [dict(r) for r in rows]


def get_engine(db_path: str) -> DemandMatchingEngine:
    """工厂函数：获取匹配引擎实例"""
    return DemandMatchingEngine(db_path)
