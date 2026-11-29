# Testing and verification

Status: Standard-library Gemini response, OCR-service client, upload-flow, and vector-storage regression tests are available
Last reviewed: 2026-11-29; uncommitted working-tree state

## Current capability

The unit suite checks the no-document fast path, Gemini stream assembly, empty output, safe provider failures, OCR capabilities/job polling/page extraction/error handling, upload orchestration, and the `chat.documents` insertion/retrieval query shape. It uses local fakes and does not need `.env.local`, PostgreSQL, or an OCR/Gemini provider request. `scripts/e2e_ocr_rag.py` is a separate live synthetic check that requires the local API, configured OCR service, PostgreSQL, and Gemini. No coverage, lint, type-check, or CI configuration was found.

Live verification on 2026-11-29: OCR recognized the synthetic marker; the real file-upload request returned HTTP 200 with the existing response fields; `chat.documents` stored a 1024-dimensional vector; and the live Gemini answer contained the marker. The immediate follow-up request returned HTTP 500 because Gemini returned upstream HTTP 503, so the second-turn live-provider check remains unavailable. The exact test row and upload file were removed. The separate live OCR/RAG E2E with Gemini mocked passed both turns and confirmed the retrieval prompt contained the marker; it also confirmed OCR job deletion.

| Check | Exact command | Owner / scope | Current status |
| --- | --- | --- | --- |
| Automated tests | `uv run --locked --env-file .env.local python -m unittest discover -s tests -v` | OCR job client, upload orchestration, response adapter, and vector persistence/retrieval using local fakes | Available; no live provider, DB, or uploaded content is used. |
| Live synthetic E2E | `uv run --locked --env-file .env.local python -m scripts.e2e_ocr_rag` | Upload a generated PDF through the API, verify one 1024-dimensional row, ask a second RAG question, and clean the exact marker/file | Latest run: upload response and first answer passed; follow-up returned HTTP 500 from Gemini upstream HTTP 503; row/file cleanup passed. |
| Live OCR/RAG with mock Gemini | `uv run --locked --env-file .env.local python -m scripts.e2e_ocr_rag_mock_gemini` | Exercise FastAPI, live OCR, BGE-M3 embedding, PostgreSQL insert/vector dimensions, actual RAG retrieval, and both response shapes; mock only Gemini generation | Passed; synthetic OCR job, row, and upload file cleanup confirmed. |
| Coverage | Not configured | No measured source scope, threshold, or report path was found | Unavailable. |
| Lint / type checks | Not configured | No project configuration or CI command was found | Unavailable. |
| Local API runtime | `uv run --locked --env-file .env.local uvicorn main:app --host 127.0.0.1 --port 5000` | Host backend with configured OCR and database | Started successfully; `GET /api/v1/healthcheck` returned HTTP 200. |
| Docker Compose runtime | `docker compose --env-file .env.local config --quiet` | Compose syntax only; does not start containers | Configuration validated; container startup not run. |

## Selecting checks for future changes

Use `.agents/skills/test-engineering/SKILL.md` and its `references/testing-contract.md`. Establish expected behavior from an owner-approved requirement; current implementation alone does not define product acceptance.

- Pure helpers in `helpers/helper.py`: unit-level cases for extension, filename, and Markdown behavior. OCR protocol behavior belongs in `helpers/ocr_client.py` tests.
- Controller/service or provider/database interactions: integration cases with isolated files, database rows, and fake or controlled provider responses.
- Critical user journey: add an end-to-end check only after the owner defines that journey and its success/failure criteria.
- Security-sensitive input or persistence changes: include negative and recovery cases, then review through `.agents/skills/security-review/SKILL.md`.

The automated suite covers the OCR service protocol and persistence boundaries with mocks. It does not replace the live synthetic E2E, which exercises the configured API, OCR service, database and Gemini. Do not run tests against production services or real user documents.
