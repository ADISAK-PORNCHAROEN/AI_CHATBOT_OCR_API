# Security model (source observations)

Status: Initial source map; owner decisions and deployment review remain open
Last reviewed: 2026-11-29; working-tree state

This is a source-derived review map, not a vulnerability scan or certification. Confirm reachability and deployed controls before treating an observation as a finding.

## Assets and trust boundaries

| Asset / boundary | Source evidence | Questions and review focus |
| --- | --- | --- |
| Questions and uploaded files | Multipart `message` and `UploadFile` enter through `controller/chatController.py`; the service validates an extension then writes under `uploads/`. | Who may call the route? What file sizes, content types, and retention are accepted? The code has no visible size limit; confirm proxy/server limits and deployed exposure. |
| Local upload storage | `config.py` derives the directory from the working directory; `services/chatService.py` writes sanitized filenames. | Files with the same sanitized name may share a path. Confirm isolation, overwrite behavior, cleanup, permissions, and retention. |
| Document text and vectors | `helpers/embedding.py` stores content and embeddings; `db.py` defines a table without owner/tenant fields. | Who may retrieve stored documents? What deletion and tenant boundaries are required? No user or tenant ownership control is visible in the table or query. |
| OCR service and uploaded content | `helpers/ocr_client.py` sends a whole file to the configured `OCR_SERVICE_BASE_URL`. The inspected service's OpenAPI has no authentication scheme; the current configured URL uses plain HTTP on a private LAN. | Verify service ownership, network isolation, transport protection, data residency, retention, and whether uploaded documents may be sent there. These policies are not in the repo. |
| Gemini chat credentials and content | `helpers/gemini_chat.py` reads `GEMINI_API_KEY` and sends a prompt containing the user question and retrieved document text to Gemini. `GEMINI_MODEL` selects the model. | Google's [Gemini API pricing page](https://ai.google.dev/gemini-api/docs/pricing) currently labels free-tier Gemma 4 content as used to improve Google products, and shows no paid Gemma 4 tier. Confirm current terms and owner approval before sending sensitive documents. The repository does not establish an approved provider-data policy. |
| Runtime/deployment | `docker-compose.yml` passes environment values and attaches to an external network; `Dockerfile` builds and runs the project with uv. `pyproject.toml` and `uv.lock` define dependency sources and resolved versions; Torch is pinned to an explicit PyTorch CPU index on Linux and Windows. | Confirm network exposure, secret injection, database isolation, TLS termination, image provenance, and which variables are required. Actual deployment is not available here. |
| Error and operational data | Controller returns exception text for some HTTP 500 responses; code prints processing errors and timing. | Review whether exception text or user/document data can disclose sensitive internals; confirm logging and monitoring policy. |

## Observed controls and unknowns

- `helpers/helper.py` applies an extension allowlist for PDF/PNG/JPEG and `secure_filename()` strips directory components and restricts characters. `helpers/ocr_client.py` checks the live OCR media types and upload limit before remote transfer. The chat service writes to local disk before that check; no pre-write disk size limit, content-signature validation, or collision-avoidance strategy is established.
- The API routes show no authentication, authorization, rate limit, or document ownership check. Whether an upstream gateway supplies controls is unknown.
- `main.py` configures CORS with `allow_origins=["*"]`; allowed origins do not establish authorization.
- `.gitignore` excludes `.env*`, but actual secret handling and deployment settings have not been inspected. The unused `SECRET_KEY` Compose variable was removed because no application source reads it.
- `helpers/embedding.py` concatenates the user question and retrieved document text into a prompt before calling `helpers/gemini_chat.py`. Prompt-injection defenses and provider-side behavior are not established.
- Some exception paths return `str(e)` as an HTTP error detail. Runtime reachability and information exposure require validation against the deployed boundary.
- Manual review for the OCR upload change considered OWASP WSTG v4.2 [WSTG-BUSL-08](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/08-Test_Upload_of_Unexpected_File_Types/) (unexpected file types) and [WSTG-BUSL-09](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/10-Business_Logic_Testing/09-Test_Upload_of_Malicious_Files/) (malicious uploads). Unit checks cover the advertised extension allowlist and safe upstream error handling; no malicious-file dynamic test or security scanner was run.

## Review criteria

For relevant code changes, trace input → validation/transformation → filesystem, database, or provider sink. Consider OWASP Top 10:2025 categories A01 (access control), A02 (configuration), A03 (supply chain), A05 (injection), A06 (design), and A10 (exception handling) only where the changed path makes them applicable. Do not claim these categories were tested merely because they appear here.

Use the project `security-review` skill for every code/security/dependency/executable-configuration diff. This setup did not run a scanner or security tests. No ASVS requirement IDs were selected; read the exact pinned requirement before using one. The owner must establish authentication and tenant rules, upload limits and retention, provider/privacy policy, deployment exposure, and incident reporting.
