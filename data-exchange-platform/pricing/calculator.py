"""
数据资产定价计算器 — 六维加权定价模型

定价公式：
    Price = Base(tier) × Pi(dimension_scores) × ScaleFactor
    Output: [0.6x, 1.4x] range (negotiation band)

六维：
    1. 合规与权属 (25%)  0 ~ 1.5
    2. 数据质量   (20%)  0.6 ~ 1.3
    3. 稀缺性     (20%)  0.8 ~ 1.5
    4. 规模       (15%)  0.7 ~ 1.4
    5. 加工深度   (10%)  0.8 ~ 1.4
    6. 场景价值   (10%)  0.9 ~ 1.3
"""
import math
from dataclasses import dataclass, field
from typing import Optional

from .anchors import ANCHOR_PRICES, BASE_TIERS, MARKET_ANCHORS, INQUIRY_SCRIPT
from .emr_schema import EMR_TABLES, check_field_completeness


@dataclass
class PricingInput:
    """定价输入 — 复用供应商交付模板 + 扩展字段"""

    # === 必填（来自需求反馈表）===
    dataset_name: str = ""
    description: str = ""
    data_interpretation: str = ""
    data_scale_text: str = ""  # 如 "1000+例", "10万条"
    sample_url: str = ""
    delivery_time: str = ""
    data_source: str = ""  # 自有 | 爬取 | 转卖
    authorization: str = ""  # 版权 | 个人授权 | 伦理批件 | 数据产权登记号

    # === 扩展（定价必需）===
    modality: str = ""  # 文本EMR | 影像DICOM | 病理WSI | 超声视频 | 多模态融合
    covered_tables: list[str] = field(default_factory=list)  # EMR覆盖的表名
    available_fields: list[str] = field(default_factory=list)  # 实际包含的字段名
    has_lab_quantitative: bool = False  # 是否有检验定量结果+参考范围
    annotation: str = ""  # 无 | 检测框 | 分割mask | 分级标签 | 文本结论
    desensitization: str = ""  # 去标识 | 匿名化(保留UID) | 未脱敏
    specialty: str = ""  # 覆盖专科/疾病
    time_window: str = ""  # 时间窗
    followup_duration: str = ""  # 随访时长
    delivery_format: str = ""  # 原始 | 结构化CSV+数据字典 | 标注 | 溯源PDF | 多模态
    supports_tee: bool = False  # 是否支持TEE/隐私计算流通
    has_property_registration: bool = False  # 是否已有/可办数据产权登记
    target_scenario: str = ""  # 药企研发 | AI大模型训练 | 保险精算 | 科研

    # === 规模量化 ===
    patient_count: int = 0  # 患者数
    record_count: int = 0  # 记录数
    image_count: int = 0  # 影像数
    storage_gb: float = 0  # 存储量GB

    # === 人工评分覆盖（可选，不填则自动计算）===
    manual_scores: dict = field(default_factory=dict)


@dataclass
class DimensionScore:
    """单个维度评分结果"""
    name: str
    weight: float
    score: float
    max_score: float
    min_score: float
    weighted_score: float
    reasoning: str
    flags: list[str] = field(default_factory=list)


@dataclass
class PricingResult:
    """定价完整结果"""
    # 价格
    tier: str
    tier_label: str
    base_price: float
    dimension_product: float
    scale_factor: float
    estimated_price: float  # 中位估价
    price_low: float  # 0.6x
    price_high: float  # 1.4x

    # 六维拆解
    dimensions: list[DimensionScore]

    # 合规
    compliance_flags: list[str]
    compliance_passed: bool

    # 锚点校准
    anchor_used: Optional[str]
    anchor_price: Optional[float]

    # 询价路径
    recommended_exchanges: list[dict]
    inquiry_needed: bool
    inquiry_script: str

    # EMR字段完整度
    field_completeness: Optional[dict] = None

    # 摘要
    summary: str = ""

    # 市场校准
    market_calibration: Optional[dict] = None


class PricingCalculator:
    """六维加权定价计算器"""

    # 权重定义
    WEIGHTS = {
        "compliance": 0.25,
        "quality": 0.20,
        "scarcity": 0.20,
        "scale": 0.15,
        "processing": 0.10,
        "scenario": 0.10,
    }

    # 系数区间
    RANGES = {
        "compliance": (0.0, 1.5),
        "quality": (0.6, 1.3),
        "scarcity": (0.8, 1.5),
        "scale": (0.7, 1.4),
        "processing": (0.8, 1.4),
        "scenario": (0.9, 1.3),
    }

    def calculate(self, inp: PricingInput) -> PricingResult:
        """执行六维定价计算"""
        # Step 1: 合规门禁
        compliance_score, compliance_flags, compliance_passed = self._score_compliance(inp)

        # Step 2: 数据质量
        quality_score, quality_detail = self._score_quality(inp)

        # Step 3: 稀缺性
        scarcity_score = self._score_scarcity(inp)

        # Step 4: 规模
        scale_score, scale_factor = self._score_scale(inp)

        # Step 5: 加工深度
        processing_score = self._score_processing(inp)

        # Step 6: 场景价值
        scenario_score = self._score_scenario(inp)

        # 构建维度列表
        dims = [
            DimensionScore("合规与权属", self.WEIGHTS["compliance"],
                           compliance_score, self.RANGES["compliance"][1], self.RANGES["compliance"][0],
                           compliance_score * self.WEIGHTS["compliance"],
                           self._compliance_reasoning(inp, compliance_score),
                           compliance_flags),
            DimensionScore("数据质量", self.WEIGHTS["quality"],
                           quality_score, self.RANGES["quality"][1], self.RANGES["quality"][0],
                           quality_score * self.WEIGHTS["quality"],
                           self._quality_reasoning(inp, quality_score, quality_detail)),
            DimensionScore("稀缺性", self.WEIGHTS["scarcity"],
                           scarcity_score, self.RANGES["scarcity"][1], self.RANGES["scarcity"][0],
                           scarcity_score * self.WEIGHTS["scarcity"],
                           self._scarcity_reasoning(inp, scarcity_score)),
            DimensionScore("规模", self.WEIGHTS["scale"],
                           scale_score, self.RANGES["scale"][1], self.RANGES["scale"][0],
                           scale_score * self.WEIGHTS["scale"],
                           self._scale_reasoning(inp, scale_score)),
            DimensionScore("加工深度", self.WEIGHTS["processing"],
                           processing_score, self.RANGES["processing"][1], self.RANGES["processing"][0],
                           processing_score * self.WEIGHTS["processing"],
                           self._processing_reasoning(inp, processing_score)),
            DimensionScore("场景价值", self.WEIGHTS["scenario"],
                           scenario_score, self.RANGES["scenario"][1], self.RANGES["scenario"][0],
                           scenario_score * self.WEIGHTS["scenario"],
                           self._scenario_reasoning(inp, scenario_score)),
        ]

        # 如果合规不通过，直接返回
        if not compliance_passed:
            return self._build_blocked_result(inp, dims, compliance_flags)

        # Step: 锚点校准 + Base 档位
        tier, base_price, anchor_used, anchor_price = self._calibrate_anchor(inp)

        # 六维系数乘积
        dim_product = 1.0
        for d in dims:
            dim_product *= d.score

        # 最终估价
        estimated = base_price * dim_product * scale_factor
        price_low = estimated * 0.6
        price_high = estimated * 1.4

        # 市场校准
        market_cal = self.calibrate_with_market(inp, estimated)
        if market_cal:
            estimated = market_cal["calibrated_price"]
            price_low = estimated * 0.6
            price_high = estimated * 1.4

        # 询价路径
        recommended = self._recommend_exchanges(inp)
        inquiry_needed = anchor_price is None or base_price == 0

        # 摘要
        summary = self._build_summary(inp, tier, estimated, price_low, price_high,
                                      compliance_passed, inquiry_needed)

        return PricingResult(
            tier=tier,
            tier_label=BASE_TIERS.get(tier, {}).get("label", ""),
            base_price=base_price,
            dimension_product=round(dim_product, 4),
            scale_factor=round(scale_factor, 4),
            estimated_price=round(estimated, 2),
            price_low=round(price_low, 2),
            price_high=round(price_high, 2),
            dimensions=dims,
            compliance_flags=compliance_flags,
            compliance_passed=compliance_passed,
            anchor_used=anchor_used,
            anchor_price=anchor_price,
            recommended_exchanges=recommended,
            inquiry_needed=inquiry_needed,
            inquiry_script=INQUIRY_SCRIPT if inquiry_needed else "",
            field_completeness=quality_detail,
            summary=summary,
            market_calibration=market_cal,
        )

    # ===================== 市场校准方法 =====================

    def calibrate_with_market(self, inp: PricingInput, estimated_price: float) -> Optional[dict]:
        """使用最接近的锚点案例调整最终价格"""
        # 找到最匹配的锚点
        best_anchor = None
        best_score = 0

        for anchor in ANCHOR_PRICES:
            if anchor.get("price") is None:
                continue
            score = self._match_score(inp, anchor)
            if score > best_score:
                best_score = score
                best_anchor = anchor

        if not best_anchor or best_score < 0.3:
            return None

        anchor_price = best_anchor["price"]
        # 根据匹配度调整：高匹配度直接锚定，低匹配度取加权平均
        if best_score >= 0.8:
            calibrated = anchor_price
        elif best_score >= 0.5:
            calibrated = (estimated_price * 0.4 + anchor_price * 0.6)
        else:
            calibrated = (estimated_price * 0.7 + anchor_price * 0.3)

        return {
            "anchor_id": best_anchor["id"],
            "anchor_case": best_anchor["case"],
            "anchor_price": anchor_price,
            "match_score": round(best_score, 2),
            "original_price": round(estimated_price, 2),
            "calibrated_price": round(calibrated, 2),
            "adjustment": round(calibrated - estimated_price, 2),
        }

    def _match_score(self, inp: PricingInput, anchor: dict) -> float:
        """计算输入与锚点的匹配度 0-1"""
        score = 0.0
        desc = (inp.description or "").lower()
        specialty = (inp.specialty or "").lower()
        anchor_case = anchor["case"].lower()

        # 疾病关键词匹配
        disease_keywords = ["肝病", "肿瘤", "癌", "高血压", "糖尿病", "结核", "罕见病", "颈动脉", "支架"]
        for kw in disease_keywords:
            if kw in specialty or kw in desc:
                if kw in anchor_case:
                    score += 0.3

        # 模态匹配
        if inp.modality == "影像DICOM" and ("ct" in anchor_case or "影像" in anchor_case):
            score += 0.2
        if inp.modality == "文本EMR" and "emr" in anchor_case:
            score += 0.2

        # 规模匹配（千例级别）
        max_scale = max(inp.patient_count, inp.record_count, inp.image_count)
        if max_scale >= 10000 and "万" in anchor.get("scale", ""):
            score += 0.2
        elif max_scale >= 1000 and "千" in anchor.get("scale", ""):
            score += 0.2

        # 专科匹配
        if "专科" in anchor_case and "专科" in desc:
            score += 0.1

        return min(1.0, score)

    # ===================== 维度1: 合规与权属 =====================

    def _score_compliance(self, inp: PricingInput) -> tuple[float, list[str], bool]:
        flags = []
        score = 0.0

        # 来源
        source_scores = {"自有": 0.4, "爬取": 0.2, "转卖": 0.0}
        src_score = source_scores.get(inp.data_source, 0.1)
        score += src_score

        if inp.data_source == "转卖":
            flags.append("RED: 数据来源为'转卖'，权属链不清晰")

        # 授权
        auth_items = [a.strip() for a in inp.authorization.split("|")] if inp.authorization else []
        auth_score = 0.0
        if "个人授权" in auth_items:
            auth_score += 0.15
        if "伦理批件" in auth_items:
            auth_score += 0.15
        if "数据产权登记号" in auth_items or inp.has_property_registration:
            auth_score += 0.25
            flags.append("GREEN: 已有/可办数据产权登记，符合国家数据局2026.7.9《数据产权登记工作指引》")
        if "版权" in auth_items:
            auth_score += 0.05
        score += auth_score

        if not auth_items:
            flags.append("RED: 无任何授权信息")
            if inp.data_source == "转卖":
                return 0.0, flags, False  # 转卖且无授权 -> 直接剔除

        # 脱敏
        desens_scores = {"匿名化(保留UID)": 0.15, "去标识": 0.12, "未脱敏": 0.0}
        desens_score = desens_scores.get(inp.desensitization, 0.05)
        score += desens_score

        if inp.desensitization == "未脱敏":
            flags.append("RED: 数据未脱敏，明文交易违规风险极高")
            if not inp.supports_tee:
                flags.append("BLOCK: 未脱敏且不支持TEE流通，不可交易")
                return 0.0, flags, False

        # TEE 溢价
        if inp.supports_tee:
            tee_bonus = 0.2
            score += tee_bonus
            flags.append("GREEN: 支持TEE/隐私计算流通，合规溢价 +0.2")

        # 钳制到 [0, 1.5]
        score = max(0.0, min(1.5, score))
        return score, flags, score > 0

    def _compliance_reasoning(self, inp: PricingInput, score: float) -> str:
        parts = []
        parts.append(f"来源={inp.data_source or '未填'}")
        parts.append(f"授权={inp.authorization or '无'}")
        parts.append(f"脱敏={inp.desensitization or '未填'}")
        parts.append(f"TEE={'是' if inp.supports_tee else '否'}")
        parts.append(f"产权登记={'是' if inp.has_property_registration else '否'}")
        return f"合规得分 {score:.2f} | {' | '.join(parts)}"

    # ===================== 维度2: 数据质量 =====================

    def _score_quality(self, inp: PricingInput) -> tuple[float, dict]:
        fc = check_field_completeness(
            available_fields=inp.available_fields if inp.available_fields else None,
            covered_tables=inp.covered_tables if inp.covered_tables else None,
            has_lab_quantitative=inp.has_lab_quantitative,
        )
        score = fc["score"]

        # 标注质量加分
        annotation_bonuses = {
            "分割mask": 0.08,
            "分级标签": 0.06,
            "检测框": 0.04,
            "文本结论": 0.02,
            "无": 0.0,
        }
        score += annotation_bonuses.get(inp.annotation, 0.0)

        # 结构化加分
        if "结构化" in (inp.delivery_format or "") or "数据字典" in (inp.delivery_format or ""):
            score = min(score + 0.05, 1.3)

        score = max(0.6, min(1.3, score))
        return score, fc

    def _quality_reasoning(self, inp: PricingInput, score: float, detail: dict) -> str:
        covered = detail.get("covered_tables", [])
        ratio = detail.get("coverage_ratio", 0)
        parts = [
            f"字段覆盖={len(covered)}/9表 ({ratio:.0%})",
            f"标注={inp.annotation or '无'}",
            f"结构化={'是' if '结构化' in (inp.delivery_format or '') else '否'}",
        ]
        return f"质量得分 {score:.2f} | {' | '.join(parts)}"

    # ===================== 维度3: 稀缺性 =====================

    def _score_scarcity(self, inp: PricingInput) -> float:
        score = 0.8  # 基准

        # 专科稀缺性
        rare_keywords = ["罕见病", "孤儿药", "罕见肿瘤", "罕见癌", "少见病"]
        if any(kw in (inp.specialty or "") for kw in rare_keywords):
            score += 0.3
        elif inp.specialty and inp.specialty not in ["综合", "通用"]:
            score += 0.15  # 专病数据集

        # 多模态融合
        if inp.modality == "多模态融合" or "多模态" in (inp.delivery_format or ""):
            score += 0.2

        # 长随访
        if inp.followup_duration:
            try:
                years = int("".join(c for c in inp.followup_duration if c.isdigit()))
                if years >= 3:
                    score += 0.15
                elif years >= 1:
                    score += 0.08
            except ValueError:
                pass

        # 首单/独家
        if "首单" in (inp.description or "") or "独家" in (inp.description or ""):
            score += 0.15

        # 手术记录（稀缺数据类型）
        if "手术记录" in (inp.covered_tables or []):
            score += 0.05

        # 病理WSI（稀缺模态）
        if inp.modality == "病理WSI":
            score += 0.1

        return max(0.8, min(1.5, score))

    def _scarcity_reasoning(self, inp: PricingInput, score: float) -> str:
        parts = [f"专科={inp.specialty or '未填'}", f"模态={inp.modality or '未填'}"]
        if inp.followup_duration:
            parts.append(f"随访={inp.followup_duration}")
        if inp.modality == "多模态融合":
            parts.append("多模态融合+0.2")
        return f"稀缺性 {score:.2f} | {' | '.join(parts)}"

    # ===================== 维度4: 规模 =====================

    def _score_scale(self, inp: PricingInput) -> tuple[float, float]:
        """返回 (规模系数, 规模因子)"""
        # 取最大量级指标
        max_scale = max(inp.patient_count, inp.record_count, inp.image_count)
        if max_scale == 0 and inp.storage_gb > 0:
            max_scale = int(inp.storage_gb * 100)  # 粗略换算

        if max_scale == 0:
            return 0.7, 1.0  # 未填规模

        # 对数 scaling
        if max_scale < 100:
            score = 0.7
        elif max_scale < 1000:
            score = 0.85
        elif max_scale < 10000:
            score = 1.0
        elif max_scale < 100000:
            score = 1.15
        elif max_scale < 1000000:
            score = 1.25
        else:
            score = 1.4

        # 规模因子（对 Base 价的乘数）
        scale_factor = 1.0 + (math.log10(max(max_scale, 1)) - 3) * 0.15
        scale_factor = max(0.5, min(3.0, scale_factor))

        return score, scale_factor

    def _scale_reasoning(self, inp: PricingInput, score: float) -> str:
        parts = []
        if inp.patient_count:
            parts.append(f"患者={inp.patient_count}")
        if inp.record_count:
            parts.append(f"记录={inp.record_count}")
        if inp.image_count:
            parts.append(f"影像={inp.image_count}")
        if inp.storage_gb:
            parts.append(f"存储={inp.storage_gb}GB")
        if not parts:
            parts.append("规模未填")
        return f"规模 {score:.2f} | {' | '.join(parts)}"

    # ===================== 维度5: 加工深度 =====================

    def _score_processing(self, inp: PricingInput) -> float:
        score = 0.8  # 原始数据基准

        fmt = inp.delivery_format or ""
        if "多模态" in fmt:
            score = 1.4
        elif "溯源" in fmt or "PDF" in fmt:
            score = 1.3
        elif "标注" in fmt:
            score = 1.2
        elif "结构化" in fmt or "数据字典" in fmt:
            score = 1.05
        elif "原始" in fmt:
            score = 0.8

        # 标注深度叠加
        if inp.annotation and inp.annotation != "无":
            score = min(score + 0.05, 1.4)

        # 随访数据
        if inp.followup_duration:
            score = min(score + 0.05, 1.4)

        return max(0.8, min(1.4, score))

    def _processing_reasoning(self, inp: PricingInput, score: float) -> str:
        return f"加工深度 {score:.2f} | 交付形态={inp.delivery_format or '未填'} | 标注={inp.annotation or '无'}"

    # ===================== 维度6: 场景价值 =====================

    def _score_scenario(self, inp: PricingInput) -> float:
        scenario_scores = {
            "药企研发": 1.3,
            "AI大模型训练": 1.25,
            "保险精算": 1.1,
            "科研": 1.0,
        }
        score = scenario_scores.get(inp.target_scenario, 0.9)

        # 多场景叠加
        if inp.target_scenario and "|" in inp.target_scenario:
            score = min(score + 0.05, 1.3)

        return max(0.9, min(1.3, score))

    def _scenario_reasoning(self, inp: PricingInput, score: float) -> str:
        return f"场景 {score:.2f} | 目标={inp.target_scenario or '未填'}"

    # ===================== 锚点校准 =====================

    def _calibrate_anchor(self, inp: PricingInput) -> tuple[str, float, Optional[str], Optional[float]]:
        """确定档位、Base价、锚点

        档位判定优先级：
        1. 影像/病理WSI + 万级患者 -> L4
        2. 多模态融合 or (标注+随访) -> L2（高质量数据集）
        3. 整院/县域首单 or 患者数>1万 -> L3
        4. 默认 -> L1（单专科EMR，山东肝病锚点3万）
        """
        max_scale = max(inp.patient_count, inp.record_count, inp.image_count)
        desc = inp.description or ""
        fmt = inp.delivery_format or ""

        # L4: 万级患者影像/病理
        if inp.modality in ("影像DICOM", "病理WSI") and max_scale >= 10000:
            tier = "L4"
        # L2: 多模态融合 or (有标注 + 有随访)的高质量数据集
        elif inp.modality == "多模态融合" or ("多模态" in fmt):
            tier = "L2"
        elif inp.annotation and inp.annotation not in ("无", "文本结论") and inp.followup_duration:
            tier = "L2"
        # L3: 整院/县域首单 or 患者数>1万
        elif "整院" in desc or "首单" in desc or max_scale >= 10000:
            tier = "L3"
        # L1: 默认单专科EMR
        else:
            tier = "L1"

        tier_info = BASE_TIERS[tier]
        anchor_price = tier_info["anchor_price"]
        anchor_used = tier_info["anchor"]

        if anchor_price is not None:
            base_price = anchor_price
        else:
            # 无锚点，用档位中值
            base_price = (tier_info["min_price"] + tier_info["max_price"]) / 2
            anchor_used = f"无公开锚点，用{tier}档位中值（需询价确认）"

        return tier, base_price, anchor_used, anchor_price

    # ===================== 推荐交易所 =====================

    def _recommend_exchanges(self, inp: PricingInput) -> list[dict]:
        """根据数据特性推荐交易所"""
        recommended = []

        # T1: 有公开医疗挂牌的
        for tier_key in ["T1_strong", "T2_moderate"]:
            for ex in MARKET_ANCHORS[tier_key]["exchanges"]:
                rec = dict(ex)
                rec["tier"] = tier_key
                rec["reason"] = "有医疗数据挂牌" if tier_key == "T1_strong" else "有医疗相关数据待核实"
                if inp.supports_tee:
                    rec["reason"] += "，建议推TEE打包方案"
                recommended.append(rec)

        return recommended[:8]  # 最多8条

    # ===================== 摘要 =====================

    def _build_summary(self, inp, tier, estimated, low, high, passed, inquiry_needed):
        status = "通过" if passed else "不通过"
        parts = [
            f"定价结果：{tier}档 | 估价 {estimated:,.0f} 元 | 区间 [{low:,.0f} ~ {high:,.0f}]",
            f"合规门禁：{status}",
        ]
        if inquiry_needed:
            parts.append("注意：无公开锚点价，需电话询价确认")
        if inp.supports_tee:
            parts.append("TEE溢价已计入")
        return " | ".join(parts)

    # ===================== 合规阻断结果 =====================

    def _build_blocked_result(self, inp, dims, flags) -> PricingResult:
        return PricingResult(
            tier="BLOCKED",
            tier_label="合规不通过，不可交易",
            base_price=0,
            dimension_product=0,
            scale_factor=1.0,
            estimated_price=0,
            price_low=0,
            price_high=0,
            dimensions=dims,
            compliance_flags=flags,
            compliance_passed=False,
            anchor_used=None,
            anchor_price=None,
            recommended_exchanges=[],
            inquiry_needed=False,
            inquiry_script="",
            summary="BLOCKED: 合规门禁未通过，" + " | ".join(flags),
            market_calibration=None,
        )

    # ===================== 预设示例 =====================

    @staticmethod
    def get_example_inputs() -> dict[str, PricingInput]:
        """返回3个预设示例，用于前端演示和测试"""
        return {
            "example_l1": PricingInput(
                dataset_name="山东肝病数据集（示例复现）",
                description="单专科肝病EMR数据集",
                data_source="自有",
                authorization="个人授权|伦理批件",
                modality="文本EMR",
                covered_tables=["门诊病历", "检验记录", "出院记录"],
                has_lab_quantitative=True,
                annotation="文本结论",
                desensitization="去标识",
                specialty="肝病",
                delivery_format="结构化CSV+数据字典",
                supports_tee=False,
                has_property_registration=False,
                target_scenario="科研",
                patient_count=1000,
            ),
            "example_l2": PricingInput(
                dataset_name="多模态专病高质量数据集（示例）",
                description="肿瘤多模态融合数据集，含影像+病理+随访",
                data_source="自有",
                authorization="个人授权|伦理批件|数据产权登记号",
                modality="多模态融合",
                covered_tables=["门诊病历", "入院记录", "手术记录", "检验记录", "检查记录", "出院记录", "病程记录"],
                has_lab_quantitative=True,
                annotation="分割mask",
                desensitization="匿名化(保留UID)",
                specialty="罕见肿瘤",
                followup_duration="5年",
                delivery_format="多模态",
                supports_tee=True,
                has_property_registration=True,
                target_scenario="药企研发",
                patient_count=5000,
            ),
            "example_l3": PricingInput(
                dataset_name="县域医院整院数据首单（示例）",
                description="闽清县总医院3专科专病库首单（复现）",
                data_source="自有",
                authorization="个人授权|伦理批件",
                modality="文本EMR",
                covered_tables=["门诊病历", "入院记录", "出院记录", "检验记录"],
                annotation="无",
                desensitization="去标识",
                specialty="神内/心内/老年科",
                delivery_format="结构化CSV+数据字典",
                supports_tee=False,
                has_property_registration=False,
                target_scenario="科研",
                patient_count=20000,
            ),
        }


if __name__ == "__main__":
    calc = PricingCalculator()
    examples = calc.get_example_inputs()

    for name, inp in examples.items():
        result = calc.calculate(inp)
        print(f"\n{'='*60}")
        print(f"  {name}: {inp.dataset_name}")
        print(f"{'='*60}")
        print(f"  档位: {result.tier} ({result.tier_label})")
        print(f"  Base: {result.base_price:,.0f} | 六维积: {result.dimension_product:.4f} | 规模因子: {result.scale_factor:.4f}")
        print(f"  估价: {result.estimated_price:,.0f} 元")
        print(f"  区间: [{result.price_low:,.0f} ~ {result.price_high:,.0f}]")
        print(f"  合规: {'PASS' if result.compliance_passed else 'BLOCKED'}")
        if result.compliance_flags:
            for f in result.compliance_flags:
                print(f"    {f}")
        print(f"  锚点: {result.anchor_used} ({result.anchor_price})")
        print(f"  询价: {'需要' if result.inquiry_needed else '不需要'}")
        if result.market_calibration:
            mc = result.market_calibration
            print(f"  市场校准: {mc['anchor_case']} 匹配度{mc['match_score']} -> {mc['calibrated_price']:,.0f} 元")
        print(f"  --- 六维拆解 ---")
        for d in result.dimensions:
            print(f"    {d.name} (w={d.weight:.0%}): {d.score:.2f} [{d.min_score}~{d.max_score}] -> {d.weighted_score:.3f}")
            print(f"      {d.reasoning}")
