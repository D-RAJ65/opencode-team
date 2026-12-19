# opencode-team

Two-model peer-review team on OpenCode Ensemble: a DeepSeek builder, a Kimi
reviewer, a Kimi deep pass, and a GLM tie-breaker — with joint sign-off,
seat-identity gates, content digests, bounded review rounds, and a
persistent audit log. Two cheap models laced together beat one bigger brain.

- **Operating protocol:** `skill/peer-review/SKILL.md`
- **Why it is shaped this way:** `DECISIONS.md`
- **Install on a machine:** `./install.sh` (symlinks into `~/.config/opencode`;
  `--copy` for plain copies). Configs are diff-checked, never overwritten —
  `config/` holds sanitized reference copies, so your live configs will
  legitimately differ (personal permission entries).

## Slash commands

| Command | What it runs |
|---|---|
| `/team <task>` | Build with peer review — builder implements, reviewer verifies, both sign off |
| `/team-review <scope>` | Review-only pass on existing work |
| `/team-sweep <repo>` | Codebase-wide bug hunt (the qa-armada mission) |

## Seats

| Seat | Model | Cost profile |
|---|---|---|
| Builder | DeepSeek v4.1 Flash (OpenRouter, fp8) | ~free, unlimited |
| Pair reviewer | Kimi `kimi-for-coding` (Kimi coding plan) | prepaid, in the loop |
| Deep pass | Kimi K3.1 Pro (plan) | prepaid, rare, high-stakes |
| Tie-break | GLM 5.4 (OpenRouter, fp8) | ~$0.50/invocation, splits only |

Model IDs are evergreen — resolved from `ensemble.json` at runtime, never
hard-coded in the protocol.
