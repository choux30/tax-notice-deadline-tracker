# Security and data boundaries

Daymark is a public-readable, single-workspace teaching demo. Treat every submitted example as public. A person with the writer key can change the whole queue. There is no per-user identity or tenant isolation.

| Threat | Control | Remaining exposure |
| --- | --- | --- |
| Personal information | Fixed labels, strict dates, allowlisted types, extra fields refused, validation errors omit original values | A person could encode information in dates or repeated actions. Do not accept real records. Avoid request body and query logging. |
| Credentials in source | Random local secrets, separate keys, writer compared on server, reader visible in the dashboard | Use TLS and rotate leaked keys. Store no keys in URLs. Keep the writer outside browsers and public build artifacts. |
| Duplicate or conflicting writes | Unique hashed idempotency key, transaction locks, one successor per computation and status validation | Extension requests are separate actions. Check history before retrying after a network failure. |
| Forged or missing history | Immutable computation and audit triggers, restricted database role, per-notice SHA-256 event chain, replay | Verification checks event content and order. It cannot detect removal of the tail by an owner without an external checkpoint. It does not prove an agency approved anything. |
| Overuse | Reader transactions are read-only, date range bounded, no uploads, no messaging | No application rate limiter or pagination. Listing returns full histories. Enforce request size, frequency, connection and timeout limits at the edge before public use. |
| Stale date | Pinned rules and calendar, review warnings, receipt checks and explicit printed dates | Guidance or closures may change. An exported calendar cannot be recalled. |

The runtime may select application tables, insert records, use sequences and update only notice and reminder statuses. An owner runs migration and seed tasks separately. Keep database owner credentials away from the web process. Use a dedicated database and role. Do not run the local provisioning script in a shared cluster.
