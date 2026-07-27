---
name: discover-exchange-datasets
description: Search Chinese data exchanges for datasets by disease, modality, provider, or business theme and return a source-linked coverage report. Use when a user asks whether a dataset is listed nationwide, asks the Agent to find exchange products, or when implementing targeted exchange collection, query expansion, freshness checks, result deduplication, and AI synthesis.
---

# Discover Exchange Datasets

Convert a natural-language request into one deterministic nationwide search workflow. Let code collect, filter, and score records; let the LLM summarize only the returned evidence.

## Required workflow

1. Parse the request into:
   - required subject terms, such as `前列腺`;
   - optional quality intent, such as `高质量数据集`;
   - modality, geography, provider, and transaction constraints.
2. Search the local evidence index first.
3. Measure coverage before claiming nationwide completeness:
   - registered exchanges;
   - searchable adapters;
   - fresh searchable sources;
   - unavailable portal-only sources;
   - successful, empty, and failed targeted searches.
4. Refresh searchable exchanges when the cache is stale or the user explicitly requests current results.
   - Pass the subject keyword to each supported adapter.
   - Limit pages and concurrency.
   - Preserve snapshots and run records.
   - Treat zero matches for a rare keyword as a search result, not a broken-source alert.
5. Search again, expand known synonyms, deduplicate by canonical URL/title/provider, and rank exact matches above broad matches.
6. Separate quality claims from quality signals.
   - `claimed_high_quality`: source explicitly says “高质量数据集”.
   - `quality_signals`: source mentions annotation, follow-up, multimodal data, structured fields, pathology, imaging, genomics, or full-course clinical coverage.
   - Never promote a quality signal into an official high-quality claim.
7. Return evidence and coverage limitations. “No indexed match” does not mean “no such dataset exists nationwide”.
8. Send numeric public prices discovered in records through `$collect-price-evidence`; use `$benchmark-dataset-price` only after evidence eligibility checks.

Read [references/search-contract.md](references/search-contract.md) before changing the search API, Agent tool, query expansion, or coverage calculation.

## Agent routing

For requests containing intent such as “帮我找”, “有没有上架”, “全国交易所”, “挂牌数据集”, or a disease plus “数据集”:

1. Call the deterministic nationwide exchange search tool.
2. Do not answer from model memory.
3. Summarize exact matches first, then broader candidates.
4. Include source, exchange, captured time, match reason, and direct URL.
5. State how many exchanges were actually searchable and which were not.
6. If the result is empty, recommend precise next searches rather than fabricating candidates.

## Required output

- normalized query and expanded terms;
- conclusion: exact matches found, broad candidates only, or no indexed match;
- ranked result cards with exchange, provider, match level, quality status, source URL, and captured time;
- coverage counts and per-source search outcome;
- freshness/cache status;
- limitations and recommended next actions;
- price-evidence sync summary when numeric prices were found.

## Success checks

- The same cached query does not trigger repeated network collection within the cache window.
- Search runs do not overwrite general source-health status.
- A rare-keyword zero result does not create a source-wide zero-result alarm.
- Exact disease matches rank above department-level or broad aliases.
- Every returned result opens to its source URL.
- Agent tool payloads exclude raw HTML and oversized metadata.
- The LLM never changes counts, prices, timestamps, or coverage calculated by code.
