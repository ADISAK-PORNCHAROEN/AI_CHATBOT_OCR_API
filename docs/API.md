# API contract (observed)

Status: Describes current source behavior; owner acceptance not established
Last reviewed: 2026-11-29; working-tree state

Routes are registered by `main.py` and `controller/chatController.py`. No authentication, authorization, or version negotiation is implemented in the inspected routes.

| Method and path | Input | Observed response |
| --- | --- | --- |
| `GET /` | None | `{"status":"ok","message":"Service is running"}` |
| `GET /api/v1/healthcheck` | None | `{"status":"ok"}` when `ChatService.healthcheck()` succeeds; controller maps non-OK to 503 and other exceptions to 500. It does not check PostgreSQL or the external provider. |
| `POST /api/v1/chat` | `multipart/form-data`; required `message` string; optional `file` upload. Supported extensions are `.pdf`, `.png`, `.jpg`, and `.jpeg`, subject to the OCR service's current advertised media types and upload limit. | Without a file and with a question: `answer`, `process_time`. With a file: those fields plus sanitized `filename`. Some failures return HTTP errors with details. |
| `POST /api/v1/chat/completions` | JSON object with `messages`: an optional initial `system` message followed by `user`/`assistant` text messages, ending with `user`. | JSON `{"answer":"..."}`; 422 for invalid input; 503 for provider failures. Uses configured Gemma directly without retrieval. |

## Behavior notes

- The upload branch submits the whole PDF or image to `OCR_SERVICE_BASE_URL` using the service's asynchronous job API. At the last live inspection, `/api/v1/ocr/capabilities` advertised `application/pdf`, `image/png`, and `image/jpeg`, with a 20 MiB maximum. The application checks these capabilities before creating a job.
- OCR returns page text only after a completed job state. For partial jobs, completed pages are used and failed/pending pages are ignored; a job with no readable page text fails before vector insertion. OCR upstream bodies and extracted text are not included in error responses or application logs.
- An upload is inserted before Gemini answer generation. If Gemini is unavailable, the request may return HTTP 500 even though its OCR text/vector was already persisted.
- An uploaded file is stored under the process working directory's `uploads/` folder. Successful-file retention is not defined by an owner.
- Error status and response details are implementation observations, not accepted compatibility guarantees.

Source: `main.py`, `controller/chatController.py`, `services/chatService.py`, `helpers/helper.py`.
