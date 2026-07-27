"""
种子数据模块
预填充用户提供的德阳市医疗数据集数据
所有数据均来自用户提供，未做任何编造
"""
from database import get_db, init_db, get_platform_id


# 平台信息（基于用户提供信息，URL待核实）
PLATFORMS = [
    {
        "code": "dyde",
        "name": "德阳数据交易所",
        "url": None,  # 待核实
        "description": "德阳数据交易所平台，代码 dyde"
    },
    {
        "code": "hzde",
        "name": "杭州数据交易所",
        "url": "https://www.hzde.com.cn",
        "description": "杭州数据交易所"
    },
    {
        "code": "bjde",
        "name": "北京国际大数据交易所",
        "url": "https://www.bjidex.com",
        "description": "北京国际大数据交易所"
    },
]


# 数据集数据（完全来自用户提供的列表，未做任何编造）
DATASETS = [
    # 诊疗人次系列
    {"name": "德阳市一级医院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市一级医院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市二级医院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市二级医院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市三级医院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市三级医院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市村卫生室总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市村卫生室总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市政府办卫生院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市政府办卫生院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市民营医院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市民营医院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市卫生院总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询卫生院总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市总计总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市基层医疗场景卫生机构总诊疗人次数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市基层医疗场景卫生机构总诊疗人次数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "诊疗人次", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},

    # 出院人数系列
    {"name": "德阳市一级医院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市一级医院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市二级医院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市二级医院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市三级医院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市三级医院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市公立医院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市公立医院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市民营医院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市民营医院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市卫生院出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市卫生院出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市基层医疗场景卫生机构出院人数数据元件", "description": "通过输入行政区划代码和报表期，查询德阳市基层医疗场景卫生机构出院人数数据", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "出院人数", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},

    # 药品管理系列
    {"name": "德阳市2014年医疗机构药品类别数量数据元件", "description": "通过医疗机构代码查询该机构2014年药品类别登记数量", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "药品管理", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市2015年医疗机构药品类别数量数据元件", "description": "通过医疗机构代码查询该机构2015年药品类别登记数量", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "药品管理", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市2020年医疗机构药品类别数量数据元件", "description": "通过医疗机构代码查询该机构2020年药品类别登记数量", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "药品管理", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
    {"name": "德阳市2021年医疗机构药品类别数量数据元件", "description": "通过医疗机构代码查询该机构2021年药品类别登记数量", "provider": "北京捷报金峰数据技术有限公司", "platform_code": "dyde", "category": "药品管理", "price": "面议", "data_volume": "-", "quality_score": "未评分", "source_type": "来源", "published_date": "2026-07-13"},
]


def seed():
    """填充种子数据"""
    init_db()
    with get_db() as conn:
        # 填充平台
        for p in PLATFORMS:
            existing = conn.execute("SELECT id FROM platforms WHERE code = ?", (p["code"],)).fetchone()
            if not existing:
                conn.execute(
                    "INSERT INTO platforms (code, name, url, description) VALUES (?, ?, ?, ?)",
                    (p["code"], p["name"], p.get("url"), p.get("description"))
                )

        # 填充数据集
        for ds in DATASETS:
            existing = conn.execute(
                "SELECT id FROM datasets WHERE name = ? AND platform_code = ?",
                (ds["name"], ds["platform_code"])
            ).fetchone()
            if not existing:
                platform_id = get_platform_id(conn, ds["platform_code"])
                conn.execute("""
                    INSERT INTO datasets
                        (name, description, provider, platform_id, platform_code, category,
                         price, data_volume, quality_score, source_type, published_date,
                         verification_status, verification_note)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds["name"], ds["description"], ds["provider"], platform_id, ds["platform_code"],
                    ds["category"], ds["price"], ds["data_volume"], ds["quality_score"],
                    ds["source_type"], ds["published_date"],
                    "unverified",
                    "数据来自用户手动提供列表，尚未通过平台直接核实"
                ))

        # 为每个数据集添加联系方式占位（未知，提供查找线索）
        datasets = conn.execute("SELECT id, provider FROM datasets").fetchall()
        for ds in datasets:
            existing_contact = conn.execute(
                "SELECT id FROM contacts WHERE dataset_id = ?", (ds["id"],)
            ).fetchone()
            if not existing_contact:
                conn.execute("""
                    INSERT INTO contacts
                        (dataset_id, provider, phone, phone_type, verification_status,
                         verification_note, source, search_clues)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds["id"], ds["provider"], None, "business",
                    "unknown",
                    "联系电话尚未获取，需通过平台详情页或提供方官网核实",
                    "用户提供的列表中联系电话为'-'",
                    "可通过以下途径查找: 1. 杭数所/北数所平台数据集详情页; 2. 提供方'北京捷报金峰数据技术有限公司'官网; 3. 天眼查/企查查查询企业联系方式"
                ))

        # 为每个数据集添加数据源定位
        for ds in datasets:
            existing_source = conn.execute(
                "SELECT id FROM data_sources WHERE dataset_id = ?", (ds["id"],)
            ).fetchone()
            if not existing_source:
                conn.execute("""
                    INSERT INTO data_sources
                        (dataset_id, source_name, source_url, source_type, access_method,
                         description, verification_status)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    ds["id"],
                    "德阳数据交易所(dyde)",
                    None,
                    "数据交易所",
                    "API调用（输入行政区划代码和报表期）",
                    "数据源为德阳数据交易所平台，提供方为北京捷报金峰数据技术有限公司。具体API接口地址待核实。",
                    "unverified"
                ))

        print(f"种子数据填充完成: {len(DATASETS)} 条数据集, {len(PLATFORMS)} 个平台")


if __name__ == "__main__":
    seed()
