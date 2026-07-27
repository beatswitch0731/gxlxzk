
-- ============================================
-- 买方需求匹配模块 (buyer-demand-matching)
-- ============================================

-- 买方需求表：存储用户发布的采购/需求信息
CREATE TABLE IF NOT EXISTS buyer_demands (
    id TEXT PRIMARY KEY,                          -- 需求UUID
    title TEXT NOT NULL,                          -- 需求标题
    description TEXT,                             -- 详细描述
    buyer_name TEXT DEFAULT '',                   -- 买方名称
    buyer_contact TEXT DEFAULT '',                -- 联系方式
    data_type TEXT DEFAULT '',                    -- 数据类型: 文本EMR|影像DICOM|病理WSI|超声视频|多模态融合
    subcategory TEXT DEFAULT '',                  -- 细分类型: 影像|病历|检验|基因|药品|器械
    modality TEXT DEFAULT '',                     -- 模态
    specialty TEXT DEFAULT '',                    -- 专科
    target_scenario TEXT DEFAULT '',              -- 应用场景: 药企研发|AI大模型训练|保险精算|科研
    min_price REAL,                               -- 预算下限(元)
    max_price REAL,                               -- 预算上限(元)
    price_unit TEXT DEFAULT '元',                 -- 价格单位
    patient_count INTEGER DEFAULT 0,              -- 患者数量要求
    record_count INTEGER DEFAULT 0,               -- 记录数量要求
    storage_gb REAL DEFAULT 0,                    -- 存储容量要求(GB)
    followup_duration TEXT DEFAULT '',            -- 随访时长要求
    desensitization TEXT DEFAULT '',              -- 脱敏要求: 去标识|匿名化|未脱敏
    annotation TEXT DEFAULT '',                   -- 标注要求: 无|检测框|分割mask|分级标签
    required_fields TEXT,                         -- 必需字段(JSON数组)
    covered_tables TEXT,                          -- 需要覆盖的EMR表(JSON数组)
    exchange_id TEXT DEFAULT '',                  -- 指定交易所(空表示不限)
    status TEXT DEFAULT 'active',                 -- active|matched|closed|expired
    priority INTEGER DEFAULT 3,                   -- 优先级 1-5
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
    expired_at TEXT                               -- 过期时间
);

CREATE INDEX IF NOT EXISTS idx_demands_status ON buyer_demands(status);
CREATE INDEX IF NOT EXISTS idx_demands_subcategory ON buyer_demands(subcategory);
CREATE INDEX IF NOT EXISTS idx_demands_created ON buyer_demands(created_at);

-- 需求匹配结果表：存储匹配引擎的计算结果
CREATE TABLE IF NOT EXISTS demand_matches (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    demand_id TEXT NOT NULL,                      -- 关联需求ID
    dataset_id TEXT NOT NULL,                     -- 关联数据集ID
    match_score REAL DEFAULT 0,                   -- 综合匹配分数 0-100
    keyword_score REAL DEFAULT 0,                 -- 关键词匹配分
    price_score REAL DEFAULT 0,                   -- 价格匹配分
    type_score REAL DEFAULT 0,                    -- 类型匹配分
    field_score REAL DEFAULT 0,                   -- 字段匹配分
    quality_score REAL DEFAULT 0,                 -- 质量匹配分
    match_reasons TEXT,                           -- 匹配原因(JSON数组)
    mismatch_reasons TEXT,                        -- 不匹配原因(JSON数组)
    status TEXT DEFAULT 'pending',                -- pending|viewed|contacted|purchased|rejected
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (demand_id) REFERENCES buyer_demands(id),
    FOREIGN KEY (dataset_id) REFERENCES datasets(id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_matches_unique ON demand_matches(demand_id, dataset_id);
CREATE INDEX IF NOT EXISTS idx_matches_score ON demand_matches(match_score);
CREATE INDEX IF NOT EXISTS idx_matches_demand ON demand_matches(demand_id);
CREATE INDEX IF NOT EXISTS idx_matches_dataset ON demand_matches(dataset_id);
