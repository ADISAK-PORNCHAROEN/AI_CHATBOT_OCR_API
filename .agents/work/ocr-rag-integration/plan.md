# OCR service to RAG integration

## Phase A: Frame
- [x] Read the principles section of `poteto-mode`.
- [x] Select the `figure-it-out` workflow for this cross-boundary integration.
- [x] Define falsifiable completion checks, scope, and rigor.
- [x] Confirm the OCR API contract, service health/capabilities, current API contract, and DB baseline.

## Phase B: Design
- [x] Trace the upload, OCR, embedding, retrieval, and answer path with `how`.
- [x] Compare two OCR integration shapes with `architect` and screen design red flags.
- [x] Synthesize one design and write the verified implementation phases.
- [x] Capture the four-item throughput checkpoint.

## Phase C: Run
- [x] Build mock tests for the OCR job lifecycle and failure boundaries.
- [x] Replace the Typhoon OCR path with the selected OCR service client.
- [x] Align upload validation, environment wiring, dependency metadata, tests, and docs with the observed API contract.
- [x] Run unit and mocked integration checks with `uv`.
- [x] Restart the local backend and run live synthetic-file E2E attempts through OCR, PostgreSQL, retrieval, and Gemini. The first upload turn returned HTTP 200 and the live answer contained the marker; the immediate follow-up returned HTTP 500 from Gemini upstream HTTP 503.
- [x] Confirm a 1024-dimensional vector, verify two-turn retrieval/response through the live OCR+DB flow with Gemini mocked, and remove only test-created OCR jobs, files, and DB rows. The direct live Gemini second-turn check remains unverified because of the 503.

## Phase D: Audit
- [x] Append decisions and real verification evidence to `decisions.tsv`.
- [x] Audit the transcript and log before handoff.
- [x] Record cross-model review availability.

## Phase E: Verify
- [x] Confirm route and response shape stayed stable and no OCR runtime path uses Typhoon.
- [x] Complete manual security and diff review.
- [x] Report live E2E verdict and any remaining gap.

## Completion predicate

The existing `POST /api/v1/chat` accepts a synthetic PDF, sends it to the documented OCR job API, waits for completed or partially completed page text, embeds that text with the existing BGE-M3 model, and inserts one row in `chat.documents` with a 1024-dimensional vector. The upload response keeps the existing answer/process_time/filename shape. A subsequent question-only request retrieves that stored synthetic text and the live Gemini answer contains the unique token in the document. The test removes only the exact row and local file it created and deletes its own OCR job. Existing routes and unrelated DB data remain intact. Unit/mock tests cover OCR success, terminal failures, transport errors, and empty OCR output. If live E2E cannot run, the completion verdict is not verified.

Provider fallback: if live Gemini returns an upstream error after the first successful upload turn, record that partial live result and the safe status, then complete the two-turn OCR/PostgreSQL/RAG verification with only Gemini generation mocked. Do not label that fallback as a full live-provider pass.

## Scope and rigor

Expected production scope is one OCR client module, the upload orchestration, file-type validation, dependency/environment wiring, and focused tests/docs, roughly 7–10 files. The work crosses the FastAPI upload boundary, a remote asynchronous OCR service, a shared PostgreSQL database, and Gemini. Rigor is high because one E2E run writes a row to the shared remote DB and creates a retained OCR job. The baseline DB is empty. All live test data is synthetic and uses a unique marker; cleanup is exact-match only.

## Throughput checkpoint
- [x] **Blocking first steps.** Read the OCR OpenAPI contract, inspect the current upload/RAG path, confirm OCR and DB reachability, and record API/test/database baselines before code or external writes.
- [x] **Independent workstreams.** OCR protocol design and read-only source exploration are independent; implementation, client tests, runtime config, and live DB flow share one contract and one code owner.
- [x] **Shared mutable state.** The OCR server has one worker and a small retained-job limit, and `chat.documents` is shared. Run live tests serially, create one synthetic job/row at a time, and delete only exact test artifacts.
- [x] **Smallest safe decomposition.** Use one implementation owner for the schema-aware OCR/RAG path; have the lead review and run the controlled E2E because helper, API, and DB behavior must agree.

## Selected workflow

`figure-it-out` with the `Feature` playbook's how, architect, ownership, and proof requirements. The API protocol was not known before reading OpenAPI, so the client must model the observed asynchronous job lifecycle rather than assume a synchronous OCR response.
