# Synthetic data fixtures (Batch 02)

All data here is fictional. No actual customers, names, contacts or Facebook accounts. Reproduce with `python scripts/generate_sales.py` and `python scripts/generate_reviews.py` from package root. Fixed PRNG seeds and explicit dates Oct 1–Nov 30, 2026 (Asia/Dhaka); not real-time. `sales.csv` is 500 line items, 400 distinct orders, multiple lines, missing times and a no-sales day. `sales_expected.json` is the golden exact-decimal aggregate for full range, Nov 1–30 and Nov 24–30. `sales_template.csv` includes example row. Formula text is deliberately valid text, not executable or a numeric field; CSV exports must neutralize it. Open malicious test inputs only as plain text, not in spreadsheet software.

`reviews.csv` matches PRD canonical import columns, UTF-8. `review_labels.json` stores provisional authored ground truth separately; 35 Bangla (bn), 35 English (en), 30 Banglish/mixed, 20 of each sentiment; 2 development examples per language/sentiment stratum (30 total), 70 held out. `review_demo.json` is label-based preview, never AI output. Keep labels and split out of runtime input, use only for evaluation. Synthetic themes/patterns are intentionally balanced and may have semantic similarities between languages and splits; not representative of market frequencies or evidence of generalization. Independent bilingual audit and a new realistic held-out corpus are required before claiming real-world accuracy.

| Negative fixture | Expected production result |
|---|---|
| negative_quantity.csv | 422 invalid quantity, no commit |
| excess_discount.csv | 422 invalid discount |
| invalid_date.csv | 422 ambiguous/non-ISO date |
| duplicate_line.csv | 422 or 409 duplicate within file, entire import rejected |
| conflicting_order_time.csv | 422 or 409 order invariant conflict |
| scientific_money.csv | 422 decimal format |
| duplicate_header.csv | 422 duplicate canonical header after alias map |
| malformed_quote.csv | 422 malformed CSV |
| invalid_utf8.csv | 422 encoding error |
| overlap_existing.csv | 409 after sales.csv imported; otherwise valid subset |

These files are test cases, not test execution of production parser. `scripts/validate_batch02.py` independently verifies golden math with Pandas/Decimal, data shape, labels and JSON Schema. Add exact-bound, ties, leading-zero IDs, SKU/name grouping, alias and deletion recompute tests at B05/B06; add malformed review CSV, duplicate review IDs, PII blocking, schema/reference and worker race tests at B07. Never silently drop invalid rows. Do not import intentionally invalid fixtures into a real business.

## Market basket fixture

`market_baskets.csv` has 600 fictional orders and 1,113 lines, with 392 multi-product orders. Separate from `sales.csv`. `market_basket_expected.json` stores independently verified counts/rules and reference ABC rows. Recreate with `PYTHONPATH=. python scripts/generate_baskets.py`; local timing JSON is non-deterministic. Do not treat planted bundles as empirical business evidence.
