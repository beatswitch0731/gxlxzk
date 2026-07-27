"""
更新数据库 - 添加从官网抓取到的更多联系信息和资讯
"""
import sys
import os
sys.path.insert(0, os.path.dirname(__file__))

from database import get_db

# 广州数据交易所补充信息
GZDE_UPDATES = {
    "phone": "020-36660930",
    "email": "service@cantonde.com",
    "address": "广州市南沙区明珠三街1号明珠开发大厦B座",
}

# 北京国际大数据交易所补充电话
BJDE_UPDATES = {
    "phone2": "010-56081036",  # 数据资产业务客服
    "phone3": "010-56081018",  # 平台客服
}

# 广州数据交易所新闻动态
GZDE_NEWS = [
    {"title": "展厅开放日丨全国科技活动周广州数据交易所数据科普主题公益活动邀您参与！", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-05-17", "category": "本所动态"},
    {"title": "数据标准周丨珠江数湾数据沙龙——标准筑基·时空赋能邀您参与", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-05-16", "category": "本所动态"},
    {"title": "湾区数超广东省首届高质量数据集创新大赛（第一期）路演启动", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-05-15", "category": "业务动态"},
    {"title": "广数引领·数权护航丨广州数据交易所成功举办数据产权与合规主题论坛", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-05-14", "category": "本所动态"},
    {"title": "国家数研院联合广州数据交易所等发布《数据流通服务机构创新发展报告（2026年）》", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-04-30", "category": "媒体关注"},
    {"title": "广数解读丨广东数据产业培育十五条发布，数据要素改革从数据大省到产业强省跨越", "source_name": "广州数据交易所", "source_url": "https://www.cantonde.cn/", "published_at": "2026-04-17", "category": "政策动态"},
]


def update():
    with get_db() as conn:
        # 更新广州数据交易所
        conn.execute("""
            UPDATE platforms SET phone = ?, email = ?, address = ?
            WHERE code = 'gzde'
        """, (GZDE_UPDATES["phone"], GZDE_UPDATES["email"], GZDE_UPDATES["address"]))
        print(f"已更新广州数据交易所联系方式: {GZDE_UPDATES['phone']}")

        # 更新北京数交所
        conn.execute("""
            UPDATE platforms SET phone2 = ?, phone3 = ?
            WHERE code = 'bjde'
        """, (BJDE_UPDATES["phone2"], BJDE_UPDATES["phone3"]))
        print(f"已更新北京数交所补充电话: {BJDE_UPDATES['phone2']}, {BJDE_UPDATES['phone3']}")

        # 添加广州数交所新闻
        for news in GZDE_NEWS:
            existing = conn.execute(
                "SELECT id FROM news WHERE title = ? AND source_name = ?",
                (news["title"], news["source_name"])
            ).fetchone()
            if not existing:
                conn.execute("""
                    INSERT INTO news (title, summary, source_name, source_url, category, region, published_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """, (
                    news["title"], "",
                    news["source_name"], news["source_url"],
                    news["category"], "中国",
                    news["published_at"]
                ))
        print(f"已添加 {len(GZDE_NEWS)} 条广州数交所新闻")

        # 验证
        total_platforms = conn.execute("SELECT COUNT(*) as cnt FROM platforms").fetchone()["cnt"]
        platforms_with_phone = conn.execute("SELECT COUNT(*) as cnt FROM platforms WHERE phone IS NOT NULL").fetchone()["cnt"]
        total_news = conn.execute("SELECT COUNT(*) as cnt FROM news").fetchone()["cnt"]

        print(f"\n=== 更新后统计 ===")
        print(f"平台总数: {total_platforms}")
        print(f"有电话的平台: {platforms_with_phone}")
        print(f"资讯总数: {total_news}")

        # 列出有电话的平台
        print(f"\n=== 已确认电话的平台 ===")
        rows = conn.execute("""
            SELECT name, phone, phone2, phone3 FROM platforms
            WHERE phone IS NOT NULL ORDER BY name
        """).fetchall()
        for r in rows:
            phones = [r["phone"]]
            if r["phone2"]: phones.append(r["phone2"])
            if r["phone3"]: phones.append(r["phone3"])
            print(f"  {r['name']}: {' / '.join(phones)}")


if __name__ == "__main__":
    update()
