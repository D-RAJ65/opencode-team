#!/usr/bin/env python3
"""Review gate CLI for the opencode-team protocol.

Wraps the vendored Council gate functions (council_core.py, MIT) and adds the
minimal adaptations agreed in the 2026-12-19 equivalence review:

  snapshot --repo R --base B [--exclude PATTERN ...]
      Git-derived snapshot (Council snapshot() + index_diff_sha256 +
      ignored_files; protocol files excluded after snapshot). Prints JSON.
  verify --repo R --base B --snapshot FILE
      Recompute the snapshot and compare sha256 (pre/post equality). Exit 1 on
      mismatch.
  validate --result FILE [--expected APPROVED|REVISE|BLOCKED]
      Validate a seat's structured verdict JSON (accepts the message text with
      a fenced json block). Maps artifact verdicts SIGN-OFF->APPROVED,
      WITHHELD->REVISE; council_core.validate_review stays byte-equivalent.
  approve --repo R --plan P --review FILE --snapshot FILE --agent NAME
          --model MODEL --session SID --out FILE
      Mint an approval record bound to repo + plan path + plan SHA-256 +
      snapshot SHA-256 + reviewer model/session. Requires verdict APPROVED.
  check --repo R --plan P --approval FILE
      Verify an approval record still matches the current plan bytes.

Run artifacts (plans, approvals, evidence over 10KB) belong in
~/.local/share/opencode/peer-review-runs/<team>/ OUTSIDE every reviewed repo.
"""
import argparse
import fnmatch
import json
import os
import re
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import council_core as cc  # noqa: E402

DEFAULT_EXCLUDES = [
    ".peer-review-log.md",
    ".team-state-*",
    ".team-sweep/",
    ".team-verdicts/",
]
VERDICT_MAP = {
    "SIGN-OFF": "APPROVED",
    "APPROVED": "APPROVED",
    "WITHHELD": "REVISE",
    "REVISE": "REVISE",
    "BLOCKED": "BLOCKED",
}


def excluded(path, excludes):
    for pat in excludes:
        if path == pat or fnmatch.fnmatch(path, pat) or path.startswith(pat.rstrip("/") + "/"):
            return True
    return False


def snapshot_review(repo: Path, base: str, excludes):
    """Council snapshot + index_diff_sha256 + ignored_files, protocol files excluded."""
    raw = cc.snapshot(repo, base)
    files = [f for f in raw["files"] if not excluded(f["path"], excludes)]
    index_diff = cc.git(repo, "diff", "--cached", "--no-ext-diff", "--no-renames",
                        "--binary", raw["base"], "--")
    ignored = cc.git(repo, "ls-files", "--others", "--ignored", "--exclude-standard", "-z")
    ignored_files = sorted(set(os.fsdecode(n) for n in ignored.split(b"\0") if n))
    ignored_files = [p for p in ignored_files if not excluded(p, excludes)]
    value = {
        "base": raw["base"],
        "files": files,
        "diff_sha256": raw["diff_sha256"],
        "index_diff_sha256": cc.digest(index_diff),
        "ignored_files": ignored_files,
    }
    value["sha256"] = cc.digest(json.dumps(value, sort_keys=True).encode())
    return value


def extract_json(text):
    text = text.strip()
    if text.startswith("{"):
        return json.loads(text)
    m = re.search(r"```json\s*(\{.*?\})\s*```", text, re.S)
    if not m:
        m = re.search(r"(\{\s*\"verdict\".*?\})", text, re.S)
    if not m:
        raise cc.RunError("no JSON verdict block found")
    return json.loads(m.group(1))


def validate_obj(obj, expected=None):
    if not isinstance(obj, dict):
        raise cc.RunError("verdict must be a JSON object")
    mapped = dict(obj)
    v = mapped.get("verdict")
    if v not in VERDICT_MAP:
        raise cc.RunError(f"invalid verdict {v!r}")
    mapped["verdict"] = VERDICT_MAP[v]
    cc.validate_review(mapped)
    if expected and mapped["verdict"] != expected:
        raise cc.RunError(f"expected verdict {expected}, got {mapped['verdict']}")
    return mapped


def main():
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)

    s = sub.add_parser("snapshot")
    s.add_argument("--repo", required=True)
    s.add_argument("--base", default="HEAD")
    s.add_argument("--exclude", action="append", default=[])

    v = sub.add_parser("verify")
    v.add_argument("--repo", required=True)
    v.add_argument("--base", default="HEAD")
    v.add_argument("--snapshot", required=True)
    v.add_argument("--exclude", action="append", default=[])

    val = sub.add_parser("validate")
    val.add_argument("--result", required=True)
    val.add_argument("--expected", choices=["APPROVED", "REVISE", "BLOCKED"], default=None)

    a = sub.add_parser("approve")
    a.add_argument("--repo", required=True)
    a.add_argument("--plan", required=True)
    a.add_argument("--review", required=True)
    a.add_argument("--snapshot", required=True)
    a.add_argument("--agent", required=True)
    a.add_argument("--model", required=True)
    a.add_argument("--session", required=True)
    a.add_argument("--out", required=True)

    c = sub.add_parser("check")
    c.add_argument("--repo", required=True)
    c.add_argument("--plan", required=True)
    c.add_argument("--approval", required=True)

    args = ap.parse_args()
    excludes = DEFAULT_EXCLUDES + (args.exclude or [])
    try:
        if args.cmd == "snapshot":
            print(json.dumps(snapshot_review(Path(args.repo).resolve(), args.base, excludes), indent=2))
        elif args.cmd == "verify":
            old = json.load(open(args.snapshot))
            new = snapshot_review(Path(args.repo).resolve(), old.get("base") or args.base, excludes)
            ok = old.get("sha256") == new["sha256"]
            print(json.dumps({"ok": ok, "old": old.get("sha256"), "new": new["sha256"]}, indent=2))
            sys.exit(0 if ok else 1)
        elif args.cmd == "validate":
            obj = extract_json(Path(args.result).read_text())
            mapped = validate_obj(obj, args.expected)
            print(json.dumps({"ok": True, "verdict": mapped["verdict"],
                              "findings": len(mapped["findings"])}, indent=2))
        elif args.cmd == "approve":
            repo = Path(args.repo).resolve()
            plan = Path(args.plan).resolve()
            plan_body = plan.read_bytes()
            review = validate_obj(extract_json(Path(args.review).read_text()), "APPROVED")
            snap = json.load(open(args.snapshot))
            record = {
                "status": "completed",
                "mode": "review",
                "repo": str(repo),
                "plan": str(plan),
                "plan_sha256": cc.digest(plan_body),
                "provider": f"opencode/{args.agent}",
                "requested_model": args.model,
                "session_id": args.session,
                "runtime_model": review.get("runtime_model") or args.model,
                "snapshot_sha256": snap.get("sha256"),
                "response": review,
                "reviewed_at": time.time(),
            }
            cc.save(Path(args.out), record)
            print(json.dumps({"ok": True, "approval": str(args.out),
                              "plan_sha256": record["plan_sha256"]}, indent=2))
        elif args.cmd == "check":
            cc.check_approval(json.loads(Path(args.approval).read_text()),
                              Path(args.plan).resolve(), Path(args.repo).resolve())
            print(json.dumps({"ok": True, "plan_sha256": cc.digest(Path(args.plan).read_bytes())}, indent=2))
    except cc.RunError as e:
        print(json.dumps({"ok": False, "error": str(e)}, indent=2))
        sys.exit(1)


if __name__ == "__main__":
    main()
