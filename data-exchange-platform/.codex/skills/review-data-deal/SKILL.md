---
name: review-data-deal
description: Review a dataset buy, sell, or intermediary quote against evidence-backed market ranges. Use when checking whether a per-case or total quote loses margin, assessing overpayment risk, preparing negotiation questions, or building a commercial decision card.
---

# Review Data Deal

Convert a quote and an evidence-backed benchmark into a commercial decision. State the user's role because the same low quote is good for a buyer and harmful for a seller.

## Required workflow

1. Define the role:
   - `seller`: user is selling or quoting to a customer.
   - `buyer`: user is purchasing from a provider.
   - `intermediary`: user has both acquisition cost and resale price.
2. Normalize quote and benchmark to the same currency, unit, quantity, license scope, and tax basis.
3. Invoke `$benchmark-dataset-price`.
4. Calculate:
   - unit gap to P50;
   - percentage gap;
   - total exposure = unit gap × quantity;
   - for intermediary deals, gross spread and gross-margin percentage.
5. Separate price risk from scope/quality risk.
6. Return a concise decision card and specific negotiation actions.

## Decision rules

For a seller:

- quote below P25: high margin-leakage risk;
- P25 to P50: discounted; require a reason;
- P50 to P75: normal negotiation zone;
- above P75: premium; prove quality and rights.

For a buyer:

- quote above P75: high overpayment risk;
- P50 to P75: expensive; negotiate or demand stronger scope;
- P25 to P50: normal-to-favorable;
- below P25: favorable only after quality, rights, uniqueness, and denominator verification.

For an intermediary, first protect a configurable minimum gross margin, then compare resale price to the seller benchmark and acquisition cost to the buyer benchmark.

## Required decision card

- verdict: `accept`, `verify`, `negotiate`, or `reject`;
- role and quote basis;
- benchmark P25/P50/P75 and confidence;
- unit and total financial exposure;
- evidence count and distinct-source count;
- top three scope/quality mismatches;
- five questions to ask the counterparty;
- suggested opening, target, and walk-away prices;
- source links used in the benchmark;
- explicit caveat when evidence is insufficient.

## Commercial integrity rules

- Do not call a saving or loss when role, unit, or quantity is missing.
- Do not fabricate a market price to make a negotiation recommendation.
- Treat `30元/例` versus a credible `50元/例` median as `20元/例` potential margin leakage only for a seller; for a buyer it is a potential saving requiring verification.
- LLM-generated language may explain evidence but must not calculate or alter prices.
- Do not expose hidden API keys, private quotes, or customer identities in public evidence.

## Success checks

- Role reversal reverses the economic interpretation.
- Every exposure amount equals a visible formula.
- The recommendation weakens when benchmark confidence is low.
- The counterparty questions target missing scope, rights, quality, and denominator evidence.
- The user can open every public source used.

Design provenance: adapted for this platform from the evidence-first deal inspection and action-oriented deliverable patterns in the MIT-licensed `msitarzewski/agency-agents` project.
