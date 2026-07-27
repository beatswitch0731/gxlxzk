import json
import os
import base64
import tempfile
import unittest
from unittest.mock import patch

from intelligence.adapters import (
    FetchResponse,
    build_source_request,
    enrich_beijing_product_record,
    enrich_beibu_product_record,
    enrich_zhejiang_product_record,
    pagination_meta,
    parse_source,
    _parse_hubei_rendered_product_link,
    _parse_hubei_vue_product,
    _parse_snsldata_vue_product,
)
from intelligence.discovery import is_verified_exchange_listing
from intelligence.service import IntelligenceService, _contains_signal_keyword, utc_now
from intelligence.sources import get_default_sources


class IntelligenceServiceTest(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.db_path = os.path.join(self.temp.name, "test.db")
        self.snapshots = os.path.join(self.temp.name, "snapshots")
        self.service = IntelligenceService(self.db_path, self.snapshots)

    def tearDown(self):
        self.temp.cleanup()

    def test_short_english_signal_keywords_require_term_boundaries(self):
        self.assertFalse(_contains_signal_keyword("WHO @ AIDS 2026", "AI"))
        self.assertFalse(_contains_signal_keyword("committee report", "TEE"))
        self.assertTrue(_contains_signal_keyword("AI dataset marketplace", "AI"))
        self.assertTrue(_contains_signal_keyword("confidential TEE platform", "TEE"))

    def test_registry_is_initialized(self):
        sources = self.service.list_sources(enabled=True)
        self.assertGreaterEqual(len(sources), 10)
        self.assertTrue(any(s["kind"] == "dataset" for s in sources))
        self.assertTrue(any(s["kind"] == "news" for s in sources))

    def test_dataset_run_saves_items_and_snapshot(self):
        payload = {
            "success": True,
            "data": {"datasets": [{
                "id": "demo/medical-set",
                "display_name": "医疗测试数据集",
                "description": "公开元数据",
                "last_modified": "2026-07-16T01:00:00Z",
                "created_at": "2026-07-15T01:00:00Z",
                "tags": ["medical"],
                "license": "apache-2.0",
            }]},
        }
        response = FetchResponse(
            url="https://modelscope.cn/openapi/v1/datasets",
            status=200,
            content_type="application/json",
            body=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            fetched_at="2026-07-16T02:00:00+00:00",
        )
        with patch("intelligence.service.fetch_url", return_value=response):
            result = self.service.run_source("cn_modelscope_medical")
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["items_new"], 1)
        self.assertEqual(self.service.query_catalog()["total"], 1)
        snapshots = self.service.list_snapshots()
        self.assertEqual(len(snapshots), 1)
        self.assertTrue(os.path.exists(os.path.join(os.path.dirname(os.path.dirname(__file__)), snapshots[0]["file_path"])) or
                        any(name.endswith(".raw.gz") for _, _, files in os.walk(self.snapshots) for name in files))

    def test_zero_result_opens_alert(self):
        response = FetchResponse(
            url="https://modelscope.cn/openapi/v1/datasets",
            status=200,
            content_type="application/json",
            body=b'{"success":true,"data":{"datasets":[]}}',
            fetched_at="2026-07-16T02:00:00+00:00",
        )
        with patch("intelligence.service.fetch_url", return_value=response):
            result = self.service.run_source("cn_modelscope_medical")
        self.assertEqual(result["status"], "empty")
        alerts = self.service.list_alerts()
        self.assertEqual(len(alerts), 1)
        self.assertEqual(alerts[0]["alert_type"], "zero_result")

    def test_procurement_parser_extracts_official_buyer_signal(self):
        source = {
            "source_id": "test_ccgp", "name": "中国政府采购网", "adapter": "ccgp_procurement",
            "url": "https://www.ccgp.gov.cn/cggg/dfgg/gkzb/index.htm", "region": "CN",
            "config": {"notice_type": "公开招标"},
        }
        html = """<ul class='c_list_bid'><li><a href='./202607/t1.htm'>某医院医疗数据平台公开招标公告</a>
        发布时间：<em>2026-07-17 08:00</em> 地域：<em>北京</em> 采购人：<em>某医院</em></li></ul>"""
        records = parse_source(source, html.encode("utf-8"), source["url"])
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["metadata"]["buyer"], "某医院")
        self.assertEqual(records[0]["record_type"], "procurement")
        self.assertIn("index_2.htm", build_source_request(source, page=3)["url"])

    def test_crm_lead_workflow_and_history(self):
        lead = self.service.create_lead({"title": "某医院数据平台", "buyer": "某医院", "owner": "张三"})
        self.assertEqual(lead["status"], "new")
        updated = self.service.update_lead(lead["lead_id"], {"status": "contacted", "next_action": "提交方案"}, actor="张三")
        self.assertEqual(updated["status"], "contacted")
        self.service.add_lead_activity(lead["lead_id"], "call", "已确认采购文件", actor="张三")
        self.assertGreaterEqual(len(self.service.list_lead_activities(lead["lead_id"])), 3)

    def test_catalog_follow_up_and_real_quote_enter_price_library(self):
        now = utc_now()
        with self.service.connect() as conn:
            conn.execute(
                """INSERT INTO catalog_items
                   (id,source_id,external_id,title,provider,description,url,category,
                    region,language,tags,metadata_json,content_hash,first_seen_at,
                    last_seen_at,captured_at,evidence_score,date_confidence)
                   VALUES ('follow-demo','exchange_hzdex','follow-demo',
                    '前列腺影像数据集','杭州市第一人民医院','含影像与标注',
                    'https://mall.hzdex.cn/product/detail?id=123','医疗数据集',
                    'CN','zh','[]','{"evidence_level":"official_listing"}',
                    'follow-demo',?,?,?,90,'captured')""",
                (now, now, now),
            )
            conn.commit()
        lead = self.service.create_lead_from_catalog("follow-demo")
        repeated = self.service.create_lead_from_catalog("follow-demo")
        self.assertEqual(lead["lead_id"], repeated["lead_id"])
        self.assertEqual(lead["contact_phone"], "0571-87918692")
        self.assertIn("企业公开联系", lead["notes"])
        quote = self.service.add_price_observation(lead["lead_id"], {
            "observation_type": "inquiry_quote",
            "counterparty": "杭州市第一人民医院",
            "price_amount": 30000,
            "quantity": 1000,
            "unit": "case",
            "quote_date": "2026-07-26",
            "verification_status": "partially_verified",
            "evidence_url": lead["source_url"],
        })
        self.assertEqual(quote["unit_price"], 30)
        self.assertTrue(quote["benchmark_eligible"])
        self.assertEqual(
            self.service.list_price_observations(lead["lead_id"])["total"], 1,
        )

    def test_contact_health_checks_official_evidence_pages(self):
        response = FetchResponse(
            url="https://exchange.example/contact",
            status=200,
            content_type="text/html",
            body=b"<html>official contact page</html>",
            fetched_at=utc_now(),
        )
        with patch("intelligence.service.fetch_url", return_value=response):
            result = self.service.check_contact_health()
        self.assertGreaterEqual(result["targets"], 18)
        self.assertEqual(result["counts"].get("evidence_unreachable", 0), 0)
        self.assertGreater(
            self.service.list_contact_health()["total"], 0,
        )

    def test_eight_exchange_portals_are_structured_sources(self):
        sources = {source["source_id"]: source for source in get_default_sources()}
        ids = {
            "exchange_anhuide", "exchange_ccde", "exchange_cqde", "exchange_dyde",
            "exchange_fjbde", "exchange_hdjs", "exchange_snsldata", "exchange_zjdex",
        }
        self.assertTrue(ids.issubset(sources))
        self.assertTrue(all(sources[source_id]["adapter"] != "portal_monitor" for source_id in ids))
        self.assertTrue(all(sources[source_id]["config"]["collection_mode"] != "portal_monitor" for source_id in ids))
        zhejiang_request = build_source_request(sources["exchange_zjdex"], page=3)
        self.assertEqual(zhejiang_request["json_body"]["pageNum"], 3)
        self.assertNotIn("pageNo", zhejiang_request["json_body"])

    def test_qingdao_legacy_source_has_an_official_clickable_entry(self):
        sources = {source["source_id"]: source for source in get_default_sources()}
        qingdao = sources["exchange_qddata"]
        self.assertEqual(
            qingdao["name"],
            "青岛市公共数据运营平台（数据流通入口）",
        )
        self.assertEqual(qingdao["url"], "https://www.qddataops.com/")
        self.assertEqual(qingdao["adapter"], "portal_monitor")
        self.assertEqual(qingdao["config"]["collection_mode"], "portal_monitor")
        self.assertIn("占位", qingdao["config"]["quality_note"])

    def test_shanghai_source_uses_current_nidts_search_api_and_direct_details(self):
        sources = {source["source_id"]: source for source in get_default_sources()}
        source = sources["exchange_shdexc"]
        request = build_source_request(source, page=3)
        self.assertEqual(
            request["url"],
            "https://nidts.chinadep.com/dex-api/dex-es/query/all/search",
        )
        self.assertEqual(request["method"], "POST")
        self.assertEqual(request["json_body"]["pageNum"], 3)
        self.assertEqual(request["json_body"]["pageSize"], 500)
        self.assertEqual(request["json_body"]["operationSubject"], "上海数据交易所")
        self.assertEqual(request["json_body"]["search"], "医疗")
        payload = {
            "code": 200,
            "data": {
                "total": 195,
                "list": [{
                    "id": 4402,
                    "dataName": "医疗机构库",
                    "dataContent": "医院名称、等级和类型等公开信息",
                    "supplierCompanyName": "广州众成大数据科技有限公司",
                    "supplierProductReleaseTime": "2024-02-27 17:14:41",
                    "productType": "数据集",
                    "dataType": "01",
                    "serviceType": "可交易",
                    "operationSubject": "上海数据交易所",
                    "sectorName": ["医疗健康", "商贸流通"],
                    "zoneName": ["生物医药专区"],
                    "aiTag": ["医疗机构", "卫生健康"],
                }],
            },
        }
        records = parse_source(
            source, json.dumps(payload, ensure_ascii=False).encode("utf-8"),
            source["url"],
        )
        self.assertEqual(len(records), 1)
        self.assertEqual(records[0]["provider"], "广州众成大数据科技有限公司")
        self.assertEqual(
            records[0]["url"],
            "https://nidts.chinadep.com/trading-market/product/detail"
            "?id=4402&type=2&from=admin&productType=2",
        )
        self.assertEqual(records[0]["metadata"]["official_query_total"], 195)
        self.assertEqual(records[0]["metadata"]["listed_status"], "可交易")

    def test_catalog_quarantines_identifier_only_unknown_records(self):
        now = utc_now()
        with self.service.connect() as conn:
            for values in (
                (
                    "catalog-valid", "valid-1", "前列腺影像数据集", "某三甲医院",
                    "含 MRI 影像与标注", "https://example.com/product/detail?id=1",
                    '["医疗","影像"]',
                ),
                (
                    "catalog-placeholder", "66", "产品_66", "", "",
                    "https://www.qddata.com.cn/proDetail.html?id=66", '["unknown"]',
                ),
            ):
                conn.execute(
                    """INSERT INTO catalog_items
                       (id,source_id,external_id,title,provider,description,url,category,
                        region,language,tags,metadata_json,content_hash,first_seen_at,
                        last_seen_at,captured_at,evidence_score,date_confidence)
                       VALUES (?,'exchange_qddata',?,?,?,?,?,'数据产品','CN','zh',?,
                        '{}',?,?,?,?,45,'unknown')""",
                    (
                        values[0], values[1], values[2], values[3], values[4],
                        values[5], values[6], values[0], now, now, now,
                    ),
                )
            conn.commit()
        default = self.service.query_catalog()
        self.assertEqual(default["total"], 1)
        self.assertEqual(default["raw_total"], 2)
        self.assertEqual(default["excluded_total"], 1)
        self.assertEqual(default["data"][0]["catalog_quality_status"], "usable")
        audit = self.service.query_catalog(include_unusable=True)
        self.assertEqual(audit["total"], 2)
        quarantined = next(
            item for item in audit["data"] if item["id"] == "catalog-placeholder"
        )
        self.assertEqual(quarantined["catalog_quality_status"], "quarantined")
        self.assertIn(
            "只有产品编号，没有名称、供应方和描述",
            quarantined["catalog_quality_reasons"],
        )

    def test_opportunity_pool_produces_meaningful_dimension_top_100(self):
        now = utc_now()
        with self.service.connect() as conn:
            rows = []
            for index in range(120):
                rows.append((
                    f"op-{index}", "catalog", f"record-{index}",
                    "cn_ccgp_local_open_tenders", "buyer_signal",
                    f"某三甲医院医疗影像数据平台采购项目 {index}",
                    "采购临床影像数据治理、标注和人工智能分析能力。",
                    f"https://www.ccgp.gov.cn/detail/{index}", "某三甲医院",
                    70 + index % 20, 30, 28, 18, 13,
                    "医疗数据采购证据完整", "下载采购文件并核验预算",
                    '["医疗","影像","数据","采购"]', "2026-07-27", now,
                    85, 90, "某三甲医院", 1000000 + index * 1000,
                    "CNY", "2026-08-15", "北京",
                ))
            rows.append((
                "op-noise", "catalog", "record-noise",
                "cn_ccgp_local_open_tenders", "buyer_signal",
                "某医院屋面防水工程竞争性磋商",
                "医院后勤维修项目。", "https://www.ccgp.gov.cn/detail/noise",
                "某医院", 99, 20, 29, 20, 5, "医院采购", "联系采购人",
                '["医院","采购"]', "2026-07-27", now, 90, 90,
                "某医院", 5000000, "CNY", "2026-08-10", "北京",
            ))
            conn.executemany(
                """INSERT INTO business_opportunities
                   (id,source_record_type,source_record_id,source_id,opportunity_type,
                    title,summary,source_url,provider,score,strategic_fit_score,
                    commercial_signal_score,freshness_score,data_readiness_score,
                    rationale,recommended_action,matched_keywords,published_at,
                    generated_at,confidence_score,evidence_completeness,buyer,
                    budget_amount,budget_currency,deadline,region)
                   VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
                rows,
            )
            conn.commit()
        ranking = self.service.query_opportunities(
            dimension="buyer", limit=100,
        )
        self.assertEqual(ranking["total"], 120)
        self.assertEqual(len(ranking["data"]), 100)
        self.assertEqual(len(ranking["dimensions"]), 8)
        self.assertTrue(all("防水工程" not in row["title"] for row in ranking["data"]))
        raw = self.service.query_opportunities(
            dimension="buyer", limit=100, include_raw=True,
        )
        self.assertEqual(raw["total"], 121)
        self.assertTrue(raw["include_raw"])
        semantic = self.service.search_opportunities(
            "找医疗影像数据平台采购项目", use_ai=False, limit=100,
        )
        self.assertGreater(semantic["total"], 0)
        self.assertFalse(semantic["ai"]["used"])

    def test_new_public_catalog_adapters_normalize_records(self):
        samples = [
            (
                "anhui_products",
                {"code": 200, "data": [{"proResourceId": "a1", "proResourceName": "医疗数据产品",
                    "companyName": "供方A", "proResourceDesc": "病例数据", "launchDate": "2026-07-20",
                    "itemPrice": "50", "productTag": "医疗健康,数据类"}]},
                "医疗数据产品",
            ),
            (
                "changchun_products",
                {"object": {"records": [{"id": "c1", "goodsName": "医学数据服务", "traderName": "供方B",
                    "specDescribe": "结构化记录", "salePrice": "30", "unit": "元", "createtime": "2026-07-20"}], "total": 1}},
                "医学数据服务",
            ),
            (
                "zhejiang_products",
                {"code": "SUCCESS", "data": {"list": [{"id": "z1", "name": "前列腺高质量数据集",
                    "providerCompanyName": "供方C", "description": "影像与病理", "displayPrice": "面议",
                    "releaseTime": "2026-07-20", "labelList": [{"name": "高质量数据集专区"}]}], "total": "1"}},
                "前列腺高质量数据集",
            ),
            (
                "fujian_applications",
                [{"contentId": 1, "title": "医疗健康", "detail": "医疗数据应用"}],
                "医疗健康数据应用目录",
            ),
        ]
        for adapter, payload, expected_title in samples:
            source = {
                "source_id": f"test_{adapter}", "name": adapter, "adapter": adapter,
                "url": "https://example.com", "region": "CN", "config": {"category": "数据产品"},
            }
            records = parse_source(source, json.dumps(payload, ensure_ascii=False).encode(), source["url"])
            self.assertEqual(records[0]["title"], expected_title)
            self.assertEqual(records[0]["record_type"], "dataset")

    def test_beijing_market_uses_stable_detail_pages_and_public_detail_fields(self):
        source = {
            "source_id": "exchange_bjidex", "name": "北京国际大数据交易所",
            "adapter": "beijing_products",
            "url": "https://webs.bjidex.com/api/dstp/data-asset-server/dataProduct/deal/list",
            "region": "CN",
            "config": {
                "http_method": "POST", "page_size": 100, "keyword": "前列腺",
                "json_body": {
                    "searchName": "", "pageSize": 100, "pageNum": 1,
                    "productType": "", "industry": None, "dataSourceRating": None, "viewCode": 1,
                },
                "category": "挂牌产品",
            },
        }
        payload = {
            "code": 200,
            "data": {
                "list": [{
                    "id": 6368, "productName": "国药东风总医院住院结构化文本数据集",
                    "productTypeName": "数据集", "productIntroduction": "住院病历结构化数据",
                    "orgName": "国药华中医疗", "industry": "卫生和社会工作",
                    "setracemoneyName": "面议", "dataScale": "287425条",
                }],
                "pageInfo": {"pageNum": 1, "pageSize": 100, "total": 1},
            },
        }
        records = parse_source(source, json.dumps(payload, ensure_ascii=False).encode(), source["url"])
        self.assertEqual(
            records[0]["url"],
            "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail?id=6368",
        )
        request = build_source_request(source, page=3)
        self.assertEqual(request["json_body"]["pageNum"], 3)
        self.assertEqual(request["json_body"]["searchName"], "前列腺")
        detail = {
            "code": 200,
            "data": {
                "id": 6368, "productCode": "PD2026072114425570",
                "orgName": "国药华中医疗", "contacts": "王毅",
                "email": "service@example.com", "phone": "encrypted-value",
                "productStatus": 1, "productExample": "sample.zip",
                "detailedIntroduction": "<p>完整产品详情</p>",
            },
        }
        enrich_beijing_product_record(
            records[0], json.dumps(detail, ensure_ascii=False).encode(),
        )
        self.assertEqual(records[0]["metadata"]["contact_name"], "王毅")
        self.assertEqual(records[0]["metadata"]["contact_email"], "service@example.com")
        self.assertNotIn("contact_phone", records[0]["metadata"])
        self.assertTrue(records[0]["metadata"]["detail_page_verified"])

    def test_zhejiang_product_requires_official_detail_api_and_real_route(self):
        source = {
            "source_id": "exchange_zjdex", "name": "浙江大数据交易中心",
            "adapter": "zhejiang_products",
            "url": "https://ditm.zjdex.com/tsslapi/product/list/guest",
            "region": "CN", "config": {"category": "数据产品"},
        }
        listing = {
            "code": "SUCCESS",
            "data": {"list": [{
                "id": "2003308598350520321",
                "name": "环天水务智慧水务数据集",
                "productType": 6,
                "productTypeName": "人工交付",
                "providerCompanyName": "眉山环天水务有限公司",
            }], "total": "1"},
        }
        record = parse_source(
            source, json.dumps(listing, ensure_ascii=False).encode(), source["url"],
        )[0]
        self.assertEqual(
            record["url"],
            "https://ditm.zjdex.com/data-service/product-details"
            "?id=2003308598350520321&productType=6",
        )
        detail = {
            "code": "SUCCESS",
            "data": {
                "productId": "2003308598350520321",
                "productName": "环天水务智慧水务数据集",
                "productType": 6,
                "productTypeName": "人工交付",
                "companyName": "眉山环天水务有限公司",
                "productDesc": "供水服务全业务流程结构化数据。",
            },
        }
        enrich_zhejiang_product_record(
            record, json.dumps(detail, ensure_ascii=False).encode(),
        )
        self.assertTrue(record["metadata"]["detail_page_verified"])
        self.assertIn("product-details?id=2003308598350520321", record["url"])
        with self.assertRaises(ValueError):
            enrich_zhejiang_product_record(
                record,
                json.dumps({"code": "SUCCESS", "data": {
                    "productId": "wrong-id", "productType": 6,
                }}).encode(),
            )

    def test_beibu_market_supports_full_pagination_and_public_detail(self):
        source = {
            "source_id": "exchange_bbgdex",
            "name": "北部湾大数据交易中心",
            "adapter": "beibu_products",
            "url": "https://www.bbgdex.com:9003/prod-api/td/front/home2/productList",
            "region": "CN",
            "authority": "exchange",
            "config": {
                "page_size": 100,
                "keyword": "",
                "category": "在架产品",
                "exchange_contact_phone": "400-6716-888",
            },
        }
        payload = {
            "code": 200,
            "total": 463,
            "rows": [{
                "id": 3064,
                "goodsName": "安全隐患数据",
                "goodsCode": "G20260701",
                "productCode": "P20260701",
                "productType": 3,
                "supplierName": "广西数据供应方",
                "supplierCode": "SUP001",
                "productIntroduction": "结构化安全隐患记录",
                "price": "0.00",
                "faceFlag": 1,
                "createTime": "2026-07-01 09:00:00",
                "updateTime": "2026-07-20 10:00:00",
                "timeList": [{"days": 365, "price": 5000000, "unit": "元"}],
            }],
        }
        body = json.dumps(payload, ensure_ascii=False).encode()
        record = parse_source(source, body, source["url"])[0]
        self.assertIn("/newDataMall/product/detail/?id=3064", record["url"])
        self.assertIn("套餐原值", record["metadata"]["price"])
        self.assertEqual(record["metadata"]["price_type"], "public_package_raw")
        self.assertEqual(record["metadata"]["price_terms"][0]["price"], 5000000)
        self.assertEqual(record["metadata"]["price_terms"][0]["duration_days"], 365)
        self.assertTrue(record["metadata"]["detail_page_verified"])
        self.assertEqual(pagination_meta(source, body, [record])["total"], 463)
        self.assertIn("pageNum=3", build_source_request(source, page=3)["url"])
        detail = {
            "code": 200,
            "data": {
                "id": 3064,
                "detailIntroduction": "<p>完整公开详情</p>",
                "productInfo": {
                    "id": 5332,
                    "goodsName": "安全隐患数据",
                    "supplierName": "广西数据供应方",
                    "productRegistrationNo": "BBG-2026-001",
                    "recordCount": 10000,
                    "updateTime": "2026-07-21 11:00:00",
                },
            },
        }
        enrich_beibu_product_record(record, json.dumps(detail, ensure_ascii=False).encode())
        self.assertEqual(record["metadata"]["product_registration_no"], "BBG-2026-001")
        self.assertEqual(record["metadata"]["product_registration_id"], 5332)
        self.assertTrue(record["metadata"]["detail_page_verified"])
        row = {**record, "authority": "exchange", "source_id": "exchange_bbgdex"}
        self.assertTrue(is_verified_exchange_listing(row))

    def test_jiangsu_catalog_is_complete_but_login_detail_is_not_overclaimed(self):
        source = {
            "source_id": "exchange_jsdataex",
            "name": "江苏省数据交易所",
            "adapter": "jiangsu_products",
            "url": "https://exchange.jsdataex.com/dc-detail/dc/getAllOnlineDcApiByDataNet",
            "region": "CN",
            "authority": "exchange",
            "config": {
                "http_method": "POST",
                "page_size": 100,
                "json_body": {
                    "pageNo": 1,
                    "pageSize": 100,
                    "categoryNames": "",
                    "displayStatusList": "100,104,105,113",
                },
                "category": "公开产品目录",
            },
        }
        payload = {
            "code": 200,
            "data": {
                "totalCount": 3429,
                "totalPage": 35,
                "pageData": [{
                    "id": "dc-1001",
                    "componentName": "医疗健康高质量数据集",
                    "componentCode": "DC1001",
                    "companyName": "江苏某医疗科技公司",
                    "description": "医疗健康数据",
                    "dataProductClassification": "数据集",
                    "categoryNames": "医疗健康,高质量数据集",
                    "createTime": "2026-07-01 09:00:00",
                    "updateTime": "2026-07-20 10:00:00",
                }],
            },
        }
        body = json.dumps(payload, ensure_ascii=False).encode()
        record = parse_source(source, body, source["url"])[0]
        self.assertIn("productDetail?productId=dc-1001", record["url"])
        self.assertEqual(record["metadata"]["detail_access"], "login_required")
        self.assertFalse(record["metadata"]["detail_page_verified"])
        self.assertEqual(pagination_meta(source, body, [record])["total"], 3429)
        request = build_source_request(source, page=4)
        self.assertEqual(request["json_body"]["pageNo"], 4)
        row = {**record, "authority": "exchange", "source_id": "exchange_jsdataex"}
        self.assertFalse(is_verified_exchange_listing(row))

    def test_hubei_rendered_card_keeps_public_detail_price_and_provider(self):
        source = {
            "source_id": "exchange_hubeidex",
            "name": "湖北省数据流通交易平台",
            "region": "CN",
            "authority": "exchange",
            "config": {"category": "湖北公开产品"},
        }
        card = "\n".join([
            "安全可信",
            "合规高效",
            "汉派中医骨伤诊疗数据集",
            "合规认证",
            "交付方式：下载地址",
            "应用场景：智慧医疗，人工智能",
            "武汉市中医医院",
            "面议",
            "可交易",
        ])
        record = _parse_hubei_rendered_product_link(
            source, card, "/product/detail/2335",
        )
        self.assertEqual(record["title"], "汉派中医骨伤诊疗数据集")
        self.assertEqual(record["provider"], "武汉市中医医院")
        self.assertEqual(
            record["url"], "https://dex.hubei-data.com/product/detail/2335",
        )
        self.assertTrue(record["metadata"]["detail_page_verified"])
        self.assertEqual(record["metadata"]["price"], "面议")
        row = {**record, "authority": "exchange", "source_id": "exchange_hubeidex"}
        self.assertTrue(is_verified_exchange_listing(row))

    def test_snsldata_structured_row_uses_official_product_detail_route(self):
        source = {
            "source_id": "exchange_snsldata",
            "name": "陕西丝路数据交易平台",
            "region": "CN",
            "authority": "exchange",
            "config": {"category": "陕西丝路数据交易产品"},
        }
        record = _parse_snsldata_vue_product(source, {
            "productId": 1075,
            "productNickName": "AI Agent智能体开发平台",
            "productDescription": "提供公开挂牌的数据智能服务。",
            "tradingOrganizationName": "陕西农帮手人工智能科技有限公司",
            "classificationName": "数据产品",
            "productTypeName": "数据服务",
            "deliveryTypeName": "API",
            "sceneTypes": [{"sceneName": "人工智能"}],
            "publishTime": "2026-07-20 10:00:00",
        })
        self.assertEqual(record["external_id"], "1075")
        self.assertEqual(
            record["url"],
            "https://www.snsldata.com/product/detail?id=1075",
        )
        self.assertEqual(
            record["provider"],
            "陕西农帮手人工智能科技有限公司",
        )
        self.assertTrue(record["metadata"]["detail_page_verified"])
        self.assertIn("人工智能", record["tags"])

    def test_coverage_distinguishes_listing_rows_from_unique_products(self):
        now = utc_now()
        with self.service.connect() as conn:
            conn.execute(
                """INSERT INTO intel_source_runs
                   (run_id,source_id,status,started_at,finished_at,items_seen,
                    advertised_total,raw_items_seen,normalized_total,crawl_mode)
                   VALUES ('sns-full','exchange_snsldata','success',?,?,2,3,3,2,'full')""",
                (now, now),
            )
            for external_id in ("101", "102"):
                conn.execute(
                    """INSERT INTO catalog_items
                       (id,source_id,external_id,title,provider,description,url,
                        category,region,language,tags,metadata_json,content_hash,
                        first_seen_at,last_seen_at,captured_at,evidence_score,
                        date_confidence)
                       VALUES (?,'exchange_snsldata',?,?,?,?,
                        ?,'数据产品','CN','zh-CN','[]','{}',?,?,?,?,90,'authoritative')""",
                    (
                        f"sns-{external_id}", external_id, f"产品 {external_id}",
                        "测试供应方", "公开挂牌商品",
                        f"https://www.snsldata.com/product/detail?id={external_id}",
                        f"hash-{external_id}", now, now, now,
                    ),
                )
            conn.commit()
        coverage = self.service.source_coverage_audit()
        item = next(
            row for row in coverage["data"]
            if row["source_id"] == "exchange_snsldata"
        )
        self.assertEqual(item["coverage_state"], "verified")
        self.assertEqual(item["official_listing_rows"], 3)
        self.assertEqual(item["deduplicated_product_total"], 2)
        self.assertEqual(item["duplicate_listing_rows"], 1)
        self.assertEqual(item["claimable_total"], 2)

    def test_hubei_structured_row_preserves_price_terms_without_fake_unit_price(self):
        source = {
            "source_id": "exchange_hubeidex",
            "name": "湖北省数据流通交易平台",
            "region": "CN",
            "authority": "exchange",
            "config": {"category": "湖北公开产品"},
        }
        record = _parse_hubei_vue_product(source, {
            "productId": "1879",
            "productNo": "P-1879",
            "productName": "基于动态计算的人类蛋白质科学高质量数据集V3.0",
            "productDescription": "用于蛋白质科学研究。",
            "productCategoryName": "数据产品",
            "productTypeName": "数据集",
            "tradingOrganizationName": "示例机构",
            "dealPackages": [{"name": "标准套餐", "price": 6000000, "billingType": 2}],
            "sceneTypes": "42",
            "deliveryType": 1,
            "platforms": "湖北省数据流通交易平台",
            "productSellStatus": 2,
        }, {"scene": [{"id": "42", "label": "智慧医疗"}]})
        self.assertEqual(record["external_id"], "1879")
        self.assertEqual(
            record["url"], "https://dex.hubei-data.com/product/detail/1879",
        )
        self.assertEqual(record["metadata"]["price_type"], "public_package_raw")
        self.assertFalse(record["metadata"]["benchmark_eligible"])
        self.assertIn("计价单位待交易所确认", record["metadata"]["price"])
        self.assertIn("智慧医疗", record["tags"])
        verified_row = {
            **record,
            "authority": "exchange",
            "source_id": "exchange_hubeidex",
        }
        self.assertTrue(is_verified_exchange_listing(verified_row))

        unconfirmed = _parse_hubei_vue_product(source, {
            "productId": "2297",
            "productName": "未确认交易状态的数据产品",
            "productSellStatus": 1,
        })
        self.assertEqual(
            unconfirmed["metadata"]["evidence_level"],
            "official_index_listing",
        )
        self.assertFalse(is_verified_exchange_listing({
            **unconfirmed,
            "authority": "exchange",
            "source_id": "exchange_hubeidex",
        }))

    def test_industry_news_feed_filters_topics_and_keeps_source_time_separate(self):
        source = self.service.get_source("cn_data_industry_news")
        relevant = {
            "record_type": "news",
            "external_id": "news-1",
            "title": "公共数据授权运营与数据定价合作落地",
            "summary": "多方建立数据产品定价与合规流通机制。",
            "url": "https://example.com/news-1",
            "publisher": "示例公开来源",
            "region": "CN",
            "language": "zh-CN",
            "topic": "中国数据产业",
            "tags": ["数据定价", "授权运营"],
            "published_at": utc_now(),
            "source_updated_at": None,
            "relevance_score": 80,
            "metadata": {},
        }
        irrelevant = {
            **relevant,
            "external_id": "news-2",
            "title": "某医院医疗设备采购公告",
            "summary": "采购一批医学影像设备。",
            "url": "https://example.com/news-2",
            "tags": [],
        }
        with self.service.connect() as conn:
            self.service._upsert_news(conn, source, relevant)
            self.service._upsert_news(conn, source, irrelevant)
            conn.commit()
        feed = self.service.news_feed(hours=24, limit=12, ai=False)
        self.assertEqual(feed["count"], 1)
        self.assertIn(feed["data"][0]["theme"], {"定价与资产化", "流通与合规"})
        self.assertEqual(feed["data"][0]["publication_status"], "published_time_known")
        self.assertEqual(feed["ai"]["status"], "not_requested")

    def test_html_news_can_infer_configured_official_url_date(self):
        source = {
            "source_id": "test_official_news",
            "name": "官方动态",
            "adapter": "html_links",
            "url": "https://example.gov.cn/list/index.html",
            "region": "CN",
            "config": {
                "keywords": ["数据交易"],
                "publisher": "官方机构",
                "topic": "政策",
                "date_from_url": True,
            },
        }
        html = (
            "<a href='/news/0724/20260724123456789_pc.html'>"
            "数据交易市场建设最新进展</a>"
        )
        record = parse_source(source, html.encode(), source["url"])[0]
        self.assertTrue(record["published_at"].startswith("2026-07-24"))
        self.assertEqual(
            record["metadata"]["date_confidence"],
            "inferred_from_official_url",
        )

    def test_deyang_base64_catalog_is_decoded_and_paginated(self):
        decoded = {
            "data": [{"id": 7, "service_name": "医疗数据服务", "provider": "德阳供方",
                      "type": "医疗健康", "tags": ["病例"], "updated_at": "2026-07-20"}],
            "meta": {"total": 21, "per_page": 10},
        }
        payload = {
            "obfuscated": True, "encoding": "base64-json-v1",
            "payload": base64.b64encode(json.dumps(decoded, ensure_ascii=False).encode()).decode(),
        }
        source = {
            "source_id": "test_deyang", "name": "德阳", "adapter": "deyang_services",
            "url": "https://example.com/api/data-services", "region": "CN",
            "config": {"page_size": 10, "category": "数据服务"},
        }
        records = parse_source(source, json.dumps(payload).encode(), source["url"])
        self.assertEqual(records[0]["title"], "医疗数据服务")
        self.assertIn("page=2", build_source_request(source, page=2)["url"])


if __name__ == "__main__":
    unittest.main()
