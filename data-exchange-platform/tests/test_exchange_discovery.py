from __future__ import annotations

import json
import os
import tempfile
import unittest
from unittest.mock import patch

from agent.chat_service import ALLOWED_TOOL_NAMES, ChatService, ToolExecutor
from intelligence.discovery import (
    compact_public_contact,
    compact_public_price,
    is_single_product_detail_url,
    parse_discovery_query,
)
from intelligence.service import IntelligenceService, utc_now


class ExchangeDiscoveryTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "discovery.db")
        self.service = IntelligenceService(
            self.db_path,
            os.path.join(self.tempdir.name, "snapshots"),
        )
        now = utc_now()
        with self.service.connect() as conn:
            conn.execute("DELETE FROM catalog_items")
            rows = [
                (
                    "exact", "exchange_gzdex", "exact",
                    "前列腺癌多模态高质量数据集",
                    "某三甲医院", "含MRI影像、病理标注与全病程随访",
                    "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail?id=6368", '["前列腺癌","多模态"]', 92,
                    '{"evidence_level":"official_listing","contact_phone":"400-123-4567","contact_role":"seller"}',
                ),
                (
                    "broad", "exchange_gde_guangzhou", "broad",
                    "泌尿外科结构化数据产品",
                    "某医疗机构", "泌尿专科结构化病例",
                    "https://www.cantonde.com/sjjy.html#/detail?id=8179", '["泌尿"]', 80,
                    '{"evidence_level":"official_rendered_listing"}',
                ),
                (
                    "catalog-scope", "exchange_fjbde", "catalog-scope",
                    "前列腺医疗数据创新应用目录",
                    "某交易所", "行业应用方向，并非上架产品",
                    "https://example.com/catalog", '["前列腺","应用目录"]', 85,
                    '{"evidence_level":"official_catalog_scope"}',
                ),
                (
                    "inactive", "exchange_shdexc", "inactive",
                    "前列腺历史挂牌数据产品",
                    "某供应方", "官网已标记暂失效",
                    "https://nidts.chinadep.com/reg-hall/product-detail?id=3448", '["前列腺"]', 88,
                    '{"evidence_level":"official_listing","listed_status":"暂失效"}',
                ),
                (
                    "dental-active", "exchange_hubeidex", "dental-active",
                    "医疗领域网络获客渠道综合价值分析数据集",
                    "武汉某口腔门诊有限公司", "口腔门诊投流和交易转化分析结果数据集",
                    "https://dex.hubei-data.com/product/detail/775", '["口腔","经营分析"]', 90,
                    '{"evidence_level":"official_structured_listing","listed_status":"可交易"}',
                ),
                (
                    "dental-unconfirmed", "exchange_hubeidex", "dental-unconfirmed",
                    "超高清人类恒牙牙体与根管三维形态数据集",
                    "某口腔医院", "包含恒牙显微CT和根管三维形态数据",
                    "https://dex.hubei-data.com/product/detail/838", '["恒牙","根管"]', 75,
                    '{"evidence_level":"official_index_listing","listed_status":"未确认可交易"}',
                ),
                (
                    "dental-inactive", "exchange_shdexc", "dental-inactive",
                    "2024年看牙帮数据",
                    "某口腔机构", "匿名化口腔就诊流程管理数据集",
                    "https://nidts.chinadep.com/reg-hall/product-detail?id=5980", '["口腔","牙科"]', 95,
                    '{"evidence_level":"official_listing","listed_status":"暂失效"}',
                ),
            ]
            for item_id, source_id, external_id, title, provider, description, url, tags, score, metadata in rows:
                conn.execute(
                    """INSERT INTO catalog_items
                       (id,source_id,external_id,title,provider,description,url,category,
                        region,language,tags,metadata_json,content_hash,first_seen_at,
                        last_seen_at,captured_at,evidence_score,date_confidence)
                       VALUES (?,?,?,?,?,?,?,'医疗数据集','CN','zh',?,?,?,?,?,?,?,'captured')""",
                    (
                        item_id, source_id, external_id, title, provider, description, url,
                        tags, metadata, item_id, now, now, now, score,
                    ),
                )
            conn.commit()

    def tearDown(self):
        self.tempdir.cleanup()

    def test_exact_high_quality_match_ranks_before_broad_candidate(self):
        report = self.service.search_exchange_datasets(
            "帮我找一下全国交易所前列腺相关高质量数据集",
            refresh=False,
            limit=10,
        )
        self.assertEqual(report["conclusion"], "confirmed_high_quality_matches")
        self.assertEqual(report["counts"]["specific_matches"], 1)
        self.assertEqual(report["results"][0]["match_level"], "exact")
        self.assertEqual(report["results"][0]["quality_status"], "claimed_high_quality")
        self.assertTrue(report["results"][0]["listing_verification"]["verified"])
        self.assertEqual(report["results"][0]["contact"]["phone"], "400-123-4567")
        self.assertEqual(report["results"][1]["match_level"], "broad")
        self.assertEqual(report["counts"]["excluded_non_listing_candidates"], 2)
        self.assertEqual(report["coverage"]["searched_now"], 0)

    def test_no_match_is_not_reported_as_nationwide_absence(self):
        report = self.service.search_exchange_datasets(
            "全国交易所有没有胰岛细胞数据集",
            refresh=False,
        )
        self.assertEqual(report["conclusion"], "no_indexed_match")
        self.assertEqual(report["counts"]["results"], 0)
        self.assertTrue(any("不能证明全国不存在" in item for item in report["limitations"]))

    def test_agent_tool_is_registered_and_payload_is_compact(self):
        self.assertIn("search_national_exchange_datasets", ALLOWED_TOOL_NAMES)
        executor = ToolExecutor(self.db_path)
        payload = executor.search_national_exchange_datasets(
            "全国交易所有没有前列腺高质量数据集",
            refresh=False,
            limit=5,
        )
        self.assertEqual(payload["conclusion"], "confirmed_high_quality_matches")
        self.assertLess(len(json.dumps(payload, ensure_ascii=False)), 12_000)
        self.assertNotIn("metadata_json", json.dumps(payload, ensure_ascii=False))

    def test_obvious_exchange_question_uses_one_call_fast_path(self):
        self.assertTrue(ChatService._is_exchange_search_request(
            "帮我找全国交易所上有没有前列腺高质量数据集"
        ))
        self.assertFalse(ChatService._is_exchange_search_request("你好"))
        parsed = parse_discovery_query("帮我找全国交易所前列腺高质量数据集")
        self.assertEqual(parsed["subject"], "前列腺")
        self.assertTrue(parsed["high_quality_intent"])

    def test_natural_language_subject_is_not_mistaken_for_polite_words(self):
        tooth = parse_discovery_query("帮我查一下 牙齿相关的数据集")
        short = parse_discovery_query("帮我查一下 牙相关的数据集")
        unknown = parse_discovery_query("麻烦帮我查一下 胰岛细胞相关的数据集")
        multimodal = parse_discovery_query("帮我找一下肺结节CT影像数据集")
        self.assertEqual(tooth["subject"], "口腔")
        self.assertEqual(short["subject"], "口腔")
        self.assertEqual(tooth["normalized_query"], short["normalized_query"])
        self.assertIn("牙髓", tooth["expanded_terms"])
        self.assertEqual(tooth["remote_terms"], ["口腔", "牙科"])
        self.assertEqual(unknown["subject"], "胰岛细胞")
        self.assertNotIn("帮我", unknown["expanded_terms"])
        self.assertEqual(multimodal["subject"], "肺部")
        self.assertEqual(multimodal["matched_input"], "肺结节")

    def test_dental_search_returns_active_and_separates_status_candidates(self):
        report = self.service.search_exchange_datasets(
            "帮我查一下 牙齿相关的数据集",
            refresh=False,
            limit=10,
        )
        self.assertEqual(report["query"]["subject"], "口腔")
        self.assertEqual(report["conclusion"], "subject_matches_found")
        self.assertEqual(report["counts"]["specific_matches"], 1)
        self.assertEqual(report["results"][0]["id"], "dental-active")
        statuses = {item["candidate_status"] for item in report["status_candidates"]}
        self.assertIn("inactive", statuses)
        self.assertIn("availability_unconfirmed", statuses)
        self.assertTrue(all(
            not item["listing_verification"]["verified"]
            for item in report["status_candidates"]
        ))

    def test_simple_lookup_uses_deterministic_evidence_format(self):
        self.assertFalse(ChatService._needs_exchange_synthesis(
            "帮我查一下牙齿相关的数据集"
        ))
        self.assertTrue(ChatService._needs_exchange_synthesis(
            "帮我分析牙齿相关数据集的商务机会和价格"
        ))
        payload = ToolExecutor(self.db_path).search_national_exchange_datasets(
            "帮我查一下牙齿相关的数据集",
            refresh=False,
            limit=10,
        )
        content = ChatService._render_exchange_search_result(payload)
        self.assertIn("系统将问题理解为 **口腔**", content)
        self.assertIn("当前满足挂牌证据规则的结果", content)
        self.assertIn("状态候选（不作为当前在售结果）", content)
        self.assertIn("超高清人类恒牙牙体与根管三维形态数据集", content)
        self.assertIn("本次仅查询现有索引", content)

    def test_local_only_search_is_not_reused_as_a_live_refresh_cache(self):
        self.service.search_exchange_datasets(
            "帮我查一下牙齿相关的数据集",
            refresh=False,
        )
        empty = {
            "status": "success", "empty_result": True, "items_seen": 0,
            "items_new": 0, "duration_ms": 1,
        }
        with patch.object(self.service, "run_source", return_value=empty):
            report = self.service.search_exchange_datasets(
                "帮我查一下牙相关的数据集",
                refresh=True,
                max_pages=1,
            )
        self.assertFalse(report["refresh"]["cache_hit"])
        self.assertTrue(report["refresh"]["executed"])
        self.assertGreater(report["coverage"]["searched_now"], 0)
        term_plans = [
            outcome["search_terms"]
            for outcome in report["refresh"]["source_results"]
        ]
        self.assertTrue(all(plan[0] == "口腔" for plan in term_plans))
        self.assertTrue(any(plan == ["口腔", "牙科"] for plan in term_plans))
        self.assertTrue(any(plan == ["口腔"] for plan in term_plans))

    def test_public_total_price_is_not_misrepresented_as_per_case(self):
        price = compact_public_price({
            "price": json.dumps({
                "price_list": json.dumps([
                    json.dumps({"price": "100000.00元", "price_buy_pattern": "全量购买价格"})
                ]),
                "trading_pattern": "可议价",
            }, ensure_ascii=False),
        })
        self.assertEqual(price["amount"], 100000)
        self.assertTrue(price["negotiable"])
        self.assertFalse(price["benchmark_eligible"])
        self.assertIn("不能换算", price["benchmark_note"])

    def test_seller_contact_wins_over_exchange_fallback(self):
        contact = compact_public_contact(
            {
                "contact_name": "供应商销售",
                "contact_phone": "13800000000",
                "contact_role": "seller",
                "contact_verified_at": "2026-07-26",
            },
            {
                "exchange_contact_name": "某数据交易所",
                "exchange_contact_channels": [
                    {"type": "phone", "label": "业务咨询", "value": "010-12345678"},
                ],
                "exchange_contact_source_url": "https://exchange.example/contact",
                "exchange_contact_verified_at": "2026-07-26",
            },
            "https://exchange.example/product/detail/1",
        )
        self.assertEqual(contact["primary_type"], "seller")
        self.assertEqual(contact["phone"], "13800000000")
        self.assertTrue(contact["seller"]["available"])
        self.assertTrue(contact["exchange"]["available"])

    def test_exchange_contact_is_explicitly_a_non_seller_fallback(self):
        contact = compact_public_contact(
            {},
            {
                "exchange_contact_name": "某数据交易所",
                "exchange_contact_channels": [
                    {"type": "phone", "label": "业务咨询", "value": "010-12345678"},
                ],
                "exchange_contact_source_url": "https://exchange.example/contact",
                "exchange_contact_verified_at": "2026-07-26",
            },
        )
        self.assertEqual(contact["primary_type"], "exchange")
        self.assertEqual(contact["phone"], "010-12345678")
        self.assertIn("非卖家直线", contact["exchange"]["label"])
        self.assertEqual(contact["source_url"], "https://exchange.example/contact")
        self.assertEqual(contact["verified_at"], "2026-07-26")

    def test_untyped_historical_phone_is_not_called_a_seller_contact(self):
        contact = compact_public_contact(
            {"contact_phone": "0571-87918713", "imported_from": "datasets"},
            {
                "exchange_contact_name": "杭州数据交易所",
                "exchange_contact_channels": [
                    {"type": "phone", "label": "客户服务", "value": "0571-87918713"},
                ],
                "exchange_contact_source_url": "https://mall.hzdex.cn/",
                "exchange_contact_verified_at": "2026-07-26",
            },
        )
        self.assertFalse(contact["seller"]["available"])
        self.assertEqual(contact["primary_type"], "exchange")
        self.assertEqual(contact["disclosure"], "official_exchange_fallback")

    def test_enterprise_contact_is_separate_from_product_owner(self):
        contact = compact_public_contact(
            {},
            {},
            "",
            {
                "provider_name": "杭州市第一人民医院",
                "contact_name": "医院公开总机",
                "contact_phone": "0571-56005600",
                "contact_label": "机构公开总机（非商品负责人）",
                "website_url": "https://www.hz-hospital.com/",
                "evidence_url": "https://www.hz-hospital.com/",
                "verified_at": "2026-07-26",
                "active": 1,
            },
        )
        self.assertEqual(contact["primary_type"], "enterprise")
        self.assertTrue(contact["enterprise"]["available"])
        self.assertFalse(contact["seller"]["available"])
        self.assertIn("非商品负责人", contact["enterprise"]["label"])

    def test_only_official_single_product_detail_urls_are_eligible(self):
        self.assertTrue(is_single_product_detail_url(
            "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail?id=6368"
        ))
        self.assertTrue(is_single_product_detail_url(
            "https://ditm.zjdex.com/data-service/product-details?id=2079759648145317890&productType=6"
        ))
        self.assertFalse(is_single_product_detail_url(
            "https://ditm.zjdex.com/product/detail/2079759648145317890"
        ))
        self.assertFalse(is_single_product_detail_url("https://www.bjidex.com/platform"))
        self.assertFalse(is_single_product_detail_url(
            "https://mall.hzdex.cn/products?keyword=前列腺"
        ))
        self.assertFalse(is_single_product_detail_url(
            "https://dsjj.guiyang.gov.cn/newsite/xwdt/xyzx/202604/t20260417_90019553.html"
        ))


if __name__ == "__main__":
    unittest.main()
