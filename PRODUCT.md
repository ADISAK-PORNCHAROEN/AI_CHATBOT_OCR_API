# AI OCR API

Status: Not established by an owner
Last reviewed: 2026-11-28; source revision `2f909fa959b821f8ba8029732271b9b3f77a9aac`

## Evidence and intent

| Type | Statement | Source / owner |
| --- | --- | --- |
| Owner-approved intent | None recorded. The product's intended users, problem, data policy, and supported deployment are not established. | No product brief or owner decision was present in the inspected repository. |
| Source observation | The API accepts a question and optional file, runs OCR for uploaded files, persists text and embeddings, retrieves context, and asks a configured chat model for an answer. | `main.py`, `controller/chatController.py`, `services/chatService.py`, `helpers/embedding.py`, and `db.py`. |

## Users and purpose

Not established. An owner needs to confirm who uses the API, what problem it should solve, and whether uploaded documents are expected to be retained or shared with external providers.

## Critical journeys

| Journey | Trigger | Observable success | Failure behavior |
| --- | --- | --- | --- |
| Ask a question with an optional document | `POST /api/v1/chat` with multipart form data | Current source returns an answer and processing time; for the file branch it also returns a sanitized filename. Owner-approved success criteria are not established. | Current code returns HTTP errors on some failures and may retain a successfully processed upload. Accepted recovery and retention behavior are not established. |

## Scope and constraints

The code currently implements a FastAPI API, PostgreSQL vector persistence, a configured OCR service integration, Gemini chat, and local upload storage. These are implementation observations, not an approved product boundary. The owner should confirm supported file types, document retention, tenant/user isolation, provider use, expected availability, and public exposure.

## Acceptance examples

No owner-approved acceptance examples are recorded yet. Establish them with the product owner before treating current responses as the intended contract. Current observed endpoints are listed in [docs/API.md](docs/API.md).
