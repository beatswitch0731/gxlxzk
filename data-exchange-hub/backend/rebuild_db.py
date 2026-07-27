"""
数据库重建脚本
删除旧数据库，用真实数据重建
运行: python rebuild_db.py
"""
import os
import sqlite3
import json
from datetime import datetime

# 路径设置
BASE_DIR = os.path.dirname(os.path.dirname(__file__))
DB_PATH = os.path.join(BASE_DIR, "data", "exchange.db")

# 导入数据
import sys
sys.path.insert(0, os.path.dirname(__file__))

from database import init_db, get_db, get_platform_id
from platforms_data import ALL_PLATFORMS, SHDE_PRODUCTS, SZDE_NEWS, SHDE_NEWS
from seed_data import DATASETS as DYDE_DATASETS


def rebuild():
    """重建数据库"""
    # 1. 删除旧数据库
    if os.path.exists(DB_PATH):
        os.remove(DB_PATH)
        print(f"已删除旧数据库: {DB_PATH}")

    # 2. 初始化新数据库
    init_db()
    print("已创建新数据库表结构")

    # 3. 写入全国数据交易所平台数据
    with get_db() as conn:
        for p in ALL_PLATFORMS:
            conn.execute("""
                INSERT INTO platforms (code, name, url, phone, phone2, phone3, email, address,
                                        description, established, type, source)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                p["code"], p["name"], p.get("url"),
                p.get("phone"), p.get("phone2"), p.get("phone3"),
                p.get("email"), p.get("address"),
                p.get("description"), p.get("established"),
                p.get("type"), p.get("source"),
            ))
        print(f"已写入 {len(ALL_PLATFORMS)} 个数据交易所平台信息")

        # 4. 写入上海数据交易所数据产品（真实抓取数据）
        for product in SHDE_PRODUCTS:
            platform_id = get_platform_id(conn, "shde")
            conn.execute("""
                INSERT INTO datasets (name, description, provider, platform_id, platform_code,
                                       category, price, source_url, source_type, published_date,
                                       verification_status, verification_note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                product["name"], product["description"], product["provider"],
                platform_id, "shde", product["category"],
                "面议", product["source_url"], "来源",
                datetime.now().strftime("%Y-%m-%d"),
                "verified",
                f"数据来源: 上海数据交易所官网 chinadep.com 国际专区，产品代码: {product.get('product_code', '未知')}，抓取时间: 2026-07-13"
            ))

            # 获取刚插入的dataset_id
            ds_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

            # 添加联系方式 - 使用上海数据交易所的官方电话
            conn.execute("""
                INSERT INTO contacts (dataset_id, provider, phone, phone_type, verification_status,
                                       verification_note, source, search_clues)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ds_id, product["provider"],
                "021-50872568", "business",
                "verified",
                "电话来自上海数据交易所官方公布 (chinadep.com)",
                "上海数据交易所官网",
                None
            ))

            # 添加数据源定位
            conn.execute("""
                INSERT INTO data_sources (dataset_id, source_name, source_url, source_type,
                                          access_method, description, verification_status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ds_id,
                "上海数据交易所",
                product["source_url"],
                "数据交易所",
                "API调用（详见产品详情页）",
                f"产品代码: {product.get('product_code', '未知')}，提供方: {product['provider']}",
                "verified"
            ))

        print(f"已写入 {len(SHDE_PRODUCTS)} 条上海数据交易所数据产品（含联系方式和数据源）")

        # 5. 写入德阳市医疗数据（用户原始提供数据）
        for ds in DYDE_DATASETS:
            platform_id = get_platform_id(conn, ds["platform_code"])
            conn.execute("""
                INSERT INTO datasets (name, description, provider, platform_id, platform_code,
                                       category, price, data_volume, quality_score,
                                       source_type, published_date,
                                       verification_status, verification_note)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ds["name"], ds["description"], ds["provider"], platform_id, ds["platform_code"],
                ds["category"], ds["price"], ds["data_volume"], ds["quality_score"],
                ds["source_type"], ds["published_date"],
                "unverified",
                "数据来自用户手动提供列表，尚未通过平台直接核实"
            ))

            ds_id = conn.execute("SELECT last_insert_rowid()").fetchone()[0]

            # 联系方式 - 未知，提供查找线索
            conn.execute("""
                INSERT INTO contacts (dataset_id, provider, phone, phone_type, verification_status,
                                       verification_note, source, search_clues)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                ds_id, ds["provider"], None, "business",
                "unknown",
                "联系电话尚未获取，需通过平台详情页或提供方官网核实",
                "用户提供的列表中联系电话为'-'",
                "可通过以下途径查找: 1. 德阳数据交易所(dyde)平台详情页; 2. 提供方'北京捷报金峰数据技术有限公司'官网; 3. 天眼查/企查查查询企业联系方式"
            ))

            # 数据源
            conn.execute("""
                INSERT INTO data_sources (dataset_id, source_name, source_url, source_type,
                                          access_method, description, verification_status)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                ds_id, "德阳数据交易所(dyde)", None,
                "数据交易所", "API调用（输入行政区划代码和报表期）",
                f"数据源为德阳数据交易所平台，提供方为{ds['provider']}。具体API接口地址待核实。",
                "unverified"
            ))

        print(f"已写入 {len(DYDE_DATASETS)} 条德阳市医疗数据（用户提供）")

        # 6. 写入资讯
        all_news = SZDE_NEWS + SHDE_NEWS
        for news in all_news:
            conn.execute("""
                INSERT INTO news (title, summary, source_name, source_url, category, region, published_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                news["title"], news.get("summary", ""),
                news["source_name"], news["source_url"],
                news["category"], "中国",
                news["published_at"]
            ))
        print(f"已写入 {len(all_news)} 条资讯")

    # 7. 验证数据
    with get_db() as conn:
        platform_count = conn.execute("SELECT COUNT(*) as cnt FROM platforms").fetchone()["cnt"]
        dataset_count = conn.execute("SELECT COUNT(*) as cnt FROM datasets").fetchone()["cnt"]
        contact_count = conn.execute("SELECT COUNT(*) as cnt FROM contacts").fetchone()["cnt"]
        source_count = conn.execute("SELECT COUNT(*) as cnt FROM data_sources").fetchone()["cnt"]
        news_count = conn.execute("SELECT COUNT(*) as cnt FROM news").fetchone()["cnt"]

        print(f"\n=== 数据库重建完成 ===")
        print(f"平台数: {platform_count}")
        print(f"数据集数: {dataset_count}")
        print(f"联系方式数: {contact_count}")
        print(f"数据源数: {source_count}")
        print(f"资讯数: {news_count}")

        # 按平台统计
        print(f"\n=== 各平台数据集统计 ===")
        rows = conn.execute("""
            SELECT p.name, p.phone, COUNT(d.id) as cnt
            FROM platforms p LEFT JOIN datasets d ON p.code = d.platform_code
            GROUP BY p.code ORDER BY cnt DESC
        """).fetchall()
        for r in rows:
            phone_display = r["phone"] if r["phone"] else "待核实"
            print(f"  {r['name']}: {r['cnt']}条数据集, 电话: {phone_display}")


if __name__ == "__main__":
    rebuild()
