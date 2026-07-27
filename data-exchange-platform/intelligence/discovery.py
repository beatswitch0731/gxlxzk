"""Deterministic query parsing and ranking for exchange dataset discovery."""

from __future__ import annotations

import json
import re
import urllib.parse
from datetime import datetime, timezone
from typing import Any


QUERY_ALIASES = {
    "前列腺": {
        "triggers": ["前列腺", "前列腺癌", "前列腺增生", "prostate"],
        "specific": ["前列腺", "前列腺癌", "前列腺增生", "prostate"],
        "broad": ["泌尿", "男科"],
        "remote": ["前列腺", "泌尿"],
    },
    "乳腺癌": {
        "triggers": ["乳腺癌", "乳癌", "breast cancer"],
        "specific": ["乳腺癌", "乳癌", "breast cancer"],
        "broad": ["乳腺", "肿瘤"],
        "remote": ["乳腺癌", "乳腺"],
    },
    "肝癌": {
        "triggers": ["肝细胞癌", "hepatocellular", "liver cancer", "肝癌"],
        "specific": ["肝癌", "肝细胞癌", "hepatocellular", "liver cancer"],
        "broad": ["肝病", "肿瘤"],
        "remote": ["肝癌", "肝脏"],
    },
    "口腔": {
        # “牙”只用于识别概念，不直接进入 LIKE 检索，否则会召回蓝牙、象牙和地名。
        "triggers": [
            "口腔", "牙齿", "牙科", "齿科", "恒牙", "乳牙", "牙体", "牙髓",
            "牙周", "根管", "正畸", "种植牙", "义齿", "颌面", "牙",
        ],
        "specific": [
            "口腔", "牙齿", "牙科", "齿科", "恒牙", "乳牙", "牙体", "牙髓",
            "牙周", "根管", "正畸", "种植牙", "义齿", "口腔颌面",
        ],
        "broad": ["口腔影像", "口腔诊疗", "口腔医院"],
        "remote": ["口腔", "牙科"],
    },
    "肝脏": {
        "triggers": ["肝脏", "肝病", "肝炎", "脂肪肝", "肝纤维化", "肝"],
        "specific": ["肝脏", "肝病", "肝炎", "脂肪肝", "肝纤维化"],
        "broad": ["消化系统", "腹部影像"],
        "remote": ["肝脏", "肝病"],
    },
    "肺部": {
        "triggers": ["肺部", "肺癌", "肺结节", "肺炎", "胸部CT", "肺"],
        "specific": ["肺部", "肺癌", "肺结节", "肺炎", "胸部CT"],
        "broad": ["呼吸系统", "胸部影像"],
        "remote": ["肺部", "肺癌"],
    },
    "心血管": {
        "triggers": ["心血管", "心脏", "冠心病", "心电", "心衰", "心肌"],
        "specific": ["心血管", "心脏", "冠心病", "心电", "心衰", "心肌"],
        "broad": ["循环系统", "心脏影像"],
        "remote": ["心血管", "心脏"],
    },
    "脑神经": {
        "triggers": ["脑神经", "脑卒中", "脑梗", "脑出血", "神经系统", "脑"],
        "specific": ["脑神经", "脑卒中", "脑梗", "脑出血", "神经系统"],
        "broad": ["头颅影像", "神经内科"],
        "remote": ["脑神经", "脑卒中"],
    },
    "肾脏": {
        "triggers": ["肾脏", "肾病", "肾炎", "肾衰", "透析", "肾"],
        "specific": ["肾脏", "肾病", "肾炎", "肾衰", "透析"],
        "broad": ["泌尿系统", "肾脏影像"],
        "remote": ["肾脏", "肾病"],
    },
    "眼科": {
        "triggers": ["眼科", "眼底", "视网膜", "青光眼", "白内障", "眼"],
        "specific": ["眼科", "眼底", "视网膜", "青光眼", "白内障"],
        "broad": ["眼部影像", "视觉健康"],
        "remote": ["眼科", "眼底"],
    },
    "糖尿病": {
        "triggers": ["糖尿病", "血糖", "糖网", "diabetes"],
        "specific": ["糖尿病", "血糖", "糖尿病视网膜病变", "diabetes"],
        "broad": ["内分泌", "代谢疾病"],
        "remote": ["糖尿病", "血糖"],
    },
    "医学影像": {
        "priority": 50,
        "triggers": ["医学影像", "影像数据", "DICOM", "CT影像", "MRI影像"],
        "specific": ["医学影像", "影像数据", "DICOM", "CT影像", "MRI影像"],
        "broad": ["放射", "影像标注"],
        "remote": ["医学影像", "影像数据"],
    },
    "病理": {
        "priority": 50,
        "triggers": ["病理切片", "数字病理", "病理图像", "WSI", "病理"],
        "specific": ["病理", "病理切片", "数字病理", "病理图像", "WSI"],
        "broad": ["组织学", "病理标注"],
        "remote": ["病理", "病理切片"],
    },
}

QUALITY_SIGNALS = {
    "explicit_high_quality": ["高质量数据集"],
    "multimodal": ["多模态", "跨模态"],
    "annotation": ["标注", "分割", "检测框", "病理标签"],
    "followup": ["随访", "全病程", "诊疗全流程"],
    "structured": ["结构化", "数据字典", "标准化"],
    "imaging": ["dicom", "影像", "ct", "mri", "病理", "wsi"],
    "genomics": ["基因", "组学"],
}

VERIFIED_LISTING_LEVELS = {
    "official_listing": "交易所单产品详情页",
    "official_rendered_listing": "交易所单产品详情页",
    "official_structured_listing": "交易所公开结构化索引及单产品详情页",
}
INACTIVE_LISTING_TERMS = (
    "暂失效", "已失效", "失效", "已下架", "下架", "注销", "撤销",
    "预挂牌", "待上架", "未上架",
)
OFFICIAL_DETAIL_HOSTS = {
    "webs.bjidex.com",
    "mall.hzdex.cn",
    "nidts.chinadep.com",
    "dtxp.chinadep.com",
    "www.cantonde.com",
    "ditm.zjdex.com",
    "www.ahdexc.com",
    "www.dbdatacloud.com",
    "www.bbgdex.com",
    "exchange.jsdataex.com",
    "dex.hubei-data.com",
}

STOP_PHRASES = [
    "麻烦帮我查一下", "麻烦帮我找一下", "帮我搜索一下", "帮我检索一下",
    "帮我查一下", "帮我找一下", "帮我看看", "帮我搜索", "帮我检索",
    "帮我查", "帮我找", "帮我", "请帮忙", "麻烦", "我想了解", "我想找",
    "我想查", "能不能", "可以帮我", "请问", "查一下", "找一下", "搜一下",
    "检索一下", "查询一下", "查看", "中国全国", "全国各个", "全国",
    "各个数据交易所", "数据交易所", "交易所", "有没有挂有", "有没有上架", "有没有",
    "挂有", "上架", "挂牌", "已经认证清楚的", "已经认证的", "认证清楚的",
    "相关的数据产品", "相关的数据集", "相关产品", "相关的", "有关的", "相关",
    "医疗数据产品", "医疗数据集", "高质量数据集", "数据产品", "数据集",
    "数据资源", "医疗", "信息", "吗", "呢",
]

_EMPTY_TOKENS = {
    "", "的", "了", "吗", "呢", "啊", "呀", "一下", "一些", "有关", "方面",
    "类型", "内容", "产品", "数据", "情况", "结果",
}


def _find_known_concept(text: str) -> tuple[str, dict, str] | None:
    """Return the most specific known concept mentioned in the request."""
    value = text.lower()
    matches: list[tuple[int, int, str, dict, str]] = []
    for canonical, config in QUERY_ALIASES.items():
        triggers = config.get("triggers") or [canonical, *config.get("specific", [])]
        for trigger in triggers:
            clean = str(trigger).strip()
            if clean and clean.lower() in value:
                matches.append((
                    int(config.get("priority", 100)),
                    len(clean),
                    canonical,
                    config,
                    clean,
                ))
    if not matches:
        return None
    _, _, canonical, config, trigger = max(
        matches, key=lambda item: (item[0], item[1])
    )
    return canonical, config, trigger


def _extract_unknown_subject(original: str) -> tuple[str, str, float, list[str]]:
    """Extract an unknown business subject without spending an LLM call."""
    quoted = re.findall(r"[“\"'「『](.+?)[”\"'」』]", original)
    if quoted:
        subject = quoted[0].strip()
        if subject:
            return subject, "quoted_subject", 0.96, []

    reduced = original
    for phrase in sorted(STOP_PHRASES, key=len, reverse=True):
        reduced = reduced.replace(phrase, " ")
    reduced = re.sub(r"(?:是什么|有哪些|有多少|怎么样|如何)$", " ", reduced.strip())
    tokens = [
        token.strip(" 的了嘛么呀啊")
        for token in re.split(r"[\s,，。；;、？?：:（）()\[\]【】/]+", reduced)
    ]
    candidates = [token for token in tokens if token not in _EMPTY_TOKENS]
    if not candidates:
        return "", "unresolved", 0.0, ["未能从问题中提取业务主题"]
    # Prefer a meaningful domain phrase, while still allowing established
    # one-character Chinese shorthand such as“肝”“肺”“牙”。
    subject = max(candidates, key=lambda token: (len(token) > 1, len(token)))
    warnings = [] if len(subject) > 1 else ["主题是单字，已保留并要求结果证据复核"]
    return subject, "cleaned_natural_language", 0.78 if len(subject) > 1 else 0.62, warnings


def parse_discovery_query(query: str, high_quality: bool | None = None) -> dict:
    original = str(query or "").strip()
    quality_intent = ("高质量" in original) if high_quality is None else bool(high_quality)
    concept = _find_known_concept(original)
    if concept:
        subject, aliases, matched_input = concept
        method, confidence, warnings = "known_concept", 0.98, []
    else:
        subject, method, confidence, warnings = _extract_unknown_subject(original)
        matched_input = subject
        aliases = {"specific": [subject] if subject else [], "broad": [], "remote": [subject]}
    focus_terms = [matched_input] if matched_input else []
    if subject == "口腔" and matched_input in {"牙", "牙齿"}:
        focus_terms = [
            "牙齿", "牙科", "齿科", "恒牙", "乳牙", "牙体", "牙髓",
            "牙周", "根管", "正畸", "种植牙", "义齿", "口腔颌面",
        ]
    specific = list(dict.fromkeys(
        str(term).strip() for term in [subject, *aliases.get("specific", [])]
        if str(term).strip()
    ))
    broad = list(dict.fromkeys(
        str(term).strip() for term in aliases.get("broad", []) if str(term).strip()
    ))
    remote_terms = list(dict.fromkeys(
        str(term).strip() for term in aliases.get("remote", [subject])
        if str(term).strip()
    ))[:2]
    normalized = subject.lower()
    return {
        "original_query": original,
        "subject": subject,
        "matched_input": matched_input,
        "concept": subject if concept else "",
        "understanding_method": method,
        "understanding_confidence": confidence,
        "understanding_warnings": warnings,
        "focus_terms": focus_terms,
        "specific_terms": specific,
        "broad_terms": broad,
        "expanded_terms": specific + broad,
        "remote_terms": remote_terms,
        "high_quality_intent": quality_intent,
        "normalized_query": normalized,
    }


def _text(row: dict) -> tuple[str, str]:
    title = str(row.get("title") or "")
    combined = " ".join([
        title, str(row.get("provider") or ""), str(row.get("description") or ""),
        str(row.get("tags") or ""),
    ])
    return title.lower(), combined.lower()


def classify_match(row: dict, parsed: dict) -> tuple[str | None, list[str]]:
    title, combined = _text(row)
    provider = str(row.get("provider") or "").lower()
    tags = " ".join(_safe_tags(row.get("tags"))).lower()
    description = str(row.get("description") or "").lower()
    priority_text = " ".join([title, provider, tags])
    subject = parsed["subject"].lower()
    focus = [term.lower() for term in parsed.get("focus_terms", []) if str(term).strip()]
    specific = [term.lower() for term in parsed["specific_terms"]]
    broad = [term.lower() for term in parsed["broad_terms"]]
    focused_title = [term for term in focus if term and term in title]
    if focused_title:
        return "exact", focused_title
    if subject and subject in title:
        return "exact", [parsed["subject"]]
    strong = [term for term in specific if term and term in priority_text]
    if strong:
        if parsed["subject"].lower() in priority_text:
            return "strong", strong
        return "alias", strong
    # A term mentioned only in a long description is useful for recall, but
    # must not be presented as an exact/strong match (for example “未来可拓展
    # 至口腔癌” in an otherwise unrelated cervical-cancer product).
    descriptive = [term for term in specific if term and term in description]
    if descriptive:
        return "broad", descriptive
    broad_matches = [term for term in broad if term and term in combined]
    if broad_matches:
        return "broad", broad_matches
    return None, []


def classify_quality(row: dict) -> tuple[str, list[str]]:
    _, combined = _text(row)
    signals = [
        label for label, terms in QUALITY_SIGNALS.items()
        if any(term.lower() in combined for term in terms)
    ]
    if "explicit_high_quality" in signals:
        return "claimed_high_quality", signals
    if signals:
        return "quality_signals", signals
    return "unknown", []


def compact_public_price(metadata: dict) -> dict:
    raw = next((
        metadata.get(key) for key in ("price", "price_value", "price_raw", "low_price")
        if metadata.get(key) not in (None, "")
    ), None)
    if raw is None:
        return {}
    display = str(raw)
    detail: dict[str, Any] = {}
    if isinstance(raw, str) and raw.lstrip().startswith("{"):
        try:
            outer = json.loads(raw)
            if isinstance(outer, dict):
                detail = outer
                display = str(outer.get("trading_pattern") or outer.get("price_list") or raw)
        except json.JSONDecodeError:
            pass
    price_list = detail.get("price_list")
    if isinstance(price_list, str):
        try:
            entries = json.loads(price_list)
            if entries:
                entry = json.loads(entries[0]) if isinstance(entries[0], str) else entries[0]
                display = str(entry.get("price") or display)
                detail["purchase_pattern"] = entry.get("price_buy_pattern")
        except (json.JSONDecodeError, TypeError, IndexError):
            price_match = re.search(
                r'"price"\s*:\s*"([0-9,.]+\s*(?:万元|元))', price_list
            )
            pattern_match = re.search(
                r'"price_buy_pattern"\s*:\s*"([^"]+)', price_list
            )
            if price_match:
                display = price_match.group(1)
            if pattern_match:
                detail["purchase_pattern"] = pattern_match.group(1)
    numbers = re.findall(r"(?<!\d)(\d+(?:\.\d+)?)(?!\d)", display.replace(",", ""))
    result = {
        "display": display[:240],
        "negotiable": "议价" in str(raw) or "面议" in str(raw),
        "benchmark_eligible": False,
        "benchmark_note": "缺少可验证数量与计价单位，不能换算为每例市场价。",
    }
    if len(numbers) == 1 and not any(word in display for word in ("面议", "免费", "开放")):
        amount = float(numbers[0])
        if "万元" in display:
            amount *= 10_000
        result["amount"] = amount
        result["currency"] = "CNY"
    for source_key, output_key in (
        ("purchase_pattern", "purchase_pattern"),
        ("trading_pattern", "trading_pattern"),
        ("try_or_not", "trial"),
    ):
        if detail.get(source_key):
            result[output_key] = detail[source_key]
    return result


def _row_metadata(row: dict) -> dict:
    metadata = row.get("metadata")
    if isinstance(metadata, dict):
        return metadata
    try:
        parsed = json.loads(row.get("metadata_json") or "{}")
        return parsed if isinstance(parsed, dict) else {}
    except (json.JSONDecodeError, TypeError):
        return {}


def is_verified_exchange_listing(row: dict) -> bool:
    metadata = _row_metadata(row)
    listed_status = str(metadata.get("listed_status") or "").strip()
    live_detail_required = row.get("source_id") == "exchange_zjdex"
    return (
        row.get("authority") == "exchange"
        and metadata.get("evidence_level") in VERIFIED_LISTING_LEVELS
        and is_single_product_detail_url(str(row.get("url") or ""))
        and (not live_detail_required or metadata.get("detail_page_verified") is True)
        and not any(term in listed_status for term in INACTIVE_LISTING_TERMS)
    )


def is_single_product_detail_url(url: str) -> bool:
    """Accept only stable, official, single-product detail routes."""
    try:
        parsed = urllib.parse.urlparse(str(url or "").strip())
    except ValueError:
        return False
    if parsed.scheme not in {"http", "https"} or parsed.hostname not in OFFICIAL_DETAIL_HOSTS:
        return False
    if parsed.hostname == "ditm.zjdex.com":
        query = urllib.parse.parse_qs(parsed.query)
        return (
            parsed.path.rstrip("/") == "/data-service/product-details"
            and bool(re.fullmatch(r"[a-zA-Z0-9-]{3,}", (query.get("id") or [""])[0]))
            and bool(re.fullmatch(r"[a-zA-Z0-9_-]{1,20}", (query.get("productType") or [""])[0]))
        )
    value = urllib.parse.unquote(str(url)).lower()
    if "keyword=" in value and not re.search(r"[?&#]id=[a-z0-9-]+", value):
        return False
    patterns = (
        r"(?:productdetail|product-details?|tradingmarket/detail|/detail|/spec)[^#?]*[?#&]id=[a-z0-9-]+",
        r"/(?:product/)?detail/[a-z0-9-]+",
        r"/data-exchange/[a-z0-9-]+",
    )
    return any(re.search(pattern, value) for pattern in patterns)


def compact_public_contact(
    metadata: dict,
    source_config: dict | None = None,
    record_url: str = "",
    provider_contact: dict | None = None,
) -> dict:
    """Separate product-seller contact from exchange fallback contact.

    Product fields come from the official product response/page.  Exchange
    channels are curated against an official exchange page and must never be
    represented as the seller's direct line.
    """
    source_config = source_config if isinstance(source_config, dict) else {}
    seller = {
        "name": str(metadata.get("contact_name") or "").strip(),
        "phone": str(metadata.get("contact_phone") or "").strip(),
        "email": str(metadata.get("contact_email") or "").strip(),
        "source_url": str(metadata.get("contact_source_url") or record_url or "").strip(),
        "verified_at": str(
            metadata.get("contact_verified_at")
            or metadata.get("detail_checked_at")
            or ""
        ).strip(),
    }
    seller_role = str(metadata.get("contact_role") or "").strip().lower()
    seller["role_verified"] = seller_role in {"seller", "supplier", "product_provider"}
    # Historical imports often placed exchange customer service in the same
    # flat phone field.  A product contact is actionable only when its seller
    # role was explicitly established by the product parser.
    seller["available"] = bool(
        (seller["phone"] or seller["email"]) and seller["role_verified"]
    )
    seller["label"] = "供应方公开联系方式"

    channels = []
    raw_channels = source_config.get("exchange_contact_channels")
    if isinstance(raw_channels, list):
        for channel in raw_channels:
            if not isinstance(channel, dict) or not str(channel.get("value") or "").strip():
                continue
            channels.append({
                "type": str(channel.get("type") or "other").strip(),
                "label": str(channel.get("label") or "业务咨询").strip(),
                "value": str(channel.get("value") or "").strip(),
            })
    # Backward compatibility for existing source configurations.
    legacy_values = (
        ("phone", "业务咨询", source_config.get("exchange_contact_phone")),
        ("email", "服务邮箱", source_config.get("exchange_contact_email")),
    )
    known_values = {channel["value"] for channel in channels}
    for kind, label, value in legacy_values:
        clean_value = str(value or "").strip()
        if clean_value and clean_value not in known_values:
            channels.append({"type": kind, "label": label, "value": clean_value})

    exchange = {
        "available": bool(channels),
        "name": str(source_config.get("exchange_contact_name") or "").strip(),
        "channels": channels,
        "label": "交易所业务咨询（非卖家直线）",
        "source_url": str(source_config.get("exchange_contact_source_url") or "").strip(),
        "verified_at": str(source_config.get("exchange_contact_verified_at") or "").strip(),
        "note": str(source_config.get("exchange_contact_note") or "").strip(),
    }
    provider_contact = provider_contact if isinstance(provider_contact, dict) else {}
    enterprise = {
        "available": bool(
            provider_contact.get("active", True)
            and (provider_contact.get("contact_phone") or provider_contact.get("contact_email"))
        ),
        "name": str(provider_contact.get("provider_name") or "").strip(),
        "contact_name": str(provider_contact.get("contact_name") or "").strip(),
        "phone": str(provider_contact.get("contact_phone") or "").strip(),
        "email": str(provider_contact.get("contact_email") or "").strip(),
        "label": str(
            provider_contact.get("contact_label")
            or "企业/机构公开联系（非商品负责人）"
        ).strip(),
        "website_url": str(provider_contact.get("website_url") or "").strip(),
        "source_url": str(provider_contact.get("evidence_url") or "").strip(),
        "verified_at": str(provider_contact.get("verified_at") or "").strip(),
        "verification_status": str(
            provider_contact.get("verification_status") or "unknown"
        ).strip(),
    }
    if seller["available"]:
        primary_type, primary = "seller", seller
        primary_phone, primary_email = seller["phone"], seller["email"]
    elif exchange["available"]:
        primary_type, primary = "exchange", exchange
        primary_phone = next(
            (item["value"] for item in channels if item["type"] == "phone"), ""
        )
        primary_email = next(
            (item["value"] for item in channels if item["type"] == "email"), ""
        )
    elif enterprise["available"]:
        primary_type, primary = "enterprise", enterprise
        primary_phone, primary_email = enterprise["phone"], enterprise["email"]
    else:
        primary_type, primary, primary_phone, primary_email = "none", {}, "", ""
    return {
        "available": primary_type != "none",
        "primary_type": primary_type,
        "name": str(primary.get("name") or ""),
        "phone": primary_phone,
        "email": primary_email,
        "source_url": str(primary.get("source_url") or ""),
        "verified_at": str(primary.get("verified_at") or ""),
        "seller": seller,
        "exchange": exchange,
        "enterprise": enterprise,
        "disclosure": (
            "official_product_contact" if primary_type == "seller"
            else "official_exchange_fallback" if primary_type == "exchange"
            else "official_enterprise_public_contact" if primary_type == "enterprise"
            else "not_publicly_disclosed"
        ),
    }


def compact_catalog_result(
    row: dict,
    parsed: dict,
    official_listings_only: bool = True,
) -> dict | None:
    metadata = _row_metadata(row)
    if official_listings_only and not is_verified_exchange_listing(row):
        return None
    match_level, matched_terms = classify_match(row, parsed)
    if not match_level:
        return None
    quality_status, quality_signals = classify_quality(row)
    price = compact_public_price(metadata)
    evidence_level = metadata.get("evidence_level") or ""
    match_points = {"exact": 400, "strong": 320, "alias": 240, "broad": 100}[match_level]
    quality_points = {"claimed_high_quality": 80, "quality_signals": 35, "unknown": 0}[quality_status]
    evidence_points = min(100, float(row.get("evidence_score") or 0))
    return {
        "id": row.get("id"),
        "title": row.get("title"),
        "provider": row.get("provider") or "",
        "exchange_id": row.get("source_id"),
        "exchange_name": row.get("source_name") or "",
        "description": str(row.get("description") or "")[:360],
        "category": row.get("category") or "",
        "tags": row.get("tags") if isinstance(row.get("tags"), list) else _safe_tags(row.get("tags")),
        "region": row.get("region") or "CN",
        "published_at": row.get("published_at"),
        "source_updated_at": row.get("source_updated_at"),
        "captured_at": row.get("captured_at"),
        "evidence_score": row.get("evidence_score") or 0,
        "date_confidence": row.get("date_confidence") or "unknown",
        "source_url": row.get("url") or "",
        "match_level": match_level,
        "matched_terms": matched_terms,
        "quality_status": quality_status,
        "quality_signals": quality_signals,
        "price": price,
        "listing_verification": {
            "verified": evidence_level in VERIFIED_LISTING_LEVELS,
            "level": evidence_level,
            "label": VERIFIED_LISTING_LEVELS.get(evidence_level, "交易所公开索引"),
            "status_raw": str(metadata.get("listed_status") or ""),
            "availability": "active_or_not_marked_inactive",
            "detail_url_verified": True,
            "detail_live_verified": (
                metadata.get("detail_page_verified") is True
                and bool(metadata.get("detail_checked_at"))
            ),
            "detail_checked_at": metadata.get("detail_checked_at"),
        },
        "contact": compact_public_contact(
            metadata,
            row.get("source_config"),
            str(row.get("url") or ""),
            row.get("provider_contact"),
        ),
        "_rank": match_points + quality_points + evidence_points,
    }


def listing_exclusion_reason(row: dict) -> tuple[str, str]:
    """Explain why a relevant official detail record is not in active results."""
    metadata = _row_metadata(row)
    status = str(metadata.get("listed_status") or "").strip()
    if any(term in status for term in ("预挂牌", "待上架", "未上架")):
        return "prelisted", "交易所标记为预挂牌或尚未上架"
    if any(term in status for term in ("暂失效", "已失效", "失效", "已下架", "下架", "注销", "撤销")):
        return "inactive", "交易所标记为暂失效或已下架"
    if "未确认可交易" in status:
        return "availability_unconfirmed", "存在官方详情记录，但尚未确认当前可交易"
    if metadata.get("evidence_level") not in VERIFIED_LISTING_LEVELS:
        return "detail_unverified", "存在官方详情地址，但详情内容尚未完成在线验证"
    if row.get("source_id") == "exchange_zjdex" and metadata.get("detail_page_verified") is not True:
        return "detail_unverified", "浙江详情页实时验证未通过"
    return "policy_excluded", "未满足当前可交易挂牌证据规则"


def compact_listing_candidate(row: dict, parsed: dict) -> dict | None:
    """Keep relevant official detail candidates visible without calling them tradable."""
    if row.get("authority") != "exchange":
        return None
    if not is_single_product_detail_url(str(row.get("url") or "")):
        return None
    if is_verified_exchange_listing(row):
        return None
    item = compact_catalog_result(row, parsed, official_listings_only=False)
    if not item:
        return None
    code, label = listing_exclusion_reason(row)
    item["candidate_status"] = code
    item["candidate_status_label"] = label
    item["listing_verification"]["verified"] = False
    item["listing_verification"]["availability"] = code
    # Candidate cards do not need the internal quality ranking payload.
    item.pop("_rank", None)
    return item


def rank_and_deduplicate(
    rows: list[dict],
    parsed: dict,
    limit: int = 20,
    official_listings_only: bool = True,
) -> list[dict]:
    compact = [
        item for row in rows
        if (item := compact_catalog_result(row, parsed, official_listings_only))
    ]
    best: dict[str, dict] = {}
    for item in compact:
        url_key = re.sub(r"[?#].*$", "", item["source_url"]).rstrip("/").lower()
        title_key = re.sub(r"\W+", "", str(item.get("title") or "").lower())
        provider_key = re.sub(r"\W+", "", str(item.get("provider") or "").lower())
        key = f"{title_key}|{provider_key}" if title_key else url_key
        if key not in best or item["_rank"] > best[key]["_rank"]:
            best[key] = item
    results = sorted(
        best.values(),
        key=lambda item: (
            item["_rank"],
            str(item.get("source_updated_at") or item.get("published_at") or item.get("captured_at") or ""),
        ),
        reverse=True,
    )[: max(1, min(int(limit), 50))]
    for item in results:
        item.pop("_rank", None)
    return results


def _safe_tags(value: Any) -> list[str]:
    if isinstance(value, list):
        return [str(item) for item in value]
    try:
        parsed = json.loads(value or "[]")
        return [str(item) for item in parsed] if isinstance(parsed, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def is_fresh(last_success_at: str | None, sla_minutes: int) -> bool:
    if not last_success_at:
        return False
    try:
        value = datetime.fromisoformat(last_success_at.replace("Z", "+00:00"))
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        age_minutes = (datetime.now(timezone.utc) - value.astimezone(timezone.utc)).total_seconds() / 60
        return age_minutes <= max(1, int(sla_minutes))
    except ValueError:
        return False
