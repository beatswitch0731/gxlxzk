PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS intel_sources (
    source_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    kind TEXT NOT NULL,
    scope TEXT NOT NULL,
    region TEXT,
    adapter TEXT NOT NULL,
    url TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1,
    interval_minutes INTEGER NOT NULL DEFAULT 360,
    timeout_seconds INTEGER NOT NULL DEFAULT 30,
    freshness_sla_minutes INTEGER NOT NULL DEFAULT 1440,
    zero_result_policy TEXT NOT NULL DEFAULT 'alert',
    authority TEXT NOT NULL DEFAULT 'aggregator',
    config_json TEXT NOT NULL DEFAULT '{}',
    last_run_at TEXT,
    last_success_at TEXT,
    last_item_at TEXT,
    last_status TEXT DEFAULT 'never',
    last_count INTEGER NOT NULL DEFAULT 0,
    last_error TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS intel_source_runs (
    run_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    status TEXT NOT NULL,
    http_status INTEGER,
    started_at TEXT NOT NULL,
    finished_at TEXT,
    duration_ms INTEGER,
    fetched_bytes INTEGER NOT NULL DEFAULT 0,
    items_seen INTEGER NOT NULL DEFAULT 0,
    items_new INTEGER NOT NULL DEFAULT 0,
    items_updated INTEGER NOT NULL DEFAULT 0,
    zero_result INTEGER NOT NULL DEFAULT 0,
    snapshot_id TEXT,
    raw_items_seen INTEGER,
    normalized_total INTEGER,
    error TEXT,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id)
);

CREATE INDEX IF NOT EXISTS idx_intel_runs_source_time
ON intel_source_runs(source_id, started_at DESC);

CREATE TABLE IF NOT EXISTS source_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    run_id TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    file_path TEXT NOT NULL,
    source_url TEXT NOT NULL,
    http_status INTEGER,
    content_type TEXT,
    size_bytes INTEGER NOT NULL,
    fetched_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id),
    FOREIGN KEY (run_id) REFERENCES intel_source_runs(run_id)
);

CREATE INDEX IF NOT EXISTS idx_snapshots_source_time
ON source_snapshots(source_id, fetched_at DESC);

CREATE TABLE IF NOT EXISTS catalog_items (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    provider TEXT,
    description TEXT,
    url TEXT NOT NULL,
    category TEXT,
    region TEXT,
    language TEXT,
    license TEXT,
    tags TEXT NOT NULL DEFAULT '[]',
    published_at TEXT,
    source_updated_at TEXT,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    content_hash TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id),
    UNIQUE(source_id, external_id)
);

CREATE INDEX IF NOT EXISTS idx_catalog_source_time
ON catalog_items(source_id, source_updated_at DESC);
CREATE INDEX IF NOT EXISTS idx_catalog_search
ON catalog_items(title, provider);

CREATE TABLE IF NOT EXISTS news_articles (
    id TEXT PRIMARY KEY,
    source_id TEXT NOT NULL,
    external_id TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    url TEXT NOT NULL,
    publisher TEXT,
    region TEXT,
    language TEXT,
    topic TEXT,
    tags TEXT NOT NULL DEFAULT '[]',
    published_at TEXT,
    source_updated_at TEXT,
    relevance_score REAL NOT NULL DEFAULT 0,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    content_hash TEXT NOT NULL,
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    captured_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id),
    UNIQUE(source_id, external_id)
);

CREATE INDEX IF NOT EXISTS idx_news_source_time
ON news_articles(source_id, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_topic_time
ON news_articles(topic, published_at DESC);
CREATE INDEX IF NOT EXISTS idx_news_search
ON news_articles(title, publisher);

CREATE TABLE IF NOT EXISTS intel_alerts (
    alert_id TEXT PRIMARY KEY,
    source_id TEXT,
    alert_type TEXT NOT NULL,
    severity TEXT NOT NULL,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'open',
    first_seen_at TEXT NOT NULL,
    last_seen_at TEXT NOT NULL,
    resolved_at TEXT,
    context_json TEXT NOT NULL DEFAULT '{}',
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id)
);

CREATE INDEX IF NOT EXISTS idx_alerts_status_time
ON intel_alerts(status, last_seen_at DESC);

CREATE TABLE IF NOT EXISTS business_opportunities (
    id TEXT PRIMARY KEY,
    source_record_type TEXT NOT NULL,
    source_record_id TEXT NOT NULL,
    source_id TEXT NOT NULL,
    opportunity_type TEXT NOT NULL,
    title TEXT NOT NULL,
    summary TEXT,
    source_url TEXT NOT NULL,
    provider TEXT,
    score REAL NOT NULL,
    strategic_fit_score REAL NOT NULL,
    commercial_signal_score REAL NOT NULL,
    freshness_score REAL NOT NULL,
    data_readiness_score REAL NOT NULL,
    rationale TEXT NOT NULL,
    recommended_action TEXT NOT NULL,
    matched_keywords TEXT NOT NULL DEFAULT '[]',
    published_at TEXT,
    generated_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id),
    UNIQUE(source_record_type, source_record_id)
);

CREATE INDEX IF NOT EXISTS idx_opportunities_score
ON business_opportunities(score DESC, generated_at DESC);
CREATE INDEX IF NOT EXISTS idx_opportunities_type_score
ON business_opportunities(opportunity_type, score DESC);

CREATE TABLE IF NOT EXISTS source_crawl_checkpoints (
    source_id TEXT PRIMARY KEY, crawl_mode TEXT NOT NULL DEFAULT 'incremental',
    last_page INTEGER NOT NULL DEFAULT 0, pages_fetched INTEGER NOT NULL DEFAULT 0,
    advertised_total INTEGER, records_seen INTEGER NOT NULL DEFAULT 0,
    last_full_crawl_at TEXT, last_incremental_crawl_at TEXT,
    checkpoint_json TEXT NOT NULL DEFAULT '{}', updated_at TEXT NOT NULL,
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id)
);

CREATE TABLE IF NOT EXISTS service_heartbeats (
    service_name TEXT PRIMARY KEY, process_id INTEGER, status TEXT NOT NULL,
    started_at TEXT NOT NULL, last_seen_at TEXT NOT NULL,
    details_json TEXT NOT NULL DEFAULT '{}'
);

CREATE TABLE IF NOT EXISTS crm_leads (
    lead_id TEXT PRIMARY KEY, opportunity_id TEXT, catalog_item_id TEXT, title TEXT NOT NULL,
    buyer TEXT, provider TEXT, source_url TEXT, source_id TEXT,
    status TEXT NOT NULL DEFAULT 'new', priority TEXT NOT NULL DEFAULT 'medium',
    owner TEXT, contact_name TEXT, contact_phone TEXT, contact_email TEXT,
    budget_amount REAL, budget_currency TEXT NOT NULL DEFAULT 'CNY',
    deadline TEXT, region TEXT, next_action TEXT, next_action_at TEXT,
    notes TEXT, tags_json TEXT NOT NULL DEFAULT '[]',
    created_at TEXT NOT NULL, updated_at TEXT NOT NULL,
    FOREIGN KEY (opportunity_id) REFERENCES business_opportunities(id),
    FOREIGN KEY (catalog_item_id) REFERENCES catalog_items(id),
    FOREIGN KEY (source_id) REFERENCES intel_sources(source_id)
);
CREATE INDEX IF NOT EXISTS idx_crm_leads_status_action ON crm_leads(status, next_action_at, updated_at DESC);
CREATE UNIQUE INDEX IF NOT EXISTS idx_crm_leads_opportunity ON crm_leads(opportunity_id) WHERE opportunity_id IS NOT NULL;

CREATE TABLE IF NOT EXISTS crm_activities (
    activity_id TEXT PRIMARY KEY, lead_id TEXT NOT NULL,
    activity_type TEXT NOT NULL, content TEXT NOT NULL, actor TEXT,
    next_action_at TEXT, created_at TEXT NOT NULL,
    FOREIGN KEY (lead_id) REFERENCES crm_leads(lead_id) ON DELETE CASCADE
);
CREATE INDEX IF NOT EXISTS idx_crm_activities_lead_time ON crm_activities(lead_id, created_at DESC);

CREATE TABLE IF NOT EXISTS provider_contacts (
    provider_key TEXT PRIMARY KEY,
    provider_name TEXT NOT NULL,
    website_url TEXT NOT NULL,
    contact_name TEXT,
    contact_phone TEXT,
    contact_email TEXT,
    contact_label TEXT NOT NULL,
    evidence_url TEXT NOT NULL,
    verification_status TEXT NOT NULL DEFAULT 'verified',
    verified_at TEXT NOT NULL,
    last_checked_at TEXT,
    last_http_status INTEGER,
    last_error TEXT,
    active INTEGER NOT NULL DEFAULT 1,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_provider_contacts_name
ON provider_contacts(provider_name, active);

CREATE TABLE IF NOT EXISTS contact_health_checks (
    check_id TEXT PRIMARY KEY,
    target_type TEXT NOT NULL,
    target_key TEXT NOT NULL,
    target_name TEXT NOT NULL,
    channel_type TEXT NOT NULL,
    channel_value TEXT NOT NULL,
    evidence_url TEXT NOT NULL,
    status TEXT NOT NULL,
    http_status INTEGER,
    error TEXT,
    checked_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_contact_health_target_time
ON contact_health_checks(target_type, target_key, checked_at DESC);

CREATE TABLE IF NOT EXISTS crm_price_observations (
    observation_id TEXT PRIMARY KEY,
    lead_id TEXT NOT NULL,
    catalog_item_id TEXT,
    observation_type TEXT NOT NULL,
    counterparty TEXT,
    price_amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'CNY',
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    unit_price REAL NOT NULL,
    quote_date TEXT NOT NULL,
    valid_until TEXT,
    tax_included INTEGER,
    annotation_included INTEGER,
    license_scope TEXT,
    evidence_url TEXT,
    notes TEXT,
    verification_status TEXT NOT NULL DEFAULT 'partially_verified',
    benchmark_eligible INTEGER NOT NULL DEFAULT 1,
    price_evidence_id TEXT,
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL,
    FOREIGN KEY (lead_id) REFERENCES crm_leads(lead_id) ON DELETE CASCADE,
    FOREIGN KEY (catalog_item_id) REFERENCES catalog_items(id)
);
CREATE INDEX IF NOT EXISTS idx_crm_price_observation_lead
ON crm_price_observations(lead_id, quote_date DESC);
CREATE INDEX IF NOT EXISTS idx_crm_price_observation_unit
ON crm_price_observations(unit, unit_price, quote_date DESC);

CREATE TABLE IF NOT EXISTS exchange_dataset_search_runs (
    search_id TEXT PRIMARY KEY,
    query_text TEXT NOT NULL,
    normalized_query TEXT NOT NULL,
    expanded_terms_json TEXT NOT NULL DEFAULT '[]',
    high_quality_intent INTEGER NOT NULL DEFAULT 0,
    force_refresh INTEGER NOT NULL DEFAULT 0,
    cache_hit INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    registered_sources INTEGER NOT NULL DEFAULT 0,
    searchable_sources INTEGER NOT NULL DEFAULT 0,
    searched_sources INTEGER NOT NULL DEFAULT 0,
    successful_sources INTEGER NOT NULL DEFAULT 0,
    empty_sources INTEGER NOT NULL DEFAULT 0,
    failed_sources INTEGER NOT NULL DEFAULT 0,
    result_count INTEGER NOT NULL DEFAULT 0,
    source_results_json TEXT NOT NULL DEFAULT '[]',
    started_at TEXT NOT NULL,
    finished_at TEXT
);

CREATE INDEX IF NOT EXISTS idx_exchange_search_query_time
ON exchange_dataset_search_runs(normalized_query, finished_at DESC);
