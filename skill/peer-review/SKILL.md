---
name: peer-review
description: >
  Two-model team with peer review and joint sign-off using OpenCode Ensemble.
  Use proactively for non-trivial implementation or review work, and whenever
  the user asks for the team, peer review, "both models sign off", or wants a
  second model to verify work before reporting done. Two equal pair seats (a
  DeepSeek builder and a Kimi reviewer, resolved evergreen from
  ensemble.json), not subagents; a Kimi deep-reviewer and a GLM tie-breaker
  join on demand. Works for any new task (coding, writing, research, docs,
  config) or for reviewing existing work.
---

# Peer Review Team (DeepSeek + Kimi pair; deep + tie-break on demand)

Native multi-seat loop on OpenCode Ensemble (`team_*` tools). No `oc-task.sh`,
no shelling out to another model. Works for ANY task — coding, writing,
research, docs, config — not just reviews.

**Protocol revision 6** (2026-12-19, post full due-diligence + equivalence
review of the Ensemble and Council repos): vendored Council gate core
(`scripts/gate.py` + `scripts/council_core.py`, MIT, tests + CI), sandboxed
formal reviewer lane (`scripts/oc_review.py` under bubblewrap), two-tier
reviewers (strict no-shell for binding passes; shell-capable + gate backstop
for routine loops), git-derived snapshot with index diff + ignored files,
plan approval bound to plan SHA-256 via approval records, structured verdict
schema + failure semantics, sweep-mode non-author fix review, blind A/B
claim-check/tie-break, XML-safe sign-offs, GLM cold final inspector on
high-stakes builds, operational limits documented. (Rev 5: shell fix + sweep
mode; rev 4: plan review, persistent log, claim checks; rev 3: identity gates,
collect-before-shutdown, content digests; rev 2: termination bounds, Kimi
matrix, adversarial mandate; rev 1: two-seat loop.)

**Tooling paths (source of truth: `~/Coding/opencode-team/`):**
- `scripts/gate.py` — snapshot / verify / validate / approve / check (Council
  vendored core; install.sh links `~/.local/bin/oc-team-gate`)
- `scripts/oc_review.py` — sandboxed formal reviewer lane (bwrap +
  `opencode --standalone run`; install.sh links `~/.local/bin/oc-team-review`)
- Run artifacts (plans, >10KB evidence, snapshots, approval records) live
  OUTSIDE every reviewed repo: `~/.local/share/opencode/peer-review-runs/<team>/`.

## Seats and models (evergreen)

Resolve model IDs at runtime; never hard-code versions in prompts, docs, or
reports. Source of truth: `~/.config/opencode/ensemble.json`.

- DeepSeek seat (builder) = the `openrouter/deepseek/…` entry in `modelPool`
- Kimi reviewer seat (pair reviewer) = the `kimi-code-plan/…` entry in
  `modelPool` — the plan's default agentic coding model, fast enough for the
  in-loop review rounds
- Kimi deep seat = `modelsByAgent["kimi-reviewer"]` — the plan's deep
  deliberation model for high-stakes passes; never in `modelPool`. The same
  model is pinned in `agents/kimi-reviewer.md` for direct subagent use — keep
  the two in sync when the model changes.
- GLM seat = `modelsByAgent["glm-tiebreaker"]` — third vendor; rules pair
  splits, and on high-stakes builds is the fresh COLD final inspector who saw
  neither plan nor build; never in `modelPool`, and `agents/glm-tiebreaker.md`
  is unpinned (the model lives in `modelsByAgent` only).
- Strict in-process reviewer = `agent: "strict-reviewer"` — edit+shell denied
  by Ensemble (mechanically read-only, Council Claude/Gemini parity); the lead
  runs the agreed proof and pastes diff/output. Use for binding/high-stakes
  plan reviews and formal sign-offs where the reviewer does not need shell.
  Routine loop uses `agent: "reviewer"` (shell-capable, gate digest backstop).
- Formal sandboxed lane = `scripts/oc_review.py` — fresh `opencode
  --standalone run` under bwrap with a read-only repo and a working shell;
  used for cold final inspection / BINDING deep passes / `/team-review` when
  the reviewer must run tests itself.

Always pass an explicit `model` on `team_spawn` for the two pair seats. The
deep and tie-break seats resolve via `modelsByAgent` (spawn with
`agent: "kimi-reviewer"` / `agent: "glm-tiebreaker"` and no explicit model).
Rotation is OFF (`modelAssignment: "default"`): an omitted model inherits the
default — never a silent seat swap. No highspeed plan variants — they burn
plan credits at a multiplier; the standard entries only. Avoid OpenRouter
`:free` pools for any seat you rely on — they queue.

**Why the reviewer agents do not structurally deny `edit`:** OpenCode
Ensemble classifies any agent whose rules deny `edit *` as read-only and then
hard-denies it `bash` as well — a worktree:false reviewer with an edit-deny
cannot run tests (live-proven 2026-12-19 smoke: "Permission denied: shell").
So reviewer edit-discipline is prompt-level, backstopped mechanically: the
digest gate is git-derived and the LEAD recomputes it at the collect gate —
any file a reviewer touched surfaces as a digest mismatch and voids the review.

## Operational limits (Ensemble 0.23.0 on OpenCode v2 — read before relying)

- **V2 starts NO watchdog and NO crash recovery.** `timeoutMs`/stall config is
  dead on V2; stuck-busy seats persist after restart and block cleanup. The
  LEAD owns wall-clock bounds and must `team_shutdown` / `force: true` stuck
  seats itself. On V1 the 30-min TTL would abort a slow deep seat mid-turn
  (state only updates on transitions) — never run V1 with default TTL; the
  shipped config sets `timeoutMs: 0`.
- **`team_view` does NOT expose models** — it returns session id / status /
  agent only. Member-view `team_status` exposes no model either. The dashboard
  `GET /api/state` model is the STORED/REQUESTED spawn model, not the served
  model. The served/selected model is read from the session API (`opencode
  api GET /api/session/<id>` + last assistant message metadata) or the seat's
  own runtime "# Your Model" header; the isolated `oc_review.py` lane reads
  its own session DB.
- **Log verdicts on receipt.** Lead compaction drops all messages
  (`system-prompt.ts:320-331`) and `team_results` marks read on first read —
  append every verdict-bearing message to `.peer-review-log.md` IMMEDIATELY
  when received, not at the end.
- **Test caches out of the repo:** `python3 -B`, `PYTHONPYCACHEPREFIX=/tmp/...`,
  `pytest -p no:cacheprovider --cache-dir=/tmp/...` (so `.pytest_cache` /
  `.ruff_cache` / `.mypy_cache` never pollute the digest set).
- **10KB message cap** — `team_message`/`team_broadcast` reject content over
  10KB. Evidence larger than that goes to a file path + SHA-256, never pasted.
- **`<task-result>` parsing** — `team_results` drops text outside the
  `<task-result>` block, and the lead prompt truncates `<details>` to 500
  chars. Put `SIGN-OFF:` / `WITHHELD:` / `RULING:` / `NEITHER:` on the FIRST
  LINE inside `<details>`; the lead always reads verdicts via `team_results`.
- **30s `team_status` throttle** — repeated calls return "No changes since
  last check."; that is not an error.
- **Plugin pinned `@hueyexe/opencode-ensemble@0.23.0`** (not `@latest` — a
  known cache bug freezes unpinned plugins).
- **`systemPromptStablePrefix: true`** is set in `ensemble.json` — static
  guidance precedes volatile team state so provider prefix cache is not
  busted on every status change. (`systemPromptTeamState` stays `"full"`;
  `"state-only"` would require `team_results` on every wake.) `mergeOnCleanup:
  false` — never auto-merge branches; `timeoutMs: 0` — the lead owns
  wall-clock bounds (V2 has no watchdog).

## Seat identity (spawn-time gate + session continuity + sign-off)

Observed 2026-12-17: a spawn without an explicit model ran the "Kimi" seat as
GLM — invisible until the seat self-disclosed. Therefore:

1. **Spawn-time gate (before work starts).** Immediately after every
   `team_spawn`, the LEAD verifies each seat's SERVED/SELECTED model via the
   OpenCode session API (`opencode api GET /api/session/<id>` + assistant
   message metadata) — NOT `team_view` and NOT member-view `team_status`
   (neither exposes models; live-proven 2026-12-17). The dashboard
   `GET /api/state` model is the stored/requested spawn model only. Confirm
   seats are model-distinct and match `ensemble.json` — on any substitution,
   report it to the user, tear the seat down, re-spawn. Disclose when the
   lead and builder share a model family (gatekeeper same-family note).
2. **Session continuity.** Record each seat's session id at spawn. Re-verify
   on round 2+ and after any seat error/restart that the session id and
   served model are unchanged — a resumed/replaced session under the same
   seat name is a different reviewer and its verdict does not carry over.
3. **Sign-off gate.** Every sign-off line carries the RUNTIME model actually
   serving the seat — from its own "# Your Model" header, never the persona
   or agent name. A sign-off that misstates its model is void. Before
   reporting done, the lead verifies all sign-offs are model-distinct and
   match requested vs observed.

## Content digest (git-derived snapshot — use `gate.py`)

- **Clean baseline or hashed dirt.** Start formal builds from a clean
  checkout; if pre-existing dirt is present, record its hashed baseline
  explicitly — never silently exclude dirty paths by name (that can hide
  later edits).
- **Baseline at spawn.** Before any seat works, the lead records the repo's
  base HEAD and pre-build snapshot:
  `python3 ~/Coding/opencode-team/scripts/gate.py snapshot --repo <repo> --base <base> > <run-dir>/pre-snapshot.json`
  (run dirs live OUTSIDE the repo: `~/.local/share/opencode/peer-review-runs/<team>/`).
- **Digest set (git-derived, Council snapshot).** `gate.py` vendors Council's
  `snapshot()` verbatim: `git diff --no-renames --name-only -z <base>` +
  `git ls-files --others --exclude-standard -z`, per-file kind (file / symlink
  / deleted) + sha256, binary `diff_sha256`, composite `sha256`; adapted with
  `index_diff_sha256` (staged-vs-worktree) and `ignored_files`; protocol files
  (`.peer-review-log.md`, `.team-state-*`, `.team-sweep/`, `.team-verdicts/`)
  excluded after snapshot.
- **Non-git workdirs** (e.g. `~/Coding` root): label the digest
  "declared-only (non-git)" and include a before/after file listing — never
  claim git-derived identity there.
- **Undeclared files block sign-off.** If the snapshot contains a file the
  builder did not declare, the hand-off is incomplete — withhold until
  declared and digested.
- **Pre/post equality.** Recompute at hand-off and at the collect gate:
  `python3 .../gate.py verify --repo <repo> --base <base> --snapshot <pre-snapshot.json>`
  — exit 0 required; any movement (builder drift or reviewer contamination)
  is a blocker. Run tests with `python3 -B` and caches out of the repo.

## Verdict schema + failure semantics

Every reviewer / deep-seat / inspector verdict is structured (Council schema)
and validated by `gate.py validate`:

- Verdict line (first line inside `<details>`): `SIGN-OFF` / `WITHHELD` /
  `BLOCKED` (artifact review), `APPROVED` / `REVISE` / `BLOCKED` (plan
  review), or `RULING` / `NEITHER` (tie-break).
- A fenced ```json block with exactly Council's keys: `verdict`
  (`APPROVED` / `REVISE` / `BLOCKED`), `summary`, `findings`, `coverage`,
  `limitations`. Findings: each `{id, severity (high/medium/low), path,
  evidence, fix}` — specific file/line evidence and a concrete fix. Severity
  is high/medium/low ONLY — never "critical" (map critical to high).
  `coverage` (what was read/run) and `limitations` (what could not be
  verified) are MANDATORY lists.
- Boundary mapping: artifact `SIGN-OFF` → `APPROVED`, `WITHHELD` → `REVISE`;
  `BLOCKED` exists for both plan and artifact reviews (missing evidence does
  not force a pseudo-finding). The lead validates with
  `python3 ~/Coding/opencode-team/scripts/gate.py validate --result <msg.txt>`
  (Council `validate_review` stays byte-equivalent).
- Validation rules: `APPROVED`/`SIGN-OFF` cannot carry unresolved high or
  medium findings; `REVISE`/`WITHHELD` must carry at least one finding;
  `BLOCKED` must state limitations; missing coverage or malformed/empty output
  is NO VERDICT (FAILED).
- **Failure semantics:** an errored, timed-out, empty, or malformed turn is
  `FAILED` — neither approval nor withhold. The lead reports it, never
  silently retries on another seat, and never lets a prior digest/verdict
  cover new edits. Zero findings is a valid outcome; a long findings list is
  not a quality score.
- **Sign-off placement (XML-safe):** put the verdict line on the FIRST LINE
  inside `<details>` (the parser drops text outside `<task-result>` and
  truncates `<details>` in the lead prompt). Evidence over 10KB goes to a
  file path + SHA-256.

## Build mode (new task: code, writing, docs, config)

Use `/team <task>`.

1. `team_create`, then `team_tasks_add` with concrete acceptance criteria.
   Record the base HEAD + pre-build snapshot via `gate.py snapshot` into the
   external run dir (see Content digest). Formal builds start from a clean
   checkout or a hashed mixed-authorship baseline.
2. **Plan review (high-stakes only).** For money/auth/production/irreversible
   or large multi-file changes: before spawning the builder, the lead writes
   the plan as a FILE (outside the repo, e.g. `<run-dir>/PLAN.md`: spec,
   acceptance criteria, files to touch, proof commands), has the reviewer
   seat (strict no-shell or sandboxed lane) review the PLAN itself — Council
   schema `APPROVED` / `REVISE` / `BLOCKED` with findings, coverage,
   limitations. Build starts only on `APPROVED`; `REVISE` reworks the plan
   (cap 2 plan rounds, then escalate to the user). **Approval binds to the
   plan bytes:** mint the approval record with
   `gate.py approve --repo R --plan PLAN.md --review review.json --snapshot pre.json --agent <agent> --model <model> --session <sid> --out <run-dir>/approval.json`
   and re-check before build and after any plan edit with
   `gate.py check --repo R --plan PLAN.md --approval approval.json` — any
   plan change voids the approval and forces re-review. Ordinary tasks skip
   this — the artifact review below stays the default gate.
3. Spawn `builder` (`agent: "build"`, `worktree: false`, explicit DeepSeek
   model) and `peerreviewer` (`agent: "reviewer"`, `worktree: false`,
   explicit Kimi reviewer model; or `strict-reviewer` for binding/high-stakes
   passes where the host runs proof). Run the spawn-time identity gate and
   record session ids. Bake two conventions into both spawn prompts: reply
   `[AT STATE n]`, and read the team state file before acting on any queued
   message.
4. Builder implements, runs verification, then FREEZES (no further edits after
   requesting review). It computes the **git-derived snapshot** via
   `gate.py snapshot` over its changed set (see Content digest; undeclared
   files block sign-off; run tests with `python3 -B`). It sends ONE hand-off
   message to the reviewer AND the lead containing: summary, files changed,
   the snapshot sha256 + base SHA, exact tests + results, AND its final
   sign-off (runtime model, files, digest, test result) with the verdict line
   on the first line inside `<details>` and the JSON block. After any rework
   round: new freeze, new snapshot, new sign-off superseding the old.
5. Reviewer recomputes the snapshot itself with `gate.py snapshot` (must match;
   undeclared or moved files = withhold), reviews THAT artifact, runs the
   tests itself, attempts to falsify the builder's claims (state what was
   attempted), **audits test validity** (tests assert acceptance criteria, not
   implementation quirks; where applicable run differential old-vs-new proof
   on real inputs), and messages builder: structured findings or
   `SIGN-OFF: <runtime model> — <digest sha256 verified> — <coverage> — <limitations>`
   plus the fenced JSON block (schema + validation rules above). The lead
   validates the block with `gate.py validate --result <file>`.
6. Rounds are BOUNDED: at most 3 review rounds. If the reviewer still
   withholds after round 3, the lead escalates to the user with the unresolved
   disagreement verbatim — never appeasement, never an unbounded loop.
7. **Collect-before-shutdown gate.** On reviewer sign-off, the lead:
   - runs `gate.py verify --repo R --base B --snapshot pre-snapshot.json` —
     exit 0 required (no file changed during review);
   - confirms it holds BOTH verdicts for the SAME snapshot sha256 (builder's
     latest freeze sign-off AND reviewer's sign-off naming that digest);
   - validates both structured verdicts with `gate.py validate`;
   - verifies session ids and served models are unchanged;
   - runs the agreed proof command on the frozen snapshot itself (host runs
     EVERY agreed proof; reviewer/lead re-runs are extra evidence).
   Any mismatch is a blocker. Only then `team_shutdown` the builder. Never
   shut down a seat whose required verdict is missing or stale — collect
   first, shutdown second.
8. High-stakes builds: spawn **GLM 5.4 as fresh COLD final inspector** (saw
   neither plan nor build) — via `strict-reviewer` (host runs proof) or the
   sandboxed `oc_review.py` lane (reviewer runs tests itself). If GLM
   inspected, a builder-vs-inspector split goes to the human (K3.1 advisory
   only). Kimi deep escalation per its modes; GLM rules pair splits. Then
   shut down all seats, delete the state file, clean up the team. Report to
   the user only when every required sign-off arrived — each line named by
   its runtime model.
9. **Log the run.** Append entries to `.peer-review-log.md` at the workdir
   root (keep it in the repo — durable audit trail; append-only, never
   overwrite) IMMEDIATELY on receipt of each verdict (compaction drops
   messages): date, team name, task summary, snapshot sha256 + base SHA,
   seats with their runtime models and session ids, plan-review verdict +
   plan SHA-256 if run, review rounds used, findings count + dispositions,
   each seat's final verdict verbatim, any escalation. The log survives the
   team's teardown.

## Rules

- One sign-off is never done. Both pair seats must sign off to the user.
- Reviewer never edits; builder owns edits and freezes at hand-off.
- The lead stays out of authoring: it coordinates, verifies identity, and
  holds the gates (round cap, collect-before-shutdown, sign-off completeness,
  `gate.py` snapshot/verify/validate, host proof run).
- **Two-tier reviewers:** binding/high-stakes plan reviews and formal
  sign-offs that do not need shell use `strict-reviewer` (Ensemble enforces
  edit+shell deny; host runs proof and pastes diff/output). Routine loops use
  `reviewer` (shell-capable, gate digest backstop). When the reviewer must run
  tests itself under a hard read-only wall, use `oc_review.py` (bwrap).
- Reviewer agents deny webfetch/websearch; no MCP servers are configured;
  repo writes by shell are detective-only (snapshot equality) on in-process
  seats and kernel-blocked in the sandboxed lane.
- **Failure semantics:** a failed/timed-out/empty/malformed seat turn is
  `FAILED` — neither approval nor withhold; report it; no silent retry on
  another seat.
- The lead is the CONVERGENCE BROKER: completed peers cannot wake each other
  (force-wake is lead-only), so peer exchange depends on the lead relaying.
  When a seat reports it could not reach a peer, the lead re-delivers or
  wakes the peer itself — never assume the exchange happened.
- Verify results with `team_results` — it is the authoritative verdict read
  (the prompt preview truncates).
- **Claim check (blind A/B).** When the seats agree on a key conclusion too
  easily — or a load-bearing conclusion is shared and unopposed — the lead
  asks a seat (or the Kimi seat) to attack it for counterexamples. The brief
  is anonymized (positions A/B, seat and vendor names stripped), bounded to
  task + constraints + positions + evidence, and framed explicitly `CHECK`
  (attack consensus) vs `TIEBREAK` (rule on a split). Agreement is not
  evidence; surviving an attack is.

## On-demand seats: Kimi deep reviewer + GLM tie-breaker (never default)

Two escalation seats beyond the pair, each invoked through the lead:

**Kimi deep reviewer** (`agent: "kimi-reviewer"`) joins when: (1) the user
explicitly asks; (2) a seat requests it; or (3) the lead judges the stakes —
money paths, auth, production fixes, irreversible operations. For BINDING
passes spawn K3.1 at hand-off alongside the pair reviewer so its slow cold
read overlaps the pair's work; for ADVISORY invoke after the pair's
independent reviews and exchange.

| Mode | Trigger | Effect |
|---|---|---|
| ADVISORY | user asks / a seat requests | Report delivered alongside the pair verdict; not required, no blocking |
| BINDING | lead-judged money/auth/production/irreversible | No unqualified team approval without its sign-off. A withhold blocks the unqualified approval claim AND escalates to the human — with ALL evidence and dissent always delivered. Never silently dropped, never a silent ship-block |

**GLM seat** (`agent: "glm-tiebreaker"`) has two read-only roles:
1. **Tie-breaker** — joins ONLY when the pair split after their exchange.
   Third vendor, decorrelated from both disputants; its `RULING` is BINDING
   on technical splits (taste/scope calls go to the user) and decides with
   evidence. Brief is blind A/B: lead presents positions as A/B with seat and
   vendor names stripped, bounded to task + constraints + positions +
   evidence. Never reviews by default, never builds, no veto over a unanimous
   pair.
2. **Fresh cold final inspector** — on high-stakes builds (money/auth/
   production/irreversible), GLM is the third-vendor inspector who saw
   neither plan nor build. If GLM served as inspector, a builder-vs-inspector
   split goes to the HUMAN (K3.1 may advise only) — GLM does not adjudicate
   its own inspection. If GLM is unavailable, the binding gate fails closed:
   report no cold third-vendor inspector; never substitute K3.1 (same vendor
   as the pair reviewer) as the "cold" inspector.

**Role rules on splits:** pair split (DeepSeek vs Kimi) → GLM rules. Builder
vs GLM-inspector → human decides (K3.1 advisory only). Kimi vs GLM → human
decides. K3.1 Pro is NOT the split adjudicator.

A unanimous pair negative is never converted to approval by any single
escalation seat.

Both on-demand seats run cold-first: spawn with the scope COLD (spec +
files, no pair findings) and the mode stated explicitly in the spawn prompt.
Each replies `COLD VIEW FORMED` to the lead once its own view exists — only
then does the lead hand it the pair's findings and the disagreement.
Background, slow by design (the deep seat especially — that deliberation is
the point at a rare seat). They reply structured `SIGN-OFF:` / `WITHHELD:`
(deep seat), or `RULING:` / `NEITHER:` (tie-breaker) — verdict line first
inside `<details>`, runtime model named.

## State stamps (minimal, identifiers that exist)

Born from an observed failure (2026-12-16: a seat burned four turns on
superseded round-1 findings). Live-proven 2026-12-17: recipients never see
inbound message IDs (only senders get them back), so the protocol anchors on
what is actually delivered:

- The LEAD is the state authority. Every substantive lead message and wake
  starts with a one-line header incrementing `n`, stamped with the team name
  and timestamp:
  `[LEAD STATE 3 | team:<name> | 2026-12-17 02:30 +08 | round 2/3 | builder: rework-done | reviewer: re-reviewing | supersedes STATE 2]`
- Seats reply `[AT STATE n]`. Quote a message ID ONLY when the lead supplied
  it (the lead records the IDs `team_message` returns into the state file);
  otherwise the state number is the anchor. A reply answering an older state
  is HISTORICAL: acknowledge as superseded, do not act on it.
- In any conflict, the highest-message-ID **VERDICT-bearing** message wins —
  verdict = sign-off OR withhold. An older sign-off never beats a newer
  withhold.
- The lead writes `.team-state-<team-name>.md` (workdir root; per-team name
  so concurrent teams never clobber; `.git/info/exclude` in a git repo; delete
  at cleanup) at PHASE CHANGES only. A woken seat reads it before acting on
  queued mail.
- Deliver primary evidence verbatim — actual sign-off text, actual command
  output — never a summary of it (over 10KB: file path + SHA-256).

## Review-only mode (existing work/diff)

Use `/team-review <scope>`. No builder, no edits. Record the scope's base
HEAD and snapshot first (`gate.py snapshot`). Spawn two `reviewer` agents
(`deepseek-reviewer` on the DeepSeek seat, `k2-reviewer` on the Kimi reviewer
seat), both `worktree: false`, with the two baked conventions; for binding/
high-stakes scopes use `strict-reviewer` or the sandboxed `oc_review.py` lane.
Run the spawn-time identity gate and record session ids. Each reviews the
scope COLD and independently, runs verification itself, then exchanges
findings with the other — the lead brokers. **Convergence cap:** if the
reviewers cannot converge after 2 exchange rounds, escalate to the user with
both positions verbatim. Both send final structured signed reports carrying
their runtime models (verdict line first inside `<details>`, Council JSON
block validated by `gate.py validate`, failure semantics apply). Kimi deep
escalation per the modes above; GLM rules pair splits (blind A/B). Lead
reports all verdicts separately — or the split, with each side's evidence
verbatim. Claim-check any conclusion the two reviewers reached identically
without probing, and append the run record to `.peer-review-log.md` on receipt
(same format as build mode).

## Sweep mode (codebase-wide bug hunt — ported from qa-armada, 2026-12-19)

Build and review modes verify a CHANGE. Sweep mode hunts bugs across an
ENTIRE repo — the old qa-armada mission, now on the team. Use when the user
asks for a codebase sweep, a bug hunt, "scrub the app", or after a large
change batch. Use `/team-sweep <repo>`.

1. **Ledger first.** If `<repo>/.team-sweep/known-fixed.md` exists, read it
   before anything — those findings are already fixed; re-reporting them
   wastes the sweep. It is the anti-duplication memory; update it after every
   pass (findings + fix commit shas, committed together with the fixes).
2. **Survey + slice.** Survey the repo: layout, LOC per directory, entry
   points, test layout, recent churn (`git log --stat -20`), and its own
   SPEC/README for doctrines. Slice into 4–8 areas — every source file in
   EXACTLY ONE area (no overlaps, no orphans); money/data-integrity paths
   get their own area; jobs/scheduling/infra their own; parsers grouped with
   the data they parse; 5–20 files per area; areas named by what they DO.
   Write the map to `.team-sweep/areas.md` and print the file→area mapping —
   verify coverage before dispatch.
3. **Artifact identity.** Record the repo's HEAD sha: verdicts apply to that
   commit only; later code changes need another sweep.
4. **Dispatch cold-parallel.** For each area, BOTH pair seats (DeepSeek +
   Kimi reviewer, `worktree: false`, spawn-time identity gate) sweep
   independently: read every line, hunt the area's failure modes, run the
   area's tests (`python3 -B`). Cross-model agreement on a finding is the
   strongest signal there is; single-seat findings get lead scrutiny before
   reporting — a reviewer told to find bugs will always find some;
   explicitly decline non-issues.
5. **Converge per area** (the lead brokers), 2 exchange rounds max, then
   escalate the split to the user verbatim. GLM tie-break (blind A/B) on
   genuine disagreement; the Kimi deep seat (BINDING) sweeps money/auth/data
   areas.
6. **Report + fix + ledger.** One ranked table (severity × area × seat). The
   seats never edit — the lead triages, verifies every finding in code, and
   applies the fixes, each with a test that fails without it. **Lead-authored
   fixes are authored work:** freeze them with their own `gate.py snapshot`,
   have a non-author pair seat re-review the fix diff + new tests before
   commit (runs the new test, proves it fails without the fix, checks the
   tests assert criteria not implementation quirks), and validate the review
   with `gate.py validate`. Log authorship in the log. Update
   `known-fixed.md` and append the run record to `.peer-review-log.md`.

## Validation / pressure scenarios

`references/eval-scenarios.md` lists the planted-defect scenarios that must
pass on OUR models after any protocol change (bad plan, weak test with
reversed operand, reviewer write attempt, malformed/timeout/wrong session,
failing proof, plan edited after approval, changed code mid-review, >10KB
evidence). Gate unit tests prove the gates; these prove the seats + lane.

## Cold-parallel variant (meta-reviews, design questions)

For questions about the system itself (or any tasteful/judgment call where
all invoked seats should stay decorrelated): spawn the pair plus whichever
escalation seats the question warrants, cold in parallel, each with the same
scope and no peer findings. Each sends `COLD VIEW FORMED` to the lead before
ANY findings exchange; the lead brokers the exchange only after every seat
has formed its view. Then converge as usual. (This is the mode the 2026-12-17
three-model review and the 2026-12-19 due-diligence both ran.)
