# AI_CHATBOT_OCR_API Agent Guide

This repository contains a FastAPI service that accepts a question and an optional document, extracts text with the configured OCR service, stores document text and vectors in PostgreSQL, and sends the question and retrieved text to Gemini chat. Product intent and accepted behavior have not yet been recorded by an owner.

## Working agreements

- Preserve the observed boundaries: `main.py`, `controller/`, `services/`, `helpers/`, `config.py`, and `db.py`.
- Treat `pyproject.toml` as direct dependency metadata and `uv.lock` as the resolved dependency lock. Use `uv run` for project commands; see [docs/agents/tools.md](docs/agents/tools.md). `Dockerfile` and `docker-compose.yml` define the container runtime.
- Run the standard-library regression check in `tests/test_embedding_response.py` with `uv run --locked python -m unittest discover -s tests -v`.
- No coverage, lint, type-check, or CI checks are configured. For behavior or test-authoring work, read [docs/TESTING.md](docs/TESTING.md) and `.agents/skills/test-engineering/SKILL.md`.
- For every code, dependency, security-configuration, or executable-configuration change, read `.agents/skills/security-review/SKILL.md` and [docs/SECURITY-MODEL.md](docs/SECURITY-MODEL.md).
- Keep credentials, uploaded documents, database contents, and provider payloads out of Git and review output. Do not assume provider retention, authentication, or deployment exposure.
- Complete authorized reversible local work. Pushes, deployments, production operations, and external data transfer require authorization that covers those actions.
- For pstack role selection in this repository, read `.agents/pstack-models.md` and use its project-local model and reasoning-effort mapping. Do not read or modify user-global pstack settings for this project.

## Find the source

- Use `.agents/skills/graphify/SKILL.md` when graph-based discovery helps. The Graphify CLI is a separate capability and was unavailable at setup; use targeted `rg` and source reads when no graph exists. The project-local `.githooks/post-commit` refreshes an existing graph after commits when the CLI is available; it does not build the initial graph or use Gemini credentials.
- Confirm every discovery result against current source. Main entry point: `main.py`; API routes: `controller/chatController.py`; orchestration: `services/chatService.py`; OCR, embedding, database, and file helpers: `helpers/` and `db.py`.
- Do not create or refresh Graphify outputs outside a user-requested run or the project-local post-commit hook, and only when the CLI is already available.

## Read by task

| Task | Read first |
| --- | --- |
| Product behavior | [PRODUCT.md](PRODUCT.md), [docs/API.md](docs/API.md), and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Domain vocabulary | [CONTEXT.md](CONTEXT.md) |
| API or module boundaries | [docs/API.md](docs/API.md) and [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) |
| Persistence | [docs/SCHEMA.md](docs/SCHEMA.md) |
| Tests and verification | [docs/TESTING.md](docs/TESTING.md) and `.agents/skills/test-engineering/SKILL.md` |
| Every code change | `.agents/skills/security-review/SKILL.md`; add test-engineering when behavior or tests change |
| Security-sensitive change | [SECURITY.md](SECURITY.md), [docs/SECURITY-MODEL.md](docs/SECURITY-MODEL.md), and `.agents/skills/security-review/SKILL.md` |
| Hook request | `.agents/skills/hook-management/SKILL.md` (explicit request only) |
| Project workflow or runtime commands | [docs/agents/tools.md](docs/agents/tools.md) |

This repository has no UI source. `DESIGN.md` records that status; do not infer a visual design system from the API implementation.

## Completion

Report the files changed, why they changed, actual checks run, and any unavailable checks or unresolved owner decisions. Do not claim runtime, test, security-scan, or host skill-loading behavior that was not observed.
