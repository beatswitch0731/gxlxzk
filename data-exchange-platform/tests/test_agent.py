from __future__ import annotations

import json
import os
import tempfile
import unittest
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace

import agent.config as agent_config
from agent.chat_service import ChatMessage, ChatService, ToolExecutor, VISUALIZATION_POLICY
from agent.config import load_settings
from agent.usage_store import AgentUsageStore, BudgetExceeded
from intelligence.service import IntelligenceService


class _FakeCompletions:
    def __init__(self):
        self.calls = []

    def create(self, **kwargs):
        self.calls.append(kwargs)
        message = SimpleNamespace(content="这是经过本地数据判断的回答。", tool_calls=None)
        return SimpleNamespace(
            choices=[SimpleNamespace(message=message, finish_reason="stop")],
            usage=SimpleNamespace(
                prompt_tokens=120,
                prompt_cache_hit_tokens=20,
                prompt_cache_miss_tokens=100,
                completion_tokens=30,
            ),
        )


class _FakeClient:
    def __init__(self):
        self.completions = _FakeCompletions()
        self.chat = SimpleNamespace(completions=self.completions)


class AgentKeyStoreTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.original_env_path = agent_config.ENV_PATH
        self.original_process_key = os.environ.pop("DEEPSEEK_API_KEY", None)
        agent_config.ENV_PATH = Path(self.tempdir.name) / ".env"

    def tearDown(self):
        agent_config.ENV_PATH = self.original_env_path
        if self.original_process_key is not None:
            os.environ["DEEPSEEK_API_KEY"] = self.original_process_key
        self.tempdir.cleanup()

    def test_saved_keys_are_masked_switchable_and_deletable(self):
        first_secret = "sk-first-test-key-123456789012345"
        second_secret = "sk-second-test-key-98765432109876"

        first = agent_config.save_api_key(first_secret)
        second = agent_config.save_api_key(second_secret)
        listed = agent_config.list_api_keys()

        self.assertEqual(len(listed["keys"]), 2)
        self.assertEqual(listed["active_id"], second["id"])
        self.assertTrue(listed["keys"][0]["active"])
        self.assertNotIn(first_secret, json.dumps(listed))
        self.assertNotIn(second_secret, json.dumps(listed))

        selected_secret, selected = agent_config.activate_api_key(first["id"])
        self.assertEqual(selected_secret, first_secret)
        self.assertTrue(selected["active"])
        self.assertIn(f"DEEPSEEK_API_KEY={first_secret}", agent_config.ENV_PATH.read_text(encoding="utf-8"))

        active_secret, after_delete = agent_config.delete_saved_api_key(first["id"])
        self.assertEqual(active_secret, second_secret)
        self.assertEqual(len(after_delete["keys"]), 1)
        self.assertTrue(after_delete["keys"][0]["active"])

    def test_legacy_env_key_is_migrated_to_masked_list(self):
        legacy = "sk-legacy-test-key-123456789012345"
        agent_config.ENV_PATH.write_text(f"DEEPSEEK_API_KEY={legacy}\n", encoding="utf-8")

        listed = agent_config.list_api_keys()

        self.assertEqual(len(listed["keys"]), 1)
        self.assertTrue(listed["keys"][0]["active"])
        self.assertTrue(listed["keys"][0]["masked"].endswith(legacy[-6:]))
        self.assertNotIn(legacy, json.dumps(listed))


class AgentUsageTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.tempdir.name, "agent.db")
        self.settings = replace(
            load_settings(),
            daily_call_limit=2,
            daily_input_token_limit=1000,
            daily_output_token_limit=500,
            monthly_budget_cny=10,
        )
        self.store = AgentUsageStore(self.db_path, self.settings)

    def tearDown(self):
        self.tempdir.cleanup()

    def test_usage_cost_budget_and_cache(self):
        self.store.record(
            request_id="r1", session_id="s1", purpose="test", mode="standard",
            model="deepseek-v4-flash",
            usage={
                "prompt_tokens": 120,
                "prompt_cache_hit_tokens": 20,
                "prompt_cache_miss_tokens": 100,
                "completion_tokens": 30,
            },
        )
        summary = self.store.summary()
        self.assertEqual(summary["today"]["api_calls"], 1)
        self.assertEqual(summary["today"]["input_tokens"], 120)
        self.assertGreater(summary["month"]["estimated_cost_cny"], 0)

        version = self.store.data_version()
        key = self.store.make_cache_key("今日机会", "standard", version)
        self.store.put_cache(key, version, "缓存回答", "deepseek-v4-flash")
        self.assertEqual(self.store.get_cache(key, version), "缓存回答")

        self.store.record(
            request_id="r2", session_id="s1", purpose="test", mode="standard",
            model="deepseek-v4-flash", usage={"prompt_tokens": 10, "completion_tokens": 5},
        )
        with self.assertRaises(BudgetExceeded):
            self.store.check_budget()

    def test_chat_records_usage_and_reuses_first_turn_cache(self):
        service = ChatService(api_key="sk-test-key-not-real-1234567890", db_path=self.db_path)
        service.settings = self.settings
        service.usage_store = AgentUsageStore(self.db_path, self.settings)
        fake = _FakeClient()
        service._client = fake

        first_session = service.create_session()
        first = json.loads(list(service.chat(first_session, "给我今日商务机会", stream=False))[-1])
        self.assertEqual(first["type"], "message")
        self.assertEqual(len(fake.completions.calls), 1)
        self.assertEqual(fake.completions.calls[0]["model"], "deepseek-v4-flash")
        self.assertEqual(fake.completions.calls[0]["max_tokens"], self.settings.max_output_tokens)
        self.assertEqual(service._output_limit("生成近7天产业简报", "standard"), self.settings.report_max_output_tokens)
        truncated, notice = service._append_length_notice("未完成", "length")
        self.assertIn("达到输出上限", truncated)
        self.assertTrue(notice)

        second_session = service.create_session()
        second = json.loads(list(service.chat(second_session, "给我今日商务机会", stream=False))[-1])
        self.assertTrue(second["cached"])
        self.assertEqual(len(fake.completions.calls), 1)

    def test_clickable_model_parameters_reach_deepseek_request(self):
        service = ChatService(api_key="sk-test-key-not-real-1234567890", db_path=self.db_path)
        service.settings = self.settings
        service.usage_store = AgentUsageStore(self.db_path, self.settings)
        fake = _FakeClient()
        service._client = fake
        session_id = service.create_session()

        result = json.loads(list(service.chat(
            session_id,
            "比较两个数据产品的商务风险",
            stream=False,
            mode="deep",
            model="deepseek-v4-pro",
            thinking="enabled",
            reasoning_effort="max",
            temperature=0.35,
            max_output_tokens=4096,
        ))[-1])

        self.assertEqual(result["type"], "message")
        request = fake.completions.calls[0]
        self.assertEqual(request["model"], "deepseek-v4-pro")
        self.assertEqual(request["temperature"], 0.35)
        self.assertEqual(request["max_tokens"], 4096)
        self.assertEqual(request["extra_body"]["thinking"]["type"], "enabled")
        self.assertEqual(request["extra_body"]["reasoning_effort"], "max")
        capped = service._runtime_options(
            "测试", "standard", "deepseek-v4-flash", "disabled",
            "high", 9, 99_999,
        )
        self.assertEqual(capped["temperature"], 2)
        self.assertEqual(capped["max_output_tokens"], 8000)

    def test_context_keeps_pending_tool_group_and_drops_completed_trace(self):
        service = ChatService(api_key="sk-test-key-not-real-1234567890", db_path=self.db_path)
        calls = [
            {"id": f"call-{index}", "type": "function", "function": {"name": "query_datasets", "arguments": "{}"}}
            for index in range(5)
        ]
        pending = [
            ChatMessage(role="system", content="system"),
            ChatMessage(role="user", content="查找机会"),
            ChatMessage(role="assistant", content="", tool_calls=calls),
            *[
                ChatMessage(role="tool", content='{"ok":true}', tool_call_id=f"call-{index}", name="query_datasets")
                for index in range(5)
            ],
        ]
        api_pending = service._api_messages(pending)
        roles = [message["role"] for message in api_pending]
        assistant_index = next(index for index, message in enumerate(api_pending) if message.get("tool_calls"))
        self.assertEqual(roles[assistant_index + 1:assistant_index + 6], ["tool"] * 5)

        completed = pending + [
            ChatMessage(role="assistant", content="最终业务回答"),
            ChatMessage(role="user", content="你好"),
        ]
        api_completed = service._api_messages(completed)
        self.assertNotIn("tool", [message["role"] for message in api_completed])
        self.assertFalse(any(message.get("tool_calls") for message in api_completed))

    def test_stream_tool_fragments_are_grouped_by_index(self):
        service = ChatService(api_key="sk-test-key-not-real-1234567890", db_path=self.db_path)

        def tool_delta(identifier, index, name, arguments):
            function = SimpleNamespace(name=name, arguments=arguments)
            return SimpleNamespace(id=identifier, index=index, function=function)

        chunks = [
            SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(
                    delta=SimpleNamespace(content=None, tool_calls=[tool_delta("call-1", 0, "query_datasets", '{"limit"')]),
                    finish_reason=None,
                )],
            ),
            SimpleNamespace(
                usage=None,
                choices=[SimpleNamespace(
                    delta=SimpleNamespace(content=None, tool_calls=[tool_delta(None, 0, None, ":10}")]),
                    finish_reason="tool_calls",
                )],
            ),
            SimpleNamespace(usage=SimpleNamespace(prompt_tokens=10), choices=[]),
        ]
        generator = service._consume_stream(iter(chunks))
        while True:
            try:
                next(generator)
            except StopIteration as finished:
                _, tool_calls, finish, usage = finished.value
                break
        self.assertEqual(finish, "tool_calls")
        self.assertEqual(len(tool_calls), 1)
        self.assertEqual(tool_calls[0]["id"], "call-1")
        self.assertEqual(tool_calls[0]["function"]["arguments"], '{"limit":10}')
        self.assertEqual(usage.prompt_tokens, 10)

    def test_structured_industry_report_always_has_complete_sections(self):
        fallback = {
            "executive_summary": ["摘要"],
            "signals": [{"scope": "国内", "topic": "医疗数据", "title": "信号", "date": "今日", "source": "来源", "url": "", "impact": "影响"}],
            "opportunities": [{"title": "机会", "reason": "原因", "action": "行动", "source_url": ""}],
            "actions": ["核验原文"],
            "data_gaps": ["发布时间待核验"],
        }
        payload = {"briefing": {"generated_at": "2026-07-17T00:00:00+00:00", "signals": []}, "top_opportunities": {"data": []}}
        report = ChatService._render_industry_report({}, fallback, payload)
        for heading in ("执行摘要", "国内 / 全球关键信号", "值得跟进的机会", "未来7天行动", "待核验与数据缺口"):
            self.assertIn(heading, report)
        self.assertIn("分析样本", report)
        self.assertIn("| 区域 / 主题 | 关键信号 | 发布时间 / 来源 | 商务判断 |", report)
        self.assertIn("| 优先级 | 机会与依据 | 建议动作 |", report)
        self.assertNotIn("完整收尾", report)
        self.assertIn("正式判断请打开来源原文", report)
        self.assertTrue(report.endswith("*"))
        self.assertTrue(ChatService._is_industry_report_request("生成近7天医疗数据产业简报"))

    def test_visualization_policy_selects_only_evidence_backed_charts(self):
        briefing = {
            "analyzed_news_count": 100,
            "signals": [
                {"name": "政策监管", "count": 13},
                {"name": "医疗数据", "count": 11},
                {"name": "可信计算", "count": 2},
                {"name": "市场交易", "count": 4},
            ],
            "daily_counts": [
                {"date": f"2026-07-{day:02d}", "count": day - 18}
                for day in range(20, 27)
            ],
            "open_alerts": {"count": 3},
        }
        charts = ChatService._industry_visualizations(briefing)
        self.assertEqual([chart["type"] for chart in charts], ["bar", "line"])
        self.assertEqual(len(charts), VISUALIZATION_POLICY["max_charts_per_answer"])
        self.assertTrue(all(chart["status"] == "warning" for chart in charts))
        self.assertEqual(charts[0]["sample_size"], 100)

        insufficient = ChatService._industry_visualizations({
            "analyzed_news_count": 10,
            "signals": [{"name": "医疗数据", "count": 2}],
            "daily_counts": [{"date": "2026-07-26", "count": 2}],
            "open_alerts": {"count": 0},
        })
        self.assertEqual(insufficient, [])

    def test_price_range_chart_requires_three_observations_and_two_sources(self):
        payload = {
            "role_label": "中间商",
            "quote_unit_price": 30,
            "benchmark": {
                "status": "usable",
                "reference": {
                    "low_p25": 30, "median_p50": 50, "high_p75": 100,
                    "currency": "CNY", "unit_label": "例",
                },
                "confidence": "medium",
                "eligible_count": 3,
                "distinct_sources": 2,
            },
        }
        charts = ChatService._price_visualizations([
            ChatMessage(role="tool", name="review_dataset_quote", content=json.dumps(payload)),
        ])
        self.assertEqual(len(charts), 1)
        self.assertEqual(charts[0]["type"], "price_range")
        self.assertEqual(charts[0]["data"]["quote"], 30)
        self.assertEqual(charts[0]["evidence_count"], 3)
        self.assertEqual(charts[0]["source_count"], 2)
        self.assertIn("agent-chart", ChatService._visualization_markdown(charts))

        payload["benchmark"]["distinct_sources"] = 1
        rejected = ChatService._price_visualizations([
            ChatMessage(role="tool", name="review_dataset_quote", content=json.dumps(payload)),
        ])
        self.assertEqual(rejected, [])

    def test_price_tool_answer_appends_deterministic_chart_without_model_markup(self):
        service = ChatService(api_key="sk-test-key-not-real-1234567890", db_path=self.db_path)
        service.settings = self.settings
        service.usage_store = AgentUsageStore(self.db_path, self.settings)
        tool_call = SimpleNamespace(
            id="price-call",
            function=SimpleNamespace(
                name="review_dataset_quote",
                arguments='{"role":"intermediary","quote_unit_price":30,"quantity":1000,"unit":"case"}',
            ),
        )
        responses = [
            SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content="", tool_calls=[tool_call]),
                    finish_reason="tool_calls",
                )],
                usage=SimpleNamespace(prompt_tokens=20, completion_tokens=5),
            ),
            SimpleNamespace(
                choices=[SimpleNamespace(
                    message=SimpleNamespace(content="该报价需要结合证据区间判断。", tool_calls=None),
                    finish_reason="stop",
                )],
                usage=SimpleNamespace(prompt_tokens=25, completion_tokens=8),
            ),
        ]

        class SequentialCompletions:
            def create(self, **kwargs):
                return responses.pop(0)

        service._client = SimpleNamespace(
            chat=SimpleNamespace(completions=SequentialCompletions())
        )
        price_payload = {
            "role_label": "中间商",
            "quote_unit_price": 30,
            "benchmark": {
                "status": "usable",
                "reference": {
                    "low_p25": 30, "median_p50": 50, "high_p75": 100,
                    "currency": "CNY", "unit_label": "例",
                },
                "confidence": "medium",
                "eligible_count": 3,
                "distinct_sources": 2,
            },
        }
        service._handle_tool_calls = lambda _: [
            ChatMessage(
                role="tool", name="review_dataset_quote",
                tool_call_id="price-call", content=json.dumps(price_payload, ensure_ascii=False),
            ),
        ]
        session_id = service.create_session()
        result = json.loads(list(service.chat(
            session_id, "我是中间商，对方报价30元一例，数量1000例，是否会亏？", stream=False,
        ))[-1])
        self.assertIn("该报价需要结合证据区间判断", result["content"])
        self.assertIn("```agent-chart", result["content"])
        self.assertIn('"type":"price_range"', result["content"])


class AgentBusinessToolTests(unittest.TestCase):
    def test_customer_leads_are_available_to_read_only_tool(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db_path = os.path.join(tempdir, "intel.db")
            snapshot_root = os.path.join(tempdir, "snapshots")
            intelligence = IntelligenceService(db_path, snapshot_root=snapshot_root)
            lead = intelligence.create_lead({
                "title": "某三甲医院医疗数据平台采购",
                "buyer": "某三甲医院",
                "priority": "high",
                "next_action": "核验采购文件和预算",
            })
            result = ToolExecutor(db_path).list_customer_leads(limit=5)
            self.assertEqual(result["total"], 1)
            self.assertEqual(result["data"][0]["lead_id"], lead["lead_id"])
            dashboard = ToolExecutor(db_path).get_visual_dashboard(hours=168)
            self.assertIn("signals", dashboard)
            self.assertIn("source_health", dashboard)
            self.assertEqual(dashboard["period_hours"], 168)

    def test_platform_stats_use_canonical_catalog_and_report_coverage(self):
        with tempfile.TemporaryDirectory() as tempdir:
            db_path = os.path.join(tempdir, "intel.db")
            snapshot_root = os.path.join(tempdir, "snapshots")
            intelligence = IntelligenceService(db_path, snapshot_root=snapshot_root)
            now = "2026-07-27T06:30:00+00:00"
            with intelligence.connect() as conn:
                conn.execute(
                    """UPDATE intel_sources SET last_status='success',last_count=3,
                       last_success_at=? WHERE source_id='exchange_shdexc'""",
                    (now,),
                )
                conn.execute(
                    """INSERT INTO intel_source_runs
                       (run_id,source_id,status,started_at,finished_at,items_seen,
                        advertised_total,crawl_mode)
                       VALUES ('full-shanghai','exchange_shdexc','success',?,?,3,3,'full')""",
                    (now, now),
                )
                for index in range(3):
                    conn.execute(
                        """INSERT INTO catalog_items
                           (id,source_id,external_id,title,provider,description,url,
                            category,region,language,tags,metadata_json,content_hash,
                            first_seen_at,last_seen_at,captured_at,evidence_score,
                            date_confidence)
                           VALUES (?,'exchange_shdexc',?,?,?,?,?,'数据集','CN','zh',?,
                            ?,?,?,?,?,90,'authoritative')""",
                        (
                            f"sh-{index}", str(4400 + index),
                            f"医疗数据产品 {index}", "测试供应方", "医疗健康数据",
                            f"https://nidts.chinadep.com/trading-market/product/detail"
                            f"?id={4400 + index}&type=2&from=admin&productType=2",
                            '["医疗健康"]',
                            json.dumps({
                                "official_query_total": 3,
                                "operation_subject": "上海数据交易所",
                            }, ensure_ascii=False),
                            f"hash-{index}", now, now, now,
                        ),
                    )
                conn.commit()
            executor = ToolExecutor(db_path)
            stats = executor.get_platform_stats(
                keyword="医疗", exchange="上海数据交易所",
            )
            self.assertEqual(stats["indexed_match_total"], 3)
            self.assertTrue(stats["coverage_complete"])
            self.assertFalse(stats["legacy_datasets_table_used"])
            self.assertEqual(stats["by_exchange"][0]["official_advertised_total"], 3)
            coverage = intelligence.source_coverage_audit()
            shanghai = next(
                item for item in coverage["data"]
                if item["exchange_id"] == "shdexc"
            )
            self.assertEqual(shanghai["coverage_state"], "verified")
            self.assertEqual(shanghai["claimable_total"], 3)
            result = executor.query_datasets(
                keyword="医疗", exchange="shdexc", limit=2,
            )
            self.assertEqual(result["matched_total"], 3)
            self.assertEqual(result["returned_count"], 2)

            service = ChatService(api_key="", db_path=db_path)
            session_id = service.create_session()
            reply = json.loads(list(service.chat(
                session_id,
                "上海数交所医疗健康相关数据共有多少个？",
                stream=False,
            ))[-1])
            self.assertTrue(reply["deterministic"])
            self.assertEqual(reply["model"], "deterministic-catalog-count")
            self.assertIn("共有 3 条产品", reply["content"])


if __name__ == "__main__":
    unittest.main()
