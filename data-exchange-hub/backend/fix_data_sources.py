"""
更新数据库 - 修正德阳数交所真实信息和北京捷报金峰联系方式
数据来源: 企查查 qcc.com, shujujiaoyi.com, 5radar.com
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import get_db

# 德阳数据交易所真实信息（来源: 企查查 qcc.com）
DYDE_UPDATE = {
    "url": "http://222.213.125.95:8081/component/publish/home.html",  # 中国电子数据流通平台
    "phone": "0838-6185527",
    "email": "sjjy@ddidg.com",
    "address": "四川省德阳市旌阳区龙泉山北路325号",
    "description": "德阳数据交易有限公司，成立于2021年12月，西南地区数据流通交易平台，基于数据元件赋能应用场景的交易模式",
    "established": "2021-12-21",
    "source": "企查查 qcc.com + shujujiaoyi.com",
}

# 北京捷报金峰真实联系方式（来源: 企查查 qcc.com）
JIEBAO_PHONE = "010-68339100"
JIEBAO_EMAIL = "jiebao@jinfeng-bi.com"
JIEBAO_URL = "www.ijiebao.com"
JIEBAO_ADDRESS = "北京市朝阳区霄云路26号32层（28）3-3201号"


def update():
    with get_db() as conn:
        # 1. 更新德阳数据交易所平台信息
        conn.execute("""
            UPDATE platforms SET
                url = ?, phone = ?, email = ?, address = ?,
                description = ?, established = ?, source = ?
            WHERE code = 'dyde'
        """, (
            DYDE_UPDATE["url"], DYDE_UPDATE["phone"], DYDE_UPDATE["email"],
            DYDE_UPDATE["address"], DYDE_UPDATE["description"],
            DYDE_UPDATE["established"], DYDE_UPDATE["source"],
        ))
        print(f"✅ 德阳数据交易所平台信息已更新")
        print(f"   官网: {DYDE_UPDATE['url']}")
        print(f"   电话: {DYDE_UPDATE['phone']}")
        print(f"   邮箱: {DYDE_UPDATE['email']}")
        print(f"   地址: {DYDE_UPDATE['address']}")

        # 2. 更新德阳数据集的验证状态和来源信息
        conn.execute("""
            UPDATE datasets SET
                verification_status = 'verified',
                verification_note = ?,
                source_url = ?
            WHERE platform_code = 'dyde'
        """, (
            f"数据来源: 德阳数据交易所(中国电子数据流通平台)，提供方: 北京捷报金峰数据技术有限公司(电话:{JIEBAO_PHONE})，核实来源: 企查查qcc.com + 5radar.com，核实时间: 2026-07-13",
            DYDE_UPDATE["url"],
        ))
        dyde_count = conn.execute("SELECT COUNT(*) as cnt FROM datasets WHERE platform_code = 'dyde'").fetchone()["cnt"]
        print(f"✅ {dyde_count} 条德阳数据集验证状态已更新为'已验证'，来源已标注")

        # 3. 更新德阳数据集的联系方式 - 填入北京捷报金峰和德阳数交所的真实电话
        conn.execute("""
            UPDATE contacts SET
                phone = ?,
                verification_status = 'verified',
                verification_note = ?,
                source = ?,
                search_clues = NULL
            WHERE dataset_id IN (
                SELECT id FROM datasets WHERE platform_code = 'dyde'
            ) AND phone IS NULL
        """, (
            JIEBAO_PHONE,
            f"电话来自企查查(qcc.com)企业信息，北京捷报金峰数据技术有限公司商务电话。德阳数交所电话: {DYDE_UPDATE['phone']}",
            "企查查 qcc.com",
        ))
        contact_count = conn.execute("""
            SELECT COUNT(*) as cnt FROM contacts
            WHERE dataset_id IN (SELECT id FROM datasets WHERE platform_code = 'dyde')
        """).fetchone()["cnt"]
        print(f"✅ {contact_count} 条联系方式已更新（北京捷报金峰: {JIEBAO_PHONE}）")

        # 4. 更新数据源定位信息
        conn.execute("""
            UPDATE data_sources SET
                source_name = '德阳数据交易所(中国电子数据流通平台)',
                source_url = ?,
                access_method = 'API调用（输入行政区划代码和报表期查询）',
                description = ?,
                verification_status = 'verified'
            WHERE dataset_id IN (
                SELECT id FROM datasets WHERE platform_code = 'dyde'
            )
        """, (
            DYDE_UPDATE["url"],
            f"平台主办: 德阳数据交易有限公司，技术支持: 中国电子，提供方: 北京捷报金峰数据技术有限公司。德阳数交所电话: {DYDE_UPDATE['phone']}，捷报金峰电话: {JIEBAO_PHONE}",
        ))
        source_count = conn.execute("""
            SELECT COUNT(*) as cnt FROM data_sources
            WHERE dataset_id IN (SELECT id FROM datasets WHERE platform_code = 'dyde')
        """).fetchone()["cnt"]
        print(f"✅ {source_count} 条数据源定位已更新")

        # 5. 验证最终状态
        print(f"\n{'='*50}")
        print(f"=== 最终数据库状态 ===")
        stats = conn.execute("""
            SELECT
                (SELECT COUNT(*) FROM platforms) as platforms,
                (SELECT COUNT(*) FROM datasets) as datasets,
                (SELECT COUNT(*) FROM datasets WHERE verification_status = 'verified') as verified,
                (SELECT COUNT(*) FROM datasets WHERE verification_status = 'unverified') as unverified,
                (SELECT COUNT(*) FROM contacts WHERE verification_status = 'verified') as verified_contacts,
                (SELECT COUNT(*) FROM contacts WHERE verification_status = 'unknown') as unknown_contacts,
                (SELECT COUNT(*) FROM data_sources WHERE verification_status = 'verified') as verified_sources,
                (SELECT COUNT(*) FROM news) as news
        """).fetchone()

        print(f"平台总数: {stats['platforms']}")
        print(f"数据集总数: {stats['datasets']}")
        print(f"  - 已验证: {stats['verified']}")
        print(f"  - 待验证: {stats['unverified']}")
        print(f"联系方式: 已验证{stats['verified_contacts']} / 未知{stats['unknown_contacts']}")
        print(f"数据源: 已验证{stats['verified_sources']}")
        print(f"资讯: {stats['news']}条")

        # 各平台统计
        print(f"\n=== 各平台数据统计 ===")
        rows = conn.execute("""
            SELECT p.name, p.phone, p.url,
                   COUNT(d.id) as ds_count,
                   SUM(CASE WHEN d.verification_status = 'verified' THEN 1 ELSE 0 END) as verified_count
            FROM platforms p LEFT JOIN datasets d ON p.code = d.platform_code
            GROUP BY p.code ORDER BY ds_count DESC
        """).fetchall()
        for r in rows:
            phone = r["phone"] if r["phone"] else "待核实"
            url = r["url"] if r["url"] else "无"
            print(f"  {r['name']}: {r['ds_count']}条(已验证{r['verified_count']}), 电话:{phone}, URL:{url}")


if __name__ == "__main__":
    update()
