# Persistence schema

Status: Source-derived and verified against the configured database catalog
Last reviewed: 2026-11-29

## `chat.documents`

Defined in `db.py`, which idempotently creates the `chat` schema and table during import:

| Column | Definition | Ownership / invariant observed |
| --- | --- | --- |
| `id` | `SERIAL PRIMARY KEY` | Database-generated row identifier. |
| `content` | `TEXT` | Text written by `helpers/embedding.py`; no owner/tenant field is defined. |
| `embedding` | `public.vector(1024)` | Vector stored beside content; source does not document an index or migration strategy. |

The table depends on PostgreSQL with the pgvector extension provisioned in `public`; application bootstrap does not install the extension. `helpers/embedding.py` creates a separate module-level connection/cursor and uses explicitly qualified `chat.documents` references for inserts and similarity/recent-row queries. Similarity uses the `public.<=>` operator and `public.vector` cast. The target `playground` database on `192.168.1.112` now has the extension and table; catalog inspection confirmed the expected columns and operator.

The pre-change catalog inspection found neither `public.documents` nor `chat.documents`; no data copy or rename was needed. A read-only execution of the production nearest/recent-row query shape against `chat.documents` succeeded after provisioning and returned zero rows. No row-level ownership, retention, deletion, or migration policy is established.
