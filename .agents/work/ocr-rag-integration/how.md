# Current upload and RAG path

## Overview

`POST /api/v1/chat` receives a required multipart `message` and an optional file. `ChatService.process_chat()` owns the upload, OCR, embedding insert, retrieval, and answer response. The OCR output crosses into the existing RAG code as one combined text string, which becomes one database row and one 1024-dimensional BGE-M3 vector.

The replacement OCR backend is asynchronous. It accepts a complete file, returns a job UUID, and exposes job status and page results. The chat API can remain synchronous by waiting inside the existing request before it embeds or answers.

## Current flow

1. `controller/chatController.py` receives `message` and optional `UploadFile`, then calls `ChatService.process_chat()`.
2. `services/chatService.py` validates an extension, sanitizes and writes the file under `uploads/`, calls `get_pdf_page_count()`, and invokes `process_document()` once per page through a thread pool.
3. `helpers/embedding.py::process_document()` builds a Typhoon OCR request for one page. It parses `natural_text` and returns a string; many errors become strings instead of exceptions.
4. The service cleans page output, filters blank results, joins the remaining text, and calls `add_documents()` once. `helpers/embedding.py` embeds the entire string with `BAAI/bge-m3` and inserts it into `chat.documents`.
5. `generate_response()` embeds the question, retrieves nearest rows and the latest row, and passes the combined context to `helpers/gemini_chat.py`. The adapter collects the provider stream and returns one completed answer.
6. An upload response contains `answer`, `process_time`, and the sanitized `filename`. A question-only response contains `answer` and `process_time`.

## Live OCR contract

`POST /api/v1/ocr/jobs` accepts multipart field `file` and returns HTTP 202 with a UUID job. Its description and capability response identify PDF, PNG, and JPEG media types. Poll `GET /api/v1/ocr/jobs/{job_id}` until a terminal job status. Fetch `GET /api/v1/ocr/jobs/{job_id}/pages` for page text. Delete the job with `DELETE /api/v1/ocr/jobs/{job_id}` after reading its pages.

Job states are `queued`, `processing`, `completed`, `partially_completed`, and `failed`. Page states are `pending`, `processing`, `completed`, and `failed`. A page can carry nullable `original_text`, optional `lines`, and optional `error`; consumers must not assume every page contains text. OpenAPI lists HTTP 422 validation errors but does not document queue saturation, expiry, or other upstream failures. OpenAPI declares no auth scheme.

The live `/health` endpoint returned 200. `/api/v1/ocr/capabilities` reported PDF/JPEG/PNG, a 20 MiB file cap, `max_pages=null`, 25M pixels per page, 80M total pixels, two pending jobs, five retained jobs, one worker, and a one-hour job TTL. These are current observations; enforcement and unspecified failure statuses have not been tested.

## Boundaries and constraints

- The OCR client should hide multipart submission, status polling, page parsing, timeouts, and job cleanup behind a text-returning operation.
- The caller should submit one file once. The OCR server owns PDF rendering and page-level processing.
- Keep the current combined-text-to-embedding boundary, table shape, retrieval logic, and chat response fields.
- The current allowlist includes `.txt`, although the live OCR backend does not advertise text files. It also sends every accepted file through PyMuPDF page counting.
- Current `add_documents()` inserts and commits before Gemini runs. The table has no upload, owner, or test marker metadata, so the E2E harness must locate and delete its own exact synthetic row.
- The DB baseline was 0 rows. Existing unit tests pass but replace the OCR provider, database retrieval, and Gemini provider with fakes.

## Files read

`controller/chatController.py`, `controller/openapi_models.py`, `services/chatService.py`, `helpers/helper.py`, `helpers/embedding.py`, `helpers/gemini_chat.py`, `db.py`, `config.py`, `tests/test_embedding_response.py`, `tests/test_storage_schema.py`, `docs/API.md`, `docs/ARCHITECTURE.md`, `docs/SCHEMA.md`, and the OCR service `/openapi.json`, `/health`, and `/api/v1/ocr/capabilities`.
