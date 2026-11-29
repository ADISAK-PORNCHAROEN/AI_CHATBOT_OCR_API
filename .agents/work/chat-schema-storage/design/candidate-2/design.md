# Candidate 2: Central search path

## Problem

Move the existing unqualified documents storage into schema chat in the existing PostgreSQL database playground on 192.168.1.112. Application callers and the request/response behavior stay the same. The persistence boundary is currently implicit: db.py creates documents during import, while helpers/embedding.py opens a different long-lived connection for inserts and reads, so changing only the bootstrap connection would leave the actual document operations in the default schema. The supplied catalog facts say that neither public.documents nor chat.documents exists, pgvector is available on the server but not installed in playground, and the current database role can create the extension and schema. docker-compose.yml currently overrides DB_HOST with archon-db.

## Usage (caller's view)

Service callers keep using the existing document and response operations:

    add_documents(combined_context)
    answer = generate_response(question)

generate_response continues to call query_documents(question, 5) internally. The caller does not select a schema, construct qualified SQL, manage a cursor, or change its return values. Every connection returned by db.getConnection() already carries the storage resolution policy, so the initializer connection and helpers/embedding.py's separate connection behave alike.

For the deployment operator, set DB_HOST and DB_NAME to the supplied target values without changing the database name, then start Compose with the environment file explicitly supplied:

    docker compose --env-file .env.local up --build

The environment file contents and credentials are not part of this artifact. Compose must pass DB_HOST through as an override rather than pinning it to archon-db.

## Shape

### Data shape

The persisted relation remains:

    chat.documents
      id        SERIAL PRIMARY KEY
      content   TEXT
      embedding vector(1024)  -- pgvector type installed in public

The table shape, embedding dimension, insert behavior, vector-nearest query, most-recent-row query, and application response remain unchanged. The extension objects live in public; the application relation lives in chat.

### Module map and signatures

- db.py owns connection construction and database bootstrap. Keep the existing getConnection() callable and return a psycopg2 connection as before. Add the fixed application search path to the connection startup options on every invocation: search_path=chat,public. Keep an internal storage initializer that, in order, executes CREATE SCHEMA IF NOT EXISTS chat and the existing unqualified CREATE TABLE IF NOT EXISTS documents definition, then commits. This initializer remains part of the current startup bootstrap behavior.
- helpers/embedding.py keeps its existing add_documents(documents), query_documents(query, k=5), and generate_response(query_text) signatures and unqualified SQL. No caller-specific schema logic is added. Because this module obtains its separate connection through getConnection(), both INSERT and both SELECT branches resolve documents in chat.
- docker-compose.yml changes its DB_HOST environment entry to interpolation with the existing in-network name as a default: DB_HOST=${DB_HOST:-archon-db}. A deployment targeting the remote host supplies DB_HOST through Compose interpolation (for this setup, docker compose --env-file .env.local ...). The existing DB_NAME variable must resolve to playground. No database creation is introduced.
- docs/SCHEMA.md records the actual intended target, the extension schema, and that chat.documents is initialized by db.py after the one-time extension setup.
- A focused database bootstrap test can use a mocked psycopg2 connection/cursor to inspect connection options and DDL order. A PostgreSQL integration smoke check should use a disposable test database with pgvector installed, not the target database, to verify the lookup/operator behavior described below.

The connection call has one extra private configuration detail and no new caller-facing option:

    getConnection() -> psycopg2 connection configured with search_path=chat,public

The storage initializer receives an already configured connection; its body is not implemented in this design sketch:

    _ensure_documents_storage(connection) -> not implemented

It creates chat before documents and commits once. getConnection remains the sole connection factory, so there is one source of truth for the search path. The schema name is a fixed application invariant, not a per-request parameter.

### Resolution and initialization flow

1. An operator connects to the existing database playground on 192.168.1.112 and runs the one-time extension DDL: CREATE EXTENSION IF NOT EXISTS vector WITH SCHEMA public. The application does not create a database. Extension installation is separated from ordinary app startup even though the current role has permission, so the database capability is established explicitly before imports that create the table.
2. On app import, db.py calls getConnection(). PostgreSQL receives search_path=chat,public in the connection startup options. The initializer creates schema chat if absent, then creates unqualified documents in the first schema on the path, chat. It commits and closes the initialization connection as it does today.
3. helpers/embedding.py obtains its own connection through the same getConnection(). Its existing INSERT and SELECT SQL resolves documents to chat.documents. The second search_path entry, public, makes vector(1024), the ::vector cast, and the unqualified <=> operator from pgvector visible.

The order chat,public is load-bearing: table names resolve to chat first, while extension type and operator names resolve from public. The application role needs USAGE on chat and public and the schema/table privileges required for the operations it performs; the target role can create the schema per the supplied inspection. If a separate owner provisions chat, grants must be explicit. With neither candidate document table present at rollout, there is no existing table or row set to move.

This is a deep-enough persistence boundary for the requested change: getConnection hides the session policy from all callers, and the existing SQL stays short. The cost is that schema resolution remains implicit in SQL, so the central factory must remain the only supported way to create application database connections. Keep the schema policy private in db.py and document it; do not expose a schema selector on each helper.

### Testability

Unit tests should patch psycopg2.connect before importing db.py, since module import currently performs bootstrap. They can assert that every constructed connection receives the chat,public startup option, that schema DDL precedes the table DDL, and that initialization commits and closes. A mocked SQL test does not establish PostgreSQL name-resolution semantics.

Before deployment, run a smoke check against a disposable PostgreSQL database with vector installed in public and the chat schema/table created. Open two independent connections through the configured factory; on each, confirm current_schema() is chat, an unqualified documents reference resolves to chat.documents, and vector casts plus embedding <=> query. The target database itself should not be used as a test fixture, and this design does not write any data there.

## Synthesis decision

This is the standalone second candidate, not a synthesis. It proposes central per-connection search_path configuration as the base shape; the orchestrator should compare it with the other candidate before selecting a final design.

## Tradeoffs accepted

- We accept search-path coupling in existing unqualified SQL in exchange for one private setting that covers table creation, inserts, and both retrieval queries across separate connections.
- We accept keeping public on the search path in exchange for pgvector type, cast, and operator visibility without qualifying every vector expression. chat remains first, so it owns documents resolution.
- We accept a one-time, operator-run extension DDL step in exchange for not making ordinary app startup own extension installation or extension privileges.
- We retain the current import-time bootstrap behavior in exchange for limiting this change to storage placement; it remains a startup dependency and should be revisited separately if initialization lifecycle becomes a requirement.
- We leave the additive schema, table, and extension in place on application rollback in exchange for preserving any documents written after rollout and avoiding destructive cleanup of a potentially shared extension.

## Alternatives considered

- Qualify every table occurrence as chat.documents and qualify the vector type/operator references in db.py and helpers/embedding.py. This makes resolution explicit at each SQL statement but repeats schema and extension details across modules and forces synchronized edits to insert and both SELECT branches. The central search-path interface is smaller and hides more storage policy from callers.
- Set a database- or role-level default search_path with ALTER ROLE ... IN DATABASE playground. This reaches all sessions but moves application behavior into remote cluster configuration and makes local/test connections behave differently unless separately provisioned. Per-connection startup options keep the policy with the application connection factory.
- Set search_path only on db.py's initialization connection. This fails because helpers/embedding.py opens another connection for actual operations.
- Create a new database for the schema change. This violates the target constraint and adds unnecessary database lifecycle and configuration work; the target is the existing playground database.

## Open questions and risks

- Will deployment always provide .env.local to Compose using --env-file, or should the supported run command/documentation use another explicit environment source? Without an override, the configured default remains archon-db.
- Who owns the one-time extension DDL in the deployment procedure, and should the application role retain extension-creation privileges after setup?
- What rollback procedure should be used after chat.documents has received new rows? Reverting to the old code alone would return to the default public search path and could make the app appear to have an empty store. The rollback must retain the schema-aware connection change or deliberately export and restore the rows before starting old code.
- The search path depends on access to both schemas. Verify USAGE on public for the runtime role so the pgvector type and operator are resolvable, and verify chat grants if schema ownership differs from the runtime role.
- If an unexpected public.documents appears before deployment, the supplied empty-catalog assumption no longer holds; stop and inspect it rather than treating CREATE TABLE IF NOT EXISTS as a migration.

## Next implementation step

Implement and review the per-connection startup search path and idempotent chat schema/table bootstrap in db.py, then update Compose host interpolation and document the one-time pgvector DDL before any deployment action.
