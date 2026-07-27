"""
单元测试 - 数据对比统计逻辑 + 增强搜索 + 价格解析
运行: python -m pytest test_compare.py -v
或:   python test_compare.py
"""
import os
import sys
import json
import unittest
import tempfile
import sqlite3

# 确保能导入后端模块
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# 在导入 main 之前，设置测试数据库
TEST_DB_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "test_compare.db")
os.environ["DB_PATH"] = TEST_DB_PATH

from database import get_db, init_db, get_platform_id
from main import _parse_price


class TestPriceParser(unittest.TestCase):
    """测试价格解析函数 _parse_price"""

    def test_none_input(self):
        self.assertIsNone(_parse_price(None))

    def test_empty_string(self):
        self.assertIsNone(_parse_price(""))
        self.assertIsNone(_parse_price("   "))

    def test_free(self):
        self.assertEqual(_parse_price("免费"), 0.0)
        self.assertEqual(_parse_price("Free"), 0.0)
        self.assertEqual(_parse_price("FREE"), 0.0)

    def test_numeric(self):
        self.assertEqual(_parse_price("100"), 100.0)
        self.assertEqual(_parse_price("99.5"), 99.5)
        self.assertEqual(_parse_price("0"), 0.0)

    def test_with_currency(self):
        self.assertEqual(_parse_price("1000元"), 1000.0)
        self.assertEqual(_parse_price("￥500"), 500.0)
        self.assertEqual(_parse_price("¥99.9"), 99.9)

    def test_with_thousands_separator(self):
        self.assertEqual(_parse_price("1,000"), 1000.0)
        self.assertEqual(_parse_price("1,234,567"), 1234567.0)
        self.assertEqual(_parse_price("1,000.50"), 1000.5)

    def test_with_unit(self):
        self.assertEqual(_parse_price("500元/次"), 500.0)
        self.assertEqual(_parse_price("100元/月"), 100.0)

    def test_negotiable(self):
        """面议无法解析为数值"""
        self.assertIsNone(_parse_price("面议"))

    def test_mixed_text(self):
        self.assertEqual(_parse_price("价格为500元"), 500.0)
        self.assertEqual(_parse_price("约1000"), 1000.0)

    def test_invalid(self):
        self.assertIsNone(_parse_price("N/A"))
        self.assertIsNone(_parse_price("未知"))


class TestCompareStats(unittest.TestCase):
    """测试数据对比统计逻辑"""

    @classmethod
    def setUpClass(cls):
        """创建测试数据库并填充已知数据"""
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)

        # 重新设置 DB_PATH
        import database
        database.DB_PATH = TEST_DB_PATH

        init_db()

        with get_db() as conn:
            # 插入测试平台
            conn.executemany("""
                INSERT INTO platforms (code, name, url, phone, description)
                VALUES (?, ?, ?, ?, ?)
            """, [
                ("test_a", "测试平台A", "https://a.example.com", "010-11111111", "平台A"),
                ("test_b", "测试平台B", "https://b.example.com", "010-22222222", "平台B"),
                ("test_c", "测试平台C", "https://c.example.com", "010-33333333", "平台C"),
            ])

            # 插入测试数据集 - 同一分类(医疗)在不同平台的定价
            # 平台A: 3条医疗数据，价格 100, 200, 300
            # 平台B: 2条医疗数据，价格 150, 250
            # 平台C: 1条医疗数据，价格 "面议"
            # 另有1条金融数据在平台A
            datasets = [
                # platform_code, name, provider, category, price
                ("test_a", "医疗数据集A1", "提供方X", "医疗", "100元"),
                ("test_a", "医疗数据集A2", "提供方X", "医疗", "200元"),
                ("test_a", "医疗数据集A3", "提供方Y", "医疗", "300元"),
                ("test_b", "医疗数据集B1", "提供方X", "医疗", "150元"),
                ("test_b", "医疗数据集B2", "提供方Y", "医疗", "250元"),
                ("test_c", "医疗数据集C1", "提供方Z", "医疗", "面议"),
                ("test_a", "金融数据集A1", "提供方X", "金融", "500元"),
            ]

            for ds in datasets:
                pid = get_platform_id(conn, ds[0])
                conn.execute("""
                    INSERT INTO datasets (name, description, provider, platform_id, platform_code,
                                           category, price, source_url, source_type, published_date,
                                           verification_status)
                    VALUES (?, '', ?, ?, ?, ?, ?, '', '来源', '2026-07-13', 'verified')
                """, (ds[1], ds[2], pid, ds[0], ds[3], ds[4]))

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)

    def test_compare_all(self):
        """测试无筛选条件的对比 - 返回所有分类"""
        from main import compare_data
        result = compare_data()

        self.assertEqual(result["total_datasets"], 7)
        self.assertEqual(result["total_platforms"], 3)

        # 找到各平台的汇总
        summaries = {s["platform_code"]: s for s in result["platforms"]}
        self.assertIn("test_a", summaries)
        self.assertIn("test_b", summaries)
        self.assertIn("test_c", summaries)

        # 平台A: 4条数据（3医疗+1金融），价格 100,200,300,500
        self.assertEqual(summaries["test_a"]["dataset_count"], 4)
        self.assertEqual(summaries["test_a"]["min_price"], 100.0)
        self.assertEqual(summaries["test_a"]["max_price"], 500.0)
        self.assertEqual(summaries["test_a"]["avg_price"], 275.0)  # (100+200+300+500)/4 = 275

        # 平台B: 2条数据，价格 150, 250
        self.assertEqual(summaries["test_b"]["dataset_count"], 2)
        self.assertEqual(summaries["test_b"]["min_price"], 150.0)
        self.assertEqual(summaries["test_b"]["max_price"], 250.0)
        self.assertEqual(summaries["test_b"]["avg_price"], 200.0)  # (150+250)/2 = 200

        # 平台C: 1条数据，价格"面议" -> 无价格统计
        self.assertEqual(summaries["test_c"]["dataset_count"], 1)
        self.assertIsNone(summaries["test_c"]["min_price"])
        self.assertIsNone(summaries["test_c"]["max_price"])
        self.assertIsNone(summaries["test_c"]["avg_price"])

    def test_compare_by_category(self):
        """测试按分类筛选对比 - 仅医疗"""
        from main import compare_data
        result = compare_data(category="医疗")

        self.assertEqual(result["total_datasets"], 6)
        self.assertEqual(result["total_platforms"], 3)

        summaries = {s["platform_code"]: s for s in result["platforms"]}

        # 平台A: 3条医疗数据，价格 100, 200, 300
        self.assertEqual(summaries["test_a"]["dataset_count"], 3)
        self.assertEqual(summaries["test_a"]["min_price"], 100.0)
        self.assertEqual(summaries["test_a"]["max_price"], 300.0)
        self.assertEqual(summaries["test_a"]["avg_price"], 200.0)  # (100+200+300)/3 = 200

        # 平台B: 2条医疗数据，价格 150, 250
        self.assertEqual(summaries["test_b"]["dataset_count"], 2)
        self.assertEqual(summaries["test_b"]["min_price"], 150.0)
        self.assertEqual(summaries["test_b"]["max_price"], 250.0)
        self.assertEqual(summaries["test_b"]["avg_price"], 200.0)  # (150+250)/2 = 200

        # 平台C: 1条医疗数据，价格"面议"
        self.assertEqual(summaries["test_c"]["dataset_count"], 1)
        self.assertIsNone(summaries["test_c"]["min_price"])

    def test_compare_by_provider(self):
        """测试按提供方筛选对比"""
        from main import compare_data
        result = compare_data(provider="提供方X")

        # 提供方X的数据: A1(100), A2(200), B1(150), A金融(500) = 4条
        self.assertEqual(result["total_datasets"], 4)

        summaries = {s["platform_code"]: s for s in result["platforms"]}
        self.assertIn("test_a", summaries)
        self.assertIn("test_b", summaries)
        self.assertNotIn("test_c", summaries)

        # 平台A: A1(100)+A2(200)+金融(500) = 3条
        self.assertEqual(summaries["test_a"]["dataset_count"], 3)
        self.assertEqual(summaries["test_a"]["min_price"], 100.0)
        self.assertEqual(summaries["test_a"]["max_price"], 500.0)
        self.assertEqual(summaries["test_a"]["avg_price"], 266.67)  # (100+200+500)/3 ≈ 266.67

        # 平台B: B1(150) = 1条
        self.assertEqual(summaries["test_b"]["dataset_count"], 1)
        self.assertEqual(summaries["test_b"]["min_price"], 150.0)
        self.assertEqual(summaries["test_b"]["max_price"], 150.0)
        self.assertEqual(summaries["test_b"]["avg_price"], 150.0)

    def test_compare_combined_filter(self):
        """测试分类+提供方组合筛选"""
        from main import compare_data
        result = compare_data(category="医疗", provider="提供方X")

        # 医疗+提供方X: A1(100), A2(200), B1(150) = 3条
        self.assertEqual(result["total_datasets"], 3)
        self.assertEqual(result["total_platforms"], 2)

        summaries = {s["platform_code"]: s for s in result["platforms"]}

        # 平台A: A1(100)+A2(200) = 2条
        self.assertEqual(summaries["test_a"]["dataset_count"], 2)
        self.assertEqual(summaries["test_a"]["min_price"], 100.0)
        self.assertEqual(summaries["test_a"]["max_price"], 200.0)
        self.assertEqual(summaries["test_a"]["avg_price"], 150.0)

        # 平台B: B1(150) = 1条
        self.assertEqual(summaries["test_b"]["dataset_count"], 1)
        self.assertEqual(summaries["test_b"]["avg_price"], 150.0)

    def test_compare_no_results(self):
        """测试无匹配结果的对比"""
        from main import compare_data
        result = compare_data(category="不存在的分类")

        self.assertEqual(result["total_datasets"], 0)
        self.assertEqual(result["total_platforms"], 0)
        self.assertEqual(result["platforms"], [])

    def test_compare_sorting(self):
        """测试结果按数据集数量降序排列"""
        from main import compare_data
        result = compare_data(category="医疗")

        platforms = result["platforms"]
        counts = [p["dataset_count"] for p in platforms]
        self.assertEqual(counts, sorted(counts, reverse=True))

    def test_compare_negotiable_price_excluded_from_stats(self):
        """测试"面议"价格不参与统计计算但保留在数据集列表中"""
        from main import compare_data
        result = compare_data(category="医疗")

        summaries = {s["platform_code"]: s for s in result["platforms"]}
        # 平台C的价格是"面议"，统计应为None
        self.assertIsNone(summaries["test_c"]["min_price"])
        self.assertIsNone(summaries["test_c"]["max_price"])
        self.assertIsNone(summaries["test_c"]["avg_price"])
        # 但数据集仍存在
        self.assertEqual(summaries["test_c"]["dataset_count"], 1)
        self.assertEqual(summaries["test_c"]["datasets"][0]["price"], "面议")
        self.assertIsNone(summaries["test_c"]["datasets"][0]["price_value"])


class TestEnhancedSearch(unittest.TestCase):
    """测试增强搜索功能"""

    @classmethod
    def setUpClass(cls):
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)
        import database
        database.DB_PATH = TEST_DB_PATH
        init_db()

        with get_db() as conn:
            conn.executemany("""
                INSERT INTO platforms (code, name, url, phone, description)
                VALUES (?, ?, ?, ?, ?)
            """, [
                ("test_a", "测试平台A", "https://a.example.com", "010-11111111", "平台A"),
                ("test_b", "测试平台B", "https://b.example.com", "010-22222222", "平台B"),
            ])

            datasets = [
                ("test_a", "医疗数据集A1", "提供方X", "医疗", "100元", "verified"),
                ("test_a", "金融数据集A2", "提供方Y", "金融", "500元", "verified"),
                ("test_a", "交通数据集A3", "提供方X", "交通", "免费", "unverified"),
                ("test_b", "医疗数据集B1", "提供方Y", "医疗", "面议", "verified"),
                ("test_b", "金融数据集B2", "提供方Z", "金融", "1,000元", "verified"),
            ]

            for ds in datasets:
                pid = get_platform_id(conn, ds[0])
                conn.execute("""
                    INSERT INTO datasets (name, description, provider, platform_id, platform_code,
                                           category, price, source_url, source_type, published_date,
                                           verification_status)
                    VALUES (?, '', ?, ?, ?, ?, ?, '', '来源', '2026-07-13', ?)
                """, (ds[1], ds[2], pid, ds[0], ds[3], ds[4], ds[5]))

    @classmethod
    def tearDownClass(cls):
        if os.path.exists(TEST_DB_PATH):
            os.remove(TEST_DB_PATH)

    def test_search_all(self):
        """测试无筛选搜索"""
        from main import enhanced_search
        result = enhanced_search()
        self.assertEqual(result["total"], 5)

    def test_search_by_keyword(self):
        """测试关键词搜索"""
        from main import enhanced_search
        result = enhanced_search(keyword="医疗")
        self.assertEqual(result["total"], 2)

    def test_search_by_platform(self):
        """测试平台筛选"""
        from main import enhanced_search
        result = enhanced_search(platform="test_a")
        self.assertEqual(result["total"], 3)

    def test_search_by_category(self):
        """测试分类筛选"""
        from main import enhanced_search
        result = enhanced_search(category="金融")
        self.assertEqual(result["total"], 2)

    def test_search_by_provider(self):
        """测试提供方筛选"""
        from main import enhanced_search
        result = enhanced_search(provider="提供方X")
        self.assertEqual(result["total"], 2)  # A1, A3

    def test_search_by_verification(self):
        """测试验证状态筛选"""
        from main import enhanced_search
        result = enhanced_search(verification_status="unverified")
        self.assertEqual(result["total"], 1)  # A3

    def test_search_by_price_range(self):
        """测试价格区间筛选"""
        from main import enhanced_search
        # 100-500之间的: A1(100), A2(500)
        result = enhanced_search(min_price=100, max_price=500)
        self.assertEqual(result["total"], 2)

    def test_search_by_min_price(self):
        """测试最低价格筛选"""
        from main import enhanced_search
        # >=500的: A2(500), B2(1000)
        result = enhanced_search(min_price=500)
        self.assertEqual(result["total"], 2)

    def test_search_free_included_in_price_range(self):
        """测试免费数据(0元)在价格区间内"""
        from main import enhanced_search
        # 0-100: A1(100), A3(免费=0)
        result = enhanced_search(min_price=0, max_price=100)
        self.assertEqual(result["total"], 2)

    def test_search_negotiable_excluded_from_price_filter(self):
        """测试面议数据在价格筛选时被排除"""
        from main import enhanced_search
        # 0-10000: A1(100), A2(500), A3(0), B2(1000) = 4条 (B1面议被排除)
        result = enhanced_search(min_price=0, max_price=10000)
        self.assertEqual(result["total"], 4)

    def test_search_combined_filters(self):
        """测试组合筛选"""
        from main import enhanced_search
        # 医疗 + 提供方X
        result = enhanced_search(category="医疗", provider="提供方X")
        self.assertEqual(result["total"], 1)  # A1

    def test_search_pagination(self):
        """测试分页"""
        from main import enhanced_search
        result = enhanced_search(page=1, page_size=2)
        self.assertEqual(result["total"], 5)
        self.assertEqual(len(result["data"]), 2)

        result2 = enhanced_search(page=2, page_size=2)
        self.assertEqual(len(result2["data"]), 2)

        result3 = enhanced_search(page=3, page_size=2)
        self.assertEqual(len(result3["data"]), 1)

    def test_search_data_type_alias(self):
        """测试data_type作为category别名"""
        from main import enhanced_search
        result = enhanced_search(data_type="医疗")
        self.assertEqual(result["total"], 2)

    def test_search_no_results(self):
        """测试无结果搜索"""
        from main import enhanced_search
        result = enhanced_search(keyword="不存在的关键词12345")
        self.assertEqual(result["total"], 0)
        self.assertEqual(result["data"], [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
