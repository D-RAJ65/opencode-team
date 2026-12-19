---
description: Two-model review-only pass (DeepSeek + Kimi) on existing work, with joint sign-off
---

The user wants an existing artifact reviewed (not newly implemented) by the two-model peer-review team, and both models must sign off before you report back:

$ARGUMENTS

Follow the `peer-review` skill's review-only mode:

1. Load `peer-review`. Resolve seat models from `~/.config/opencode/ensemble.json` (never hard-code versions): pair reviewers = `openrouter/deepseek/…` and `kimi-code-plan/…` modelPool entries; deep third = `modelsByAgent["kimi-reviewer"]`; GLM = `modelsByAgent["glm-tiebreaker"]`. `team_create` + review tasks with explicit scope. Record base HEAD + `oc-team-gate snapshot` into `~/.local/share/opencode/peer-review-runs/<team>/`.
2. Spawn two read-only reviewers, `worktree: false`, with the two state conventions baked in. Run the spawn-time identity gate via session API:
   - `deepseek-reviewer` — `agent: "reviewer"`, DeepSeek model
   - `k2-reviewer` — `agent: "reviewer"`, Kimi pair-reviewer model
   For binding/high-stakes scopes use `strict-reviewer` (host runs proof) or the sandboxed lane `oc-team-review --repo R --model M --brief FILE` (bwrap read-only, reviewer runs tests itself).
3. Each reviews the scope COLD and independently, runs verification commands itself, then exchanges findings with the other (the lead brokers). Convergence cap: if they cannot converge after 2 exchange rounds, escalate to the user with both positions verbatim.
4. BOTH send final structured signed reports carrying their RUNTIME models: verdict line first inside `<details>` (SIGN-OFF/WITHHELD/BLOCKED) + fenced Council JSON block (verdict APPROVED/REVISE/BLOCKED, summary, findings high/medium/low, coverage, limitations). Lead validates with `oc-team-gate validate --result <file>` and logs verdicts immediately.
5. Kimi deep seat per its modes (ADVISORY/BINDING, cold scope first, wait for COLD VIEW FORMED); GLM rules any pair split (blind A/B); if GLM inspected, split goes to the human. `oc-team-gate verify` pre/post snapshot equality before reporting.
6. No files are edited. Shut down and clean up (delete the state file). Report only after all required signed reports arrive, each verdict named by its RUNTIME model — verify seats were model-distinct first. If they disagree, present the split, the tie-break ruling, and each side's evidence verbatim. Claim-check any conclusion the two reviewers reached identically without probing, and append the run record to `.peer-review-log.md` (append-only).
