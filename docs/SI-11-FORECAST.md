# SI-11 forecast baseline contract

Daily net revenue in integer BDT paisa; ordered consecutive Asia/Dhaka dates
ending at the caller-verified last complete day. Missing/partial coverage is
unavailable, not silently zero-filled; the authorized snapshot service must
explicitly establish true zero-sales days. No future observations are accepted.

History: 14–366 consecutive days. Horizon: 1–14 days. Constant trailing seven-day
mean, rounded half up to one paisa. A chronological fixed seven-day holdout
trains on earlier days only and compares the moving-average prediction with the
last-observation naive baseline via mean absolute error in paisa. MAE is defined
at zero actual revenue; no percentage metric or probabilistic uncertainty
interval is implied. The production prediction then refits on all observed days.

This is a deterministic baseline, not a guarantee or AI output. It does not
authorize retrieval of data or expose an endpoint. Integration, bilingual
labels, validation of snapshot coverage, chart and export remain gated on the
SI-08/09/10 delivery requirements. No new packages or external calls.
