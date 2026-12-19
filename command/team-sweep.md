---
description: Codebase-wide bug hunt — both pair seats sweep every area cold-parallel, with a known-fixed ledger (the qa-armada mission on the team)
---

The user wants an entire repo swept for bugs — the old qa-armada mission, now on the peer-review team:

$ARGUMENTS

Follow the `peer-review` skill's sweep mode:

1. Read `<repo>/.team-sweep/known-fixed.md` first if it exists — do not re-report fixed findings.
2. Survey the repo (layout, LOC, entry points, tests, `git log --stat -20` churn, SPEC/README doctrines), then slice into 4–8 non-overlapping areas covering EVERY source file exactly once (money/data-integrity paths get their own area; 5–20 files per area; named by what they do). Write `.team-sweep/areas.md`, print the file→area map, verify no orphans/overlaps. Record the repo's HEAD sha — verdicts apply to that commit only.
3. Dispatch BOTH pair seats (DeepSeek + Kimi pair-reviewer model, `agent: "reviewer"`, `worktree: false`, spawn-time identity gate) to sweep every area cold-parallel: read every line, hunt the area's failure modes, run the area's tests (`python3 -B`, caches in /tmp). Cross-model agreement is the strongest signal; single-seat findings get your scrutiny — a reviewer told to find bugs will always find some; explicitly decline non-issues.
4. Converge per area (you broker — peers cannot wake each other), 2 exchange rounds max, then escalate splits to the user verbatim. GLM tie-break (blind A/B) on genuine disagreement; Kimi deep seat (BINDING) on money/auth/data areas.
5. Report one ranked table (severity × area × seat). Seats never edit — you triage, verify every finding in code, and apply fixes, each with a test that fails without it. Lead-authored fixes are authored work: freeze them with `oc-team-gate snapshot`, have a non-author pair seat re-review the fix diff + new tests (runs the new test, proves it fails without the fix, checks tests assert criteria not implementation quirks), and validate the review with `oc-team-gate validate`. Update `.team-sweep/known-fixed.md` (findings + fix commit shas, committed with the fixes) and append the run record to `.peer-review-log.md`.
