# OCR job integration: candidate 2

## Problem

Replace the synchronous, per-page Typhoon calls with the asynchronous OCR job API while keeping `POST /api/v1/chat` synchronous and preserving its successful response fields and downstream path: one combined OCR string, one `chat.documents` embedding insert, retrieval, then Gemini. The current `ChatService` owns the chat request workflow, while `helpers/embedding.py` mixes OCR transport with embedding and retrieval. The new backend accepts one file per job and exposes a multi-step lifecycle, so the design needs to keep that protocol out of both the HTTP controller and the RAG helpers. Product acceptance for the currently observed file and error behavior is not recorded by an owner.

## Usage (caller's view)

The route remains the same. A caller uploads one supported document and receives the established upload response shape after OCR, embedding, retrieval, and answer generation finish:

```python
# Existing HTTP request; internal dependency is composed when the app starts.
result = await request.app.state.chat_service.process_chat(question=message, file=file)
# Upload result: {"answer": str, "process_time": str, "filename": str}
```

An uploaded PDF or image follows one extraction call regardless of its page count:

```python
text = await self.ocr_service.extract_text(staged_upload)
add_documents(clean_markdown(text))       # one combined document row
answer = generate_response(question)      # existing retrieval -> Gemini path
return {"answer": clean_markdown(answer), "process_time": elapsed, "filename": safe_name}
```

A question without a file continues through retrieval and Gemini without starting an OCR job:

```python
result = await request.app.state.chat_service.process_chat(
    question="Summarize the latest upload", file=None
)
# Question-only result: {"answer": str, "process_time": str}
```

The caller does not see a job ID, poll interval, page wire model, or cleanup operation. `ChatService` coordinates the chat-level operation; `OCRService` supplies the single text-extraction capability.

## Shape

### Module map

- `controller/chatController.py` keeps the multipart route and response boundary. It still delegates to `ChatService.process_chat()`.
- `main.py` composes one `ChatService` with an `OCRService` and transport during app setup. The controller obtains that instance from app state, so tests can construct the same service with a fake OCR dependency.
- `services/chatService.py` owns upload validation and bounded temporary staging, invokes its injected `OCRService.extract_text()`, and then calls the existing `add_documents()` and `generate_response()` sequence. It applies the same markdown cleanup and returns the same successful response fields.
- `services/ocrService.py` owns the OCR job state machine, poll budget, page selection, text combination, and best-effort job deletion. Its public surface is one operation: extract text from a staged file.
- A private `_OCRTransport` in `services/ocrService.py` owns HTTP requests and parsing. It uses `httpx.AsyncClient`, sends multipart `file` to `POST /api/v1/ocr/jobs`, reads `GET /api/v1/ocr/jobs/{job_id}` and `GET /api/v1/ocr/jobs/{job_id}/pages`, validates `DELETE /api/v1/ocr/jobs/{job_id}` returns 204, and parses responses into private domain types. No OpenAPI response model or raw JSON is re-exported.
- `helpers/embedding.py` owns the existing embedding insert, retrieval, and Gemini orchestration. The Typhoon client and `process_document()` leave this module; `add_documents()` and `generate_response()` keep their current roles.
- `helpers/helper.py` keeps filename sanitization and gains a single extension-to-media-type mapping for PDF, PNG, and JPEG. The old PDF page counter is no longer part of upload processing.
- `config.py` supplies the OCR base URL, upload cap, request timeouts, poll deadline, and delete timeout. The configured base URL defaults to the supplied `http://192.168.1.112:8001`. No authentication header is sent because the inspected OpenAPI declares no security scheme; this does not assert that the service is safe to expose without network controls.
- `pyproject.toml` and `uv.lock` add `httpx` as a direct dependency and remove Typhoon/OpenAI OCR packages plus PyMuPDF if the page-count helper is removed and no other imports remain. The project targets Python 3.11, so use `NewType` or `TypeAlias` for the UUID alias rather than Python 3.12's `type` statement.

### Types and signatures

Types below are internal to `services/ocrService.py`; HTTP status codes, JSON field names, and provider error bodies stay at the transport boundary.

```python
OCRJobId = NewType("OCRJobId", UUID)

class JobStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    PARTIALLY_COMPLETED = "partially_completed"
    FAILED = "failed"

class PageStatus(StrEnum):
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"

@dataclass(frozen=True)
class StagedUpload:
    path: Path
    filename: str       # sanitized display name, also sent as multipart filename
    media_type: str     # derived from supported suffix, not trusted from client header
    size_bytes: int     # counted while staging

@dataclass(frozen=True)
class OCRPage:
    response_position: int
    status: PageStatus
    original_text: str | None

class OCRFailure(Exception):
    kind: Literal["transport", "protocol", "job_failed", "deadline", "no_text"]

class OCRService:
    def __init__(self, transport: _OCRTransport, limits: OCRLimits): ...
    async def extract_text(self, upload: StagedUpload) -> str: ...

class _OCRTransport(Protocol):
    async def submit(self, upload: StagedUpload) -> OCRJobId: ...
    async def status(self, job_id: OCRJobId) -> JobStatus: ...
    async def pages(self, job_id: OCRJobId) -> Sequence[OCRPage]: ...
    async def delete(self, job_id: OCRJobId) -> None: ...

class ChatService:
    def __init__(self, ocr_service: OCRService): ...
    async def process_chat(self, question: str, file: UploadFile | None = None) -> dict[str, str]: ...
```

`OCRLimits` is one immutable settings object with maximum upload bytes, connect/upload/read/delete timeouts, and the absolute job deadline. `OCRService` creates one job ID after a successful submission, polls that ID until a terminal state, fetches pages for completed or partially completed jobs, and always attempts deletion once it has an ID. No method retries submission.

### State and page rules

The remote state flow is `submitted -> queued -> processing -> completed | partially_completed | failed`. The first status read may already be `processing` or terminal. `queued` and `processing` are the only nonterminal states. A known terminal state ends polling; an unknown status or an impossible backward transition becomes a protocol failure. `failed` ends the chat upload with a safe OCR error and does not fetch pages. `completed` and `partially_completed` fetch the page list once.

For a completed job, collect nonblank `original_text` only from pages whose status is `completed`. For `partially_completed`, apply the same rule and use the available completed-page text; failed, pending, processing, null, and whitespace-only page results contribute no text. Join accepted pages in the backend's declared page order with a blank line separator, then let `ChatService` apply the existing markdown cleanup and call `add_documents()` once. `lines` and page `error` fields are parsed only as opaque transport data if needed for schema validation; they are excluded from the RAG text, database, logs, and public error details. If no completed page has usable `original_text`, return a safe processing error without inserting a row or calling Gemini.

The page-list order must be confirmed from the actual OpenAPI contract before implementation. If the response exposes a page number, sort by that number; otherwise preserve its documented order. Do not use completion order or invent ordering from page contents.

### File and resource rules

- Accept case-insensitive `.pdf`, `.png`, `.jpg`, and `.jpeg` suffixes, mapping them to `application/pdf`, `image/png`, and `image/jpeg`. Check the matching file signature while staging; do not trust `UploadFile.content_type`. The current `.txt` allowlist entry has no advertised OCR support and currently still enters PDF page counting; remove it from this upload path unless an owner confirms text-file compatibility.
- Copy the incoming upload to a uniquely named temporary file in bounded chunks, stopping once it exceeds the observed 20 MiB cap. Count bytes while copying rather than trusting a request header or `UploadFile.size`. Close the inbound upload and delete the temporary file in `finally` after OCR succeeds or fails. Keep the sanitized original name for the response.
- Submit the whole file once. The OCR service owns PDF rendering and page-level processing. Its current capability report gives 25M pixels per page, 80M total pixels, `max_pages=null`, two pending jobs, one worker, five retained jobs, and a 3600-second TTL. Enforce the 20 MiB chat upload cap locally; rely on the backend for rendered-pixel and queue policy because the chat process cannot validate those limits without duplicating its renderer or coordinating concurrent callers.
- The current API does not document auth, queue-saturation, expiry, or other error contracts. The adapter sends no credentials and treats any non-success HTTP response as a generic transport failure, retaining at most the numeric status internally. It never logs or returns response bodies, file bytes, page text, local paths, or request payloads.

### Polling, idempotency, and errors

Use a monotonic deadline for the entire job, defaulting to 600 seconds (below the observed 3600-second retention TTL). Poll with asynchronous sleep and bounded backoff from 250 ms to 2 seconds. Suggested network limits are 5 seconds to connect, 60 seconds for file submission, 15 seconds for status/pages reads, and 3 seconds for deletion. All limits are configurable and must be lower than the service's job TTL. A deployment whose HTTP request timeout is below the job deadline must lower this value or change its API contract; the chat route remains synchronous in this design.

Submission is attempted once because the API exposes no idempotency key. A submission timeout may leave a backend job whose ID was never received; do not resubmit, and let the backend TTL expire that orphan. A job ID that was received is polled repeatedly without creating another job. GET reads may retry only connection and timeout failures within the original deadline; an HTTP error is not retried because its semantics are undocumented. DELETE is attempted once in cleanup, with cancellation-safe bounded best effort; cleanup errors never replace the primary OCR result or error. Chat-level retries remain at-least-once: the current request and `chat.documents` schema have no idempotency key or upload identity. One successful chat invocation inserts one combined row, though a client retry can create another job and row.

Expose only stable safe chat errors: unsupported extension keeps the existing 400 detail; an oversized upload maps to 413; OCR transport, failed-job, malformed-response, or no-usable-text errors map to a generic 502 detail; the job deadline maps to 504. These are proposed chat API choices, not inferred OCR backend statuses. Never interpolate an upstream body, page error, provider exception, credential, document text, or filesystem path into HTTP details or logs. The existing database commit still happens before Gemini, so a Gemini failure after insertion retains the row as in the current flow.

### Interface depth

The public operation hides four HTTP calls, UUID and status parsing, polling timing, partial-page policy, page text combination, and cleanup. `ChatService` knows one extraction operation and the existing RAG sequence. The private transport contains endpoint paths and wire formats. This keeps call chains short while giving the OCR lifecycle one owner and preventing `helpers/embedding.py` from owning both OCR protocol and vector retrieval (`per interface-depth and information-leakage red flags`). File validation and response shaping remain at the chat boundary (`per boundary-discipline`). State changes are monotonic and repeated polling cannot resubmit a job (`per make-operations-idempotent`).

### Verification plan

- Use a fake `_OCRTransport` to cover `queued -> processing -> completed`, immediate terminal status, `partially_completed` with good and failed pages, `failed`, unknown status, missing/null/blank text, page ordering, timeout, submit timeout without resubmission, GET connection retry within the deadline, no retry for HTTP errors, and cleanup after success and each failure path. Assert that text and upstream error bodies never appear in exceptions or captured logs.
- Construct `ChatService` with fake OCR, embedding, and Gemini functions. Assert one combined insert before answer generation for completed and partial jobs; no insert or Gemini call for failed/empty OCR; the question-only path never calls OCR; upload files close and temporary files disappear on success and failure; upload responses keep exactly `answer`, `process_time`, and sanitized `filename`.
- Retain the existing embedding response and storage schema regressions. Remove the Typhoon-specific test and Typhoon/OpenAI setup fakes once `helpers/embedding.py` no longer imports those packages. Run the repository's standard check with `uv run --locked python -m unittest discover -s tests -v` after implementation.
- Add a separately gated live end-to-end test using a generated, one-page PDF containing a unique synthetic marker. With `OCR_E2E=1`, configured OCR/Gemini settings, and the intended test database, send it through the real `POST /api/v1/chat`, assert the response shape, and confirm the marker occurs in the newly inserted `chat.documents` row. Check for the unique marker before the request and abort if it already exists. In `finally`, delete only row IDs created by this run, using parameterized `id` plus exact marker matching; never print the row content. The test exercises local OCR, embedding, retrieval, and Gemini with synthetic data. Keep it outside default unittest discovery because it transfers data and writes the configured database. Do not run it without authorization covering those actions.

## Synthesis decision

This is candidate 2 for the picker to compare. It recommends an OCR-specific service that owns the job lifecycle and offers `extract_text()` to `ChatService`; the picker should fill in the synthesis decision after comparing the independent candidates.

## Tradeoffs accepted

- We accept a new OCR service module and explicit settings in exchange for keeping job timing and page policy out of the already broad chat and embedding modules.
- We accept a local 20 MiB cap that must be reviewed if the OCR capability changes in exchange for rejecting oversized uploads before creating a backend job.
- We accept temporary local disk use and deterministic deletion in exchange for avoiding upload-sized memory copies and filename collisions.
- We accept that partial OCR is silent in the existing response body in exchange for preserving its response shape; completed page text still enters RAG.
- We accept that an ambiguous submit timeout can leave an OCR job until its TTL because the server exposes no idempotency key and the client has no job ID to delete.

## Alternatives considered

- **Put the full job state machine in `ChatService` and call a thin adapter's `submit/status/pages/delete` methods.** This aligns lifecycle work with the chat request, but makes `ChatService` coordinate transport steps, poll timing, partial-page policy, and cleanup. The job state is then easier to reimplement inconsistently at another OCR call site. `OCRService.extract_text()` hides more capability behind a smaller interface.
- **Expose the OCR job API directly from `controller/chatController.py` or `helpers/embedding.py`.** The controller would gain backend protocol knowledge; the embedding helper would couple vector storage/retrieval to job states and page parsing. Both shapes leak wire decisions into modules that already have separate boundaries.

## Open questions and risks

- Does the owner want `.txt` support preserved through a separate local text extraction path, or is dropping it acceptable given the advertised OCR media types?
- Does the pages response guarantee array order, and what exact page-number field and status/value spelling does its OpenAPI define?
- Is a 600-second synchronous OCR wait within the API server, proxy, and client request budgets, or is a shorter value required?
- Should the chat response expose that OCR was partial? The current upload response model has only `answer`, `process_time`, and `filename`.
- Does the OCR service require network-level authentication or allowlisting outside the inspected OpenAPI? No documented scheme was present, but that does not establish deployment exposure.
- Successful uploads are currently left under `uploads/`; retention has no owner-defined policy. This design treats staged files as temporary and deletes them on success as well as failure.

## Next implementation step

Implement `OCRService.extract_text()` and its fake transport tests first, then connect it to `ChatService` while keeping one combined text insert and the existing chat response contract.
