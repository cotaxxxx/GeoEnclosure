#!/usr/bin/env python3
"""Register the frozen independent Lagrange result on its one new branch.

Only the prescribed base commit is fetched. The worktree is not checked out.
No benchmark, numerical code, result interpretation, reset, or retry is run.
"""
import datetime
import hashlib
import json
import os
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path("/home/daybreak/LAGRANGE_CHECK_20261208_73875f0")
CHECKOUT = ROOT / "registration_checkout"
PREFIX = "examples/lagrange-points/results"
DEST = CHECKOUT / PREFIX
BRANCH = "dig/lagrange-points-check-result-20261208"
BASE = "3f173e8b8328a6a462a95049be9eff15dd2e1a7b"
APPROVAL = "73875f005b8692936571c454658dee456b4ae332"
ORIGIN = "https://github.com/cotaxxxx/GeoEnclosure.git"
IDENTITY_REPO = pathlib.Path("/home/daybreak/bg-triaxial-family")
ENV = dict(os.environ, GIT_TERMINAL_PROMPT="0")
commit_record = None
push_started = False
absence_checks = []


def stamp():
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def byte_sha(data):
    return hashlib.sha256(data).hexdigest()


def file_sha(path):
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def blob_sha(path):
    h = hashlib.sha1(b"blob " + str(path.stat().st_size).encode("ascii") + b"\0")
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def write_new(path, value):
    with path.open("x", encoding="utf-8") as stream:
        json.dump(value, stream, ensure_ascii=False, sort_keys=True, indent=2)
        stream.write("\n")


def redact(text):
    return re.sub(r"(https?://)[^/@\s]+@", r"\1<redacted>@", text)


def log_result(label, result, private=False):
    with (ROOT / "REGISTRATION_GIT.log").open("a", encoding="utf-8") as log:
        log.write(stamp() + " " + label + " exit=" + str(result.returncode) + "\n")
        if not private:
            log.write(redact(result.stdout + result.stderr))


def command(label, argv, cwd=None, private=False):
    result = subprocess.run(argv, cwd=cwd, env=ENV, stdin=subprocess.DEVNULL,
                            capture_output=True, text=True)
    log_result(label, result, private)
    if result.returncode:
        raise RuntimeError(label + " failed with exit " + str(result.returncode)
                           + "; see REGISTRATION_GIT.log")
    return result.stdout


def git(label, *args, private=False):
    return command(label, ["git", "-C", str(CHECKOUT), *args], private=private)


def require_remote_branch_absent(label):
    result = subprocess.run(
        ["git", "-C", str(CHECKOUT), "ls-remote", "--exit-code", "--heads",
         "origin", "refs/heads/" + BRANCH],
        env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True)
    log_result(label, result)
    absent = result.returncode == 2 and not result.stdout.strip()
    absence_checks.append({"utc": stamp(), "phase": label,
                           "returncode": result.returncode, "absent": absent})
    if not absent:
        raise RuntimeError("new target branch is present or absence could not be verified")


def inventory():
    entries = list(DEST.rglob("*"))
    if any(path.is_symlink() for path in entries):
        raise ValueError("result directory contains a symlink")
    return sorted(path for path in entries if path.is_file())


def verify_manifest(prepared, run_sha_command):
    manifest = DEST / "RESULT_SHA256SUMS.txt"
    raw = manifest.read_bytes()
    manifest_hash = byte_sha(raw)
    if manifest_hash != prepared["outer_manifest_sha256"]:
        raise ValueError("outer manifest hash differs from the prepared receipt")
    listed = {}
    for line in raw.decode("utf-8").splitlines():
        digest, name = line.split("  ", 1)
        rel = pathlib.PurePosixPath(name)
        if (not re.fullmatch(r"[0-9a-f]{64}", digest) or rel.is_absolute()
                or ".." in rel.parts or name in listed
                or name == "RESULT_SHA256SUMS.txt"):
            raise ValueError("invalid or duplicate outer manifest entry")
        listed[name] = digest
    paths = inventory()
    expected = {path.relative_to(DEST).as_posix() for path in paths if path != manifest}
    if set(listed) != expected:
        raise ValueError("outer manifest does not cover exactly all registered files")
    for name, digest in listed.items():
        if file_sha(DEST / name) != digest:
            raise ValueError("result SHA-256 mismatch: " + name)
    total_bytes = sum(path.stat().st_size for path in paths)
    if len(paths) != prepared["file_count"] or total_bytes != prepared["total_bytes"]:
        raise ValueError("registered file count or byte count differs")
    if run_sha_command:
        command("outer SHA-256 check", ["sha256sum", "-c", "RESULT_SHA256SUMS.txt"], cwd=DEST)
    return paths, manifest_hash


def main():
    global commit_record, push_started
    if not ROOT.is_dir() or not DEST.is_dir():
        raise SystemExit("STOP: the prepared independent result is absent")
    if (CHECKOUT / ".git").exists() or (ROOT / "REGISTRATION_COMMIT.json").exists():
        raise SystemExit("STOP: registration already has Git state; no automatic retry")
    script_hash = file_sha(pathlib.Path(__file__))
    started = stamp()
    write_new(ROOT / "REGISTRATION_STARTED.json", {
        "started_utc": started, "pid": os.getpid(), "branch": BRANCH,
        "prefix": PREFIX, "fixed_base": BASE, "approval": APPROVAL,
        "registration_script_sha256": script_hash,
    })
    try:
        prepared_path = ROOT / "REGISTRATION_PREPARED.json"
        prepared = json.loads(prepared_path.read_text())
        if (type(prepared.get("schema")) is not int or prepared["schema"] != 1
                or prepared.get("status") != "READY"
                or prepared.get("source_copy_checks_passed") is not True
                or prepared.get("prefix") != PREFIX
                or prepared.get("bundle_parent_commit") != BASE
                or prepared.get("branch") != BRANCH
                or pathlib.Path(prepared.get("destination", "")).resolve() != DEST):
            raise ValueError("packager has not marked this exact fixed-base result READY")
        paths, manifest_hash = verify_manifest(prepared, run_sha_command=True)
        expected_paths = {path.relative_to(CHECKOUT).as_posix() for path in paths}
        git("initialize isolated new branch", "init", "--initial-branch=" + BRANCH)
        git("set fixed repository origin", "remote", "add", "origin", ORIGIN)
        for key in ("user.name", "user.email"):
            value = command("read " + key + " privately",
                            ["git", "-C", str(IDENTITY_REPO), "config", "--get", key],
                            private=True).strip()
            if not value:
                raise ValueError("existing Git identity has an empty " + key)
            git("copy " + key + " privately", "config", key, value, private=True)
        require_remote_branch_absent("check only new target branch before fetch")
        git("fetch fixed base commit only", "fetch", "--depth=1", "--filter=blob:none",
            "--no-tags", "origin", BASE)
        fetched = git("read fetched commit", "rev-parse", "FETCH_HEAD").strip()
        if fetched != BASE:
            raise ValueError("fetched commit is not the prescribed fixed base")
        if git("check destination absent in base", "ls-tree", "-r", "--name-only",
               BASE, "--", PREFIX).strip():
            raise ValueError("result prefix already exists in the fixed base")
        git("set local new branch base", "update-ref", "refs/heads/" + BRANCH, BASE)
        git("load base index without checkout", "read-tree", BASE)
        git("add only independent result prefix", "-c", "core.autocrlf=false",
            "add", "--force", "--", PREFIX)
        changed = git("check staged scope", "diff", "--cached", "--name-status",
                      "--no-renames", "-z").split("\0")
        if changed and changed[-1] == "":
            changed.pop()
        if len(changed) % 2:
            raise ValueError("malformed staged path listing")
        staged_paths = []
        for action, path in zip(changed[::2], changed[1::2]):
            if action != "A" or not path.startswith(PREFIX + "/"):
                raise ValueError("staged change is outside the prescribed additions")
            staged_paths.append(path)
        if set(staged_paths) != expected_paths or len(staged_paths) != len(expected_paths):
            raise ValueError("staged paths differ from the frozen file inventory")
        checked_blobs = 0
        for entry in git("read staged blob identities", "ls-files", "--stage", "-z",
                         "--", PREFIX).split("\0"):
            if not entry:
                continue
            metadata, path = entry.split("\t", 1)
            mode, blob, stage = metadata.split()
            if (stage != "0" or mode not in {"100644", "100755"}
                    or path not in expected_paths or blob != blob_sha(CHECKOUT / path)):
                raise ValueError("staged bytes/mode differ from the source: " + path)
            checked_blobs += 1
        if checked_blobs != len(paths):
            raise ValueError("staged blob count differs")
        verify_manifest(prepared, run_sha_command=False)
        message = (
            "dig: register independent Lagrange PC result\n\n"
            "Approval " + APPROVAL + ".\n"
            "Fixed independent bundle parent " + BASE + ".\n"
            "Preserve emitted raw records and all recorded execution states without "
            "changing settings or rerunning numerical work.\n"
            "Operator status: " + str(prepared.get("operator_status", "see operator record")) + ".\n"
            "Scientific judgment remains pending chat.\n"
        )
        message_path = ROOT / "REGISTRATION_COMMIT_MESSAGE.txt"
        with message_path.open("x", encoding="utf-8") as stream:
            stream.write(message)
        git("commit frozen result", "commit", "--quiet", "-F", str(message_path))
        commit = git("read new commit", "rev-parse", "HEAD").strip()
        parent = git("read new parent", "rev-parse", "HEAD^").strip()
        tree = git("read new tree", "rev-parse", "HEAD^{tree}").strip()
        if parent != BASE:
            raise ValueError("new commit does not have the prescribed fixed parent")
        committed_paths = set(filter(None, git(
            "check committed additions", "diff-tree", "--no-commit-id", "--name-only",
            "-r", "-z", commit).split("\0")))
        if committed_paths != expected_paths:
            raise ValueError("committed paths differ from the frozen inventory")
        commit_record = {
            "schema": "lagrange_independent_registration_commit_v1",
            "commit": commit, "parent": parent, "tree": tree,
            "branch": BRANCH, "prefix": PREFIX, "approval": APPROVAL,
            "source_manifest_sha256": manifest_hash, "source_file_count": len(paths),
            "source_total_bytes": prepared["total_bytes"],
            "checked_staged_blobs": checked_blobs, "source_copy_checks_passed": True,
            "operator_status": prepared.get("operator_status"),
            "registration_script_sha256": script_hash,
            "prepared_record_sha256": file_sha(prepared_path),
            "started_utc": started, "committed_utc": stamp(),
        }
        write_new(ROOT / "REGISTRATION_COMMIT.json", commit_record)
        require_remote_branch_absent("check only new target branch immediately before push")
        push_started = True
        push = subprocess.run(
            ["git", "-C", str(CHECKOUT), "push", "--porcelain", "origin",
             commit + ":refs/heads/" + BRANCH],
            env=ENV, stdin=subprocess.DEVNULL, capture_output=True, text=True)
        log_result("non-force new-branch push", push)
        created = any(
            line.startswith("*\t") and
            (":refs/heads/" + BRANCH + "\t") in line
            for line in push.stdout.splitlines())
        push_status = ("CREATED" if created else "UNEXPECTED_PUSH_STATUS") if push.returncode == 0 else "PUSH_FAILED"
        push_record = {
            "schema": "lagrange_independent_registration_push_v1",
            "status": push_status, "push_attempted": True, "returncode": push.returncode,
            "commit": commit, "branch": BRANCH, "finished_utc": stamp(),
            "stdout": redact(push.stdout), "stderr": redact(push.stderr),
            "target_absence_checks": absence_checks, "new_branch_reported": created,
            "force": False, "retried": False,
        }
        write_new(ROOT / "PUSH_RESULT.json", push_record)
        print(json.dumps({**commit_record, "push_status": push_status,
                          "push_exit_code": push.returncode}, sort_keys=True))
        return 0 if push.returncode == 0 and created else 2
    except (OSError, ValueError, RuntimeError, KeyError, TypeError) as exc:
        record = {
            "status": "STOPPED", "push_attempted": push_started,
            "commit": None if commit_record is None else commit_record["commit"],
            "reason": type(exc).__name__ + ": " + str(exc),
            "finished_utc": stamp(), "target_absence_checks": absence_checks,
            "retried": False,
        }
        if not (ROOT / "PUSH_RESULT.json").exists():
            write_new(ROOT / "PUSH_RESULT.json", record)
        print(json.dumps(record, sort_keys=True), file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())

