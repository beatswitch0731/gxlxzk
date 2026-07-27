PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS price_evidence (
    evidence_id TEXT PRIMARY KEY,
    canonical_deal_key TEXT,
    title TEXT NOT NULL,
    data_category TEXT NOT NULL DEFAULT 'medical_dataset',
    modality TEXT,
    specialty TEXT,
    annotation TEXT,
    license_scope TEXT,
    region TEXT,
    claim_type TEXT NOT NULL,
    price_amount REAL NOT NULL,
    currency TEXT NOT NULL DEFAULT 'CNY',
    quantity REAL,
    unit TEXT,
    unit_price REAL,
    price_raw TEXT,
    quantity_raw TEXT,
    derivation_note TEXT,
    source_id TEXT NOT NULL,
    source_name TEXT NOT NULL,
    source_url TEXT NOT NULL,
    source_authority TEXT NOT NULL,
    snapshot_id TEXT,
    published_at TEXT,
    captured_at TEXT NOT NULL,
    date_confidence TEXT NOT NULL DEFAULT 'unknown',
    evidence_score REAL NOT NULL DEFAULT 0,
    verification_status TEXT NOT NULL DEFAULT 'unverified',
    benchmark_eligible INTEGER NOT NULL DEFAULT 0,
    exclusion_reason TEXT,
    is_public INTEGER NOT NULL DEFAULT 1,
    metadata_json TEXT NOT NULL DEFAULT '{}',
    created_at TEXT NOT NULL,
    updated_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_price_evidence_unit
ON price_evidence(unit, benchmark_eligible, unit_price);
CREATE INDEX IF NOT EXISTS idx_price_evidence_source
ON price_evidence(source_id, captured_at DESC);
CREATE INDEX IF NOT EXISTS idx_price_evidence_deal
ON price_evidence(canonical_deal_key);

CREATE TABLE IF NOT EXISTS price_quote_reviews (
    review_id TEXT PRIMARY KEY,
    role TEXT NOT NULL,
    title TEXT,
    quote_unit_price REAL NOT NULL,
    quantity REAL NOT NULL,
    unit TEXT NOT NULL,
    currency TEXT NOT NULL DEFAULT 'CNY',
    target_json TEXT NOT NULL DEFAULT '{}',
    result_json TEXT NOT NULL,
    created_at TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_price_reviews_created
ON price_quote_reviews(created_at DESC);
