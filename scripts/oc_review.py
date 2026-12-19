#!/usr/bin/env python3
"""Sandboxed formal reviewer lane for the opencode-team protocol.

Runs a fresh `opencode --standalone run` reviewer inside bubblewrap:
  - whole filesystem read-only; repo cannot be written at kernel level
  - private tmpfs /tmp; isolated XDG dirs (own opencode.db, auth imported)
  - locked-down config profile (no plugins/MCP; edit/write/subagent/web denied; shell allowed)
  - host validates the structured review with Council's validate_review,
    checks the session id + served model from the isolated session DB,
    and verifies pre/post snapshot equality (gate.snapshot_review).

Usage:
  oc_review.py --repo R --model provider/model --brief FILE [--team NAME]
               [--base HEAD] [--timeout 900] [--agent cli-reviewer]

Writes the run record under ~/.local/share/opencode/peer-review-runs/<team>/
(outside the reviewed repo). Exit 0 only when the turn succeeded, the review
validated, the served model matched the request, and the repo did not move.
"""
import argparse
import json
import os
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import time
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))
import gate  # noqa: E402
import council_core as cc  # noqa: E402

PROFILE = SCRIPTS.parent / "config" / "cli-reviewer-profile"
RUNS_ROOT = Path.home() / ".local" / "share" / "opencode" / "peer-review-runs"


def parse_jsonl(path: Path):
    texts, session, errors = [], None, []
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            e = json.loads(line)
        except ValueError:
            continue
        if not isinstance(e, dict):
            continue
        if e.get("sessionID"):
            session = e["sessionID"]
        t = e.get("type")
        if t == "error":
            err = e.get("error") or {}
            errors.append(err.get("message") if isinstance(err, dict) else str(err))
        if t == "text":
            part = e.get("part") or {}
            if isinstance(part.get("text"), str):
                texts.append(part["text"])
    return "".join(texts), session, errors


def prepare_credentials(run_dir: Path, env: dict):
    """Export host auth and import into the isolated data dir (then delete the file)."""
    export = subprocess.run(["opencode", "auth", "export"], capture_output=True, text=True)
    if export.returncode != 0 or not export.stdout.strip():
        raise cc.RunError("could not export host auth for the sandboxed reviewer")
    secret = run_dir / "auth-export.json"
    secret.write_text(export.stdout)
    os.chmod(secret, 0o600)
    try:
        imp = subprocess.run(["opencode", "--standalone", "auth", "import", str(secret)],
                             env=env, capture_output=True, text=True, timeout=60)
        if imp.returncode != 0:
            raise cc.RunError(f"auth import into sandbox failed: {imp.stderr.strip()[:200]}")
    finally:
        secret.unlink(missing_ok=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--model", required=True)
    ap.add_argument("--brief", required=True)
    ap.add_argument("--team", default="default")
    ap.add_argument("--base", default="HEAD")
    ap.add_argument("--timeout", type=int, default=900)
    ap.add_argument("--agent", default="cli-reviewer")
    args = ap.parse_args()

    repo = Path(args.repo).resolve()
    brief_text = Path(args.brief).read_text()
    ts = time.strftime("%Y%m%d-%H%M%S")
    run_dir = RUNS_ROOT / args.team / f"{ts}-{os.getpid()}"
    (run_dir / "data").mkdir(parents=True)
    (run_dir / "cache").mkdir()
    (run_dir / "state").mkdir()
    (run_dir / "config").mkdir()
    shutil.copytree(PROFILE, run_dir / "config" / "opencode")
    (run_dir / "brief.md").write_text(brief_text)
    (run_dir / "brief.sha256").write_text(cc.digest(brief_text.encode()) + "\n")

    env = os.environ.copy()
    env.update({
        "XDG_CONFIG_HOME": str(run_dir / "config"),
        "XDG_DATA_HOME": str(run_dir / "data"),
        "XDG_CACHE_HOME": str(run_dir / "cache"),
        "XDG_STATE_HOME": str(run_dir / "state"),
        "OPENCODE_DISABLE_PROJECT_CONFIG": "1",
    })

    result = {"ok": False, "run_dir": str(run_dir), "model_requested": args.model,
              "repo": str(repo), "base": args.base}
    try:
        pre = gate.snapshot_review(repo, args.base, gate.DEFAULT_EXCLUDES)
        cc.save(run_dir / "pre-snapshot.json", pre)
        result["pre_snapshot"] = pre["sha256"]

        prepare_credentials(run_dir, env)

        cmd = [
            "bwrap", "--die-with-parent", "--new-session",
            "--ro-bind", "/", "/", "--dev", "/dev", "--proc", "/proc", "--tmpfs", "/tmp",
            "--dir", "/tmp/oc-cfg", "--dir", "/tmp/oc-data", "--dir", "/tmp/oc-cache",
            "--dir", "/tmp/oc-state", "--dir", "/tmp/oc-home",
            "--bind", str(run_dir / "data"), "/tmp/oc-data",
            "--bind", str(run_dir / "cache"), "/tmp/oc-cache",
            "--bind", str(run_dir / "state"), "/tmp/oc-state",
            "--ro-bind", str(run_dir / "config" / "opencode"), "/tmp/oc-cfg/opencode",
            "--setenv", "XDG_CONFIG_HOME", "/tmp/oc-cfg",
            "--setenv", "XDG_DATA_HOME", "/tmp/oc-data",
            "--setenv", "XDG_CACHE_HOME", "/tmp/oc-cache",
            "--setenv", "XDG_STATE_HOME", "/tmp/oc-state",
            "--setenv", "HOME", "/tmp/oc-home",
            "--setenv", "OPENCODE_DISABLE_PROJECT_CONFIG", "1",
            "--chdir", str(repo),
            "opencode", "--standalone", "run", "--agent", args.agent,
            "--model", args.model, "--format", "json", "--archived", brief_text,
        ]
        started = time.time()
        try:
            p = subprocess.run(cmd, capture_output=True, text=True, timeout=args.timeout)
        except subprocess.TimeoutExpired as e:
            (run_dir / "stdout.jsonl").write_text((e.stdout or "") if isinstance(e.stdout, str) else "")
            raise cc.RunError(f"reviewer timed out after {args.timeout}s")
        result["elapsed_s"] = round(time.time() - started, 1)
        (run_dir / "stdout.jsonl").write_text(p.stdout)
        (run_dir / "stderr.txt").write_text(p.stderr)
        if p.returncode != 0:
            raise cc.RunError(f"opencode exited {p.returncode}: {p.stderr.strip()[:300]}")

        text, session_id, errors = parse_jsonl(run_dir / "stdout.jsonl")
        if errors:
            raise cc.RunError("reviewer error event: " + "; ".join(str(x) for x in errors)[:300])
        if not session_id:
            raise cc.RunError("no session id in reviewer output")
        if not text.strip():
            raise cc.RunError("reviewer produced no text output")
        obj = gate.extract_json(text)
        review = gate.validate_obj(obj)
        result["verdict"] = review["verdict"]
        result["session_id"] = session_id

        # Verify served model + agent from the isolated session DB.
        db = run_dir / "data" / "opencode" / "opencode.db"
        if not db.exists():
            db = run_dir / "data" / "opencode.db"
        con = sqlite3.connect(db)
        row = con.execute("SELECT agent, model FROM session_v2 WHERE id=?", (session_id,)).fetchone()
        con.close()
        if not row:
            raise cc.RunError("reviewer session not found in isolated DB")
        served_agent, served_model_raw = row
        served = json.loads(served_model_raw) if isinstance(served_model_raw, str) else served_model_raw
        served_ref = f"{served.get('providerID')}/{served.get('id')}"
        result["served_model"] = served_ref
        result["agent"] = served_agent
        if served_agent != args.agent:
            raise cc.RunError(f"served agent {served_agent!r} != requested {args.agent!r}")
        if served_ref != args.model:
            raise cc.RunError(f"served model {served_ref!r} != requested {args.model!r}")

        post = gate.snapshot_review(repo, args.base, gate.DEFAULT_EXCLUDES)
        cc.save(run_dir / "post-snapshot.json", post)
        result["post_snapshot"] = post["sha256"]
        if post["sha256"] != pre["sha256"]:
            raise cc.RunError("repo snapshot changed during review (artifact moved)")

        result["ok"] = True
        result["review"] = review
    except cc.RunError as e:
        result["error"] = str(e)
    except Exception as e:  # noqa: BLE001
        result["error"] = f"unexpected: {e}"

    cc.save(run_dir / "result.json", result)
    print(json.dumps(result, indent=2))
    sys.exit(0 if result["ok"] else 1)


if __name__ == "__main__":
    main()
