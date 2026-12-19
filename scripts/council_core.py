"""Vendored pure gate functions from Council (MIT, Copyright (c) 2026 Chase AI).

Source: github.com/chaseai-yt/council, skills/council/scripts/runner.py at
commit e254e9cb8c26b9974e1a835d37f5a91e75939c36. Functions copied verbatim:
digest, git, snapshot, validate_review, check_approval, previous_record, plus
REVIEW_SCHEMA and SEVERITIES. See THIRD-PARTY-NOTICES.md.
"""
import hashlib
import json
import os
import subprocess
import uuid
from pathlib import Path

SEVERITIES = ("high", "medium", "low")
REVIEW_SCHEMA = {
    "type": "object", "additionalProperties": False,
    "properties": {
        "verdict": {"type": "string", "enum": ["APPROVED", "REVISE", "BLOCKED"]},
        "summary": {"type": "string"},
        "findings": {"type": "array", "items": {
            "type": "object", "additionalProperties": False,
            "properties": {key: ({"type": "string", "enum": list(SEVERITIES)} if key == "severity"
                                 else {"type": "string"})
                           for key in ("id", "severity", "path", "evidence", "fix")},
            "required": ["id", "severity", "path", "evidence", "fix"],
        }},
        "coverage": {"type": "array", "items": {"type": "string"}},
        "limitations": {"type": "array", "items": {"type": "string"}},
    },
    "required": ["verdict", "summary", "findings", "coverage", "limitations"],
}


class RunError(Exception):
    pass


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save(path: Path, value) -> None:
    path.write_text(json.dumps(value, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")


def git(repo: Path, *args: str) -> bytes:
    result = subprocess.run(["git", *args], cwd=repo, capture_output=True, timeout=30)
    if result.returncode:
        raise RunError(result.stderr.decode("utf-8", errors="replace").strip())
    return result.stdout


def snapshot(repo: Path, base: str) -> dict:
    """Read tracked, staged, deleted and untracked changes without staging anything."""
    base_id = git(repo, "rev-parse", "--verify", base + "^{commit}").decode().strip()
    # --no-renames: a staged rename must list its old path as deleted, not drop it.
    tracked = git(repo, "diff", "--no-ext-diff", "--no-renames", "--name-only", "-z", base_id, "--")
    untracked = git(repo, "ls-files", "--others", "--exclude-standard", "-z")
    names = sorted(set(os.fsdecode(n) for n in (tracked + untracked).split(b"\0") if n))
    files = []
    for name in names:
        path = repo / name
        if path.is_symlink():
            body = os.fsencode(os.readlink(path))
            kind = "symlink"
        elif path.is_file():
            body = path.read_bytes()
            kind = "file"
        elif path.is_dir():
            raise RunError(f"Changed directory/submodule needs explicit inspection: {name}")
        else:
            body, kind = b"", "deleted"
        files.append({"path": name, "kind": kind, "sha256": digest(body)})
    diff = git(repo, "diff", "--no-ext-diff", "--no-textconv", "--binary", base_id, "--")
    value = {"base": base_id, "files": files, "diff_sha256": digest(diff)}
    value["sha256"] = digest(json.dumps(value, sort_keys=True).encode())
    return value


def validate_review(value) -> dict:
    if not isinstance(value, dict) or set(value) != set(REVIEW_SCHEMA["required"]):
        raise RunError("Review must contain exactly verdict, summary, findings, coverage and limitations.")
    if value["verdict"] not in ("APPROVED", "REVISE", "BLOCKED"):
        raise RunError("Invalid review verdict.")
    if not isinstance(value["summary"], str) or not value["summary"].strip():
        raise RunError("Missing review summary.")
    for key in ("coverage", "limitations"):
        if not isinstance(value[key], list) or any(not isinstance(x, str) or not x.strip() for x in value[key]):
            raise RunError(f"Invalid {key} list.")
    if value["verdict"] != "BLOCKED" and not value["coverage"]:
        raise RunError("A completed review must identify what was inspected.")
    if not isinstance(value["findings"], list):
        raise RunError("Invalid findings list.")
    ids = set()
    for finding in value["findings"]:
        if not isinstance(finding, dict) or set(finding) != {"id", "severity", "path", "evidence", "fix"}:
            raise RunError("Invalid finding fields.")
        if any(not isinstance(v, str) or not v.strip() for v in finding.values()):
            raise RunError("Every finding needs an id, severity, path, evidence and fix.")
        if finding["id"] in ids or finding["severity"] not in SEVERITIES:
            raise RunError("Finding IDs must be unique; severity must be high, medium or low.")
        ids.add(finding["id"])
    material = any(f["severity"] in ("high", "medium") for f in value["findings"])
    if value["verdict"] == "APPROVED" and material:
        raise RunError("APPROVED cannot contain unresolved high/medium findings.")
    if value["verdict"] == "REVISE" and not value["findings"]:
        raise RunError("REVISE must explain at least one concrete finding.")
    if value["verdict"] == "BLOCKED" and not value["limitations"]:
        raise RunError("BLOCKED must explain the limitation.")
    return value


def check_approval(record: dict, plan: Path, repo: Path, plan_body: bytes | None = None) -> None:
    if (record.get("status") != "completed" or record.get("mode") != "review"
            or record.get("response", {}).get("verdict") != "APPROVED"):
        raise RunError("A completed APPROVED plan review is required.")
    if record.get("repo") != str(repo) or record.get("plan") != str(plan):
        raise RunError("Approval belongs to a different repository or plan path.")
    if record.get("plan_sha256") != digest(plan.read_bytes() if plan_body is None else plan_body):
        raise RunError("Plan changed after approval. Review the current plan again.")


def previous_record(path: Path, repo: Path, plan: Path, provider: str, mode: str,
                    model, effort) -> dict:
    record = json.loads(path.read_text(encoding="utf-8"))
    for key, expected in {"repo": str(repo), "plan": str(plan), "provider": provider,
                          "mode": mode, "requested_model": model,
                          "requested_effort": effort, "status": "completed"}.items():
        if record.get(key) != expected:
            raise RunError(f"Resume {key} does not match this run. Start fresh instead.")
    try:
        uuid.UUID(record["session_id"])
    except (ValueError, KeyError, TypeError, AttributeError) as exc:
        raise RunError("Resume record has no valid session UUID.") from exc
    return record
