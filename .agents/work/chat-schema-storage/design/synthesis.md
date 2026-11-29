# Architecture synthesis: `chat.documents`

## Decision

Use explicitly schema-qualified SQL in the existing persistence modules. Keep the current table contract (`id SERIAL`, `content TEXT`, `embedding public.vector(1024)`), create `chat` and `chat.documents` idempotently in the existing `db.py` bootstrap, and provision the pgvector extension separately in `public` before app startup. Compose should accept an explicit `DB_HOST` override while preserving `archon-db` as its default.

## Scored candidates

Scores are 1 (weak) to 5 (strong), based on the five criteria in `arena-plan.md`.

| Criterion | Candidate 1: qualified SQL | Candidate 2: search_path |
|---|---:|---:|
| All storage statements target `chat.documents` | 5 | 4 |
| Vector type/operator resolution is clear | 5 | 4 |
| Idempotent, preserves existing state | 5 | 5 |
| Runtime host selection without credential exposure | 5 | 5 |
| Small, clear, testable for current callers | 4 | 4 |
| **Total** | **24** | **22** |

## Rationale and grafts

Candidate 1 wins because each statement names the relation and pgvector operator/type it uses. This avoids relying on session `search_path` across the bootstrap connection and the separate long-lived embedding connection. Candidate 2 correctly emphasized that both connections must receive identical policy and that Compose needs a host override; these are retained as verification points, while its search-path mechanism is not grafted.

The extension remains a one-time database provisioning step rather than startup DDL, so application startup does not need extension-install privileges. There is no data copy or rename because read-only catalog inspection found neither `public.documents` nor `chat.documents` in `playground`.

## Verification constraints

- Cross-judge was not run: the configured pool and available model choices in this session are limited to the same GPT model family, while the Arena workflow calls for a different-family judge.
- Candidate artifacts are independent design sketches, not executable evidence. The implementation must still be checked against source, focused mocked tests, and the target database catalog.
- Remote DDL is serialized after implementation review. It is additive; do not drop existing schemas, relations, or extension objects.
