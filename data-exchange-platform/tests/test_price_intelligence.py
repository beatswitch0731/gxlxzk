import tempfile
import unittest
from pathlib import Path

from agent.chat_service import ToolExecutor
from pricing.intelligence import PriceIntelligenceService, source_link_status


class PriceIntelligenceTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        root = Path(self.temp_dir.name)
        self.service = PriceIntelligenceService(
            str(root / "price.db"),
            str(root / "snapshots"),
        )
        with self.service.connect() as conn:
            conn.execute("DELETE FROM price_evidence")
            conn.execute("DELETE FROM price_quote_reviews")
            conn.commit()

    def tearDown(self):
        self.temp_dir.cleanup()

    def add_case_evidence(self, price, source_number):
        return self.service.add_evidence({
            "title": f"可比成交 {source_number}",
            "claim_type": "transaction",
            "price_amount": price * 1000,
            "currency": "CNY",
            "quantity": 1000,
            "unit": "case",
            "modality": "文本EMR",
            "specialty": "肝病",
            "source_name": f"官方来源 {source_number}",
            "source_url": f"https://example.com/deal/{source_number}",
            "source_authority": "official_transaction",
            "published_at": "2026-07-01",
            "date_confidence": "authoritative",
            "evidence_score": 90,
            "verification_status": "verified",
            "benchmark_eligible": True,
            "canonical_deal_key": f"deal-{source_number}",
        })

    def add_three_comparables(self):
        for number, price in enumerate((40, 50, 60), start=1):
            self.add_case_evidence(price, number)

    def target(self):
        return {
            "unit": "case",
            "modality": "文本EMR",
            "specialty": "肝病",
            "annotation": "",
            "license_scope": "",
            "region": "",
            "quantity": 1000,
        }

    def test_benchmark_uses_weighted_comparables(self):
        self.add_three_comparables()
        result = self.service.benchmark(self.target())

        self.assertEqual(result["confidence"], "low")
        self.assertEqual(result["distinct_sources"], 3)
        self.assertEqual(result["reference"], {
            "low_p25": 40.0,
            "median_p50": 50.0,
            "high_p75": 60.0,
            "currency": "CNY",
            "unit": "case",
            "unit_label": "例",
        })

    def test_role_reversal_changes_the_business_interpretation(self):
        self.add_three_comparables()
        shared = {
            **self.target(),
            "quote_unit_price": 30,
            "quantity": 100,
            "currency": "CNY",
        }
        seller = self.service.review_quote({**shared, "role": "seller"})
        buyer = self.service.review_quote({**shared, "role": "buyer"})

        self.assertEqual(seller["verdict"], "negotiate")
        self.assertEqual(seller["unit_gap"], 20)
        self.assertEqual(seller["total_exposure"], 2000)
        self.assertEqual(buyer["verdict"], "verify")
        self.assertEqual(buyer["unit_gap"], -20)
        self.assertEqual(buyer["total_exposure"], -2000)

    def test_insufficient_evidence_does_not_claim_a_loss(self):
        self.add_case_evidence(50, 1)
        result = self.service.review_quote({
            **self.target(),
            "role": "seller",
            "quote_unit_price": 30,
            "quantity": 100,
            "currency": "CNY",
        })

        self.assertEqual(result["benchmark"]["confidence"], "insufficient")
        self.assertEqual(result["verdict"], "verify")
        self.assertIsNone(result["total_exposure"])
        self.assertIn("不能据此认定损失", result["message"])

    def test_market_scale_is_never_benchmark_eligible(self):
        # Re-seed the built-in evidence after the clean test setup.
        self.service.sync_known_evidence()
        with self.service.connect() as conn:
            row = conn.execute(
                "SELECT claim_type, benchmark_eligible, exclusion_reason "
                "FROM price_evidence WHERE evidence_id='anchor:bjidex_market'"
            ).fetchone()
        self.assertEqual(row["claim_type"], "market_scale")
        self.assertEqual(row["benchmark_eligible"], 0)
        self.assertIn("不是数据集或单位价格", row["exclusion_reason"])

    def test_public_benchmark_requires_a_concrete_evidence_page(self):
        self.assertEqual(source_link_status("https://example.com/"), "portal")
        self.assertEqual(
            source_link_status("https://example.com/product/detail?id=123"),
            "detail",
        )
        evidence = self.service.add_evidence({
            "title": "只有交易所首页的报价",
            "claim_type": "listing",
            "price_amount": 30000,
            "currency": "CNY",
            "quantity": 1000,
            "unit": "case",
            "source_name": "示例交易所",
            "source_url": "https://example.com/",
            "source_authority": "official_listing",
            "evidence_score": 90,
            "verification_status": "verified",
            "benchmark_eligible": True,
        })
        row = self.service.get_evidence(evidence["evidence_id"])
        self.assertFalse(row["benchmark_eligible"])
        self.assertEqual(row["source_link_status"], "portal")
        self.assertIn("不是具体公告", row["exclusion_reason"])

    def test_evidence_list_returns_real_total_and_pages(self):
        for number in range(65):
            self.add_case_evidence(40 + number, number)
        first = self.service.list_evidence(offset=0, limit=50)
        second = self.service.list_evidence(offset=50, limit=50)
        filtered = self.service.list_evidence(query="可比成交 64", limit=50)
        self.assertEqual(first["total"], 65)
        self.assertEqual(len(first["data"]), 50)
        self.assertEqual(len(second["data"]), 15)
        self.assertEqual(filtered["total"], 1)

    def test_agent_quote_tool_is_deterministic_and_read_only(self):
        self.add_three_comparables()
        executor = ToolExecutor(self.service.db_path)
        result = executor.review_dataset_quote(
            role="seller",
            quote_unit_price=30,
            quantity=100,
            unit="case",
            modality="文本EMR",
            specialty="肝病",
        )
        with self.service.connect() as conn:
            saved_reviews = conn.execute("SELECT COUNT(*) FROM price_quote_reviews").fetchone()[0]

        self.assertEqual(result["unit_gap"], 20)
        self.assertEqual(result["total_exposure"], 2000)
        self.assertEqual(saved_reviews, 0)


if __name__ == "__main__":
    unittest.main()
