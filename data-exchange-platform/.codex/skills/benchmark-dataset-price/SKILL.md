---
name: benchmark-dataset-price
description: Calculate an explainable dataset market price range from comparable, time-weighted evidence. Use when estimating fair prices, building pricing APIs or dashboards, selecting comparable transactions, or checking whether the available evidence supports a defensible market reference.
---

# Benchmark Dataset Price

Produce a reference range that tells the user what the evidence supports and how uncertain it is. A formula estimate is not a market benchmark unless comparable external evidence exists.

## Required workflow

1. Invoke the rules from `$collect-price-evidence`; reject ineligible observations.
2. Define the target precisely: category, modality, disease/specialty, annotation, follow-up, geography, license/use scope, quantity, and unit.
3. Select comparables in this order:
   - same unit and modality;
   - same or adjacent specialty;
   - compatible quality/annotation and license scope;
   - reasonably recent and geographically relevant.
4. Calculate a transparent match score. Do not hide manual rules in an LLM prompt.
5. Apply weights for evidence authority, verification, recency, and comparability.
6. Return weighted P25/P50/P75 and the evidence rows used.
7. Downgrade or refuse the benchmark when evidence is thin.

Read [references/benchmark-method.md](references/benchmark-method.md) before implementing or changing the calculation.

## Confidence gates

- `high`: at least 8 eligible observations, 3 distinct authoritative sources, strong unit compatibility.
- `medium`: at least 5 observations and 2 distinct sources.
- `low`: at least 3 observations and 2 distinct sources.
- `insufficient`: fewer than 3 observations or only one source.

With insufficient evidence, show observations and an exploratory model estimate separately. Never present the model estimate as “market price”.

## Required output

- target specification and normalized unit;
- reference low/P25, median/P50, high/P75;
- recommended negotiation band;
- confidence level and score;
- eligible and rejected evidence counts;
- distinct source count and newest/oldest evidence dates;
- every comparable with source link, claim type, observed/derived unit price, weight, and match reason;
- limitations and next data-collection actions.

## Guardrails

- Never mix procurement budgets, asking prices, and completed transactions without labeling claim type.
- Never include aggregate market size.
- Never compare total dataset price with per-case price.
- Use weighted median/quantiles rather than a simple mean when samples are sparse.
- Cap any single source's total influence so copied stories or repeated listings cannot dominate.
- Keep current six-dimension valuation as `model_estimate`; expose it beside, not inside, the evidence benchmark.

## Success checks

- Recomputing with the same evidence produces the same result.
- Each number can be traced to included evidence and a documented weight.
- Removing one outlier does not silently change the method.
- Confidence falls when source diversity, recency, or unit compatibility falls.
- The UI distinguishes observed market evidence from calculated valuation.

Design provenance: adapted for this platform from the specialized-role, evidence-first, deliverable, and measurable-success patterns in the MIT-licensed `msitarzewski/agency-agents` project.
