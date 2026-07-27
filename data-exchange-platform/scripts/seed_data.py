"""种子数据：把已确认公开的医疗数据集写入数据库，保证平台立即可用"""
import os
import sqlite3
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from storage.init_db import init_db, DB_PATH
from scraper.base import parse_price, parse_data_count, normalize_medical_subcategory


def seed():
    init_db()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    # 已确认的真实数据（来自官方/权威报道/交易所页面）
    seed_items = [
        # 杭州数据交易所
        ("hzdex", "HZIDEC01200192048", "蔡秀军教授\"AI分身\"之肝癌全景多模态高质量数据集", "浙江大学医学院附属邵逸夫医院", "数据集", "面议", "", "10万~100万条", "0.003TB", "每日更新", "2026-01-30", "涵盖肝癌诊疗相关的影像检查记录、诊断信息、临床文书及随访等全景多模态数据。", "https://mall.hzdex.cn/data-exchange/111601200192048"),
        ("hzdex", "117602800183025", "2014年至2018年医学影像四肢关节CT数据集", "杭州联众医疗科技股份有限公司", "数据集", "面议", "", "", "", "", "", "四肢关节CT数据集，可用于人工智能训练。", "https://mall.hzdex.cn/data-exchange/117602800183025"),
        ("hzdex", "hzdex_medical_quality", "医疗质量管理与控制指标监测服务", "熙牛医疗科技（浙江）有限公司", "数据服务", "面议", "", "", "", "", "", "面向医疗质量管理与安全管控场景，基于国家医疗质量控制标准构建统一数据指标体系。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_data_desens", "医疗数据脱敏", "国盛君安（杭州）医疗科技有限公司", "数据服务", "面议", "", "", "", "", "", "提供医疗数据脱敏、匿名化或去标识化服务。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_data_standard", "医疗数据标准化", "国盛君安（杭州）医疗科技有限公司", "数据服务", "面议", "", "", "", "", "", "对不同医院、不同标准的医疗数据进行统一标准化处理。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_data_clean", "医疗数据清洗", "国盛君安（杭州）医疗科技有限公司", "数据服务", "面议", "", "", "", "", "", "医疗数据清洗有利于提高数据质量、确保一致性、增强可用性和保护隐私。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_text_label", "医疗病历文本数据标注", "国盛君安（杭州）医疗科技有限公司", "数据服务", "面议", "", "", "", "", "", "通过对电子病历的标注使数据更加结构化和规范化。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_governance", "医疗健康全域数据治理", "熙牛医疗科技（浙江）有限公司", "数据服务", "面议", "", "", "", "", "", "面向医院全场景数据资产建设，通过统一标准、治理体系与智能化工具实现数据全流程可控。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_datacenter", "医疗健康数据中台", "熙牛医疗科技（浙江）有限公司", "数据服务", "面议", "", "", "", "", "", "通过数据资产化实现全院数据统一管理。", "https://mall.hzdex.cn/data-exchange"),
        ("hzdex", "hzdex_accident", "医疗机构重大事故隐患判定数据集", "四川源汇工程咨询有限公司", "数据集", "面议", "", "", "", "", "", "用于医疗机构重大事故隐患判定数字化产品。", "https://mall.hzdex.cn/data-exchange"),

        # 北京国际大数据交易所
        ("bjidex", "bjidex_bj_north_hospital", "国药北方医院基于胸腹部疾病的多模态全病程数据集", "国药北方医院", "数据集", "面议", "", "", "", "", "", "胸腹部疾病多模态全病程数据集。", "https://www.bjidex.com/platform"),
        ("bjidex", "bjidex_xuanwu", "颈动脉支架手术数据集", "首都医科大学宣武医院", "数据集", "面议", "", "", "", "", "", "北京市首笔公立医院数据交易，包含匿名化、清洗后的颈动脉支架手术数据。", "https://www.bjidex.com/platform"),
        ("bjidex", "bjidex_changgeng", "原发性肝癌钇90治疗回顾性数据集", "清华大学附属北京清华长庚医院", "数据集", "面议", "", "", "", "", "", "北京市单例医疗数据资产交易纪录。", "https://www.bjidex.com/platform"),
        ("bjidex", "bjidex_chest_ct", "CT胸部病变标注数据", "北京一脉阳光医学信息技术有限公司", "数据集", "面议", "", "", "", "", "", "患者授权、去标识化后的CT胸部影像标注数据集。", "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail?id=5549"),
        ("bjidex", "bjidex_level2_hospital", "二级医疗机构信息", "北京医百科技有限公司", "数据集", "面议", "", "", "", "", "", "全国二级医疗机构详细信息，包括机构名称、等级、省市区、业务情况等。", "https://webs.bjidex.com/sys-bsc-home/#/bscConsole/tradingMarket/detail?id=4167"),

        # 上海数据交易所
        ("shdexc", "shdexc_head_neck", "头颈部肿瘤肠道菌群数据", "上海芯超数据科技有限公司", "数据集", "面议", "", "", "", "", "", "整合头颈部肿瘤患者肠道菌群数据，涵盖微生物组成、丰度分布及多样性等。", "https://dtxp.chinadep.com/home/index/productDetail?id=9329&fitId=10006235"),
        ("shdexc", "shdexc_target_drug", "靶向药物数据", "上海芯超数据科技有限公司", "数据集", "面议", "", "", "", "", "", "整合已上市、临床试验阶段及在研靶向药物信息，包括药物靶点、作用机制、适应症等。", "https://dtxp.chinadep.com/home/index/productDetail?id=9328&fitId=10006236"),
        ("shdexc", "shdexc_pharmacogenomics", "药物遗传学数据", "上海芯超数据科技有限公司", "数据集", "面议", "", "", "", "", "", "整合遗传变异对药物代谢、转运、靶点及药物反应的影响信息。", "https://dtxp.chinadep.com/home/index/productDetail?id=9322&fitId=10006232"),
        ("shdexc", "shdexc_ymaj", "炎症与牙髓炎的关联与研究大数据分析报告", "许昌市中心医院", "数据报告", "面议", "", "", "", "", "2025-11", "国内首款医企医疗数据产品，完成实际交易，涵盖影像、病理、基因检测与随访数据。", "https://www.cnfin.com/qy-lb/detail/20251126/4340959_1.html"),
        ("shdexc", "shdexc_chest_ct_label", "CT胸部病变标注数据", "北京一脉阳光医学信息技术有限公司", "数据集", "面议", "", "", "", "", "", "一脉阳光首批数据集，CT胸部病变标注数据。", "http://www.jx.xinhuanet.com/20250403/3c4183b29dd44d1588e3e3c9110c165b/c.html"),

        # 深圳数据交易所
        ("szdex", "SZDEX-DP0120240730000001", "进展性及横断面的糖尿病视网膜病变定量化融合数据集", "深圳市罗湖医院集团", "数据集", "面议", "", "", "", "", "", "眼底病变定量化融合数据集，覆盖人口学、生活方式及生化数据。", "https://zhaoshu168.com/list_1/345.html"),
        ("szdex", "SZDEX-DP0120250609000006", "麻醉超声诊断数据集", "深圳华声医疗技术股份有限公司", "数据集", "面议", "", "", "", "", "", "面向麻醉临床及科研的标准化超声图像数据集。", "https://zhaoshu168.com/list_1/361.html"),
        ("szdex", "szdex_tumor_db", "肿瘤综合数据库", "华大基因", "数据集", "面议", "", "", "", "", "", "遗传性肿瘤变异知识库、肿瘤体细胞变异与用药知识库。", "https://www.sznews.com/news/content/2025-06/11/content_31595958.htm"),
        ("szdex", "szdex_shenzhen_renmin", "深圳市人民医院十年临床数据首宗场内交易", "深圳市人民医院", "数据集", "面议", "", "", "", "", "", "深圳市人民医院十年临床数据首宗场内交易。", "https://www.sztv.com.cn/ysz/zx/zw/80564761.shtml"),

        # 山东数据交易中心（有公开成交价锚点）
        ("sddep", "sddep_liver", "山东肝病数据集（1000+例）", "山东·山科智心", "数据集", "30000", "元", "1000+例", "", "", "", "山东省公开成交的肝病数据集，成交价3万元。", "http://www.shandong.gov.cn/art/2026/4/8/art_97560_722250.html"),
        ("sddep", "SDDR2026022700027", "金域医学淋巴瘤精准诊疗模型", "济南金域医学检验实验室有限公司", "数据集", "面议", "", "", "", "", "2026-02-27", "淋巴瘤精准诊疗模型。", "https://www.sddep.com/zscx"),
        ("sddep", "SDDR2026022700026", "金域医学淋巴瘤阳性率分析报告", "济南金域医学检验实验室有限公司", "数据集", "面议", "", "", "", "", "2026-02-27", "淋巴瘤阳性率分析报告。", "https://www.sddep.com/zscx"),
        ("sddep", "SDDR2026031100031", "胸腹部肿瘤多模态数据集", "数巨有谱数据集团有限公司", "数据报告", "面议", "", "", "", "", "2026-03-11", "胸腹部肿瘤多模态数据集。", "https://www.sddep.com/zscx"),
        ("sddep", "SDDR2026022700024", "金域医学碳青霉烯耐药地图", "济南金域医学检验实验室有限公司", "数据集", "面议", "", "", "", "", "2026-02-27", "碳青霉烯耐药地图。", "https://www.sddep.com/zscx"),

        # 福建大数据交易所
        ("fjbde", "fjbdex_minqing", "闽清县总医院3专科专病库数据集", "闽清县总医院", "数据集", "450000", "元", "", "", "", "2026-01", "福建省县域首单医疗数据交易，评估值45万余元，含神经内科、心内科、老年科专病库。", "https://www.mqxww.com/html/35/20260119/696ddc735b9fa.shtml"),

        # 贵阳大数据交易所
        ("gzdex", "gzdex_70_cancer", "70+高质量医疗数据集（肺癌/肝癌等）", "西安佑君医疗信息有限公司", "数据集", "面议", "", "", "", "", "2026-04", "聚焦肺癌、肝癌等高发癌种及多专科疑难重症，来源于西安头部医院真实诊疗场景。", "https://dsjj.guiyang.gov.cn/newsite/xwdt/xyzx/202604/t20260417_90019553.html"),
        ("gzdex", "gzdex_gz_tcm", "CT影像+病理报告+基因数据跨模态数据集", "贵州中医药大学第一附属医院", "数据集", "面议", "", "", "", "", "", "获评2024年度建设高质量数据集综合排名前十。", "https://big5.cri.cn/gate/big5/gz.cri.cn/n/20250627/3a6410d5-4d0b-c1c3-e3a2-5a83b7371ca9.html"),
        ("gzdex", "gzdex_public_health_41", "贵州省公共数据授权运营卫生健康产品41个", "贵州大数据集团等", "数据产品/服务", "面议", "", "", "", "", "2026-06", "覆盖治疗费用明细、门急诊住院病历、慢病患者信息、医保信息、医护人员资质核验等。", "https://m.sohu.com/a/1044565806_122014422"),

        # 海南数据产品超市
        ("hainan", "hainan_breast_cancer", "乳腺癌高质量数据集", "海南省肿瘤医院", "数据集", "面议", "", "", "", "", "2026-04", "海南省肿瘤医院牵头，覆盖乳腺癌诊疗全流程核心数据。", "https://hnszlyy.cn/event/480.html"),
        ("hainan", "hainan_internet_medical", "互联网医疗统计分析数据接口", "海虎（海南）创业孵化器有限公司", "数据API", "面议", "", "", "", "", "2026-03", "基于陕西、湖北两省互联网医院真实问诊处方数据，覆盖诊疗、药品、人群画像。", "http://m.hkwb.net/content/2026-03/03/content_4354577.htm"),
    ]

    now = datetime.now().isoformat()
    rows = []
    for exchange_id, product_id, title, provider, category, price_raw, price_unit, data_count, storage, update_freq, release_date, description, source_url in seed_items:
        price_type, price_value, punit, _ = parse_price(price_raw + (price_unit if price_unit else ""))
        if price_unit and not punit:
            punit = price_unit
        count_text, count_min, count_max = parse_data_count(data_count)
        subcategory = normalize_medical_subcategory(title + " " + description)
        rows.append((
            f"{exchange_id}:{product_id}", exchange_id, product_id, title, provider, "",
            category, subcategory, price_type, price_value, punit, price_raw,
            count_text, count_min, count_max, storage, update_freq, release_date,
            description, "", "", "", "", "", source_url, "", now, "high", 1
        ))

    cur.executemany(
        """INSERT OR REPLACE INTO datasets
        (id, exchange_id, product_id, title, provider, provider_type, category,
        subcategory, price_type, price_value, price_unit, price_raw, data_count,
        data_count_min, data_count_max, storage_size, update_frequency, release_date,
        description, application, fields, blockchain_hash, contact_phone, contact_email,
        source_url, raw_json, captured_at, confidence, is_medical)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        rows,
    )
    conn.commit()
    conn.close()
    print(f"Seeded {len(rows)} real medical datasets into {DB_PATH}")


if __name__ == "__main__":
    seed()
