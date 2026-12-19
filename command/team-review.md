---
description: Two-model review-only pass (DeepSeek + Kimi) on existing work, with joint sign-off
---

The user wants an existing artifact reviewed (not newly implemented) by the two-model peer-review team, and both models must sign off before you report back:

$ARGUMENTS

Follow the `peer-review` skill's review-only mode:

1. Load `peer-review`. Resolve seat models from `~/.config/opencode/ensemble.json` (never hard-code versions): pair reviewer seats = the `openrouter/deepseek/…` and `kimi-code-plan/…` modelPool entries; deep third = `modelsByAgent["kimi-reviewer"]`; tie-break = `modelsByAgent["glm-tiebreaker"]`. `team_create` + review tasks with explicit scope.
2. Spawn two read-only reviewers, `worktree: false`, with the two state conventions baked in. Run the spawn-time identity gate (verify served models via session info or `team_view`):
   - `deepseek-reviewer` — `agent: "reviewer"`, DeepSeek model
   - `k2-reviewer` — `agent: "reviewer"`, Kimi pair-reviewer model
3. Each reviews the scope COLD and independently, runs verification commands itself, then exchanges findings with the other (the lead brokers — peers cannot wake each other). Convergence cap: if they cannot converge after 2 exchange rounds, escalate to the user with both positions verbatim.
4. BOTH send final signed reports carrying their RUNTIME models: `SIGN-OFF: <runtime model> — <verdict> — <commands run + results>`.
5. Escalation per the skill: Kimi deep seat (ADVISORY/BINDING, mode stated in the spawn prompt, spawn `agent: "kimi-reviewer"`, no explicit model, cold scope, wait for `COLD VIEW FORMED`); GLM tie-breaker (`agent: "glm-tiebreaker"`, no explicit model) rules any split.
6. No files are edited. Shut down and clean up (delete the state file). Report only after all required signed reports arrive, each verdict named by its RUNTIME model — verify the seats were model-distinct first. If they disagree, present the split, the tie-break ruling, and each side's evidence verbatim. Claim-check any conclusion the two reviewers reached identically without probing, and append the run record to `.peer-review-log.md` (append-only: date, team, scope, seats + runtime models, verdicts verbatim, escalations).
