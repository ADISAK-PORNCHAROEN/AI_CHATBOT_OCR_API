# Security standards and project mapping

Read before selecting risks, verification requirements or abuse cases for a diff.
During foundation setup/repair, adapt this contract to actual source, assets,
trust boundaries and policy. Retain every source below with its role, version
and local application. Link the project security model and SECURITY.md as the
owners of observed boundaries/invariants and reporting policy.

## Sources and application

| Source / edition | Principle to apply | Project mapping and evidence to establish |
| --- | --- | --- |
| [OWASP Top 10:2025](https://top10.owasp.org/2025/0x00_2025-Introduction/) | Identify applicable risk categories from changed boundaries | `docs/SECURITY-MODEL.md` maps observed multipart input, external configuration, dependency/build inputs, absent authentication/ownership controls, prompt context, and exception paths to candidate categories. Re-evaluate only categories reachable from each changed path. |
| [OWASP ASVS 5.0.0](https://github.com/OWASP/ASVS/tree/v5.0.0/5.0) | Select concrete, testable security requirements | No ASVS IDs are selected for this setup. The pinned GitHub tree could not be fetched by the available web reader; read exact requirement text before recording any ID or claiming verification. |
| [OWASP WSTG v4.2](https://wstg.owasp.org/v4.2/4-Web_Application_Security_Testing/) | Select applicable verification scenarios | `docs/SECURITY-MODEL.md` identifies candidate input validation, file handling, error handling, and configuration scenarios. No security test was run; select versioned scenarios only for an authorized local target and a concrete code change. |
| [OWASP Secure Code Review Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Code_Review_Cheat_Sheet.html) | Incremental diff review, data flow and validation of candidate issues | Trace `UploadFile`/`message` in `controller/chatController.py` through `services/chatService.py` and `helpers/helper.py`, and query/document text in `helpers/embedding.py` to database/provider sinks. Validate reachability and deployment exposure before confirming findings. |
| [OWASP Secure Coding with AI Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secure_Coding_with_AI_Cheat_Sheet.html) | Review AI-generated code, test changes and tooling provenance | Review dependency changes in `pyproject.toml`/`uv.lock`, container behavior in `Dockerfile`/`docker-compose.yml`, AI-authored assertions, and negative/recovery cases at upload, provider, and database boundaries. No application test gate is configured. |
| [OpenAI Codex Security](https://help.openai.com/en/articles/20001107-codex-security) | Contextual investigation and isolated validation | This setup did not invoke a scanner. For future diffs, use the host diff-review capability only when present; otherwise report a bounded manual review and its exact scope. |

Keep versioned editions stable until an authorized workflow update reviews the
new edition and mappings. Read exact selected requirement/scenario text before
recording IDs. Recheck evolving cheat sheets or host documentation when a decision
depends on them; preserve unavailable links and report failed reads honestly.
Top 10 categories alone do not prove complete coverage or OWASP compliance.

## Map and review actual boundaries

For each affected asset/boundary, identify the source/caller, attacker control,
validation, transformation, sink, accepted invariant and relevant tests. Follow
the real diff, including new executable files, into supporting callers. Examine
authorization, hostile input, output, secrets, dependencies, exceptional paths
and logging where reachable. Explain excluded web/session scenarios from the
actual application; revisit them when a change introduces those boundaries.

Use the installed diff-review capability for patches. Repository/scoped baseline
audits and multi-pass scans require their explicit task scope. Preserve the same
durable scan identity and its recovery rules. If the capability is unavailable,
record the blocker and identify the bounded manual review actually performed.

Before confirming a candidate, establish reachability, prerequisites, protections
and concrete impact. Keep confirmed issues, candidates and unreviewed scope
distinct. A correctness defect alone does not establish exploitable impact.

## Connect the workflow and evidence

The generated SKILL.md routes here directly and connects to the project-local
test-engineering skill for relevant negative/regression checks. A host diff
scanner is optional; the local manual method remains complete without it.
Inherit the native quality profile, reporting policy, evidence owner and
isolated fixture rules. Keep custom hooks, disabled controls and action
authorization consistent with the existing harness. Report patch identity,
paths, actual tool/mode (or manual review), selected requirements/cases,
findings/candidates, exclusions and coverage gaps. A clean result applies only
to the reviewed snapshot.

## Project map (source snapshot 2f909fa)

- Trust boundaries and candidate abuse cases are owned by `docs/SECURITY-MODEL.md`;
  reporting policy is owned by `SECURITY.md`.
- HTTP input enters through `controller/chatController.py`; upload validation,
  disk writes, OCR and cleanup are in `services/chatService.py` and
  `helpers/helper.py`.
- `helpers/embedding.py` sends query/document context to the configured chat
  provider and persists content/vector values through a module-level database
  connection. `db.py` reads database credentials from environment variables
  and creates the `documents` table during import.
- Deployment and dependency evidence is in `Dockerfile`, `docker-compose.yml`,
  `pyproject.toml`, `uv.lock`, and `.gitignore`. No CI workflow, tests, or
  security-scan configuration was found in the project source tree.
- These observations identify review paths, not validated vulnerabilities.
  Authentication, authorization, provider retention, public network exposure,
  secret rotation, and the owner's incident-reporting channel remain unknown.
