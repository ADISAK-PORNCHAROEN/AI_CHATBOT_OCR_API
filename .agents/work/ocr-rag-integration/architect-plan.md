# OCR integration design arena

## Phases
- [x] Ground the problem in the current upload/RAG flow and live OpenAPI.
- [x] Produce two structurally distinct design sketches in isolated artifact paths.
- [x] Cross-judge with a different model family if the configured pool permits it. The configured pool is GPT-only, so this review is skipped.
- [x] Score both candidates against the same observable contract and choose a base.
- [x] Graft only useful points from the losing candidate and record rejected choices.
- [x] Verify the synthesized signatures and data shapes against current source/API facts.

## Artifact

Each runner writes one caller-first architecture sketch with signatures, domain state, module ownership, error/partial-page policy, configuration, tests, and live E2E proof. No runner edits application code.

## Rubric

1. Sends one whole file per upload and models the observed asynchronous job/page states.
2. Preserves the chat route, success response shape, whole-document embedding, `chat.documents` schema, and Gemini retrieval path.
3. Validates OCR media types/size and rejects empty/failed OCR before persistence without embedding error strings.
4. Bounds network waits, handles the documented terminal states, and cleans up only its own OCR job.
5. Uses no unnecessary dependency and supports mock tests plus a safe synthetic live E2E that verifies a 1024-dimensional stored vector and a follow-up RAG answer.

## Runner setup

Two independent candidates use `gpt-6-luna` at xhigh. The configured cross-judge is `gpt-6.1-sol`; both are in the GPT model family, so the different-family review will be skipped rather than violate the project model restriction.
