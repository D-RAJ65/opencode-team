# opencode-team

Two-model peer-review team on OpenCode Ensemble: a DeepSeek builder, a Kimi
reviewer, a Kimi deep pass, and a GLM tie-breaker / cold inspector — with
joint sign-off, seat-identity gates, git-derived snapshots, a vendored
Council gate core, a sandboxed formal reviewer lane, bounded review rounds,
and a persistent audit log.

- **Operating protocol:** `skill/peer-review/SKILL.md`
- **Why it is shaped this way:** `DECISIONS.md`
- **Third-party credits:** `THIRD-PARTY-NOTICES.md`
- **Install on a machine:** `./install.sh` (symlinks into `~/.config/opencode`
  and `~/.local/bin`; `--copy` for plain copies). Configs are diff-checked,
  never overwritten — `config/` holds sanitized reference copies.

## Prerequisites / dependencies

- **OpenCode v2** (`opencode --version`) on Linux or macOS.
- **OpenCode Ensemble plugin** (the team engine):
  `opencode plugin add @hueyexe/opencode-ensemble@0.23.0`
  (runtime requirement of the plugin: Bun ≥1.0, or Node ≥24 for the
  Node/Electron host; the plugin's own SQLite store).
- **Provider credentials** in OpenCode (`opencode auth login`) for the seats
  you use: DeepSeek via OpenRouter, Kimi coding plan (`kimi-code-plan-global`),
  GLM via OpenRouter (`z-ai/glm-5.4`). Nothing else is needed; the gate
  scripts use **only Python 3.10+ standard library** (no pip installs).
- **git** — the snapshot gate is git-derived (`oc-team-gate snapshot`); non-git
  workdirs fall back to an explicitly labelled declared-only manifest.
- **bubblewrap (`bwrap`)** — Linux only, for the sandboxed formal reviewer
  lane (`oc-team-review`). The in-process Ensemble path and `oc-team-gate`
  work without it.
- **bash** — for `install.sh`.

`install.sh` symlinks the skill, commands, agents and gate tools; it diffs
`config/ensemble.json` and `config/opencode.json` against your live configs
and never overwrites them (those reference copies are sanitized — merge your
own permissions/model IDs).

## Slash commands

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
- `tests/test_gate.py` — contract tests; CI in `.github/workflows/validate.yml`.
- `skill/peer-review/references/eval-scenarios.md` — planted-defect pressure
  tests to run on our models after protocol changes.

## Seats

| Seat | Model | Cost profile |
|---|---|---|
| Builder | DeepSeek v4.1 Flash 1214 (OpenRouter, fp8) | ~free, unlimited |
| Pair reviewer | Kimi `kimi-for-coding` (Kimi coding plan) | prepaid, in the loop |
| Deep pass | Kimi K3.1 Pro (plan) | prepaid, rare, high-stakes advisory/binding |
| Tie-break + cold final inspector | GLM 5.4 (OpenRouter, fp8) | ~$0.50–0.65/run, splits + high-stakes inspection |

Model IDs are evergreen — resolved from `ensemble.json` at runtime, never
hard-coded in the protocol.
