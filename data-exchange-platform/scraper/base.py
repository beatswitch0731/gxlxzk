"""数据交易所爬虫基类与公共工具"""
import json
import re
import sqlite3
from abc import ABC, abstractmethod
from dataclasses import dataclass, asdict
from datetime import datetime
from typing import List, Optional, Dict, Any
import urllib.parse


@dataclass
class DatasetItem:
    """统一数据集结构"""
    product_id: str
    title: str
    provider: str = ""
    provider_type: str = ""
    category: str = ""
    subcategory: str = ""
    price_type: str = "unknown"  # fixed / negotiable / free / unknown
    price_value: Optional[float] = None
    price_unit: str = ""
    price_raw: str = ""
    data_count: str = ""
    data_count_min: Optional[float] = None
    data_count_max: Optional[float] = None
    storage_size: str = ""
    update_frequency: str = ""
    release_date: str = ""
    description: str = ""
    application: str = ""
    fields: str = ""  # JSON
    blockchain_hash: str = ""
    contact_phone: str = ""
    contact_email: str = ""
    source_url: str = ""
    raw_json: str = ""
    confidence: str = "medium"
    is_medical: int = 1

    def to_db_tuple(self, exchange_id: str) -> tuple:
        return (
            f"{exchange_id}:{self.product_id}",
            exchange_id,
            self.product_id,
            self.title,
            self.provider,
            self.provider_type,
            self.category,
            self.subcategory,
            self.price_type,
            self.price_value,
            self.price_unit,
            self.price_raw,
            self.data_count,
            self.data_count_min,
            self.data_count_max,
            self.storage_size,
            self.update_frequency,
            self.release_date,
            self.description,
            self.application,
            self.fields,
            self.blockchain_hash,
            self.contact_phone,
            self.contact_email,
            self.source_url,
            self.raw_json,
            datetime.now().isoformat(),
            self.confidence,
            self.is_medical,
        )


class BaseScraper(ABC):
    """交易所爬虫基类"""

    def __init__(self, exchange_id: str, name: str, db_path: str):
        self.exchange_id = exchange_id
        self.name = name
        self.db_path = db_path

    @abstractmethod
    def list_products(self, keyword: str = "", max_pages: int = 10) -> List[DatasetItem]:
        """获取产品列表"""
        pass

    @abstractmethod
    def get_product_detail(self, product_id: str) -> Optional[DatasetItem]:
        """获取产品详情"""
        pass

    def save(self, items: List[DatasetItem]) -> int:
        """批量写入数据库"""
        if not items:
            return 0
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        rows = [item.to_db_tuple(self.exchange_id) for item in items]
        cur.executemany(
            """INSERT OR REPLACE INTO datasets
            (id, exchange_id, product_id, title, provider, provider_type, category,
            subcategory, price_type, price_value, price_unit, price_raw, data_count,
            data_count_min, data_count_max, storage_size, update_frequency, release_date,
            description, application, fields, blockchain_hash, contact_phone, contact_email,
            source_url, raw_json, captured_at, confidence, is_medical)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            rows,
        )
        conn.commit()
        conn.close()
        return len(rows)

    def log(self, job_type: str, status: str, items_count: int, error_msg: str = ""):
        conn = sqlite3.connect(self.db_path)
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO crawl_logs (exchange_id, job_type, status, items_count, error_msg, started_at, finished_at) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (self.exchange_id, job_type, status, items_count, error_msg, datetime.now().isoformat(), datetime.now().isoformat()),
        )
        conn.commit()
        conn.close()


# --- 公共工具函数 ---

def parse_price(price_text: str) -> tuple:
    """
    解析价格文本 -> (price_type, price_value, price_unit, price_raw)
    支持：面议、30000元、1.5万元、0.5元/次、免费等
    """
    text = str(price_text).strip()
    if not text:
        return "unknown", None, "", ""
    if text in ["面议", "价格面议", "待议", "询价", "咨询客服"]:
        return "negotiable", None, "", text
    if text in ["免费", "0元"]:
        return "free", 0.0, "元", text

    # 提取数字和单位
    m = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*(万?元?)(?:\s*/\s*(次|条|年|月|日|小时|天|千次|万次|套))?|[0-9]+(?:\.[0-9]+)?', text)
    if not m:
        return "unknown", None, "", text

    num = float(m.group(1))
    unit = m.group(2) or "元"
    period = m.group(3) or ""

    if unit == "万元":
        value = num * 10000
        unit = "元"
    elif unit == "元":
        value = num
    else:
        value = num

    full_unit = unit + (f"/{period}" if period else "")
    return "fixed", value, full_unit, text


def parse_data_count(count_text: str) -> tuple:
    """解析数据条数 -> (text, min, max)"""
    text = str(count_text).strip()
    if not text:
        return text, None, None

    # 匹配范围：10万~100万条、10-100万
    m = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*[万億亿]?\s*[-~～]\s*([0-9]+(?:\.[0-9]+)?)\s*[万億亿]?(?:条|个|张|组)?', text)
    if m:
        a, b = float(m.group(1)), float(m.group(2))
        scale = 1
        if '万' in text: scale = 10000
        if '亿' in text or '億' in text: scale = 100000000
        return text, a * scale, b * scale

    # 单值
    m = re.search(r'([0-9]+(?:\.[0-9]+)?)\s*[万億亿]?(?:条|个|张|组)?', text)
    if m:
        val = float(m.group(1))
        scale = 1
        if '万' in text: scale = 10000
        if '亿' in text or '億' in text: scale = 100000000
        return text, val * scale, val * scale

    return text, None, None


def normalize_medical_subcategory(text: str) -> str:
    """根据标题/描述推断医疗数据子分类"""
    t = text.lower()
    keywords = {
        "影像": ["影像", "ct", "mri", "x光", "超声", "病理", "dicom", "放射"],
        "病历": ["病历", "病程", "入院记录", "出院小结", "门诊", "住院", "电子病历"],
        "检验": ["检验", "化验", "实验室", "生化", "血常规", "尿常规"],
        "基因": ["基因", "测序", "基因组", "肿瘤", "靶向", "遗传"],
        "药品": ["药品", "药物", "用药", "处方", "药理", "药剂"],
        "器械": ["器械", "设备", "耗材", "手术", "植入"],
        "随访": ["随访", "预后", "生存", "复发"],
        "医保": ["医保", "结算", "收费", "drg", "dip"],
        "公共卫生": ["公卫", "疾控", "流行病", "疫苗", "慢病"],
        "ai语料": ["语料", "知识库", "问答", "标注"],
    }
    for sub, kws in keywords.items():
        if any(k in t for k in kws):
            return sub
    return "综合医疗数据"
