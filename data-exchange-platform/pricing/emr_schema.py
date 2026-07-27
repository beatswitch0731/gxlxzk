# EMR 9 表字段 Schema（字段完整度自动比对基准）
# 来源：字段单条样例0613.xlsx
# 定价时据此计算"字段完整度"维度得分

EMR_TABLES = {
    "门诊病历": {
        "fields": [
            "就诊号", "患者编号", "就诊时间", "就诊医院", "就诊科室", "就诊医生",
            "性别", "年龄", "主诉", "现病史", "既往史", "过敏史", "月经史",
            "婚育史", "家族史", "个人史", "体格检查", "检查检验/辅助检查",
            "诊断", "医嘱/处理建议/诊疗计划"
        ],
        "weight": 1.0,
    },
    "入院记录": {
        "fields": [
            "文档编号", "就诊号", "患者编号", "入院时间", "性别", "年龄",
            "就诊医院", "就诊科室", "就诊医生", "主诉", "现病史", "既往史",
            "个人史", "过敏史", "月经史", "婚育史", "家族史", "体格检查",
            "专科检查", "检查检验/辅助检查", "入院诊断"
        ],
        "weight": 1.0,
    },
    "病程记录": {
        "fields": [
            "文档编号", "就诊号", "患者编号", "文档记录时间",
            "病例特点", "入院诊断", "诊断依据", "鉴别诊断", "诊疗计划"
        ],
        "weight": 0.8,
    },
    "手术记录": {
        "fields": [
            "文档编号", "就诊号", "患者编号", "手术开始时间", "手术结束时间",
            "术前诊断", "术后诊断", "麻醉方式", "手术名称", "手术经过"
        ],
        "weight": 1.2,  # 手术记录稀缺性更高
    },
    "出院记录": {
        "fields": [
            "文档编号", "就诊号", "患者编号", "入院日期", "出院日期",
            "入院诊断", "出院诊断", "入院情况", "出院情况",
            "诊疗经过", "出院医嘱"
        ],
        "weight": 1.0,
    },
    "检验记录": {
        "fields": [
            "检验报告单号", "就诊号", "患者编号", "检验时间",
            "检验套餐名称", "检验标本", "检验项目中文名称",
            "检验定量结果", "检验定性结果", "检验单位",
            "参考范围", "就诊类型"
        ],
        "weight": 1.5,  # 结构化价值最高：含定量结果+参考范围
    },
    "检查记录": {
        "fields": [
            "报告编号", "就诊号", "患者编号", "检查时间",
            "检查项目名称", "检查类型", "检查部位",
            "检查所见", "检查结论", "就诊类型"
        ],
        "weight": 1.0,
    },
    "药品医嘱": {
        "fields": [
            "医嘱编号", "就诊号", "患者编号", "医嘱开始时间", "医嘱结束时间",
            "医嘱名称", "商品名", "通用名", "频次", "用药途径",
            "药品规格", "单次剂量", "单次剂量单位", "是否长期医嘱",
            "数量", "就诊类型"
        ],
        "weight": 0.9,
    },
    "非药品医嘱": {
        "fields": [
            "就诊编号", "患者编号", "医嘱名称", "就诊类型",
            "医嘱类型", "医嘱开始时间", "医嘱停止时间",
            "医生嘱托", "长期或临时"
        ],
        "weight": 0.6,
    },
}


def check_field_completeness(available_fields: list[str] | None = None,
                             covered_tables: list[str] | None = None,
                             has_lab_quantitative: bool = False) -> dict:
    """
    计算字段完整度得分。

    参数:
        available_fields: 数据集实际包含的字段名列表
        covered_tables: 数据集覆盖的表名列表（如 ["门诊病历", "检验记录"]）
        has_lab_quantitative: 是否包含检验定量结果+参考范围

    返回:
        {
            "score": float,          # 0.6 ~ 1.3
            "covered_tables": list,   # 覆盖的表名
            "coverage_ratio": float,  # 覆盖比例
            "weighted_score": float,  # 加权覆盖分
            "detail": dict,           # 各表明细
        }
    """
    if not covered_tables:
        covered_tables = []

    # 如果提供了字段列表，自动推断覆盖的表
    if available_fields and not covered_tables:
        for table_name, table_info in EMR_TABLES.items():
            overlap = set(available_fields) & set(table_info["fields"])
            if len(overlap) >= len(table_info["fields"]) * 0.5:
                covered_tables.append(table_name)

    total_weight = sum(t["weight"] for t in EMR_TABLES.values())
    covered_weight = sum(EMR_TABLES[t]["weight"] for t in covered_tables if t in EMR_TABLES)
    coverage_ratio = covered_weight / total_weight if total_weight > 0 else 0

    # 基础分：覆盖比例映射到 0.6~1.2 区间
    base_score = 0.6 + coverage_ratio * 0.6

    # 检验定量结果+参考范围加分（最高+0.1）
    if has_lab_quantitative or "检验记录" in covered_tables:
        base_score = min(base_score + 0.1, 1.3)

    # 手术记录加分（稀缺性）
    if "手术记录" in covered_tables:
        base_score = min(base_score + 0.05, 1.3)

    # 钳制到 [0.6, 1.3]
    score = max(0.6, min(1.3, base_score))

    detail = {}
    for table_name in EMR_TABLES:
        in_set = table_name in covered_tables
        field_count = len(EMR_TABLES[table_name]["fields"])
        if available_fields:
            overlap = len(set(available_fields) & set(EMR_TABLES[table_name]["fields"]))
            field_match = overlap / field_count
        else:
            field_match = 1.0 if in_set else 0.0
        detail[table_name] = {
            "covered": in_set,
            "fields_total": field_count,
            "fields_matched": int(field_match * field_count),
            "weight": EMR_TABLES[table_name]["weight"],
        }

    return {
        "score": round(score, 3),
        "covered_tables": covered_tables,
        "coverage_ratio": round(coverage_ratio, 3),
        "weighted_score": round(covered_weight / total_weight, 3) if total_weight > 0 else 0,
        "detail": detail,
    }


if __name__ == "__main__":
    # 测试
    result = check_field_completeness(
        covered_tables=["门诊病历", "检验记录", "出院记录"],
        has_lab_quantitative=True,
    )
    print(f"Score: {result['score']}, Coverage: {result['coverage_ratio']}")
    for table, info in result["detail"].items():
        marker = "✓" if info["covered"] else "✗"
        print(f"  {marker} {table} (w={info['weight']})")
