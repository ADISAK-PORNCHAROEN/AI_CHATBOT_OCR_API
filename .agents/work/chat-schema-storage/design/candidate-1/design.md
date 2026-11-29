# Candidate 1: Explicit schema-qualified SQL

## Usage (caller’s view)

Keep the public request and service calls unchanged. A caller still posts `message` with an optional file to `POST /api/v1/chat`; the response stays `{answer, process_time}` and includes `filename` on the upload path. The existing internal call sites remain:

```python
await ChatService.process_chat(question=message, file=file)
add_documents(combined_context)       # upload path
generate_response(question)            # upload and question-only paths
query_documents(query, k=5)             # retrieval inside generate_response
```

No caller learns a schema name or changes arguments or return values. The persistence functions continue to store the OCR text and its embedding together, retrieve nearest rows, and include the latest row in the same result set.

## Problem

The service selects the existing PostgreSQL database through `DB_HOST` and `DB_NAME`, but its bootstrap, insert, and both retrieval branches use the unqualified relation `documents`. The app opens one connection for bootstrap in `db.py` and a separate long-lived connection in `helpers/embedding.py`; configuring `search_path` on one would not configure the other. The target is the existing database `playground` on `192.168.1.112`, in schema `chat`; catalog inspection found neither `public.documents` nor `chat.documents`. The pgvector files are available on the server but the extension is not installed in this database. The confirmed current role can create the extension and schema. No existing table data needs copying.

## Shape

### Data shape

Keep the current table contract in one relation:

```sql
chat.documents (
    id        SERIAL PRIMARY KEY,
    content   TEXT,
    embedding public.vector(1024)
)
```

The table’s vector type and `<=>` operator belong to pgvector, which will be installed in `public`. Qualify both the table and extension objects so neither connection depends on ambient `search_path`:

```sql
CREATE SCHEMA IF NOT EXISTS chat;
CREATE TABLE IF NOT EXISTS chat.documents (
    id SERIAL PRIMARY KEY,
    content TEXT,
    embedding public.vector(1024)
);

INSERT INTO chat.documents (content, embedding) VALUES (%s, %s);

SELECT content,
       embedding OPERATOR(public.<=>) %s::public.vector AS similarity_score,
       id
FROM chat.documents
ORDER BY similarity_score ASC
LIMIT %s;
```

The latest-row branch also reads `chat.documents`. Preserve the current columns, `UNION ALL`, vector distance, ordering, limits, and Python result shape; do not add ownership fields, constraints, indexes, or data lifecycle behavior as part of this relocation. PostgreSQL resolves unqualified types and operators through `search_path` as well as table names, and offers `OPERATOR(schema.operator)` syntax for qualification ([PostgreSQL schema documentation](https://www.postgresql.org/docs/current/ddl-schemas.html), [expression syntax](https://www.postgresql.org/docs/current/sql-expressions.html)).

### Module map and signatures

- `db.py` remains the sole owner of connection settings and bootstrap. Keep `getConnection()` unchanged. Extract the existing import-time DDL into a private `_initialize_storage(connection) -> None` helper (or equivalent local bootstrap block) that runs the two idempotent statements above in a transaction. Bootstrap creates `chat` and `chat.documents`; it never issues `CREATE EXTENSION`.
- `helpers/embedding.py` remains the owner of insert/retrieval SQL and RAG behavior. Keep `add_documents(documents) -> None`, `query_documents(query, k=5) -> rows`, and `generate_response(query_text) -> str` signatures and behavior. Qualify every table reference, including both SELECT branches, as `chat.documents`; qualify the type cast and cosine-distance operator as above.
- `docker-compose.yml` changes the hardcoded container host to `DB_HOST=${DB_HOST:-archon-db}`. When targeting the configured remote host, Compose must receive `.env.local` as its interpolation file (for example, `docker compose --env-file .env.local ...`); the file contents remain outside Git and review output. Keep `DB_NAME`, credentials, and port wiring as-is.
- Update `docs/SCHEMA.md` to record that the source contract now targets `chat.documents` and that pgvector is a database-level prerequisite. Update `docs/agents/tools.md` only as needed to explain the Compose host override / `--env-file` invocation.

The interface is intentionally small: existing application callers see no new options or storage types; SQL ownership stays in the two current modules. Explicit names hide the schema-resolution rule in the statements that own each operation, instead of requiring every connection creator to coordinate session state.

### Provisioning and rollout

Install the extension once in the existing `playground` database as an infrastructure/DB provisioning operation, before starting the application:

```sql
CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public;
```

Verify `pg_extension` reports `vector` in `public`, and verify the installed type and `<=>` operator are visible there. Do not put extension installation in app bootstrap: it is a database infrastructure prerequisite, has elevated privilege implications, and should not become a startup-time privilege requirement. Then roll out the app changes. Its bootstrap creates `chat` if needed and creates `chat.documents` if absent. Verify the relation and its three expected columns before serving requests; use an isolated test database for behavioral verification, not production documents.

Because both candidate relations were confirmed absent, there is no row migration or public-table rename step. If application startup or the first SQL operation fails after provisioning, revert the app image/config and leave the extension and empty table in place for a retry. They are additive and contain no pre-existing rows. To remove the new relation during recovery, stop app writes first; drop `chat.documents` only if it is still empty or its new rows have been preserved. Keep the `vector` extension installed because it is database infrastructure that another consumer may use. Do not drop `chat` if it has acquired other objects.

### Tests

- Keep the existing standard-library response/OCR regression suite and add mocked SQL-shape coverage: bootstrap emits schema-qualified table DDL, insert and both SELECT branches name `chat.documents`, the vector cast/operator are qualified, and app bootstrap does not execute `CREATE EXTENSION`.
- Add an opt-in integration check against a disposable PostgreSQL database with pgvector installed by test setup. Run bootstrap twice, then insert and retrieve a row through the existing functions; verify nearest-row and latest-row results retain the current shape. Run app SQL under the intended application role so the test demonstrates that runtime operations do not require extension-creation privilege.
- Do not point integration tests at the remote target database or real user/provider data. Existing mocked tests alone do not exercise SQL or schema resolution.

## Synthesis decision

Candidate 1 proposes the base shape: schema-qualified table/type/operator names, app-owned idempotent schema/table bootstrap, and one-time external extension provisioning. Cross-candidate synthesis is pending; no claim is made here about adaptations from other candidates.

## Tradeoffs accepted

- We accept repeating `chat.documents` in each SQL statement in exchange for keeping behavior independent of connection-local `search_path` state.
- We accept an app bootstrap that can create the schema/table in exchange for preserving the repository’s existing initialization boundary; the extension remains a separately provisioned prerequisite.
- We accept additive empty objects after rollback in exchange for a recovery path that does not remove shared extension infrastructure.
- We accept a Compose fallback of `archon-db` in exchange for preserving existing deployments while allowing an explicit host override for this target.

## Alternatives considered

- **Set `search_path` on each connection and keep `documents` unqualified.** This has fewer repeated schema names, but exposes connection-setup policy to both `db.py` and `helpers/embedding.py`, and a missed connection silently targets another schema. PostgreSQL also applies `search_path` to type and operator resolution. It is shallower because callers and connection owners must remember a hidden session invariant; it also conflicts with the goal of explicit table qualification.
- **Provision schema and table only through a migration/operations script; remove runtime DDL.** This gives the app a smaller privilege surface, but introduces a second delivery mechanism and new startup ordering without an existing migration framework. It also changes the established bootstrap responsibility. It is a stronger future option if the owner later chooses a migration system and a runtime role with no DDL rights.

## Open questions and risks

- Should schema/table creation remain on the current import-time bootstrap connection for this bounded change, or should a later migration establish a separate deployment-owned lifecycle?
- `CREATE TABLE IF NOT EXISTS` makes initial creation repeatable but does not reconcile an already-existing incompatible definition; the target catalog check establishes that this first rollout begins without either table.
- The existing module-level connection/cursor lifetime and vector parameter adaptation are unchanged. The integration check should expose any existing incompatibility on the target pgvector/psycopg2 combination without expanding this schema change into a connection-lifecycle rewrite.
- Compose only receives `.env.local` when its invocation passes that file (or equivalent environment values); verify the actual deployment command resolves the configured host inside the container.

## Next implementation step

Implement the narrow SQL and Compose host changes, provision pgvector separately in `playground`, then add the mocked SQL-shape checks and isolated PostgreSQL integration check before rollout.
