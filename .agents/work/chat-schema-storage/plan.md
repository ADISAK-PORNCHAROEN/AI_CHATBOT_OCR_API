# Chat schema storage migration

## Phase A: Frame
- [x] Read the Principles section of the poteto-mode skill.
- [x] Select one playbook: Feature.
- [x] Define the completion predicate and risk level.
- [x] Confirm PostgreSQL privileges and available pgvector extension on the remote target.

## Phase B: Design the workflow
- [x] Read the affected subsystem with the `how` skill.
- [x] Compare the schema ownership options with the `architect` skill.
- [x] Capture the throughput checkpoint.
- [x] Record the phase sequence and baseline evidence.

## Phase C: Run the loop
- [x] Delegate the code-writing slice to one implementation owner; the delegate hit its usage limit, so the lead completed the coupled code slice as the sole writer and reviewed it.
- [x] Review the code diff and verify `db.py` bootstraps `chat.documents`.
- [x] Run focused mocked tests and lock/schema checks with `uv`.
- [x] Create the remote schema/table only after the code path is reviewable.
- [x] Restart the backend and verify health plus database object location.

## Phase D: Keep the audit trail
- [x] Append decisions and verification results to `decisions.tsv`.
- [x] Audit the log against the work performed.
- [x] Record the different-family review as unavailable; available/configured model choices for this session are restricted to the GPT family.

## Phase E: Verify and hand back
- [x] Check all storage SQL and runtime config use the selected server and schema.
- [x] Report verified work and remaining limits.

## Completion predicate
The configured app connects to the existing database `playground` on `192.168.1.112`. The only chatbot document table it reads and writes is `chat.documents`, with the existing `id`, `content`, and 1024-dimensional vector columns. The remote schema/table and pgvector extension are verified. Existing data is preserved; baseline inspection showed neither `public.documents` nor `chat.documents` existed. The backend healthcheck returns 200 after restart.

## Scope and rigor
One FastAPI project, one existing table shape, one database/schema target, and one remote PostgreSQL server. The code scope is `db.py`, `helpers/embedding.py`, runtime Compose host wiring, schema docs, and focused tests. Rigor is high because the remote database is shared, though the DDL is additive and the baseline shows no existing chatbot table to move. The work remains reversible by removing the new table/schema, but the schema/table should not be dropped as part of this task.

## Throughput checkpoint
- [x] Blocking first steps: inspect current SQL callers and confirm target DB privileges, schema state, and pgvector availability before any remote write.
- [x] Independent workstreams: no independent code or database writer; the helper SQL, bootstrap DDL, and remote table must agree on one schema, so the code owner writes and the lead serializes remote DDL after review.
- [x] Shared mutable state: one shared remote database. Use additive idempotent DDL and avoid table/data deletion. No concurrent writers are started.
- [x] Smallest safe decomposition: one implementation worker owns the code/docs/test slice because it is a single schema migration across coupled files; the lead independently reviews and performs the remote database operation.

## Selected playbook: Feature
1. `how` over the affected subsystem.
2. `architect` for parallel design exploration.
3. Write the throughput checkpoint as four todo items. A dimension that genuinely does not apply (single file, no fan-out) keeps its item with `n/a: <reason>` rather than being dropped:
   - **Blocking first steps.** Gates run before fan-out.
   - **Independent workstreams.** Disjoint files, services, or layers parallelize. Shared writes serialize.
   - **Shared mutable state.** Default to splitting the target (the **separate-before-serializing-shared-state** principle skill). Serialize only for real invariants.
   - **Smallest safe decomposition.** If one worker is best, name why.
4. Delegate code-writing to a subagent using your configured feature model (default `grok-4.7-xhigh-fast`) with a specific scope (file paths, named data shape and its organizing structure per **principle-model-the-domain**, a state machine over scattered booleans, a table/registry over branching, a typed model over repeated shape assumptions, chosen before the delegate writes logic, and success criteria). Pick each subagent's reasoning level and fast or standard speed for the job, per the Subagents section. When the implementation admits multiple valid shapes (error handling, abstraction layer, test structure), delegate via the **arena** skill instead so the runners surface the alternatives and the cross-judge guards the pick. Mandatory: no skip-with-reason escape, and Laziness Protocol does not override it (the gain is review separation, not lines saved). A subagent forbidden to spawn satisfies this by owning the diff directly with the same review separation. No "standing by" reply that waits on a nested agent. Comments per **Comments**. Surgical edits, re-ground against the source for upstream-derived files. Port shared-primitive improvements to all consumers and verify each. Commit liberally.
5. Verify on the matching surface. "Inconclusive" or wrong-surface is not a pass. Flag it.
6. Rebase into small, ordered commits. Stack follow-ups.
   Use the **sequence-verifiable-units** principle skill, building, verifying, and committing each small unit before the next.
7. If the design is contested, `interrogate` before shipping.
8. Run **Opening a PR**.
