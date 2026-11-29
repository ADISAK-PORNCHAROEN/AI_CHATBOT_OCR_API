# Architecture

Status: Source-derived; runtime behavior not exercised
Last reviewed: 2026-11-28; source revision `2f909fa959b821f8ba8029732271b9b3f77a9aac`

## Components and flow

1. `main.py` creates the FastAPI application, loads environment values, creates the `uploads` directory under the current working directory, registers the chat router, and exposes `/`.
2. `controller/chatController.py` defines `/api/v1/healthcheck` and `/api/v1/chat`.
3. `services/chatService.py` validates an optional filename extension, writes the upload under `uploads/`, calls `helpers/ocr_client.py` for OCR, then coordinates embedding, retrieval, and response generation.
4. `helpers/helper.py` contains extension, Markdown cleanup, and filename helpers. `helpers/ocr_client.py` checks the OCR service capabilities, submits a whole file, polls its asynchronous job, collects completed page text, and deletes the job.
5. `helpers/embedding.py` creates the embedding model, inserts document text and vectors, retrieves similar/recent rows, builds the chat prompt, and calls `helpers/gemini_chat.py` to generate an answer.
6. `db.py` opens PostgreSQL using environment variables and creates the `documents` table when imported. The compose file expects an externally managed PostgreSQL network and database.

## Boundaries and lifecycle

- HTTP boundary: FastAPI form fields and uploaded files enter through the controller. There is no authentication or ownership check in the inspected routes.
- Local storage boundary: uploaded files are written to `os.getcwd()/uploads`. The service deletes the file on exceptions during its OCR/storage/response block, but the successful file path is not deleted in the inspected code.
- Provider boundary: the configured OCR service receives uploaded document bytes. Gemini receives a prompt containing the question plus retrieved document text. Provider retention and data location are not established; see [docs/SECURITY-MODEL.md](SECURITY-MODEL.md).
- Persistence boundary: one `documents` table stores content and a 1024-dimensional vector. No document owner or tenant key is present in the table definition.
- Startup boundary: database and embedding connections/models are initialized during module imports, so imports can depend on configured services and network access.

See [docs/API.md](API.md), [docs/SCHEMA.md](SCHEMA.md), and [docs/SECURITY-MODEL.md](SECURITY-MODEL.md) for contracts and risks. Deployment commands and prerequisites are in [docs/agents/tools.md](agents/tools.md).
