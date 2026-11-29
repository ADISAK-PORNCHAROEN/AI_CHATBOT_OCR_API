# OCR-to-RAG design synthesis

## Decision

Use Candidate 1's single `OCRClient.extract_text()` boundary in `helpers/ocr_client.py`. The client owns capabilities validation, one multipart job submission, bounded status polling, page normalization, and deletion of the known job ID. `ChatService` calls it once for the saved whole file, then keeps the existing one-string `add_documents()` and `generate_response()` flow. The chat route and successful JSON fields stay unchanged.

The client uses the Python standard library rather than adding HTTPX. Since the chat handler is async, run this bounded synchronous client call in `asyncio.to_thread()` so OCR polling does not hold the event loop. Keep the current local upload save/retention behavior; this change replaces OCR transport, not file retention.

## Candidate scores

Scores are 1 (weak) to 5 (strong), based on `architect-plan.md`.

| Criterion | Candidate 1: one client operation | Candidate 2: service plus transport |
|---|---:|---:|
| Whole-file async job lifecycle | 5 | 5 |
| Preserves chat and RAG boundary | 4 | 4 |
| Validates media/size and keeps errors safe | 4 | 5 |
| Bounds waits, avoids duplicate submits, cleans jobs | 5 | 5 |
| Small dependency surface and verifiable E2E | 5 | 3 |
| **Total** | **23** | **22** |

Candidate 1 wins by keeping one caller-facing text operation and avoiding app-state wiring, a second transport abstraction, and a new HTTP dependency. Candidate 2's bounded file-size handling and explicit transport/error coverage are retained. Its HTTPX dependency, `main.py` service composition, and temporary-upload retention change are rejected as unnecessary for this project boundary.

## Implementation details fixed by observed evidence

- Use one job per entire PDF/JPEG/PNG file. Do not count pages locally or submit one job per page.
- Read `/api/v1/ocr/capabilities` before submission and enforce its `supported_media_types` and `max_upload_bytes` values. Map only `.pdf`, `.png`, `.jpg`, and `.jpeg` to the observed MIME types; `.txt` is no longer accepted by this OCR path.
- Poll only `queued` and `processing`; treat `completed`, `partially_completed`, and `failed` as terminal. Use a monotonic overall deadline below the observed one-hour job TTL. Do not retry the non-idempotent create request.
- Sort returned pages by the documented `page_number`. For completed pages, use nonblank `original_text`, with the returned `lines[].text` as a fallback when `original_text` is null or blank. For partial jobs, include only pages whose status is completed. If no usable text remains, fail before `add_documents()`.
- Delete the OCR job once its UUID is known, in a `finally` path. A deletion failure must not replace the OCR result or original failure; the OCR service reports a one-hour retention TTL.
- Keep provider response bodies, page text, API keys, and uploaded file bytes out of logs and HTTP error details. Preserve the current 500 class for OCR processing failures with a safe detail.
- Keep `uploads/` success retention as observed. The live E2E uses a unique filename and removes only that file after verification.
- Remove `typhoon-ocr`, the `openai` client dependency, and Typhoon-only variables only after a repository-wide search confirms no other application consumer. Keep PyMuPDF because the E2E harness uses it to generate a synthetic PDF.

## Verification and tradeoffs

Mock tests exercise the OCR HTTP contract and chat orchestration without live services. A separate E2E command uses a high-contrast synthetic PDF and the real local backend, OCR service, PostgreSQL database, and Gemini provider. It verifies the answer contains the unique token, confirms one matching `chat.documents` row has a 1024-dimensional vector, asks a second question without a file, then deletes only rows containing its exact random token and the unique upload file. The configured database was empty at baseline; no existing row will be deleted.

Partial OCR keeps only successful page text, matching the current service's filter-and-join behavior. The chat response does not gain a partial-status field because that would change the existing contract. If every page is empty or failed, the request fails and the database is untouched.

The cross-judge was skipped because the configured architect runners and judge are all from the GPT family; the project model map does not permit a different-family reviewer.
