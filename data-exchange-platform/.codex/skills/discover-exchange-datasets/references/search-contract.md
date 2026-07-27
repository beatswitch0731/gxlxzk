# Nationwide exchange search contract

## Match levels

1. `exact`: required subject term occurs in title.
2. `strong`: required subject term occurs in description or tags.
3. `alias`: a specific synonym occurs, such as `前列腺癌` or `prostate`.
4. `broad`: a department or adjacent concept occurs, such as `泌尿`.

Never describe a broad match as a confirmed subject match.

## Coverage states

- `searchable`: the platform has a public-product index for the exchange.
- `target_refresh`: the current adapter accepts a keyword and can refresh that query on demand.
- `indexed_only`: a maintained legacy collector can enumerate products but cannot reliably accept a keyword; search its latest local index and let the scheduler refresh it.
- `portal_only`: the exchange is registered but has no maintainable public collector.
- `fresh`: the source has a successful general or targeted run inside its freshness SLA.
- `stale`: searchable but outside its freshness SLA.
- `failed`: the targeted request failed.
- `empty`: request succeeded and returned no matching records.

Coverage percentage uses searchable exchanges as the operational numerator over registered exchanges. Report registered, searchable, target-refresh, indexed-only, and portal-only counts separately.

## Cache

Normalize a cache key from subject terms, quality intent, and filters. Reuse a successful targeted search for six hours unless `force_refresh=true`.

## Result record

Return only:

- catalog record ID;
- title and provider;
- exchange/source ID and name;
- description excerpt;
- category, tags, and region;
- published/source-updated/captured times;
- evidence score and date confidence;
- source URL;
- match level and matched terms;
- explicit quality claim and quality signals;
- public price fields when present.

Do not return raw snapshots, raw HTML, credentials, internal-only source references, or full metadata blobs to the Agent.
