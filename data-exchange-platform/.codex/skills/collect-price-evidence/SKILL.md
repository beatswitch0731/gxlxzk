---
name: collect-price-evidence
description: Collect, normalize, and audit dataset transaction price evidence with immutable source provenance. Use when adding or changing crawlers, importing quotes or transactions, extracting prices from catalog/procurement records, or assessing whether platform price data is trustworthy enough for a benchmark.
---

# Collect Price Evidence

Turn public listings, disclosed transactions, procurement records, and internal quotes into auditable price evidence. Optimize for replayability and truthfulness, not record count.

## Required workflow

1. Preserve the source before interpretation.
   - Keep `source_url`, source name, authority, capture time, publication time, and snapshot identifier/path.
   - Keep the original price text and raw quantity text.
   - Never replace an observed value with an inferred value.
2. Classify the claim.
   - `transaction`: disclosed completed transaction.
   - `listing`: public asking/listed price.
   - `procurement`: buyer budget, ceiling, or awarded amount.
   - `quote`: supplier/broker/customer quote.
   - `research`: analyst or interview reference.
   - `market_scale`: aggregate market size; never a comparable unit-price observation.
3. Normalize only when the denominator is explicit.
   - Store amount, currency, quantity, and unit separately.
   - Derive `unit_price = total_price / quantity` only when both are observed and compatible.
   - Record conversion notes for 万元→元, 千例→例, annual→per-use, or foreign currencies.
4. Score evidence quality.
   - Prefer official transaction proof and award notices over listings, media summaries, and anonymous research.
   - Penalize missing date, missing denominator, stale evidence, indirect citation, and unverifiable source.
5. Validate the run.
   - Collection must be idempotent.
   - A successful run returning zero records must create a zero-result alert when the source policy requires it.
   - Schema drift, parse failures, and material count drops must be visible; never silently pass.

## Minimum evidence contract

Every benchmark-eligible record must include:

- identity: `evidence_id`, `title`, `data_category`, `modality`
- price: `claim_type`, `price_amount`, `currency`, `quantity`, `unit`, `unit_price`
- scope: disease/specialty, annotation level, follow-up, geography, license/use scope
- provenance: `source_id`, `source_name`, `source_url`, `source_authority`, `snapshot_id`
- time: `published_at`, `captured_at`, `date_confidence`
- quality: `evidence_score`, `verification_status`, `exclusion_reason`

Read [references/evidence-contract.md](references/evidence-contract.md) before changing the database contract or a price extractor.

## Admission rules

- Admit to the raw evidence ledger when a price claim and source can be identified.
- Mark `benchmark_eligible=false` when unit, denominator, source, or claim type is unsuitable.
- Never label research estimates as verified transactions.
- Never use `market_scale` in a dataset price distribution.
- Keep conflicting evidence as separate rows; do not overwrite inconvenient observations.

## Deliverable

Return or implement:

1. records added/updated/rejected;
2. exact rejection reasons;
3. freshness and zero-result status;
4. source/snapshot links;
5. count of benchmark-eligible evidence by claim type and distinct source.

## Success checks

- 100% of benchmark-eligible records have a source URL and capture time.
- 100% of derived unit prices retain numerator, denominator, and derivation note.
- Duplicate reruns do not increase the evidence count.
- Zero-result and schema anomalies are surfaced.
- No market-size statistic is treated as a dataset unit price.

Design provenance: adapted for this platform from the reliability, explicit workflow, deliverable, and success-metric patterns in the MIT-licensed `msitarzewski/agency-agents` project.
