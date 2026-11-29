# Storage subsystem walkthrough

## Overview
The intended target is server `192.168.1.112`, database `playground`, schema `chat`, table `documents`. The project selects a server/database from environment variables, but table schema resolution is currently implicit.

## Key Concepts
- `DB_HOST` and `DB_NAME` choose the PostgreSQL server and database.
- `chat.documents` names the target table inside the existing database.
- `search_path` resolves unqualified table names per connection.
- pgvector provides `vector(1024)`, the `::vector` cast, and `<=>` operator.

## How It Works
`db.py` opens a connection at import time, runs unqualified `CREATE TABLE IF NOT EXISTS documents`, commits, and closes. `helpers/embedding.py` then opens a separate long-lived connection/cursor. `add_documents()` inserts one combined OCR result and its embedding. `query_documents()` selects vector-nearest rows and the most recent row. Both functions reference unqualified `documents`, so table creation, insert, and both SELECT branches must target the same schema. A session-local `search_path` on only the initialization connection would not change the embedding connection.

The supplied remote catalog inspection found schema `chat` exists in `playground`, neither `public.documents` nor `chat.documents` exists, and pgvector is available server-side but not installed in this database. The configured role can create the extension and objects. These observations are from the root agent's read-only catalog checks.

## Where Things Live
- `db.py`: connection settings and import-time table creation.
- `helpers/embedding.py`: insert, vector retrieval, and RAG prompt context.
- `docker-compose.yml`: runtime environment; `DB_HOST` is still hardcoded to `archon-db`.
- `tests/test_embedding_response.py`: mocked chat/OCR behavior; it does not validate SQL or schema resolution against PostgreSQL.

## Gotchas
- pgvector being available on the server does not mean it is installed in `playground`.
- `CREATE TABLE IF NOT EXISTS` does not move a table between schemas.
- The initialization and document-operation code use different connections.
- Database initialization happens during import, so a missing extension/table can prevent app startup.
- The existing schema is empty of both candidate document tables, so there is no current data to migrate.
