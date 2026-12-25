# SI-12: exports

| Route | Contents |
|---|---|
| `GET /v1/exports/sales?format=csv\|json` | Normalized sales lines; CSV uses the import template's columns |
| `GET /v1/exports/report?format=csv\|json` | The dashboard's figures plus the 7-day estimate |

Both accept the same period parameters as `/v1/analytics/sales`, and the dashboard exports the period
on screen. Every report row is marked `actual`, `estimate` or `info`, so estimates cannot be mistaken
for sales. JSON metadata includes the range, generation time (Asia/Dhaka) and currency.

**Formula safety.** In CSV, an apostrophe goes before any text whose first visible character is `=`,
`+`, `-` or `@` (including full-width forms), or that starts with a tab or line break. JSON and the
database keep the original. The rule was tested as text, not in Excel or LibreOffice. An ID that got
an apostrophe would be a different ID if the CSV were imported again.

CSV starts with a UTF-8 BOM so that Excel detects Bangla. Rows are read in one tenant-scoped query,
at most 100,000 by workspace capacity, and streamed after the transaction ends. A deletion that
happens later cannot recall a file already downloaded. PDF and review exports are not included.
