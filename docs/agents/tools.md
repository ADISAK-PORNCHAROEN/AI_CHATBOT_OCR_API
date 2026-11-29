# Project tool entry points

## Runtime

- Python runtime version: 3.11 in `.python-version` and `Dockerfile`.
- Container uses uv 0.11.7; use that version locally to keep lockfile behavior aligned.
- Declare direct dependencies in `pyproject.toml`; `uv.lock` records exact resolved versions. Torch uses the explicit PyTorch CPU index on Linux and Windows.
- Install and sync the local environment with `uv sync --locked`.
- Start locally with `uv run --locked --env-file .env.local uvicorn main:app --host 0.0.0.0 --port 5000`; set `OCR_SERVICE_BASE_URL`, `GEMINI_API_KEY`, and database values in the ignored `.env.local` file first. `GEMINI_MODEL` defaults to `gemma-4-26b-a4b-it`.
- The container installs dependencies with `uv sync --locked` and starts the service through `uv run --locked --no-sync uvicorn main:app --host 0.0.0.0 --port 5000`.
- Compose service: `fastapi-backend` in `docker-compose.yml` publishes port 5000 and requires the external Docker network `postgres_archon_postgres_network`, a reachable database, and environment values for provider and database settings. The compose file passes `OCR_SERVICE_BASE_URL` for OCR, `GEMINI_API_KEY` and `GEMINI_MODEL` for chat, and `DB_HOST`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, and `DB_PORT`; `DB_HOST` defaults to `archon-db` but can be set in `.env.local` to select another reachable host (for the playground, `DB_HOST=192.168.1.112`). PostgreSQL must have pgvector installed in `public` before the app starts; chatbot document rows live in `chat.documents`.
- The Gemini chat prompt contains the question and retrieved document text. Google's [Gemini API pricing page](https://ai.google.dev/gemini-api/docs/pricing) currently says that free-tier Gemma 4 content may be used to improve Google products. Check current terms and approve this data transfer before sending sensitive documents.
- `docker compose --env-file .env.local up --build` builds and starts the container using the ignored local environment file. It was not run during this change. The regression tests used fakes and did not start the application or contact external database/provider services.

## Verification

Run the mocked chat-response tests with `uv run --locked python -m unittest discover -s tests -v`.
No lint, type-check, coverage, or CI command is configured. See [docs/TESTING.md](../TESTING.md) for test scope.

## Git hooks

- The project-local `.githooks/post-commit` hook is enabled for this checkout with `core.hooksPath=.githooks`.
- After a successful commit, it runs `graphify . --update` only when the Graphify CLI and an existing `graphify-out/graph.json` are available. Otherwise it prints a skip message. Build the initial graph from an agent session first.
- The hook removes ambient `GEMINI_API_KEY` and `GOOGLE_API_KEY` values before running Graphify, because a Git hook has no host agent for semantic extraction and must not send project documents to Gemini unattended. If Graphify fails, it reports the failure while leaving the completed commit successful.
- To enable the hook in another clone, run `git config --local core.hooksPath .githooks`.

## Discovery

The project-local Graphify skill is available at `.agents/skills/graphify/SKILL.md`; the Graphify CLI was not found on PATH at setup. The skill provides read-only fallback guidance. Do not install or run a Graphify executable unless explicitly requested.
