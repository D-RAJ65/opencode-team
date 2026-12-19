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

Protocol revision 4 (2026-12-19, post Council comparison): high-stakes
plan-review round, persistent `.peer-review-log.md`, claim-check pattern,
zero-findings framing. (Rev 3, 2026-12-17, post three-model re-review:
collect-before-shutdown gate, Kimi outcome matrix, content digests,
spawn-time identity gate, verdict-bearing state anchors, cold-view checkpoint.)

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
- GLM tie-break seat = `modelsByAgent["glm-tiebreaker"]` — third vendor,
  rules only on splits; never in `modelPool`, and `agents/glm-tiebreaker.md`
  is unpinned (the model lives in `modelsByAgent` only).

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
LEAD recomputes the content digest at the collect gate — any file a reviewer
touched surfaces as a digest mismatch and voids the review.

## Seat identity (spawn-time gate + sign-off)

Observed 2026-12-17: a spawn without an explicit model ran the "Kimi" seat as
GLM — invisible until the seat self-disclosed. Therefore, two gates:

1. **Spawn-time gate (before work starts).** Immediately after every
   `team_spawn`, the LEAD verifies each seat's SERVED model from a lead-side
   surface that exposes it — the session model via the OpenCode server API or
   `team_view` (member-view `team_status` does NOT expose models; live-proven
   2026-12-17). Confirm seats are model-distinct and match `ensemble.json` —
   on any substitution, report it to the user, tear the seat down, re-spawn.
2. **Sign-off gate.** Every sign-off line carries the RUNTIME model actually
   serving the seat — from its own "# Your Model" header, never the persona
   or agent name. A sign-off that misstates its model is void. Before
   reporting done, the lead verifies all sign-offs are model-distinct.

## Build mode (new task: code, writing, docs, config)

Use `/team <task>`.

1. `team_create`, then `team_tasks_add` with concrete acceptance criteria.
2. **Plan review (high-stakes only).** For money/auth/production/irreversible
   or large multi-file changes: before spawning the builder, the lead locks
   the plan (spec, acceptance criteria, files to touch, proof commands) on
   the task board and has the reviewer seat review the PLAN itself — verdict
   APPROVED / REVISE / BLOCKED with findings. Build starts only on APPROVED;
   REVISE reworks the plan (cap 2 plan rounds, then escalate to the user).
   Cheap errors die before code exists. Ordinary tasks skip this — the
   artifact review below stays the default gate.
3. Spawn `builder` (`agent: "build"`, `worktree: false`, explicit DeepSeek
   model) and `peerreviewer` (`agent: "reviewer"`, `worktree: false`,
   explicit Kimi reviewer model). Run the spawn-time identity gate. Bake two
   conventions into both spawn prompts: reply `[AT STATE n]`, and read the
   team state file before acting on any queued message.
4. Builder implements, runs verification, then FREEZES (no further edits after
   requesting review). It computes the **content digest**: per-file SHA-256
   over its DECLARED changed-file set (`sha256sum <files>`; `git diff --stat`
   is a locator, not an identity). Run tests with `python3 -B` so cache
   artifacts (`__pycache__`) never pollute the tree. It sends ONE hand-off
   message to the reviewer AND the lead containing: summary, files changed,
   the digest, exact tests + results, AND its final sign-off (runtime model,
   files, digest, test result). After any rework round: new freeze, new
   digest, new sign-off superseding the old.
5. Reviewer recomputes the digest itself, reviews THAT artifact, runs the
   tests itself, attempts to falsify the builder's claims (state what was
   attempted), and messages builder: findings (specific, file/line) or
   `SIGN-OFF: <runtime model> — <digest verified> — …`.
6. Rounds are BOUNDED: at most 3 review rounds. If the reviewer still
   withholds after round 3, the lead escalates to the user with the unresolved
   disagreement verbatim — never appeasement, never an unbounded loop.
7. **Collect-before-shutdown gate.** On reviewer sign-off, the lead checks it
   holds BOTH verdicts for the SAME digest (the builder's latest freeze
   sign-off AND the reviewer's sign-off naming that digest) — AND the lead
   ITSELF recomputes the digest over the declared files: a mismatch means
   the artifact moved after freeze (builder drift or reviewer contamination)
   and is a blocker. Only then `team_shutdown` the builder. Never shut down
   a seat whose required verdict is missing or stale — collect first,
   shutdown second.
8. Kimi deep escalation and/or GLM tie-break (below) if warranted. Then shut
   down all seats, delete the state file, clean up the team. Report to the
   user only when every required sign-off arrived — each line named by its
   runtime model.
9. **Log the run.** Append one entry to `.peer-review-log.md` at the workdir
   root (keep it in the repo — it is the durable audit trail; append-only,
   never overwrite): date, team name, task summary, content digest, seats
   with their runtime models, plan-review verdict if run, review rounds used,
   findings count + dispositions, each seat's final verdict verbatim, any
   escalation. The log survives the team's teardown.

## Rules

- One sign-off is never done. Both pair seats must sign off to the user.
- Reviewer never edits; builder owns edits and freezes at hand-off.
- The lead stays out of authoring: it coordinates, verifies identity, and
  holds the gates (round cap, collect-before-shutdown, sign-off completeness).
- The lead is the CONVERGENCE BROKER: completed peers cannot wake each other
  (force-wake is lead-only), so peer exchange depends on the lead relaying.
  When a seat reports it could not reach a peer, the lead re-delivers or
  wakes the peer itself — never assume the exchange happened.
- Verify results with `team_results` when a message is truncated.
- **Claim check.** When the seats agree on a key conclusion too easily — or
  a load-bearing conclusion is shared and unopposed — the lead asks a seat
  (or the Kimi seat) to attack it for counterexamples before treating it as
  verified. Agreement is not evidence; surviving an attack is.

## On-demand seats: Kimi deep reviewer + GLM tie-breaker (never default)

Two escalation seats beyond the pair, each invoked through the lead:

**Kimi deep reviewer** (`agent: "kimi-reviewer"`) joins when: (1) the user
explicitly asks; (2) a seat requests it; or (3) the lead judges the stakes —
money paths, auth, production fixes, irreversible operations. Invoke AFTER
the pair's independent reviews and their exchange.

| Mode | Trigger | Effect |
|---|---|---|
| ADVISORY | user asks / a seat requests | Report delivered alongside the pair verdict; not required, no blocking |
| BINDING | lead-judged money/auth/production/irreversible | No unqualified team approval without its sign-off. A withhold blocks the unqualified approval claim AND escalates to the human — with ALL evidence and dissent always delivered. Never silently dropped, never a silent ship-block |

**GLM tie-breaker** (`agent: "glm-tiebreaker"`) joins ONLY when the pair
split after their exchange. Third vendor, decorrelated from both disputants;
its `RULING` decides the split with evidence. It never reviews by default,
never builds, and holds no veto over a unanimous pair.

A unanimous pair negative is never converted to approval by any single
escalation seat.

Both on-demand seats run cold-first: spawn with the scope COLD (spec +
files, no pair findings) and the mode stated explicitly in the spawn prompt.
Each replies `COLD VIEW FORMED` to the lead once its own view exists — only
then does the lead hand it the pair's findings and the disagreement.
Background, slow by design (the deep seat especially — that deliberation is
the point at a rare seat). They reply `SIGN-OFF: <runtime model> — …` or
`WITHHELD: …` (deep seat), or `RULING: <runtime model> — …` / `NEITHER: …`
(tie-breaker).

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
  output — never a summary of it.

## Review-only mode (existing work/diff)

Use `/team-review <scope>`. No builder, no edits. Spawn two `reviewer` agents
(`deepseek-reviewer` on the DeepSeek seat, `k2-reviewer` on the Kimi reviewer
seat), both `worktree: false`,
with the two baked conventions. Each reviews the scope COLD and independently,
runs verification itself, then exchanges findings with the other — the lead
brokers. **Convergence cap:** if the reviewers cannot converge after 2
exchange rounds, escalate to the user with both positions verbatim. Both send
final signed reports carrying their runtime models. Kimi deep escalation per
the modes above; the GLM tie-breaker rules any split. Spawn-time identity
gate applies. Lead reports all verdicts
separately — or the split, with each side's evidence verbatim. Claim-check
any conclusion the two reviewers reached identically without probing, and
append the run record to `.peer-review-log.md` (same format as build mode).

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
   escalate the split to the user verbatim. GLM tie-break on genuine
   disagreement; the Kimi deep seat (BINDING) sweeps money/auth/data areas.
6. **Report + fix + ledger.** One ranked table (severity × area × seat). The
   seats never edit — the lead triages, verifies every finding in code, and
   applies the fixes, each with a test that fails without it. Update
   `known-fixed.md` and append the run record to `.peer-review-log.md`.

## Cold-parallel variant (meta-reviews, design questions)

For questions about the system itself (or any tasteful/judgment call where
all invoked seats should stay decorrelated): spawn the pair plus whichever
escalation seats the question warrants, cold in parallel,
each with the same scope and no peer findings. Each sends `COLD VIEW FORMED`
to the lead before ANY findings exchange; the lead brokers the exchange only
after every seat has formed its view. Then converge as usual. (This is the
mode the 2026-12-17 three-model review actually ran.)
