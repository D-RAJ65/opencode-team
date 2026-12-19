---
description: Run ANY new task (coding, writing, research, config) through the team with peer review and joint sign-off
---

The user wants this new task done by the two-model team, and both models must sign off before you report back:

$ARGUMENTS

Follow the `peer-review` skill's build mode:

1. Load `peer-review`. Resolve seat models from `~/.config/opencode/ensemble.json` (never hard-code versions): builder = the `openrouter/deepseek/…` modelPool entry; pair reviewer = the `kimi-code-plan/…` modelPool entry; deep third seat = `modelsByAgent["kimi-reviewer"]`; tie-break = `modelsByAgent["glm-tiebreaker"]`. `team_create` + `team_tasks_add` with explicit acceptance criteria.
2. HIGH-STAKES ONLY (money/auth/production/irreversible or large multi-file): before spawning the builder, lock the plan (spec, criteria, files, proof commands) on the task board and have the reviewer seat review the PLAN first — verdict APPROVED/REVISE/BLOCKED, cap 2 plan rounds then escalate. Build starts only on APPROVED. Ordinary tasks skip this.
3. Spawn `builder` (`agent: "build"`, `worktree: false`, DeepSeek model) and `peerreviewer` (`agent: "reviewer"`, `worktree: false`, Kimi pair-reviewer model). Run the spawn-time identity gate (verify each seat's served model via session info or `team_view` — NOT member `team_status` — before work starts). Bake in the two state conventions: reply `[AT STATE n]` and read the team state file before acting on queued mail.
4. Builder implements, verifies, FREEZES, computes the content digest (per-file SHA-256 over its DECLARED changed files; run tests with `python3 -B` so `__pycache__` never pollutes the tree), and sends ONE hand-off to the reviewer AND the lead: summary, files, digest, tests + results, AND its final sign-off (runtime model, files, digest, test result). Reviewer recomputes the digest, reviews that artifact, runs verification itself (`python3 -B`), attempts to falsify, then messages builder findings or SIGN-OFF carrying its RUNTIME model and the digest verified.
5. At most 3 review rounds; still unresolved → escalate to the user with both seats' last messages verbatim. COLLECT-BEFORE-SHUTDOWN: on reviewer sign-off, confirm you hold BOTH verdicts for the SAME digest AND recompute the digest yourself over the declared files (mismatch = the artifact moved — builder drift or reviewer contamination — report it) — only then `team_shutdown` the builder.
6. Escalation per the skill: Kimi deep seat (state its mode — ADVISORY/BINDING — explicitly in the spawn prompt; spawn `agent: "kimi-reviewer"`, no explicit model, cold scope; wait for its `COLD VIEW FORMED` before handing it pair findings; background, slow by design). GLM tie-breaker (`agent: "glm-tiebreaker"`, no explicit model, cold scope) ONLY if the pair split. Claim-check any conclusion the seats agreed on too easily.
7. Shut down and clean up (delete the state file). Report ONLY after all required sign-offs arrived, each line named by its RUNTIME model — verify the seats were model-distinct before reporting done. Any substitution or withhold is reported with ALL evidence and dissent.
8. Append the run record to `.peer-review-log.md` at the workdir root (append-only: date, team, task, digest, seats + runtime models, plan-review verdict if run, rounds, findings + dispositions, final verdicts verbatim, escalations).
