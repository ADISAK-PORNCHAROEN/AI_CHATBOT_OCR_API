# Foundation document delivery

Scope: project-local setup, with Impeccable explicitly excluded by the user.
Source revision at setup: `2f909fa959b821f8ba8029732271b9b3f77a9aac`
Reviewed on: 2026-11-28

| Canonical path | Applicability / owner | Evidence reviewed | Content review and remaining work |
| --- | --- | --- | --- |
| `AGENTS.md` | Required; shared project rules | Current Python source, runtime files, project-local skill routes | Four-section guide routes only to installed project skills; no global or UI skill route. |
| `CLAUDE.md` | Required bridge | New shared guide | Exactly `@AGENTS.md`; host loading not observed. |
| `PRODUCT.md` | Required; product intent | README and API/service source | Owner intent and acceptance explicitly marked unknown; source behavior kept separate. |
| `CONTEXT.md` | Required; domain vocabulary | Python source and README | No confirmed project vocabulary; revisit after owner input. |
| `DESIGN.md` | Required; design status | Repository file inventory | No UI or visual system found; no visual direction invented. |
| `SECURITY.md` | Required; reporting policy | Repository security-related configuration and source | No contact/policy invented; owner must supply it. |
| `docs/ARCHITECTURE.md` | Applicable; application source exists | `main.py`, controller, service, helpers, database and runtime files | Entry points, data flow and persistence/provider boundaries recorded; runtime not exercised. |
| `docs/API.md` | Applicable; API source exists | `main.py`, `controller/chatController.py`, service/helper | Current routes and response shapes recorded as observations; acceptance remains unapproved. |
| `docs/SCHEMA.md` | Applicable; database code exists | `db.py`, `helpers/embedding.py` | `documents` table and vector field recorded; deployed database/extension not inspected. |
| `docs/TESTING.md` | Applicable; source exists | Source file inventory, requirements, README, Docker files | No suite/config/CI found; no tests run or added. Runner and acceptance remain owner decisions. |
| `docs/SECURITY-MODEL.md` | Applicable; public input, files, database and external provider paths exist | Controller, service, helper, database, compose, Dockerfile, `.gitignore` | Trust boundaries and unknown controls recorded; this is not a scan or validation. |
| `docs/agents/tools.md` | Applicable; runtime entry points exist | `requirements.txt`, `Dockerfile`, `docker-compose.yml` | Runtime owners and prerequisites recorded; no runtime command executed. |
| `docs/agents/foundation.json` | Required setup manifest | This delivery list, selected skill source/destination inventories, source revision | Exact selected paths, exclusions, hashes, package differences, and route/discovery status are recorded. |
| `docs/agents/skills-checklist.md` | Required normal-setup checklist | Foundation manifest and full package inventories | Four selected skills are complete; Impeccable is explicitly excluded, not incomplete. |
| `docs/AI-FOUNDATION-REPORT.md` | Required durable setup report | Source, configuration, package inventories and review evidence | Records delivered state, checks and gaps. |
| `.agents/skills/test-engineering/SKILL.md` | Selected project skill | Bundled entrypoint and local contract | Route trigger and local contract pointer retained. |
| `.agents/skills/test-engineering/references/testing-contract.md` | Selected skill contract | Bundled sources plus current project source/config | Project map added; one approved contract adaptation; no test runner invented. |
| `.agents/skills/security-review/SKILL.md` | Selected project skill | Bundled entrypoint and local contract | Diff-review trigger and project security-model route retained. |
| `.agents/skills/security-review/references/review-contract.md` | Selected skill contract | Bundled sources plus current project source/config | Project map added; one approved contract adaptation; unavailable ASVS read recorded. |
| `.agents/skills/graphify/SKILL.md` | Selected project skill | Complete bundled entrypoint | Graphify remains instruction-only; CLI unavailable and not installed. |
| `.agents/skills/graphify/references/*` and license/notice files | Required package resources | Complete 12-file source/destination inventory; relative Markdown links | All 8 references and 3 license/notice resources are preserved byte-for-byte; no missing relative Markdown targets. |
| `.agents/skills/hook-management/SKILL.md` | Selected, explicit-only project skill | Bundled entrypoint and contract | User exclusion removed upstream detector-specific package instructions. |
| `.agents/skills/hook-management/references/hook-change-contract.md` | Selected skill contract | Bundled contract and project scope | Detector route marked excluded by user request; one approved package adaptation. No hooks configured. |
| `.agents/skills/impeccable/` | Excluded by explicit user request | Pre-setup project inventory | Directory did not exist and was not created. No global skill or settings were touched. |

The exact source and destination per-file SHA-256 maps live in `docs/agents/foundation.json`; package summaries and differences are in the checklist.

## Runtime follow-up

After this Foundation snapshot, dependency management moved from `requirements.txt` to `pyproject.toml` and `uv.lock`; the old requirements file was removed. The table above records the setup-time evidence. Current run/install instructions are in [docs/agents/tools.md](tools.md).
