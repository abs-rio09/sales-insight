# SI-07: confirmation, history and deletion

| Route | Result |
|---|---|
| `GET /v1/imports?limit&offset` | Pending and committed imports, newest first, at most 100 per page |
| `POST /v1/imports/{id}/commit` with `content_hash` | 200, all rows or none; repeating it returns the same import |
| `DELETE /v1/imports/{id}` | 204, idempotent; discards a pending stage or removes a committed import |

Every operation takes the account lock then an exclusive workspace lock, so confirmation,
deletion and uploads for one business run one at a time. Confirmation rechecks hash, expiry,
capacity, line IDs and order date/time, because another import may have been confirmed after
validation. Deletion removes the import's lines, removes orders left empty and recomputes the
order time from the remaining lines. A content-free marker row stays in `imports`.

Failures: 404 not found or other owner, 409 `CONFLICT`, `HASH_MISMATCH`, `ALREADY_IMPORTED` or
`CAPACITY_EXCEEDED`, 410 `EXPIRED`.

`ops_private.sweep_expired_stages()` clears up to 100 expired stages across all tenants. Only the
new `si_cleanup` login may call it. It is **not scheduled yet**; a deployment must provision that
login and run it regularly, for example every 15 minutes, to meet the 24-hour limit for owners who
never return. Expired stages cannot be read or confirmed in the meantime.

Tested on disposable PostgreSQL only, including concurrent confirm/confirm and confirm/delete.
