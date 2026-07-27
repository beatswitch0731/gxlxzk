# Price evidence contract

## Authority weight

| Source class | Examples | Base weight |
|---|---|---:|
| official_transaction | transaction certificate, official exchange disclosure | 1.00 |
| official_award | government award/contract announcement | 0.95 |
| official_listing | official exchange/product listing | 0.80 |
| official_budget | procurement budget/ceiling | 0.70 |
| internal_quote | attributable supplier or customer quote | 0.65 |
| reputable_secondary | authoritative media citing named parties | 0.55 |
| research | analyst/interview reference with method | 0.40 |
| anonymous | unattributed statement | 0.15 |

## Verification statuses

- `verified`: URL and source snapshot support the price claim and denominator.
- `partially_verified`: claim exists but denominator, transaction status, or scope is incomplete.
- `unverified`: no direct support is available.
- `disputed`: sources conflict materially.

Only verified and partially verified records may enter a benchmark. Partially verified records receive a quality penalty.

## Required normalization notes

Record:

- original amount and currency;
- original quantity and unit wording;
- normalized CNY amount when relevant;
- normalized unit from the controlled vocabulary;
- formula used to derive unit price;
- whether currency conversion was used and its dated rate.

Controlled units for the first release: `case`, `patient`, `record`, `image`, `study`, `slide`, `hour`, `dataset`, `specialty`, `year`, `api_call`.

Do not coerce `dataset`, `specialty`, or `year` to `case` without a separately evidenced conversion.
