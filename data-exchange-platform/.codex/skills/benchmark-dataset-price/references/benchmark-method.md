# Benchmark method

## Comparability score

Start at zero and add:

- same normalized unit: 0.30 (required);
- same modality: 0.20 exact, 0.10 adjacent;
- same specialty/disease: 0.15 exact, 0.07 adjacent;
- compatible annotation/processing: 0.10;
- compatible license/use scope: 0.10;
- compatible geography: 0.05;
- compatible scale band: 0.10.

Reject observations below 0.35 or with an incompatible unit.

## Final observation weight

`weight = comparability × authority × verification × recency`

- authority comes from the evidence contract;
- verification: verified 1.0, partially verified 0.65;
- recency: `0.5 ** (age_days / half_life_days)`, default half-life 730 days;
- undated evidence receives recency 0.35.

Cap total normalized influence from any one `source_id` at 40%.

## Statistics

Sort observations by unit price. Use cumulative normalized weights to obtain P25, P50, and P75. Return both raw and weighted counts.

Confidence score (0–100):

- evidence count: up to 30;
- distinct-source diversity: up to 25;
- average evidence quality: up to 20;
- average comparability: up to 15;
- recency: up to 10.

The textual confidence gate still applies; a high numeric score cannot bypass the minimum observation/source requirements.
