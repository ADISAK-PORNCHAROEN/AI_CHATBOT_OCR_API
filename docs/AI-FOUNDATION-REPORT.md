# AI Project Foundation setup report

Status: Project-local setup and independent review complete; new-session host loading unobserved
Date: 2026-11-28
Project revision before setup: `2f909fa959b821f8ba8029732271b9b3f77a9aac`

## Scope and baseline

The user requested project-only Foundation setup and explicitly excluded Impeccable. The initial Git working tree was clean. The repository had no existing `AGENTS.md`, `CLAUDE.md`, Foundation manifest, project-local skill directory, or Impeccable skill folder. No global installation or settings were changed.

The source is a Python 3.11 FastAPI API with a PostgreSQL vector table, local upload storage, Typhoon OCR, and a configured chat-model client. `README.md` contains only the project title. Product intent, approved acceptance, retention, identity/tenant policy, provider policy, and security reporting policy remain unestablished and are marked as such in the canonical documents.

## Delivered

- Created the shared instruction bridge and required product, vocabulary, design-status, security-policy, architecture, API, schema, testing, security-model, tool-entrypoint, delivery, checklist, manifest, and report documents.
- Installed four project-local skill packages under `.agents/skills/`: `test-engineering`, `security-review`, `graphify`, and `hook-management`.
- Recorded Impeccable as excluded by user request. The project did not contain an Impeccable folder before setup, and none was installed.
- Adapted test/security contracts to the current source. Removed hook guidance that depended on an Impeccable detector, while preserving the explicit-only hook workflow.
- Configured project routes to the supported `.agents/skills/` location. A new Codex session's actual skill loading has not been observed.

## Package integrity

See [the skills checklist](agents/skills-checklist.md) and [the foundation manifest](agents/foundation.json) for exact source/destination counts, fingerprints, per-file hashes, changed paths, approved adaptations, and discovery status. All four selected packages have no missing or added files. Graphify is byte-identical to its bundled snapshot. Test/security have one documented project mapping adaptation apiece; hook-management has two documented exclusion adaptations. Graphify CLI was not found on PATH and was not installed.

## Review and checks

- Source and configuration review: Python entry points, API/controller/service/helper/database files, dependency pins, Dockerfile, Compose configuration, README, and `.gitignore`.
- Primary guidance consulted: Google testing and coverage guidance, OWASP Top 10:2025 and WSTG v4.2, OWASP review/AI coding cheat sheets, and OpenAI code verification guidance. The pinned OWASP ASVS GitHub tree could not be fetched; no ASVS IDs were selected.
- Skill package review: full selected package inventories and relative Markdown link scan; no missing relative Markdown links found.
- Application tests, runtime startup, database/provider calls, and security scanning: not run. No project-owned test suite or CI baseline was found; setup changed documentation and skill guidance only.
- Actual Codex loading of the newly written project skills: not observed in a new target session. The supported project path is configured; this is reported separately from package completeness.

## Representative source-to-check trace

No owner-approved requirement or acceptance ID exists. One source-observed journey is `POST /api/v1/chat` with a question and no file: [docs/API.md](API.md) records the current response shape; `controller/chatController.py` calls `services/chatService.py`, which calls `helpers/embedding.py` and the configured provider/database paths. A future test scenario can assert that the question-only branch returns `answer` and `process_time`, but no test/runtime command is configured and this scenario was not executed. This trace documents implementation evidence without treating it as product approval.

## Final independent review

An independent AI review inspected the canonical documents and selected skills. It identified a malformed checklist table separator, which was corrected; a follow-up structural/link check confirmed that the table now has separate header, separator, and data rows. The reviewer also confirmed routes and inventory align, no Impeccable folder/route exists, and representative Graphify/test/hook routing reports the actual limitations. Fresh-session host skill loading remains unobserved.

## Open owner decisions

Confirm product purpose/users/acceptance; critical journey and supported file behavior; upload size and retention; identity and document ownership; external provider/data policy; deployment exposure and secret handling; security reporting contact; and whether to establish a Python test runner/CI baseline.
