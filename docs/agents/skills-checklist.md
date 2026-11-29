# Project skills checklist

This checklist tracks the project-local skills selected in `docs/agents/foundation.json`. The bundled standard catalog contains **5** skills; this setup selects **4** by explicit user choice. Impeccable is recorded as excluded, not as an incomplete package.

- Standard catalog skills: **5**
- Selected standard skills: **4**
- Selected project-local skills: **4**
- Complete package installations: **4/4**
- Incomplete or missing selected installations: **0/4**
- Project paths configured for Codex discovery: **4/4**
- New-session host loading observed: **0/4**
- Explicitly excluded standard skill: **Impeccable (1)**

Package completeness is separate from host loading. `docs/agents/foundation.json` contains each source and installed per-file SHA-256, normalized package fingerprint, exact differences, approved adaptations, and required resources. Fingerprints use UTF-8 records sorted by ordinal relative path: `file<TAB>path<TAB>sha256`, one LF-terminated record per file. No symlinks were present. Codex documentation identifies `.agents/skills/` as the current-project location; actual loading in a fresh target session remains unobserved.

| Complete | Skill | Authoritative source @ revision | Project path | Source → installed entries | Source → installed inventory SHA-256 | Missing / changed / added paths | Manifest and route | Runtime discovery | Notes |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| [x] | `test-engineering` | `asset-snapshot-sha256:48ab7a5135418971cc6e79b2bdc61e35008cde8c4fe7d1b99d7f5a57c0dd4bb5` | `.agents/skills/test-engineering` | `2 → 2` | `48ab7a5135418971cc6e79b2bdc61e35008cde8c4fe7d1b99d7f5a57c0dd4bb5 → 803557360aab027347bcc83604494101f07841973e9a81b91330d0b89af1e27b` | changed: references/testing-contract.md | AGENTS.md route aligned | supported path configured; new-session load not observed | project map and uv runtime guidance; no test runner |
| [x] | `security-review` | `asset-snapshot-sha256:fd361917704ead6725794dea94fc08def2916ca5c8a561a9517192f7a4821d8a` | `.agents/skills/security-review` | `2 → 2` | `fd361917704ead6725794dea94fc08def2916ca5c8a561a9517192f7a4821d8a → 626426532c42aaf6902f77ee3641003c587440c06ccf4e17b98fcb3e44ecec1c` | changed: references/review-contract.md | AGENTS.md route aligned | supported path configured; new-session load not observed | project map and uv dependency-source adaptation |
| [x] | `graphify` | `asset-snapshot-sha256:aab00021382bf9fa662577f3db7605d38269edc8aa9f690d80a47176cd34ccd7; Graphify v0.9.80 @ 6478eb71237c86ee5fb6a35c702835e987ca445d` | `.agents/skills/graphify` | `12 → 12` | `aab00021382bf9fa662577f3db7605d38269edc8aa9f690d80a47176cd34ccd7 → aab00021382bf9fa662577f3db7605d38269edc8aa9f690d80a47176cd34ccd7` | none | AGENTS.md route aligned | supported path configured; new-session load not observed | 12 files; CLI unavailable |
| [x] | `hook-management` | `asset-snapshot-sha256:01e66efa463c5fff70ccf3b1eee3cfc741b693de6de574d9c2dc2f91a18fd10b` | `.agents/skills/hook-management` | `2 → 2` | `01e66efa463c5fff70ccf3b1eee3cfc741b693de6de574d9c2dc2f91a18fd10b → 4c5df4a5d2f2d9dd28e3c8cae3e26dd0180b23a15332f1689cffb2f3a6a94f86` | changed: references/hook-change-contract.md; changed: SKILL.md | AGENTS.md route aligned | supported path configured; new-session load not observed | explicit-only; user exclusion adaptation |

## Excluded by user request

| Skill | Project state before setup | Outcome |
| --- | --- | --- |
| `impeccable` | `.agents/skills/impeccable/` did not exist | Not installed or routed. No global skill or setting was changed. |

## Review evidence

- Project revision before setup: `2f909fa959b821f8ba8029732271b9b3f77a9aac`.
- Inventory method: recursive project-relative file listing, SHA-256 per file, source/destination set comparison, ordinal canonical fingerprint.
- Relative Markdown links in the selected skill packages: no missing targets found.
- Graphify CLI: unavailable on PATH; not installed or invoked.
- Discovery: the project-local Codex path is configured; fresh-session automatic loading was not observed.
- Last checked: 2026-11-28.
