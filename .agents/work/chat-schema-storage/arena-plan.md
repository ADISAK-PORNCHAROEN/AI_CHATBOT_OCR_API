# Architect arena

## Artifact
Two isolated design sketches for the PostgreSQL storage change, written as usage, shape, rationale, tradeoffs, alternatives, risks, and next step. No code edits.

## Rubric
1. Every chatbot `documents` create/insert/select path targets `chat.documents` consistently.
2. The vector type and operator are usable in the selected database without hidden search-path assumptions.
3. The migration is idempotent and preserves the existing schema/table state; no table or data is dropped.
4. Local uv and Compose runtimes point at the requested server/database without leaking credentials.
5. The change is the smallest clear shape for current callers and is testable with local mocks plus remote catalog checks.

## Runner setup
Two independent candidates use the configured architect model `gpt-6-luna` at xhigh. The cross-judge pool contains only GPT-family models, the same family as both runners and parent, so the required family-distinct judge cannot run under the user's configured model restriction.

## Candidate phases
- [x] Frame the candidate contract and isolated output directories.
- [x] Fan out both candidate sketches.
- [x] Cross-judge with a different family if one is available; otherwise record skip.
- [x] Score each candidate against the rubric and select a base.
- [x] Graft only useful distinct points, if any.
- [x] Verify the selected design against the real code and remote state.
