# Candidate 1: one whole-file OCR transaction

## Problem

`POST /api/v1/chat` must remain a synchronous question-and-optional-file endpoint with the same success fields, and its RAG boundary is one combined OCR string inserted once into `chat.documents` before retrieval and Gemini. The current upload code instead counts pages locally, starts one Typhoon request per page, and lets OCR transport live in `helpers/embedding.py`. The replacement service accepts one whole file asynchronously, so the chat request must wait for a remote job while keeping job IDs, polling, page schemas, cleanup, and OCR failure policy out of the RAG and route layers. The service advertises PDF/JPEG/PNG, 20 MiB uploads, pixel limits, and a 3,600-second job TTL; it does not document auth or every failure response.

## Usage (caller's view)

The controller contract stays as it is for successful calls:

```python
# Existing public HTTP call; no OCR job details cross the chat API.
response = await client.post(
    "/api/v1/chat",
    data={"message": question},
    files={"file": ("report.pdf", pdf_bytes, "application/pdf")},
)
# Upload success: {"answer": ..., "process_time": ..., "filename": ...}
```

The upload branch in `ChatService` calls one OCR operation and then keeps the existing RAG sequence:

```python
async def process_chat(question: str, file: UploadFile | None = None):
    if file is not None and file.filename:
        filename = secure_filename(file.filename)
        try:
            ocr_text = await ocr_client.extract_text(
                filename=filename,
                source=file.file,
            )
            document_text = clean_markdown(ocr_text)
            add_documents(document_text)       # one combined row/vector
            answer = clean_markdown(generate_response(question))
            return {"answer": answer, "process_time": elapsed(), "filename": filename}
        finally:
            await file.close()                 # service still owns UploadFile
```

Question-only calls bypass OCR and retain the current retrieval/answer path:

```python
answer = clean_markdown(generate_response(question))
return {"answer": answer, "process_time": elapsed()}
```

Tests call the same `OCRClient.extract_text(filename=..., source=...)` operation with an in-memory binary stream and a fake HTTP transport. No caller receives a job object or has to sequence OCR methods.

## Shape

### Module map

| Module | Responsibility after replacement |
| --- | --- |
| `controller/chatController.py` | Keep `POST /api/v1/chat` request and successful response shape unchanged. |
| `services/chatService.py` | Validate through the OCR client's accepted-file policy, await one whole-file text result, call `add_documents` once, call `generate_response`, preserve the sanitized filename and response fields, and close the upload. |
| `helpers/ocr_client.py` | Own the OCR service URL and wire format, bounded upload read, extension-to-media-type mapping, job creation/polling/pages/deletion, terminal-state policy, normalization, deadlines, and safe typed errors. Expose only `OCRClient` and its `extract_text` operation. |
| `helpers/embedding.py` | Remove Typhoon imports/client and `process_document`; keep embedding insertion, retrieval, and response generation unchanged. |
| `helpers/helper.py` | Keep filename sanitization and answer/document Markdown cleanup. Remove or retire the old OCR allowlist/page-count path when no longer referenced; it must not retain a conflicting `.txt` acceptance list. |
| `tests/` | Replace Typhoon-specific expectations with OCR client contract tests and a service orchestration test; retain storage/RAG regression coverage. |

`OCRClient.from_env()` constructs configuration without network I/O. It uses `OCR_BASE_URL` (default `http://192.168.1.112:8001`) and operation-local async HTTP transport, so imports do not open a connection. No auth header is sent because the observed OpenAPI has no security scheme. Internal wire DTOs and HTTP response objects stay private to `helpers/ocr_client.py`; exact JSON member names must match the observed OpenAPI schema rather than being guessed from this sketch.

### Types and signatures

```python
from enum import StrEnum
from pathlib import Path
from typing import BinaryIO
from uuid import UUID

class JobState(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"

class PageState(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass(frozen=True)
class OCRPage:
    number: int
    state: PageState
    original_text: str | None

@dataclass(frozen=True)
class OCRJob:
    id: UUID
    state: JobState

class OCRClientError(Exception): ...
class UnsupportedOCRInput(OCRClientError): ...
class OCRDeadlineExceeded(OCRClientError): ...
class OCRProtocolError(OCRClientError): ...
class OCRFailed(OCRClientError): ...
class OCRNoText(OCRClientError): ...

class OCRClient:
    @classmethod
    def from_env(cls) -> "OCRClient": ...  # not implemented

    async def extract_text(self, *, filename: str, source: BinaryIO) -> str:
        """Read and validate one upload, await one OCR job, return normalized text."""
        ...  # not implemented
```

Private methods keep the protocol in one owner:

```python
async def _create_job(client, upload: _PreparedUpload) -> UUID: ...
async def _wait_for_terminal(client, job_id: UUID, deadline: float) -> JobState: ...
async def _read_pages(client, job_id: UUID) -> tuple[OCRPage, ...]: ...
async def _delete_job_once(client, job_id: UUID) -> None: ...
def _combine_pages(state: JobState, pages: tuple[OCRPage, ...]) -> str: ...
```

Bodies are intentionally not implemented in this design. The public surface is one method: callers provide a filename and standard binary stream and receive a string. It hides multipart encoding, job lifecycle, polling, terminal status rules, page order, and cleanup. It does not expose HTTPX types, wire DTOs, or a series of caller-coordinated stages. This keeps the call chain from upload to RAG within `ChatService` plus the OCR client (per interface-depth and minimize-reader-load principles).

### Job lifecycle and retry rules

The state machine is explicit:

```text
create once -> queued/processing -> poll until completed/partially_completed/failed
                                     |                         |
                                     +-> pages on completed ---+
                                     +-> pages on partial -----+ -> normalize -> delete once
                                     +-> no pages on failed --------------------> delete once
```

`queued` and `processing` are the only polling states. `completed`, `partially_completed`, and `failed` are terminal. An unknown status, malformed UUID, a terminal/page-state contradiction, or a malformed page record is an `OCRProtocolError`; it is not coerced to success. The client gets pages only for the two successful terminal states. `failed` is fatal even if a server happens to retain some page text.

`POST /api/v1/ocr/jobs` is non-idempotent in the documented contract. Send it once. If the request times out after the server may have accepted it, return a generic submission failure without retrying; the client cannot safely discover or delete an unknown job, and server TTL is the only documented cleanup fallback. Poll and page GETs may retry bounded transport failures because they are reads, within the same total deadline. Send DELETE once in `finally` after a UUID is known. A cleanup failure is logged as a safe category and does not replace the original OCR result/error; the server TTL bounds leaked jobs. No idempotency header or undocumented cancellation/status behavior is assumed.

Use monotonic time for one job deadline. Proposed defaults: 3 seconds to connect, 10 seconds per HTTP request, 1 second poll interval, and 300 seconds total from accepted job creation to terminal state. Clamp each request timeout to remaining time. Make these settings configurable; keep the total below the observed 3,600-second retention. The 300-second synchronous wait is a proposed operational default, not an observed OCR SLA.

### File and page rules

- Read at most 20 MiB plus one byte before job creation; reject larger files locally. Do not write successful uploads to `uploads/` merely to submit them. The service that received the upload remains responsible for closing it.
- Accept `.pdf`, `.png`, `.jpg`, and `.jpeg`, mapping suffixes to `application/pdf`, `image/png`, or `image/jpeg`. Derive media type from the sanitized suffix, not the client-provided MIME header. Reject `.txt`; the OCR backend does not advertise it. Do not count/split PDF pages or create per-page jobs.
- Let the OCR service enforce 25M pixels/page and 80M pixels/file. `max_pages=null` means this client adds no page-count ceiling. The current queue and worker capabilities are not used as client-side assumptions.
- For a successful terminal job, normalize page records in their documented page-number order. If the OpenAPI does not define an ordinal or stable response order, treat that as a contract gap and fail closed rather than inventing an order. Use `original_text` only; null means empty text. Do not reconstruct text from `lines`, whose text shape/order is not specified here, and do not include page `errors` in output.
- For `completed`, require every returned page to be completed; any pending, processing, or failed page contradicts the job state and is a protocol error. For `partially_completed`, include only completed pages and ignore failed pages; pending/processing pages are a protocol error. Join nonblank page text in page order with one newline and trim outer whitespace. Apply the existing `clean_markdown` at the service boundary before embedding.
- If a completed or partially completed job yields no usable text, raise `OCRNoText` and do not insert an empty vector. A partial job with at least one usable completed page is accepted and proceeds through the unchanged single-row RAG flow. This is the explicit partial-status policy.

### Safe errors and chat boundary

`OCRClientError` subclasses carry a stable category, never raw provider text, page errors, submitted bytes, or upstream response bodies. `ChatService` maps unsupported suffix to the existing 400 class, oversized upload to 413, job deadline to 504, and backend/protocol/failed/no-text outcomes to generic 502/422 client-safe details. Preserve the existing success JSON keys and sanitized filename. Do not pass `str(exc)` from HTTP transport or the OCR server into `HTTPException`; do not log page text, filenames, request bodies, auth data, or provider bodies. Logs may record a category, upstream status code, elapsed time, and whether cleanup succeeded. These error status choices are proposed local behavior; the OCR API's undocumented failures are not inferred.

OCR runs before `add_documents`. Any OCR error therefore leaves `chat.documents` untouched. On accepted partial output, insert exactly one combined text/vector, then retain the existing latest/retrieval/Gemini sequence. The chat controller, table schema, retrieval SQL, and no-file path need no new OCR knowledge.

### Verification plan

- Client unit tests with a fake HTTP transport: 202 + UUID extraction, multipart field name `file`, single submission, queued/processing polling, both success terminal states, failed state, page ordering, nullable text, null/blank pages, partial page selection, malformed/unknown status, request deadline, read retry bound, no retry after ambiguous create, one cleanup attempt on success/failure, and cleanup failure not masking the primary result. Assert provider body and page text never appear in exception strings or logs.
- Service tests with fake OCR/embedding/Gemini: one extraction for one upload, one `add_documents` call with one combined string, then one answer call; partial text follows the same flow; OCR error makes no DB insert; question-only calls never invoke OCR; upload response preserves `answer`, `process_time`, and sanitized `filename`.
- Replace `test_process_document_still_calls_typhoon_ocr` and Typhoon module stubs in regression tests with the new client tests. Keep `test_storage_schema.py` assertions that embedding insert/retrieval still address `chat.documents` and its 1024-dimensional vector.
- Future live E2E is opt-in only; it is not run by ordinary unit discovery. Use a dedicated disposable OCR service/database and a one-page synthetic PDF created in a temporary directory. Submit it through `POST /api/v1/chat`, assert the unchanged success response and that one exact synthetic content row was inserted, then delete only that row by its captured ID in `finally`. If real Gemini is included, use a dedicated test credential and synthetic prompt/document only. Never use a shared/production database or real documents. Assert OCR job deletion where the backend's documented response permits it; a submission timeout without a returned UUID remains covered by the TTL limitation.

## Synthesis decision

This is Candidate 1's independent sketch. Base selection and graft decisions belong to the picker; this runner makes no synthesis claim.

## Tradeoffs accepted

- We accept one bounded in-memory upload read up to 20 MiB in exchange for removing successful local-file retention and the local PDF render/page-pool path.
- We accept a synchronous request that may wait up to the configured job deadline in exchange for keeping the public chat response and existing RAG contract.
- We accept that a timed-out non-idempotent submission can leave an unaddressable job until TTL expiry in exchange for avoiding duplicate OCR jobs.
- We accept indexing only completed pages from `partially_completed` jobs in exchange for preserving useful text when one page fails; failed pages are omitted without pretending the document was complete.
- We accept relying on the backend for per-page and total pixel enforcement because it owns PDF/image decoding and advertises those limits.

## Alternatives considered

- **Put all HTTP calls and job polling in `ChatService`:** rejected. It hides little behind the service and makes orchestration depend on multipart details, status strings, page wire types, deadlines, and deletion policy. A future service edit can skip cleanup or embed partial/error text because it sees protocol internals. The single-method client hides those coupled rules from the caller.
- **Submit one OCR job per locally counted PDF page and merge in the service:** rejected. It preserves the old temporal shape but duplicates the backend's whole-file/page work, requires local PDF parsing, can exceed the advertised pending queue, and scatters ordering/failure policy between the service and OCR API. One upload must map to one OCR job.
- **Change `/chat` to return a job ID and make the caller poll:** rejected. It would expose OCR lifecycle to API consumers and change the required synchronous response contract.

## Open questions and risks

- Is a 300-second maximum synchronous chat wait acceptable for the deployed API/gateway, or should the configured deadline be lower?
- Does the checked OpenAPI guarantee a page ordinal or response order, and what are the exact JSON field names for job UUID, job status, and page status? The adapter must pin those documented names before implementation.
- Should `partially_completed` results be accepted when at least one page has text, as proposed, or should any failed page fail the entire chat upload?
- Does the deployment owner approve sending the synthetic live E2E fixture and resulting prompt to the OCR/Gemini services over the configured network, and is there a dedicated database available? The observed OCR URL is plain HTTP and documents no auth scheme.
- The capability response gives pixel and upload caps but no maximum page text/JSON response size. Should the client enforce a configurable response-byte ceiling?

## Next implementation step

Implement the isolated `helpers/ocr_client.py` contract and its fake-transport tests first, then replace the upload branch's Typhoon/page-pool calls with one `extract_text` call while preserving the RAG and response boundary.
