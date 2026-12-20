# opencode-team

A peer-review protocol for AI coding agents on **OpenCode Ensemble**: two
models from different vendors do the work, check each other's work, and both
must sign off before you're told it's done. A third vendor is available as a
tie-breaker and a fresh cold inspector for high-stakes changes.

It is a thin protocol layer — not a model, not a full harness. The team
runtime is the unmodified [OpenCode Ensemble](https://github.com/hueyexe/opencode-ensemble)
plugin; the enforcement gates are a vendored slice of
[Council](https://github.com/chaseai-yt/council)'s tested Python runner.

## What it does

- **Two-seat peer review by default.** A DeepSeek builder implements and
  freezes; a Kimi reviewer independently inspects the frozen artifact, runs
  the tests itself, tries to break it, and either signs off or withholds with
  concrete findings. They iterate directly (peer-to-peer messages, no human
  relaying) until the reviewer signs off. **Both** then send their own
  sign-off to the lead — one sign-off is never "done".
- **Mechanical gates, not just good intentions.** A git-derived snapshot
  (tracked + untracked + deleted + symlinks + binary diff) binds every review
  to exact bytes; plan approvals are bound to the plan's SHA-256; verdicts
  are validated against a strict schema (Council's `validate_review`);
  pre/post snapshot equality catches drift or reviewer tampering.
- **A hard read-only lane.** `oc-team-review` runs a fresh reviewer inside
  bubblewrap with the repo mounted read-only at the kernel level, isolated
  XDG dirs, no plugins/MCP, and a locked-down profile — so the reviewer can
  still run tests while being unable to edit a byte.
- **Identity gates.** Every seat's served model is verified at spawn; every
  sign-off must state the runtime model actually serving the seat. Silent
  seat substitution is caught, not assumed away.
- **Escalation seats on demand, never by default.** Kimi K3.1 Pro is a slow,
  deliberative deep/BINDING pass for high-stakes work. GLM 5.4 is the third
  vendor: tie-breaker on a pair split, and fresh cold final inspector on
  high-stakes builds (it saw neither the plan nor the build).
- **A codebase sweep mode.** Slice a repo into non-overlapping areas, have
  both seats sweep cold-parallel, keep an append-only `known-fixed.md` ledger
  so repeat sweeps don't re-report fixed bugs.
- **A durable audit trail.** `.peer-review-log.md` records the digest, seats,
  runtime models, rounds, findings, dispositions, and verdicts for every run.
- **Bounded.** At most 3 review rounds (2 plan rounds), then escalation to
  you with the disagreement verbatim. Failure semantics are explicit:
  timeout / empty / malformed / wrong-session output is `FAILED` — never
  approval, never a silent seat swap.

## Who it's for

- Solo developers or small teams using **OpenCode** who already pay for more
  than one model family (e.g. a cheap pay-per-token model plus a coding-plan
  subscription) and want a second, independent model to actually verify work
  before it lands.
- People who want **cross-vendor review** (different training lineages, not
  two copies of the same model) without installing Claude Code, Codex, or
  Antigravity — this runs on OpenCode + Ensemble with whatever providers you
  have.
- Anyone who has been burned by a single model confidently marking its own
  homework and wants structure: freeze, digest, independent verification,
  both sign-offs, audit log.
- Linux users for the full sandboxed lane; the in-process path and gate
  scripts work on macOS/Linux without bubblewrap.

## Why you would want it

- **Two cheap models laced together beat one bigger brain** on review — the
  reviewer re-runs the tests, audits whether the tests are meaningful, and
  tries to falsify the builder's claims instead of confirming them.
- **The reviewer is structurally independent**: different vendor, different
  session, read-only (mechanically in the sandbox lane), with its own context
  — it can't just agree with the builder's story.
- **Cheap by design**: the heavy-token builder runs on a ~free unlimited
  model; the in-loop reviewer runs on a prepaid coding plan; the expensive
  third-vendor seat is rare and costs cents per invocation.
- **You stay the decision-maker**: technical splits are ruled by a third
  vendor; scope/taste calls and inspector disagreements escalate to you.
  Nothing is settled by a vote.
- **Works on any task** — coding, writing, docs, config, research — not just
  code reviews.

## Honest pros and cons

**Pros**

- Real cross-vendor peer review with both seats required to sign off.
- Mechanical enforcement: git-derived snapshots, SHA-256 plan binding, strict
  verdict validation, sandboxed read-only lane, 17 contract tests + CI.
- Native in-process seats with full tools — reviewers can grep, run tests,
  and inspect git themselves (unlike some CLI-guest harnesses).
- Identity gates catch silent model substitution; runtime model named in
  every sign-off.
- Sweep mode and the known-fixed ledger have no equivalent in Council's
  default loop.
- Persistent team state, dashboard (`:4747`), and a durable run log.
- Model IDs are evergreen — resolved from `ensemble.json` at runtime, so a
  roster bump is a config edit, not a protocol rewrite.

**Cons / limitations (read these)**

- **It is a protocol layer, not a standalone product.** You must have
  OpenCode v2 and the Ensemble plugin installed; `install.sh` only links
  files and diffs configs — it does not install the engine or set up provider
  accounts.
- **The routine in-process path is detective, not preventive.** Ensemble
  0.23.0 classifies any agent that denies `edit *` as read-only and then
  denies it shell too — so the shell-capable reviewer cannot have a
  structural edit-deny. Its edits are caught after the fact by snapshot
  equality; the sandboxed lane (`oc-team-review`) is the hard wall, and it is
  Linux-only.
- **The lead is an agent.** It still decides when to invoke the gates and
  orchestrates phase transitions; the protocol constrains it and checks its
  outputs, but does not replace human judgment. If you want a guaranteed
  unskippable gate, that's not this layer (and hard teardown hooks risk
  deadlocks).
- **V2 has no watchdog/crash recovery.** `timeoutMs`/stall config is dead on
  OpenCode v2; the lead owns wall-clock bounds and stuck-seat shutdown.
- **Model quality is not proven by unit tests.** The gate tests prove the
  gates; review competence on cheap models needs the planted-defect scenarios
  in `skill/peer-review/references/eval-scenarios.md` run against the live
  roster.
- **Some rough edges are real**: 10KB message cap (big evidence goes via
  file + SHA-256), a 30s `team_status` throttle, peer mail doesn't wake
  completed peers (the lead brokers/force-wakes), and context compaction can
  drop messages (verdicts are logged on receipt).
- **Cost profile depends on your plans.** DeepSeek/Kimi prepaid is cheap;
  GLM 5.4 costs roughly $0.50–0.65 per high-stakes inspection. If you run
  everything on expensive pay-per-token models, this is not cheap.
- **No live viewer with user notes** (unlike Council Live); the Ensemble
  dashboard shows status/messages.
- **Linux-only sandbox lane**; macOS/Windows users get the in-process path +
  gate scripts, not bwrap confinement.
- **Not a replacement for Council or Ensemble** — it's the glue that makes
  cheap multi-vendor seats behave like a disciplined review team.

## Quick start

```bash
git clone https://github.com/D-RAJ65/opencode-team
cd opencode-team
./install.sh          # symlinks skill, commands, agents, gate tools; diffs configs
opencode reload
```

Then in any project chat:

```
/team implement X with tests; both models sign off
/team-review review my uncommitted changes
/team-sweep audit this repo for bugs
```

See `skill/peer-review/SKILL.md` for the full protocol and
`references/eval-scenarios.md` for the pressure tests.

## Prerequisites / dependencies

- **OpenCode v2** (`opencode --version`) on Linux or macOS.
- **OpenCode Ensemble plugin** (the team engine):
  `opencode plugin add @hueyexe/opencode-ensemble@0.23.0`
  (plugin runtime: Bun ≥1.0, or Node ≥24 on the Node/Electron host).
- **Provider credentials** in OpenCode (`opencode auth login`) for the seats
  you use: DeepSeek via OpenRouter, Kimi coding plan (`kimi-code-plan-global`),
  GLM via OpenRouter (`z-ai/glm-5.4`). Gate scripts use **Python 3.10+
  standard library only** — no pip installs.
- **git** — snapshots are git-derived; non-git workdirs fall back to an
  explicitly labelled declared-only manifest.
- **bubblewrap (`bwrap`)** — Linux only, for `oc-team-review`.
- **bash** — for `install.sh`.

`install.sh` diffs `config/ensemble.json` and `config/opencode.json` against
your live configs and never overwrites them; those repo copies are sanitized
reference copies — merge your own permissions and model IDs.

## Commands

| Command | What it runs |
|---|---|
| `/team <task>` | Build with peer review — builder implements, reviewer verifies, both sign off |
| `/team-review <scope>` | Review-only pass on existing work |
| `/team-sweep <repo>` | Codebase-wide bug hunt (area slicing + known-fixed ledger) |

## Gate tooling

- `oc-team-gate snapshot|verify|validate|approve|check` — git-derived
  snapshot with pre/post equality, Council-schema verdict validation, plan
  approval bound to plan SHA-256. Vendor core: `scripts/council_core.py`
  (Council, MIT — see `THIRD-PARTY-NOTICES.md`).
- `oc-team-review` (`scripts/oc_review.py`) — sandboxed formal reviewer lane:
  `bwrap` read-only repo + isolated XDG + locked-down profile +
  `opencode --standalone run --format json`, validated and identity-checked.
- `tests/test_gate.py` — 17 contract tests; CI in `.github/workflows/validate.yml`.

## Seats

| Seat | Model | Cost profile |
|---|---|---|
| Builder | DeepSeek v4.1 Flash 1214 (OpenRouter, fp8) | ~free, unlimited |
| Pair reviewer | Kimi `kimi-for-coding` (Kimi coding plan) | prepaid, in the loop |
| Deep pass | Kimi K3.1 Pro (plan) | prepaid, rare, high-stakes advisory/binding |
| Tie-break + cold final inspector | GLM 5.4 (OpenRouter, fp8) | ~$0.50–0.65/run, splits + high-stakes inspection |

Model IDs are evergreen — resolved from `ensemble.json` at runtime, never
hard-coded in the protocol. The roster is an example; any providers you have
in OpenCode can fill the seats.

## Repository layout

```
skill/peer-review/   the protocol (SKILL.md + references/eval-scenarios.md)
command/             /team, /team-review, /team-sweep
agents/              reviewer, strict-reviewer, kimi-reviewer, glm-tiebreaker
scripts/             council_core.py (vendored), gate.py, oc_review.py
config/              sanitized reference configs + cli-reviewer-profile
tests/               gate contract tests
DECISIONS.md         why the system is shaped this way (history + incidents)
THIRD-PARTY-NOTICES.md
install.sh           symlink installer + config drift check
```
