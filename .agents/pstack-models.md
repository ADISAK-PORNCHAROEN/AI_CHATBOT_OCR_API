# pstack model configuration. One line per role. This project-local file overrides pstack skill defaults.
# Codex exposes reasoning effort separately from the model slug, so each role records both explicitly.
# budget: medium (high)
feature, refactoring: gpt-6-luna; reasoning_effort=xhigh
bug-fix: gpt-6-luna; reasoning_effort=xhigh
perf-issue: gpt-6-luna; reasoning_effort=xhigh
hillclimb: gpt-6-luna; reasoning_effort=xhigh
judgment and prose: gpt-6.1-sol; reasoning_effort=medium
hardest tasks: gpt-6-luna; reasoning_effort=max
how explorer: gpt-6.1-sol; reasoning_effort=medium
how explainer: gpt-6.1-sol; reasoning_effort=medium
why investigators: gpt-6.1-sol; reasoning_effort=medium
why synthesizer: gpt-6.1-sol; reasoning_effort=medium
reflect tooling: gpt-6-luna; reasoning_effort=xhigh
reflect judgment, divergent, synthesizer: gpt-6.1-sol; reasoning_effort=medium
arena runners: gpt-6-luna; reasoning_effort=xhigh (one runner)
arena cross-judge pool: gpt-6.1-sol; reasoning_effort=medium
swarm workers: gpt-6-luna; reasoning_effort=xhigh
architect runners: gpt-6-luna; reasoning_effort=xhigh (one runner)
interrogate reviewers: gpt-6.1-sol; reasoning_effort=medium
