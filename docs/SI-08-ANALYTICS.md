# SI-08/10/11: sales analytics API

`GET /v1/analytics/sales` returns KPIs, the previous period, a revenue series, products with
ABC classes, and weekday/hour distributions from one snapshot.

- Range: `range=7d|30d|90d|all`, or `start_date` and `end_date` together (at most 366 days).
  The default is the last 30 Asia/Dhaka days including today. Mixed or oversized ranges get 422.
- `previous` compares with the equal period just before, and is `null` for all-time. The change
  is `null` when the previous revenue is zero.
- The series is daily with zeros filled in, or monthly when all-time spans more than 366 days.
- `products` lists the top 100; `product_count` and `abc` always cover every product.
- `peaks` lists every tied weekday (0 = Monday) or hour and is empty when revenue is zero. Hours
  use only lines with a known order time, disclosed by `lines_covered` / `lines_total`.
- Money is a decimal string in BDT.

`GET /v1/analytics/forecast?horizon=1..14` applies the SI-11 contract. A committed import covers
every day from its first to its last sale date, so a covered day without sales is a real zero.
History is the longest unbroken covered run ending at the latest covered day, never including
today. Days between imports are unknown and end the run. `data_through` shows how current it is.

Both reads share-lock the workspace, so an import cannot commit or be deleted halfway through.

Evidence: all-time, 30-day and 7-day results match `data/sales_expected.json` for totals, daily
revenue, products, weekday, hour, ties and coverage. One local measurement with 100,000 lines:
all-time 2.6 s, 90 days 0.4 s, 30 days 0.15 s. This is not a hosted or concurrent load test.
