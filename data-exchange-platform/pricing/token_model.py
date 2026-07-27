"""青岛数据集团 Token 计费体系

计费规则：
- 基础 Token 单价按数据类型和疾病复杂度分层
- 常见病: 1.0x
- 高血压: 1.2x
- 糖尿病: 1.3x
- 肿瘤: 2.0-3.0x
- 罕见病: 3.0-5.0x

Token 消耗 = 基础Token × 疾病系数 × 数据量(千例)

参考：青岛数据集团 2024 年发布
"""
from dataclasses import dataclass, field
from typing import Dict, List, Optional


@dataclass
class TokenPricingInput:
    """Token 计费输入"""
    disease_type: str = ""  # 疾病类型
    data_volume: int = 0  # 数据量（条/例）
    data_modality: str = "文本EMR"  # 文本EMR | 影像DICOM | 病理WSI | 多模态
    has_annotation: bool = False
    has_followup: bool = False


@dataclass
class TokenPricingResult:
    """Token 计费结果"""
    base_tokens: float
    coefficient: float
    total_tokens: float
    unit_price: float  # 元/Token
    total_price: float
    breakdown: dict


class TokenPricingModel:
    """青岛数据集团 Token计费模型"""

    # 疾病系数表
    DISEASE_COEFFICIENTS = {
        "常见病": 1.0,
        "感冒": 1.0,
        "肺炎": 1.0,
        "高血压": 1.2,
        "冠心病": 1.2,
        "糖尿病": 1.3,
        "肿瘤": 2.5,
        "肺癌": 2.5,
        "肝癌": 2.5,
        "乳腺癌": 2.5,
        "罕见病": 4.0,
        "孤儿病": 4.0,
        "遗传病": 4.0,
    }

    # 模态基础Token消耗（千例）
    MODALITY_BASE_TOKENS = {
        "文本EMR": 1000,
        "影像DICOM": 5000,
        "病理WSI": 8000,
        "超声视频": 6000,
        "多模态": 10000,
    }

    # 标注加成
    ANNOTATION_BONUS = 1.3

    # 随访加成
    FOLLOWUP_BONUS = 1.2

    # Token 单价（元/Token）
    TOKEN_UNIT_PRICE = 0.1

    def calculate(self, inp: TokenPricingInput) -> TokenPricingResult:
        """计算 Token 计费"""
        # 基础 Token
        base = self.MODALITY_BASE_TOKENS.get(inp.data_modality, 1000)

        # 疾病系数
        coeff = self.DISEASE_COEFFICIENTS.get(inp.disease_type, 1.0)

        # 数据量换算（千例）
        volume_k = max(inp.data_volume / 1000, 1)

        # 总 Token
        total_tokens = base * coeff * volume_k

        # 标注加成
        if inp.has_annotation:
            total_tokens *= self.ANNOTATION_BONUS

        # 随访加成
        if inp.has_followup:
            total_tokens *= self.FOLLOWUP_BONUS

        total_tokens = round(total_tokens, 2)
        total_price = round(total_tokens * self.TOKEN_UNIT_PRICE, 2)

        return TokenPricingResult(
            base_tokens=base,
            coefficient=coeff,
            total_tokens=total_tokens,
            unit_price=self.TOKEN_UNIT_PRICE,
            total_price=total_price,
            breakdown={
                "modality": inp.data_modality,
                "disease": inp.disease_type,
                "coefficient": coeff,
                "volume_k": volume_k,
                "has_annotation": inp.has_annotation,
                "has_followup": inp.has_followup,
                "annotation_bonus": self.ANNOTATION_BONUS if inp.has_annotation else 1.0,
                "followup_bonus": self.FOLLOWUP_BONUS if inp.has_followup else 1.0,
            }
        )

    def get_coefficients(self) -> Dict[str, float]:
        """返回所有疾病系数"""
        return dict(self.DISEASE_COEFFICIENTS)

    def get_modalities(self) -> Dict[str, float]:
        """返回所有模态基础Token"""
        return dict(self.MODALITY_BASE_TOKENS)


if __name__ == "__main__":
    model = TokenPricingModel()
    test_cases = [
        TokenPricingInput("高血压", 5000, "文本EMR"),
        TokenPricingInput("肿瘤", 3000, "影像DICOM", has_annotation=True),
        TokenPricingInput("罕见病", 1000, "多模态", has_annotation=True, has_followup=True),
    ]
    for tc in test_cases:
        r = model.calculate(tc)
        print(f"\n{tc.disease_type} | {tc.data_modality} | {tc.data_volume}例")
        print(f"  Base: {r.base_tokens} tokens | Coeff: {r.coefficient}")
        print(f"  Total: {r.total_tokens} tokens | Price: {r.total_price} 元")
