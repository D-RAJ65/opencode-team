#!/usr/bin/env python3
"""Contract tests for scripts/gate.py and the vendored Council core.

Run: python3 -B -m unittest discover -s tests -v
"""
import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))
import gate  # noqa: E402
import council_core as cc  # noqa: E402


def git(repo, *args):
    subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True)


def make_repo(tmp):
    repo = Path(tmp)
    git(repo, "init", "-q")
    (repo / "a.txt").write_text("alpha\n")
    (repo / "b.txt").write_text("beta\n")
    git(repo, "add", ".")
    git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "init")
    return repo


class SnapshotTests(unittest.TestCase):
    def test_untracked_and_modified_and_deleted(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            (repo / "a.txt").write_text("changed\n")
            (repo / "c.txt").write_text("new\n")
            (repo / "b.txt").unlink()
            s = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            paths = {f["path"]: f for f in s["files"]}
            self.assertEqual(paths["a.txt"]["kind"], "file")
            self.assertEqual(paths["b.txt"]["kind"], "deleted")
            self.assertEqual(paths["c.txt"]["kind"], "file")
            self.assertIn("sha256", s)
            self.assertIn("index_diff_sha256", s)
            self.assertIn("ignored_files", s)

    def test_staged_vs_worktree_index_diff(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            (repo / "a.txt").write_text("staged\n")
            git(repo, "add", "a.txt")
            s1 = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            (repo / "a.txt").write_text("worktree\n")
            s2 = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            self.assertEqual(s1["index_diff_sha256"], s2["index_diff_sha256"])
            self.assertNotEqual(s1["diff_sha256"], s2["diff_sha256"])

    def test_symlink_and_rename(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            os.symlink("a.txt", repo / "link.txt")
            s = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            kinds = {f["path"]: f["kind"] for f in s["files"]}
            self.assertEqual(kinds["link.txt"], "symlink")
            git(repo, "add", "link.txt")
            (repo / "a.txt").rename(repo / "renamed.txt")
            git(repo, "add", "-A")
            s2 = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            names = {f["path"] for f in s2["files"]}
            self.assertIn("a.txt", names)  # old path kept as deleted
            self.assertIn("renamed.txt", names)

    def test_protocol_files_excluded_after_snapshot(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            (repo / ".peer-review-log.md").write_text("log\n")
            (repo / ".team-state-x.md").write_text("state\n")
            (repo / ".team-sweep").mkdir()
            (repo / ".team-sweep" / "areas.md").write_text("x\n")
            (repo / "real.txt").write_text("real\n")
            s = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            names = {f["path"] for f in s["files"]}
            self.assertIn("real.txt", names)
            for p in (".peer-review-log.md", ".team-state-x.md", ".team-sweep/areas.md"):
                self.assertNotIn(p, names)

    def test_verify_detects_movement(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            (repo / "c.txt").write_text("new\n")
            s = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            snap = Path(d) / "snap.json"
            snap.write_text(json.dumps(s))
            (repo / "c.txt").write_text("moved\n")
            old = json.loads(snap.read_text())
            new = gate.snapshot_review(repo, old["base"], gate.DEFAULT_EXCLUDES)
            self.assertNotEqual(old["sha256"], new["sha256"])

    def test_ignored_files_reported(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            (repo / ".gitignore").write_text("*.log\n")
            git(repo, "add", ".gitignore")
            git(repo, "-c", "user.email=t@t", "-c", "user.name=t", "commit", "-qm", "ignore")
            (repo / "x.log").write_text("ignored\n")
            s = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            self.assertIn("x.log", s["ignored_files"])


class ValidateTests(unittest.TestCase):
    def base(self, **kw):
        v = {"verdict": "APPROVED", "summary": "ok", "findings": [],
             "coverage": ["read a.txt"], "limitations": ["none"]}
        v.update(kw)
        return v

    def test_valid_approved(self):
        self.assertEqual(gate.validate_obj(self.base())["verdict"], "APPROVED")

    def test_signoff_withheld_mapping(self):
        self.assertEqual(gate.validate_obj(self.base(verdict="SIGN-OFF"))["verdict"], "APPROVED")
        self.assertEqual(gate.validate_obj(self.base(verdict="WITHHELD", findings=[
            {"id": "F1", "severity": "low", "path": "a.txt", "evidence": "e", "fix": "f"}]
        ))["verdict"], "REVISE")

    def test_approved_with_high_or_medium_rejected(self):
        for sev in ("high", "medium"):
            with self.assertRaises(cc.RunError):
                gate.validate_obj(self.base(findings=[
                    {"id": "F1", "severity": sev, "path": "a", "evidence": "e", "fix": "f"}]))

    def test_critical_rejected(self):
        with self.assertRaises(cc.RunError):
            gate.validate_obj(self.base(findings=[
                {"id": "F1", "severity": "critical", "path": "a", "evidence": "e", "fix": "f"}]))

    def test_revise_requires_finding(self):
        with self.assertRaises(cc.RunError):
            gate.validate_obj(self.base(verdict="REVISE", findings=[]))

    def test_blocked_requires_limitations(self):
        with self.assertRaises(cc.RunError):
            gate.validate_obj(self.base(verdict="BLOCKED", limitations=[]))

    def test_malformed_missing_fields(self):
        with self.assertRaises(cc.RunError):
            gate.validate_obj({"verdict": "APPROVED"})

    def test_duplicate_ids_and_empty_coverage(self):
        f = {"id": "F1", "severity": "low", "path": "a", "evidence": "e", "fix": "f"}
        with self.assertRaises(cc.RunError):
            gate.validate_obj(self.base(verdict="REVISE", findings=[f, dict(f)]))
        with self.assertRaises(cc.RunError):
            gate.validate_obj(self.base(coverage=[]))

    def test_extract_json_from_fenced_message(self):
        msg = "SIGN-OFF: x\n<details>\n```json\n" + json.dumps(self.base()) + "\n```\n</details>"
        self.assertEqual(gate.extract_json(msg)["verdict"], "APPROVED")


class ApprovalTests(unittest.TestCase):
    def test_approval_binds_plan_hash(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            plan = repo / "PLAN.md"
            plan.write_text("build x\n")
            review = {"verdict": "APPROVED", "summary": "ok", "findings": [],
                      "coverage": ["plan"], "limitations": ["none"],
                      "runtime_model": "test/model"}
            snap = gate.snapshot_review(repo, "HEAD", gate.DEFAULT_EXCLUDES)
            rec = {"status": "completed", "mode": "review", "repo": str(repo),
                   "plan": str(plan), "plan_sha256": cc.digest(plan.read_bytes()),
                   "response": review}
            cc.check_approval(rec, plan, repo)
            plan.write_text("build y\n")
            with self.assertRaises(cc.RunError):
                cc.check_approval(rec, plan, repo)

    def test_approval_requires_approved_verdict(self):
        with tempfile.TemporaryDirectory() as d:
            repo = make_repo(d)
            plan = repo / "PLAN.md"
            plan.write_text("build x\n")
            rec = {"status": "completed", "mode": "review", "repo": str(repo),
                   "plan": str(plan), "plan_sha256": cc.digest(plan.read_bytes()),
                   "response": {"verdict": "REVISE"}}
            with self.assertRaises(cc.RunError):
                cc.check_approval(rec, plan, repo)


if __name__ == "__main__":
    unittest.main()
