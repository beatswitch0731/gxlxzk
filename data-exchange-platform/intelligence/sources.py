"""Curated, configurable sources for the first production collection wave.

The registry intentionally favors public APIs, RSS feeds and official pages.
Additional provincial portals and commercial sources can be added without
changing the collection engine.
"""

from __future__ import annotations

from copy import deepcopy


EXCHANGE_ALIASES = {
    "shanghai": "shdexc",
    "chinadep": "shdexc",
    "bjidex_detail": "bjidex",
}


# Official, publicly disclosed exchange contact channels.  These are fallback
# business-matching channels, not product-seller direct lines.  A channel is
# added only after the exchange's own website has been checked.
VERIFIED_EXCHANGE_CONTACTS = {
    "tjbde": {
        "exchange_contact_name": "北方大数据交易中心",
        "exchange_contact_channels": [
            {"type": "phone", "label": "业务电话", "value": "022-86558399"},
            {"type": "email", "label": "合作邮箱", "value": "cooperation@datadmz.com"},
        ],
        "exchange_contact_source_url": "https://www.datadmz.com/gywm/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "hdjs": {
        "exchange_contact_name": "盐城市大数据集团（华东江苏运营主体）",
        "exchange_contact_channels": [
            {"type": "phone", "label": "运营主体总机", "value": "0515-68559693"},
        ],
        "exchange_contact_source_url": "https://www.ycdatagroup.cn/",
        "exchange_contact_verified_at": "2026-07-26",
        "exchange_contact_note": "运营主体公开总机，不是挂牌商品卖家直线。",
    },
    "sddep": {
        "exchange_contact_name": "山东数据交易有限公司",
        "exchange_contact_channels": [
            {"type": "phone", "label": "公司电话", "value": "0531-81172557"},
            {"type": "email", "label": "服务邮箱", "value": "service@sddep.com"},
        ],
        "exchange_contact_source_url": "https://www.sddep.com/companyProfile",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "gde_guangzhou": {
        "exchange_contact_name": "广州数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "业务电话", "value": "020-36660930"},
            {"type": "email", "label": "服务邮箱", "value": "service@cantonde.com"},
        ],
        "exchange_contact_source_url": "https://www.cantonde.com/home.html#/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "dyde": {
        "exchange_contact_name": "德阳数据交易平台",
        "exchange_contact_channels": [
            {"type": "phone", "label": "业务电话", "value": "0838-6185527"},
            {"type": "email", "label": "业务邮箱", "value": "sjjy@ddidg.com"},
        ],
        "exchange_contact_source_url": "https://www.dysdsj.com/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "zjdex": {
        "exchange_contact_name": "浙江大数据交易中心",
        "exchange_contact_channels": [
            {"type": "phone", "label": "服务电话（工作日 9:00-17:30）", "value": "0571-56132050"},
        ],
        "exchange_contact_source_url": "https://ditm.zjdex.com/home",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "szdex": {
        "exchange_contact_name": "深圳数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "服务电话", "value": "0755-88999757"},
            {"type": "email", "label": "服务邮箱", "value": "service@szdex.com"},
        ],
        "exchange_contact_source_url": "https://www.szdex.com/portal/home",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "hunandex": {
        "exchange_contact_name": "湖南大数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "服务电话", "value": "0731-81888358"},
        ],
        "exchange_contact_source_url": "https://www.hunandex.com/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "cqde": {
        "exchange_contact_name": "重庆数字资源集团（西部数据交易运营主体）",
        "exchange_contact_channels": [
            {"type": "phone", "label": "运营主体总机", "value": "023-67725668"},
        ],
        "exchange_contact_source_url": "https://www.bigdatacq.com/projects.html",
        "exchange_contact_verified_at": "2026-07-26",
        "exchange_contact_note": "运营主体公开总机，不是挂牌商品卖家直线。",
    },
    "zzbdex": {
        "exchange_contact_name": "郑州数据交易中心",
        "exchange_contact_channels": [
            {"type": "phone", "label": "服务电话", "value": "0371-68212166"},
            {"type": "email", "label": "服务邮箱", "value": "service@zzbdex.com"},
        ],
        "exchange_contact_source_url": "https://market.zzbdex.com/trade/product",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "ccde": {
        "exchange_contact_name": "长春数智云",
        "exchange_contact_channels": [
            {"type": "phone", "label": "业务电话", "value": "0431-88779008"},
            {"type": "email", "label": "市场合作邮箱", "value": "ccdn@neadt.com"},
        ],
        "exchange_contact_source_url": "https://www.dbdatacloud.com/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "snsldata": {
        "exchange_contact_name": "陕西丝路数据交易平台",
        "exchange_contact_channels": [
            {"type": "phone", "label": "服务电话", "value": "029-38038104"},
            {"type": "email", "label": "服务邮箱", "value": "snsldata@snbigdata.cn"},
        ],
        "exchange_contact_source_url": "https://www.snsldata.com/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "shdexc": {
        "exchange_contact_name": "上海数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "咨询电话", "value": "021-50872568"},
            {"type": "email", "label": "咨询邮箱", "value": "zixun@chinadep.com"},
        ],
        "exchange_contact_source_url": "https://www.chinadep.com/about",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "bjidex": {
        "exchange_contact_name": "北京国际大数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "数据交易业务咨询", "value": "010-56081022"},
            {"type": "phone", "label": "平台客服", "value": "010-56081018"},
            {"type": "email", "label": "服务邮箱", "value": "service@mail.bjidex.com"},
        ],
        "exchange_contact_source_url": "https://www.bjidex.com/platform/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "bbgdex": {
        "exchange_contact_name": "北部湾大数据交易中心",
        "exchange_contact_channels": [
            {"type": "phone", "label": "客服热线", "value": "400-6716-888"},
            {"type": "email", "label": "客服邮箱", "value": "kf1001@caih.com"},
        ],
        "exchange_contact_source_url": "https://www.bbgdex.com/aboutus/contact",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "jsdataex": {
        "exchange_contact_name": "江苏省数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "客服电话", "value": "025-66780092"},
            {"type": "email", "label": "服务邮箱", "value": "service@jsdataex.com"},
        ],
        "exchange_contact_source_url": "https://www.jsdataex.com/index.html",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "hzdex": {
        "exchange_contact_name": "杭州数据交易所",
        "exchange_contact_channels": [
            {"type": "phone", "label": "业务合作", "value": "0571-87918692"},
            {"type": "phone", "label": "客户服务", "value": "0571-87918713"},
            {"type": "email", "label": "服务邮箱", "value": "hss@hzfi.cn"},
        ],
        "exchange_contact_source_url": "https://mall.hzdex.cn/",
        "exchange_contact_verified_at": "2026-07-26",
    },
    "hubeidex": {
        "exchange_contact_name": "湖北省数据流通交易平台",
        "exchange_contact_channels": [
            {"type": "phone", "label": "产品页平台咨询", "value": "13554191898"},
        ],
        "exchange_contact_source_url": "https://dex.hubei-data.com/product/detail/2335",
        "exchange_contact_verified_at": "2026-07-26",
        "exchange_contact_note": "已在两个不同供应方的官方产品详情页交叉核验；该号码为平台咨询，不是卖家直线。",
    },
}


# Exact-name provider directory.  These are corporate/institutional public
# channels, never product-owner direct lines.  Fuzzy company-name matching is
# deliberately avoided so a similarly named supplier cannot inherit a number.
VERIFIED_PROVIDER_CONTACTS = [
    {
        "provider_key": "杭州市第一人民医院",
        "provider_name": "杭州市第一人民医院",
        "website_url": "https://www.hz-hospital.com/",
        "contact_name": "医院公开总机",
        "contact_phone": "0571-56005600",
        "contact_email": "",
        "contact_label": "机构公开总机（非商品负责人）",
        "evidence_url": "https://www.hz-hospital.com/",
        "verified_at": "2026-07-26",
    },
    {
        "provider_key": "浙江大学医学院附属邵逸夫医院",
        "provider_name": "浙江大学医学院附属邵逸夫医院",
        "website_url": "https://www.srrsh.com/abouts",
        "contact_name": "医院公开总机",
        "contact_phone": "0571-86090073",
        "contact_email": "",
        "contact_label": "机构公开总机（非商品负责人）",
        "evidence_url": "https://www.srrsh.com/abouts",
        "verified_at": "2026-07-26",
    },
]


CORE_SOURCE_OVERRIDES = {
    "qddata": {
        "name": "青岛市公共数据运营平台（数据流通入口）",
        "adapter": "portal_monitor",
        "url": "https://www.qddataops.com/",
        "config": {
            "referer": "https://www.qddataops.com/",
            "category": "青岛公共数据产品",
            "collection_mode": "portal_monitor",
            "quality_note": "旧版只得到无标题占位记录，已暂停结构化入库，等待公开详情接口。",
        },
    },
    "bbgdex": {
        "adapter": "beibu_products",
        "url": "https://www.bbgdex.com:9003/prod-api/td/front/home2/productList",
        "config": {
            "keyword": "",
            "page_size": 500,
            "max_pages": 10,
            "incremental_pages": 2,
            "full_sync_days": 7,
            "detail_limit": 50,
            "full_detail_limit": 500,
            "detail_api": "https://www.bbgdex.com:9003/prod-api/td/front/home2/getDetail?id={product_id}",
            "referer": "https://www.bbgdex.com:9003/newDataMall/product",
            "category": "北部湾大数据交易中心在架产品",
            "collection_mode": "official_public_api",
            "exchange_contact_phone": "400-6716-888",
            "exchange_contact_email": "kf1001@caih.com",
        },
    },
    "jsdataex": {
        "adapter": "jiangsu_products",
        "url": "https://exchange.jsdataex.com/dc-detail/dc/getAllOnlineDcApiByDataNet",
        "config": {
            "http_method": "POST",
            "json_body": {
                "pageNo": 1,
                "pageSize": 500,
                "categoryNames": "",
                "dataProductClassification": "",
                "productFrom": None,
                "displayStatusList": "100,104,105,113",
                "zoneNames": [],
            },
            "keyword": "",
            "page_size": 100,
            "max_pages": 50,
            "incremental_pages": 2,
            "full_sync_days": 7,
            "referer": "https://exchange.jsdataex.com/trade-home/#/project/tradingMarket/dataProducts",
            "category": "江苏省数据交易所公开产品目录",
            "collection_mode": "official_public_index_api",
            "exchange_contact_phone": "025-66780092",
            "exchange_contact_email": "service@jsdataex.com",
        },
    },
    "hubeidex": {
        "adapter": "browser_catalog",
        "url": "https://dex.hubei-data.com/product/list",
        "config": {
            "keyword": "",
            "page_size": 100,
            "max_pages": 30,
            "incremental_pages": 2,
            "full_sync_days": 7,
            "card_selector": "a[href^='/product/detail/']",
            "rendered_parser": "hubei_vue_products",
            "wait_timeout_ms": 60000,
            "category": "湖北省数据流通交易平台公开产品",
            "collection_mode": "official_frontend_structured_catalog",
        },
    },
    "bjidex": {
        "adapter": "beijing_products",
        "url": "https://webs.bjidex.com/api/dstp/data-asset-server/dataProduct/deal/list",
        "config": {
            "http_method": "POST",
            "json_body": {
                "searchName": "", "productType": "", "industry": None,
                "dataSourceRating": None, "viewCode": 1, "pageSize": 100, "pageNum": 1,
            },
            "keyword": "", "page_size": 100, "max_pages": 100,
            "incremental_pages": 2, "full_sync_days": 7, "detail_limit": 20,
            "detail_api": "https://webs.bjidex.com/api/dstp/data-asset-server/dataProduct/deal/info/{product_id}",
            "referer": "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket",
            "category": "北京国际大数据交易所挂牌产品",
            "collection_mode": "official_public_api",
        },
    },
    "anhuide": {
        "adapter": "anhui_products",
        "url": "https://www.ahdexc.com/api/zone-service/home/queryProduct",
        "config": {
            "http_method": "POST", "json_body": {"pageNum": 1, "pageSize": 100}, "keyword": "",
            "category": "安徽数据交易产品", "collection_mode": "official_public_api",
        },
    },
    "ccde": {
        "adapter": "changchun_products",
        "url": "https://www.dbdatacloud.com/api/goodsInfo/pageList",
        "config": {
            "http_method": "POST", "json_body": {"showFlag": "1", "page": {"size": 100, "current": 1}}, "keyword": "",
            "page_size": 100, "max_pages": 50, "incremental_pages": 2, "full_sync_days": 7,
            "referer": "https://www.dbdatacloud.com/", "category": "长春数智云商品",
            "collection_mode": "official_public_api",
        },
    },
    "cqde": {
        "adapter": "official_exchange_links",
        "url": "https://www.bigdatacq.com/projects.html",
        "config": {
            "category": "西部数据交易业务目录", "keyword": "",
            "keywords": ["数据", "交易", "产品", "服务", "模型", "汽车", "金融"],
            "publisher": "西部数据交易中心",
            "collection_mode": "official_public_catalog",
        },
    },
    "dyde": {
        "adapter": "deyang_services",
        "url": "https://sjgw.sczyzx.cn/api/data-services",
        "config": {
            "page_size": 10, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7, "keyword": "",
            "referer": "http://www.dysdsj.com/", "category": "德阳数据服务",
            "collection_mode": "official_public_api",
        },
    },
    "fjbde": {
        "adapter": "fujian_applications",
        "url": "https://www.fjbdex.com/homePage/innovateApplication.do?classId=11051",
        "config": {
            "http_method": "POST", "json_body": {"classId": 11051}, "keyword": "",
            "referer": "https://www.fjbdex.com/", "category": "福建数据交易行业目录",
            "collection_mode": "official_public_catalog",
        },
    },
    "hdjs": {
        "adapter": "official_exchange_links",
        "url": "https://www.ycdatagroup.cn/index.html",
        "config": {
            "category": "华东江苏数据产品业务信号", "keyword": "",
            "keywords": ["数据产品", "数据交易", "挂牌", "数据资产", "公共数据"],
            "publisher": "盐城市大数据集团 / 华东江苏大数据交易中心",
            "collection_mode": "official_parent_company_signals",
        },
    },
    "snsldata": {
        "adapter": "browser_catalog",
        "url": "https://www.snsldata.com/product/list?productClassificationId=1",
        "config": {
            "page_size": 100, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7, "keyword": "",
            "category": "陕西丝路数据交易产品", "collection_mode": "official_browser_rendered_catalog",
            "card_selector": ".list-item-wrapper",
            "rendered_parser": "snsldata_vue_products",
            "official_count_scope": "官网挂牌列表行数；平台按 productId 去重为独立商品数",
        },
    },
    "zjdex": {
        "adapter": "zhejiang_products",
        "url": "https://ditm.zjdex.com/tsslapi/product/list/guest",
        "config": {
            "http_method": "POST",
            "json_body": {"orderQueryKey": "new_query_key", "pageSize": 100, "pageNum": 1, "regionLabelId": "", "subLabelId": None, "productType": []},
            "keyword": "",
            "page_size": 100, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7,
            "referer": "https://ditm.zjdex.com/high-quality-dataset-zone/index",
            "detail_api": "https://ditm.zjdex.com/tsslapi/open/product/detail/guest",
            "detail_url_template": "https://ditm.zjdex.com/data-service/product-details?id={product_id}&productType={product_type}",
            "detail_validation_limit": 100,
            "category": "浙江数据交易产品", "collection_mode": "official_public_api",
        },
    },
    "shdexc": {
        "adapter": "chinadep_products",
        "url": "https://nidts.chinadep.com/dex-api/dex-es/query/all/search",
        "config": {
            "keyword": "医疗",
            # niDts currently accepts 500 rows in one official API response.
            # Keeping this source on one page avoids page-boundary drift while
            # products are being added during a crawl.
            "page_size": 500,
            "max_pages": 100,
            "incremental_pages": 3,
            "full_sync_days": 7,
            "http_method": "POST",
            "referer": "https://nidts.chinadep.com/trading-market/product",
            "json_body": {
                "pageNum": 1,
                "pageSize": 500,
                "operationSubject": "上海数据交易所",
                "dataType": "",
                "serviceType": "",
                "zone": "",
                "sectorName": "",
                "aiTag": "",
                "search": "医疗",
            },
            "category": "上海数据交易所医疗数据产品",
            "collection_mode": "official_public_api",
            "official_count_scope": "上海数据交易所 + 搜索词医疗",
            "prune_missing_on_full": True,
        },
    },
    "hzdex": {
        "adapter": "hangzhou_mall",
        "url": "https://mall.hzdex.cn/api/item/mall/search",
        "config": {"keyword": "医疗", "page_size": 100, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7, "category": "医疗数据产品"},
    },
    "sddep": {
        "adapter": "shandong_registry",
        "url": "https://zcdj.sddep.com/sjdj",
        "config": {"category": "数据登记产品"},
    },
    "szdex": {
        "adapter": "shenzhen_registry",
        "url": "https://datareg.szdex.com/dregister/v1.0/firstRegister/registerCatalog",
        "config": {
            "http_method": "POST", "json_body": {"pageNo": 1, "pageSize": 100, "keyword": "医疗"}, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7,
            "referer": "https://datareg.szdex.com/trade-regportal/", "category": "医疗数据产权登记",
        },
    },
    "gde_guangzhou": {
        "adapter": "guangzhou_products",
        "url": "https://www.cantonde.com/si/sjjy/list",
        "config": {
            "http_method": "POST",
            "json_body": {"NAME": "医疗", "SORT": 0, "pageNo": 1, "pageSize": 100, "SSZQ": "5", "ISSW": 2}, "max_pages": 100, "incremental_pages": 2, "full_sync_days": 7,
            "referer": "https://www.cantonde.com/home.html#/list", "category": "医疗数据产品",
        },
    },
}


DEFAULT_SOURCES = [
    {
        "source_id": "cn_modelscope_medical",
        "name": "魔搭社区·医疗数据集",
        "kind": "dataset",
        "scope": "china",
        "region": "CN",
        "adapter": "modelscope",
        "url": "https://modelscope.cn/openapi/v1/datasets",
        "interval_minutes": 120,
        "freshness_sla_minutes": 360,
        "zero_result_policy": "alert",
        "authority": "platform",
        "config": {"search": "医疗", "limit": 50, "category": "AI/医疗数据集"},
    },
    {
        "source_id": "cn_modelscope_health",
        "name": "魔搭社区·健康与医学数据集",
        "kind": "dataset",
        "scope": "china",
        "region": "CN",
        "adapter": "modelscope",
        "url": "https://modelscope.cn/openapi/v1/datasets",
        "interval_minutes": 180,
        "freshness_sla_minutes": 480,
        "zero_result_policy": "alert",
        "authority": "platform",
        "config": {"search": "medical", "limit": 50, "category": "AI/医学数据集"},
    },
    {
        "source_id": "global_huggingface_medical",
        "name": "Hugging Face·Medical Datasets",
        "kind": "dataset",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "huggingface",
        "url": "https://huggingface.co/api/datasets",
        "interval_minutes": 180,
        "freshness_sla_minutes": 480,
        "zero_result_policy": "alert",
        "authority": "platform",
        "config": {"search": "medical", "limit": 50, "category": "AI/Medical"},
    },
    {
        "source_id": "global_huggingface_chinese_medical",
        "name": "Hugging Face·Chinese Medical Datasets",
        "kind": "dataset",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "huggingface",
        "url": "https://huggingface.co/api/datasets",
        "interval_minutes": 240,
        "freshness_sla_minutes": 720,
        "zero_result_policy": "alert",
        "authority": "platform",
        "config": {"search": "Chinese medical", "limit": 50, "category": "AI/中文医疗"},
    },
    {
        "source_id": "global_data_gov_uk_health",
        "name": "UK National Data Library·Health",
        "kind": "dataset",
        "scope": "global",
        "region": "GB",
        "adapter": "ckan",
        "url": "https://data.gov.uk/api/action/package_search",
        "interval_minutes": 360,
        "freshness_sla_minutes": 1440,
        "zero_result_policy": "alert",
        "authority": "government",
        "config": {"query": "health", "rows": 30, "portal": "https://data.gov.uk", "category": "政府开放数据"},
    },
    {
        "source_id": "global_hdx_health",
        "name": "Humanitarian Data Exchange·Health",
        "kind": "dataset",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "ckan",
        "url": "https://data.humdata.org/api/3/action/package_search",
        "interval_minutes": 360,
        "freshness_sla_minutes": 1440,
        "zero_result_policy": "alert",
        "authority": "international",
        "config": {"query": "health", "rows": 15, "portal": "https://data.humdata.org", "category": "人道与公共卫生"},
    },
    {
        "source_id": "cn_national_dataset_portal",
        "name": "国家数据集管理服务平台",
        "kind": "monitor",
        "scope": "china",
        "region": "CN",
        "adapter": "portal_monitor",
        "url": "https://www.ndsms.cn",
        "interval_minutes": 360,
        "freshness_sla_minutes": 1440,
        "zero_result_policy": "ignore",
        "authority": "government",
        "config": {},
    },
    {
        "source_id": "cn_public_data_registry",
        "name": "国家公共数据资源登记平台",
        "kind": "monitor",
        "scope": "china",
        "region": "CN",
        "adapter": "portal_monitor",
        "url": "https://sjdj.nda.gov.cn",
        "interval_minutes": 360,
        "freshness_sla_minutes": 1440,
        "zero_result_policy": "ignore",
        "authority": "government",
        "config": {},
    },
    {
        "source_id": "cn_data_industry_news",
        "name": "中国数据要素产业新闻",
        "kind": "news",
        "scope": "china",
        "region": "CN",
        "adapter": "rss",
        "url": "https://news.google.com/rss/search",
        "interval_minutes": 60,
        "freshness_sla_minutes": 180,
        "zero_result_policy": "alert",
        "authority": "aggregator",
        "config": {
            "query": (
                "数据交易所 OR 数据交易 OR 数据要素市场 OR 数据产品 OR 数据资产 OR 数据定价 "
                "OR 数据估值 OR 数据入表 OR 数据流通 OR 公共数据授权运营 OR 数据跨境 "
                "OR 可信数据空间 OR 隐私计算 OR 高质量数据集 OR 训练数据 OR 合成数据 OR 数据标注"
            ),
            "locale": "zh-CN",
            "country": "CN",
            "ceid": "CN:zh-Hans",
            "topic": "中国数据产业",
            "language": "zh-CN",
            "keywords": [
                "数据交易所", "数据交易", "数据要素市场", "数据产品", "数据资产", "数据定价",
                "数据估值", "数据入表", "数据流通", "授权运营", "公共数据", "数据跨境",
                "可信数据空间", "隐私计算", "高质量数据集", "训练数据", "合成数据", "数据标注",
            ],
        },
    },
    {
        "source_id": "global_data_industry_news",
        "name": "全球数据产业新闻",
        "kind": "news",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "rss",
        "url": "https://news.google.com/rss/search",
        "interval_minutes": 60,
        "freshness_sla_minutes": 180,
        "zero_result_policy": "alert",
        "authority": "aggregator",
        "config": {
            "query": (
                "\"data marketplace\" OR \"data exchange\" OR \"data valuation\" OR \"data monetization\" "
                "OR \"data licensing\" OR \"data clean room\" OR \"trusted data space\" "
                "OR \"privacy-enhancing technology\" OR \"training data\" OR \"synthetic data\""
            ),
            "locale": "en-US",
            "country": "US",
            "ceid": "US:en",
            "topic": "全球数据产业",
            "language": "en",
            "keywords": [
                "data marketplace", "data exchange", "data valuation", "data monetization",
                "data licensing", "data clean room", "trusted data space", "privacy-enhancing",
                "training data", "synthetic data", "health data", "dataset",
            ],
        },
    },
    {
        "source_id": "global_gdelt_health_data",
        "name": "GDELT·全球医疗数据产业",
        "kind": "news",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "gdelt",
        "url": "https://api.gdeltproject.org/api/v2/doc/doc",
        "interval_minutes": 60,
        "freshness_sla_minutes": 180,
        "zero_result_policy": "alert",
        "authority": "aggregator",
        "config": {
            "query": (
                "(\"health data\" OR \"medical dataset\" OR \"data marketplace\" OR \"data exchange\" "
                "OR \"data valuation\" OR \"data clean room\" OR \"trusted data space\" "
                "OR \"training data\" OR \"synthetic data\")"
            ),
            "timespan": "3d",
            "max_records": 75,
            "topic": "全球医疗数据",
            "language": "multi",
            "keywords": [
                "health data", "medical dataset", "data marketplace", "data exchange",
                "data valuation", "data clean room", "trusted data", "training data",
                "synthetic data", "privacy", "AI",
            ],
        },
    },
    {
        "source_id": "cn_nda_official_news",
        "name": "国家数据局·官方动态",
        "kind": "news",
        "scope": "china",
        "region": "CN",
        "adapter": "html_links",
        "url": "https://www.nda.gov.cn/sjj/swdt/list/index_pc_1.html",
        "interval_minutes": 120,
        "freshness_sla_minutes": 360,
        "zero_result_policy": "alert",
        "authority": "government",
        "config": {
            "topic": "政策与监管",
            "language": "zh-CN",
            "keywords": ["数据", "数据集", "数据要素", "数据资源", "可信数据空间", "人工智能"],
            "publisher": "国家数据局",
            "date_from_url": True,
        },
    },
    {
        "source_id": "global_who_news",
        "name": "WHO·全球卫生动态",
        "kind": "news",
        "scope": "global",
        "region": "GLOBAL",
        "adapter": "html_links",
        "url": "https://www.who.int/news-room",
        "interval_minutes": 120,
        "freshness_sla_minutes": 360,
        "zero_result_policy": "warn",
        "authority": "international",
        "config": {
            "topic": "全球卫生",
            "language": "en",
            "keywords": ["data", "digital", "AI", "health", "research", "guideline", "report"],
            "publisher": "World Health Organization",
            "min_title_length": 20,
        },
    },
]


PROCUREMENT_SOURCES = [
    {
        "source_id": "cn_ccgp_local_open_tenders", "name": "中国政府采购网·地方公开招标（医疗数字化）",
        "kind": "procurement", "scope": "china", "region": "CN", "adapter": "ccgp_procurement",
        "url": "https://www.ccgp.gov.cn/cggg/dfgg/gkzb/index.htm", "interval_minutes": 60,
        "freshness_sla_minutes": 180, "zero_result_policy": "warn", "authority": "government",
        "config": {"page_size": 20, "max_pages": 30, "incremental_pages": 3, "full_sync_days": 1, "detail_limit": 30, "notice_type": "地方公开招标"},
    },
    {
        "source_id": "cn_ccgp_central_open_tenders", "name": "中国政府采购网·中央公开招标（医疗数字化）",
        "kind": "procurement", "scope": "china", "region": "CN", "adapter": "ccgp_procurement",
        "url": "https://www.ccgp.gov.cn/cggg/zygg/gkzb/index.htm", "interval_minutes": 60,
        "freshness_sla_minutes": 180, "zero_result_policy": "warn", "authority": "government",
        "config": {"page_size": 20, "max_pages": 30, "incremental_pages": 3, "full_sync_days": 1, "detail_limit": 30, "notice_type": "中央公开招标"},
    },
    {
        "source_id": "cn_ccgp_local_consultations", "name": "中国政府采购网·竞争性磋商（医疗数字化）",
        "kind": "procurement", "scope": "china", "region": "CN", "adapter": "ccgp_procurement",
        "url": "https://www.ccgp.gov.cn/cggg/dfgg/jzxcs/index.htm", "interval_minutes": 60,
        "freshness_sla_minutes": 180, "zero_result_policy": "warn", "authority": "government",
        "config": {"page_size": 20, "max_pages": 30, "incremental_pages": 3, "full_sync_days": 1, "detail_limit": 30, "notice_type": "竞争性磋商"},
    },
]


def get_default_sources() -> list[dict]:
    sources = deepcopy(DEFAULT_SOURCES + PROCUREMENT_SOURCES)
    # Reuse every maintainable exchange adapter as a first-class monitored
    # source. Unavailable bytecode-only stubs are deliberately excluded.
    try:
        from scraper import SCRAPER_REGISTRY
        from scraper.exchanges import EXCHANGES

        for exchange_id in sorted(EXCHANGES):
            if exchange_id in EXCHANGE_ALIASES:
                continue
            config = EXCHANGES.get(exchange_id, {})
            has_scraper = exchange_id in SCRAPER_REGISTRY
            source = {
                "source_id": f"exchange_{exchange_id}",
                "name": config.get("name") or f"数据交易来源 {exchange_id}",
                "kind": "dataset",
                "scope": "china",
                "region": "CN",
                "adapter": "legacy_exchange" if has_scraper else "portal_monitor",
                "url": config.get("list_url") or config.get("website") or "",
                "interval_minutes": 720 if has_scraper else 1440,
                "freshness_sla_minutes": 2160,
                "zero_result_policy": "alert" if has_scraper else "ignore",
                "authority": "exchange",
                "config": {
                    "exchange_id": exchange_id,
                    "keyword": "医疗",
                    "max_pages": 5,
                    "category": "数据交易产品",
                    "collection_mode": "scraper" if has_scraper else "portal_monitor",
                },
            }
            override = CORE_SOURCE_OVERRIDES.get(exchange_id)
            if override:
                source["name"] = override.get("name", source["name"])
                source["adapter"] = override["adapter"]
                source["url"] = override["url"]
                source["interval_minutes"] = 360
                source["freshness_sla_minutes"] = 720
                source["zero_result_policy"] = (
                    "ignore" if override["adapter"] == "portal_monitor" else "alert"
                )
                source["config"].update(override.get("config", {}))
                source["config"].setdefault("collection_mode", "official_public_api")
            source["config"].update(
                deepcopy(VERIFIED_EXCHANGE_CONTACTS.get(exchange_id, {}))
            )
            sources.append(source)
    except Exception:
        pass
    # Older desktop databases already carried this Qingdao code, while fresh
    # installs did not because the legacy scraper registry omitted its public
    # platform metadata. Keep the source registry identical in both cases.
    if not any(source["source_id"] == "exchange_qddata" for source in sources):
        override = CORE_SOURCE_OVERRIDES["qddata"]
        sources.append({
            "source_id": "exchange_qddata",
            "name": override["name"],
            "kind": "dataset",
            "scope": "china",
            "region": "CN",
            "adapter": override["adapter"],
            "url": override["url"],
            "interval_minutes": 720,
            "freshness_sla_minutes": 2160,
            "zero_result_policy": "ignore",
            "authority": "exchange",
            "config": {
                "exchange_id": "qddata",
                "keyword": "医疗",
                "max_pages": 5,
                **deepcopy(override["config"]),
            },
        })
    return sources
