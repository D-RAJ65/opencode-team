# opencode-team — decision record

The two-model peer-review team on OpenCode Ensemble. This file records WHY
the system is shaped the way it is. The operating protocol is
`skill/peer-review/SKILL.md`; this is the history and rationale.

## Roster (2026-12-19)

| Seat | Model | Why |
|---|---|---|
| Lead | openrouter/deepseek-v4.1-flash-1214 | Session default; the lead coordinates, never authors |
| Builder | openrouter/deepseek-v4.1-flash-1214 | Heaviest token burn — ~free, unlimited, no mid-run halts |
| Pair reviewer | kimi-code-plan-global/kimi-for-coding | Kimi coding plan, prepaid — the plan's default agentic coding model, fast enough for the in-loop review rounds |
| Deep pass | kimi-code-plan-global/k3.1-pro | The thinker — full deliberation, correct at a rare seat. Slowest per step (typical 11–21s step, 3–7.5s first-token wait; long pole in setup-review-v2 at 505s to final report vs 295s/327s; second of four in equivalence-check and fewest reasoning tokens). Kept on-demand only: deep/BINDING seat, spawned at hand-off for BINDING passes so its slow cold read overlaps the pair |
| Tie-break | openrouter/z-ai/glm-5.4 | Third vendor, maximum decorrelation exactly where independence matters; ~$0.50/invocation |

The z.ai basic legacy plan left the team on 2026-12-19: its 5-hour token
windows halted a team run mid-task. GLM moved to OpenRouter pay-per-token.

K2.8 is reached only through the plan's `kimi-for-coding` alias — the plan
provider exposes no version-named K2 entry.

## Provider routing rules (2026-12-17/19)

- DeepSeek 1214: `deepinfra` → `stepfun`, fp8 only.
- Pareto Research rejected despite price: doubles rates during weekday
  SGT working hours (UTC 01–04, 06–10 overrides).
- All fp4/mxfp4 quantization excluded by owner rule — quality risk over the
  cheap seats. GLM 5.4 pinned `baseten` (fp8) → `primeintellect`.
- `:free` OpenRouter pools banned for any relied-on seat — they queue.
- Highspeed plan variants banned — plan credits burn at a multiplier.

## Cost data (per 1M tokens, 2026-12-19)

- DeepSeek 1214 (deepinfra fp8): $0.098 in / $0.294 out / $0.00294 cache
- GLM 5.4 (baseten fp8): ~$1.4 in / ~$4.4 out — negligible at tie-break frequency
- Kimi plan: prepaid, $0 marginal
- GLM 5.3 via OpenRouter (rejected for the roster): flash $0.0375/$0.125 — kept as reference

## The identity incident (2026-12-17) and its gates

A `kimi-reviewer` spawned without an explicit model silently ran as
GLM-5.3 — invisible to every protocol layer until the seat itself disclosed
its runtime model. The incident seat's report: "I am GLM-5.3 wearing the Kimi
name tag." Root cause: Ensemble's model resolution never reads the
agent-file pin; the spawn fell through to the rotation default.

Fixes (rev 3), both live-proven on a re-spawn:
1. **Spawn-time identity gate** — the lead verifies each seat's SERVED model
   from a lead-side surface (session info / `team_view`) immediately after
   spawn. Member-view `team_status` does NOT expose models (live-proven).
2. **Runtime model in every sign-off** — from the seat's own "# Your Model"
   header, never the persona name; a sign-off that misstates its model is
   void.
3. Rotation OFF (`modelAssignment: "default"`); the Kimi seat resolves via
   `modelsByAgent`, never the pool.

## The shell incident (2026-12-19) and its fix

Smoke run: a worktree:false reviewer got "Permission denied: shell" despite
`shell: allow` in its agent file — it could not run the tests, so it verified
by pure-JS SHA-256 reimplementation and a semantic port (10k differential
fuzz, zero defects) and correctly WITHHELD formal sign-off. Root cause in the
plugin: any agent whose rules deny `edit *` is classified read-only
(`agentRulesAreReadOnly`) and then hard-denied `bash` too. Direct-subagent
spawn of the same agent works fine — the denial is Ensemble-spawn-specific.

Fix (rev 5): reviewer agents carry NO edit-deny. Edit discipline is
prompt-level, backstopped mechanically — the LEAD recomputes the content
digest at the collect gate; any file a reviewer touches surfaces as a digest
mismatch and voids the review. Tests run with `python3 -B` so `__pycache__`
never pollutes the digest set; the digest covers the builder's DECLARED
changed-file set.

## Protocol revisions

- **rev 1** (2026-12-16): two-seat loop, both sign off to the user.
- **rev 2** (2026-12-17, post first three-model review): identity gates,
  termination bounds, Kimi outcome matrix, adversarial mandate, state
  stamps, cold-read isolation.
- **rev 3** (2026-12-17, post re-review): collect-before-shutdown gate,
  content digests, verdict-bearing anchors, cold-view checkpoint,
  convergence-broker duty. (The re-review's seats independently found the
  step-6 ordering bug introduced in rev 2 — the fixes themselves get
  reviewed.)
- **rev 4** (2026-12-19, after comparing to github.com/chaseai-yt/council):
  plan review on high stakes, persistent `.peer-review-log.md`, claim
  checks, zero-findings framing. Council independently converged on the same
  core rules — bounded rounds, digests, cold reads, no votes,
  builder-never-grades — which validated the architecture.
- **rev 5** (2026-12-19, smoke run + armada port): the shell fix above, and
  sweep mode — area slicing + the known-fixed ledger ported from qa-armada
  (whose script-lane mechanism was retired with the skill the same day).
- **rev 6** (2026-12-19, after full source-level equivalence review of Council
  + Ensemble by all four seats): **vendored Council's gate core verbatim**
  (`scripts/council_core.py`, MIT, commit e254e9c: digest, git, snapshot,
  validate_review, check_approval, previous_record, REVIEW_SCHEMA/SEVERITIES)
  with `scripts/gate.py` CLI (snapshot/verify/validate/approve/check) + 17
  contract tests + CI; **sandboxed formal reviewer lane** `scripts/oc_review.py`
  (bwrap read-only repo + isolated XDG + locked-down profile + `opencode
  --standalone run --format json`, served-model/session check, pre/post
  snapshot equality — live-smoke passed 12.1s); **two-tier reviewers**
  (`strict-reviewer` mechanically read-only for binding passes; shell-capable
  `reviewer` + gate backstop for routine loops); plan as a file with approval
  bound to plan SHA-256; Council verdict schema (high/medium/low only, no
  `critical` loophole, `BLOCKED` for artifacts); failure semantics; sweep
  non-author fix review; blind A/B tie-break; log verdicts on receipt;
  config truth fixes (pinned plugin 0.23.0, `systemPromptStablePrefix: true`,
  `timeoutMs: 0`, `mergeOnCleanup: false`); role change: **GLM 5.4 is the
  fresh cold third-vendor final inspector on high-stakes builds**, pair split
  → GLM rules, if GLM inspected a builder-vs-inspector split goes to the human
  (K3.1 advisory only, never the split adjudicator). The equivalence review
  verdict as-installed was WITHHELD (near-equivalent rules, lacking
  enforcement); after rev 6: **equivalent for formal/binding reviews routed
  through gate + sandboxed lane, near-equivalent overall** — residuals:
  routine in-process shell writes are detective-only, lead still invokes
  gates, no V2 watchdog, model-quality equivalence unproven until the
  planted-defect scenarios in `references/eval-scenarios.md` are run.

## Equivalence review (2026-12-19)

All four seats read the actual Council + Ensemble source and ran Council's
suite on this machine (157 tests OK, 1 skipped). Per-mechanism verdicts as
installed: snapshot/plan-SHA/schema/session = rule present, mechanism lacking
until rev 6; write confinement = genuinely lacking preventively; host proof /
test validity / blind A-B framing = equivalent or near; validation harness/CI
= genuinely lacking until rev 6. After rev 6 (P0–P2): formal lane equivalent;
overall near-equivalent. The team rejected an `opencode` provider adapter for
Council's runner.py (provider-keyed role logic, no schema flag, moves review
out of Ensemble) and a hard teardown-blocking plugin (deadlock risk);
`/**` classifier-bypass edit-deny was rejected as a production gate.

## Standing frictions (live-proven, survived by design)

- Peer mail does not wake completed peers — the lead force-wakes or relays
  (convergence-broker duty; `force: true` exists and works).
- `team_message` returns message IDs only to the sender; recipients never
  see them — seats anchor on `[AT STATE n]`, the lead records IDs it gets.
- Lifecycle events race mail delivery — receipts arrive after teardown.
  Collect everything before `team_cleanup`.
- Never pass placeholder task IDs at spawn — `team_tasks_add` returns real
  ones; use them (violated in the 2026-12-19 smoke by the lead itself).
- A same-family tie-breaker is weaker evidence than a third-vendor one:
  correlated blind spots, not favoritism. This drove GLM into the tie-break
  seat. (Counter-data point: in the 2026-12-17 review, a family-correlated
  seat ruled against its own family's position.)

## Sources and credits

- **Council** (github.com/chaseai-yt/council, MIT, Copyright (c) 2026 Chase
  AI) — convergent validation in rev 4 (plan-review, review log, claim
  checks); in rev 6 its pure gate functions are vendored verbatim in
  `scripts/council_core.py` (commit e254e9c) and its mechanisms adapted in
  `scripts/gate.py` / `scripts/oc_review.py`. See `THIRD-PARTY-NOTICES.md`.
- **qa-armada** — area slicing + known-fixed ledger adopted in rev 5; the
  skill (CodingKit) was retired 2026-12-19 after the port.
- **OpenCode Ensemble** (github.com/hueyexe/opencode-ensemble, MIT) — the team
  substrate (npm dependency, not vendored); its permission and lifecycle
  quirks are documented above.
