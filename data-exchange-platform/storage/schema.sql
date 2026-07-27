-- 中国数据交易所医疗数据集聚合平台数据库Schema
-- 统一字段：每条数据都带交易所、来源URL、采集时间、置信度

CREATE TABLE IF NOT EXISTS exchanges (
    exchange_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    name_en TEXT,
    province TEXT,
    city TEXT,
    website TEXT,
    api_doc_url TEXT,
    status TEXT DEFAULT 'active', -- active, blocked, pending
    note TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    updated_at TEXT DEFAULT (datetime('now', 'localtime'))
);

CREATE TABLE IF NOT EXISTS datasets (
    id TEXT PRIMARY KEY, -- exchange_id:product_id 全局唯一
    exchange_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    title TEXT NOT NULL,
    provider TEXT,
    provider_type TEXT, -- 医院、企业、政府、科研机构等
    category TEXT, -- 行业数据/数据服务/数据API/算法模型/数据报告/数据工具
    subcategory TEXT, -- 医疗细分：影像、病历、检验、基因、药品、器械等
    price_type TEXT, -- fixed(明码标价), negotiable(面议), free(免费), unknown(未知)
    price_value REAL, -- 统一转成人民币元，面议为NULL
    price_unit TEXT, -- 元、万元、元/次、元/年、元/条
    price_raw TEXT, -- 原始价格字符串
    data_count TEXT, -- 数据条数，如 10万~100万条
    data_count_min REAL, -- 数值下限
    data_count_max REAL, -- 数值上限
    storage_size TEXT, -- 存储总量
    update_frequency TEXT, -- 每日/每周/每月/每年/不更新
    release_date TEXT, -- 发布时间
    description TEXT,
    application TEXT, -- 应用领域/场景
    fields TEXT, -- 关键字段(JSON)
    covered_tables TEXT, -- 覆盖的EMR表(JSON)
    blockchain_hash TEXT,
    contact_phone TEXT,
    contact_email TEXT,
    source_url TEXT NOT NULL,
    raw_json TEXT, -- 原始爬取JSON
    captured_at TEXT NOT NULL, -- 采集时间
    confidence TEXT DEFAULT 'medium', -- high(官方API/官网), medium(页面爬取), low(第三方聚合)
    is_medical INTEGER DEFAULT 1, -- 是否医疗相关
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

CREATE INDEX IF NOT EXISTS idx_datasets_exchange ON datasets(exchange_id);
CREATE INDEX IF NOT EXISTS idx_datasets_price_type ON datasets(price_type);
CREATE INDEX IF NOT EXISTS idx_datasets_provider ON datasets(provider);
CREATE INDEX IF NOT EXISTS idx_datasets_subcategory ON datasets(subcategory);
CREATE INDEX IF NOT EXISTS idx_datasets_capture ON datasets(captured_at);
CREATE INDEX IF NOT EXISTS idx_datasets_medical ON datasets(is_medical);
CREATE INDEX IF NOT EXISTS idx_datasets_search ON datasets(title, provider, description);

CREATE TABLE IF NOT EXISTS crawl_logs (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    exchange_id TEXT NOT NULL,
    job_type TEXT, -- list, detail, full
    status TEXT, -- success, partial, failed
    items_count INTEGER DEFAULT 0,
    error_msg TEXT,
    started_at TEXT,
    finished_at TEXT,
    FOREIGN KEY (exchange_id) REFERENCES exchanges(exchange_id)
);

-- 数据集历史记录（用于价格一致性检测）
CREATE TABLE IF NOT EXISTS datasets_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id TEXT NOT NULL,
    exchange_id TEXT NOT NULL,
    product_id TEXT NOT NULL,
    title TEXT,
    price_type TEXT,
    price_value REAL,
    price_raw TEXT,
    data_count TEXT,
    captured_at TEXT,
    FOREIGN KEY (dataset_id) REFERENCES datasets(id)
);

CREATE INDEX IF NOT EXISTS idx_history_dataset ON datasets_history(dataset_id, captured_at);

-- 数据质量评分表
CREATE TABLE IF NOT EXISTS dataset_quality (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    dataset_id TEXT NOT NULL,
    exchange_id TEXT,
    product_id TEXT,
    field_completeness_score REAL DEFAULT 0,
    price_consistency_score REAL DEFAULT 0,
    source_freshness_score REAL DEFAULT 0,
    overall_score REAL DEFAULT 0,
    flags TEXT, -- JSON array of flag strings
    details TEXT, -- JSON object with detailed scores
    scanned_at TEXT DEFAULT (datetime('now', 'localtime')),
    FOREIGN KEY (dataset_id) REFERENCES datasets(id)
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_quality_dataset_unique ON dataset_quality(dataset_id, scanned_at);

CREATE INDEX IF NOT EXISTS idx_quality_overall ON dataset_quality(overall_score);
CREATE INDEX IF NOT EXISTS idx_quality_dataset ON dataset_quality(dataset_id);

-- 异步爬虫任务追踪表
CREATE TABLE IF NOT EXISTS crawl_jobs (
    id TEXT PRIMARY KEY, -- job UUID
    exchange_id TEXT,
    job_type TEXT, -- batch, discover, detail
    status TEXT DEFAULT 'pending', -- pending, running, completed, failed
    total_items INTEGER DEFAULT 0,
    processed_items INTEGER DEFAULT 0,
    failed_items INTEGER DEFAULT 0,
    params TEXT, -- JSON
    result TEXT, -- JSON
    result_json TEXT, -- JSON (兼容旧字段名)
    error_msg TEXT,
    created_at TEXT DEFAULT (datetime('now', 'localtime')),
    started_at TEXT,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_crawl_jobs_status ON crawl_jobs(status);
