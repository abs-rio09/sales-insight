# SI-06: bounded CSV upload and private staging

`POST /v1/imports/sales/validate` takes multipart form data with exactly one `file`
part and returns 201 with a preview. Nothing reaches the sales tables in this slice;
confirmation, history and deletion are SI-07. `GET /v1/imports/{id}` re-reads the
metadata and the first 20 rows.

Order of checks, cheapest first:

1. Bearer JWT, multipart type, no compression, declared length.
2. Two concurrent uploads per API process, otherwise 503 `BUSY`. This does not use quota.
3. `ops_private.admit_sales_import()` locks account then workspace and atomically counts
   the attempt: 20 per Asia/Dhaka day, 3 live stages, 100,000 retained lines.
4. The body is counted while streaming (5 MB file, 60 seconds) and kept in memory. No
   temporary file is created and raw bytes are dropped after parsing.
5. `parse_sales_csv` applies strict UTF-8, CSV, header and row rules, then uses Pandas for
   duplicate line IDs and order date/time consistency. One bad row rejects the file.
6. `ops_private.stage_sales_import()` checks content hash, stage bytes (15 MB), capacity
   and conflicts with committed sales, then stages normalized rows for at most 24 hours.

Errors use the standard envelope. `details` has up to 50 `{row, field, code}` entries and
never contains uploaded text; `row` is the spreadsheet row, with the header as row 1.
Text changed by normalization keeps its original in `source_product_name`/`source_sku`.
The content hash covers normalized rows, so re-saving with a BOM or CRLF is the same import.

`si_import` is a non-login, non-BYPASSRLS function owner limited to the current owner's
workspace by forced RLS. `si_api` receives EXECUTE on two functions and no table writes.

Known gaps: a stray quote inside an unquoted field is accepted as text by Python's CSV
reader; the upload concurrency limit is per process, not global; expired stages are
removed on the owner's next import, with the cross-tenant sweeper following in SI-07.
The `/v1` prefix follows the merged SI-05 routes rather than `/api/v1` in the PRD.
Verified only against disposable PostgreSQL and generated keys, not hosted Supabase.
