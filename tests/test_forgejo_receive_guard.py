"""Behavioral harness for the exact-base Forgejo pre-receive guard.

Every case builds a synthetic bare repository pair under ``tmp_path``, installs
the guard behind a stand-in for the generated Forgejo ``pre-receive.d``
dispatcher and drives it with a real push or with hand-written hook input.
Identifiers, paths and grants are generated per test; nothing here names a real
account, repository, host or deployment path.
"""
import ast
import hashlib
import json
import os
import shlex
import shutil
import subprocess
import sys
import time
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
GUARD = ROOT / "dot_local/lib/homelab-git-hosting/private_forgejo-receive-guard.py"
GIT = shutil.which("git")
# The interpreter the installed wrapper calls. Override it to prove the guard
# under the server's own Python version; the default is the harness interpreter.
PYTHON = os.environ.get("FORGEJO_GUARD_PYTHON") or sys.executable
ZERO = "0" * 40
DENIED = "exact-base guard denied: "
PROTECTED = "refs/heads/trunk"
FEATURE = "refs/heads/topic/feature"
REPOSITORY_ID = 33101
ACTOR_ID = 47017
PULL_REQUEST_ID = 550021
ACTIVATION_ID = hashlib.sha256(b"harness activation").hexdigest()
MISSING = object()

FIXED_CHILD_ENVIRONMENT = {
    "PATH": "/usr/bin:/bin", "LC_ALL": "C", "LANG": "C", "TZ": "UTC",
    "GIT_NO_REPLACE_OBJECTS": "1", "GIT_GRAFT_FILE": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_ATTR_NOSYSTEM": "1", "GIT_TERMINAL_PROMPT": "0",
}

# Stand-in for the generated Forgejo dispatcher: every executable in
# pre-receive.d receives the whole batch and any nonzero exit refuses it.
DISPATCHER = """\
#!/bin/sh
data=$(cat)
[ -n "$data" ] || exit 0
status=0
for entry in {hooks}/pre-receive.d/*; do
\t[ -x "$entry" ] || continue
\tprintf '%s\\n' "$data" | "$entry"
\tstatus=$((status | $?))
done
exit $status
"""

# Stand-in for the installed wrapper. It runs the real guard with the batch it
# was given. A control file makes it hold an admitted push after the guard
# returned 0, which is how the harness reproduces a competing writer.
HARNESS_HOOK = '''\
"""Harness stand-in for the installed wrapper around the real guard."""
import json
import os
import pathlib
import subprocess
import sys
import time

guard, state, overlap = sys.argv[1:4]
dropped = os.environ.get("GUARD_HARNESS_DROP", "").split()
pathlib.Path(overlap, "hook-environment.json").write_text(json.dumps(sorted(os.environ)))
environment = {name: value for name, value in os.environ.items() if name not in dropped}
result = subprocess.run([sys.executable, "-I", "-B", guard, state], env=environment)
control = pathlib.Path(overlap, "control")
if result.returncode == 0 and control.exists():
    control.rename(pathlib.Path(overlap, "consumed"))
    pathlib.Path(overlap, "reached").write_text("reached\\n")
    release = pathlib.Path(overlap, "release")
    deadline = time.monotonic() + 30
    while not release.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
sys.exit(result.returncode)
'''

RECORDING_STAND_IN = """\
printf '%s\\t' "$@" >> {recorder}/arguments
printf '\\n' >> {recorder}/arguments
[ -e {recorder}/environment ] || env > {recorder}/environment
exec {git} "$@"
"""

pytestmark = pytest.mark.skipif(GIT is None, reason="git is required")


def load():
    """Execute the guard source as a module without writing bytecode."""
    module = types.ModuleType("forgejo_receive_guard")
    module.__file__ = str(GUARD)
    exec(compile(GUARD.read_bytes(), str(GUARD), "exec"), module.__dict__)
    return module


def remote_lines(result):
    """Exactly what the hook chain wrote while git served the push.

    git relays hook output as ``remote:`` lines and pads each one with
    trailing spaces, which are stripped here and nowhere else.
    """
    return [line[len("remote: "):].rstrip(" ") if line.startswith("remote: ") else ""
            for line in result.stderr.splitlines() if line.startswith("remote:")]


def wait_for(path, timeout=30):
    deadline = time.monotonic() + timeout
    while not path.exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    assert path.exists(), f"{path.name} was never produced"


class Lab:
    """A synthetic bare source and target, the guard state and the installed chain."""

    def __init__(self, root):
        self.root = root
        self.source = root / "source.git"
        self.target = root / "target.git"
        self.state = root / "state"
        self.hook_state = self.state
        self.overlap = root / "harness" / "overlap"
        self.env = {
            "PATH": "/usr/bin:/bin", "HOME": str(root),
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null",
            "GIT_AUTHOR_NAME": "Harness", "GIT_AUTHOR_EMAIL": "harness@example.invalid",
            "GIT_COMMITTER_NAME": "Harness", "GIT_COMMITTER_EMAIL": "harness@example.invalid",
            "GITEA_REPO_ID": str(REPOSITORY_ID), "GITEA_PUSHER_ID": str(ACTOR_ID),
            "GITEA_PR_ID": str(PULL_REQUEST_ID), "GITEA_PUSH_TRIGGER": "pr-merge-to-base",
        }
        self.overlap.mkdir(parents=True)
        for repository in (self.source, self.target):
            self.git(None, "init", "--bare", "--initial-branch=trunk", str(repository))
        self.base_tree = self.tree("base")
        self.base = self.commit(self.base_tree)
        self.git(self.source, "update-ref", PROTECTED, self.base)
        self.git(self.source, "push", str(self.target), f"{self.base}:{PROTECTED}")
        self.head_tree = self.tree("head")
        self.head = self.commit(self.head_tree, self.base)
        self.merge = self.commit(self.head_tree, self.base, self.head)
        self.state.mkdir(mode=0o700)
        (self.state / "grants").mkdir(mode=0o700)
        self.write_config()
        self.install_hook()

    def run(self, command, payload=None, env=None, cwd=None):
        result = subprocess.run(command, input=payload, capture_output=True,
                                env=env or self.env, cwd=cwd, timeout=60)
        return types.SimpleNamespace(returncode=result.returncode,
                                     stdout=result.stdout.decode(), stderr=result.stderr.decode())

    def git(self, repository, *args, payload=None, check=True, env=None):
        command = [GIT] + (["--git-dir", str(repository)] if repository else []) + list(args)
        result = self.run(command, payload.encode() if payload is not None else None, env=env)
        if check and result.returncode:
            raise AssertionError(f"fixture command {args[0]} failed: {result.stderr[-600:]}")
        return result

    def push(self, oid=None, *extra, env=None):
        return self.git(self.source, "push", str(self.target),
                        f"{oid or self.merge}:{PROTECTED}", *extra, check=False, env=env)

    def push_to(self, refspec, *extra):
        return self.git(self.source, "push", str(self.target), refspec, *extra, check=False)

    def upload(self, *oids):
        """Make commits reachable in the target through a feature ref, as a push would.

        A direct run of the guard reads the target repository without a
        quarantine, so the objects under inspection must already exist there.
        """
        return self.push_to(" ".join(f"{oid}:{FEATURE}/objects-{index}"
                                     for index, oid in enumerate(oids or (self.merge,))))

    def protected(self):
        return self.git(self.target, "rev-parse", "--verify", PROTECTED).stdout.strip()

    def ref_exists(self, ref):
        return self.git(self.target, "rev-parse", "--verify", "--quiet", ref, check=False).returncode == 0

    def direct(self, payload=b"", env=None, guard=None, arguments=None, cwd=None):
        """Run the guard itself, exactly as the wrapper does, with hand-written hook input."""
        command = [PYTHON, "-I", "-B", str(guard or GUARD)]
        command += [str(self.state)] if arguments is None else list(arguments)
        return self.run(command, payload, env=env, cwd=cwd or self.target)

    def tree(self, text):
        blob = self.git(self.source, "hash-object", "-w", "--stdin", payload=text + "\n").stdout.strip()
        return self.git(self.source, "mktree", payload=f"100644 blob {blob}\tfile.txt\n").stdout.strip()

    def crafted_commit(self, headers):
        """Write a commit object with hand-written headers, stored without any layout check."""
        return self.git(self.source, "hash-object", "-t", "commit", "-w", "--stdin", "--literally",
                        payload="\n".join(headers) + "\n\nharness commit\n").stdout.strip()

    def install_object(self, oid):
        """Copy a loose object into the target as it would exist there, without git parsing it."""
        relative = Path("objects") / oid[:2] / oid[2:]
        (self.target / relative).parent.mkdir(exist_ok=True)
        shutil.copy2(self.source / relative, self.target / relative)

    def commit(self, tree, *parents):
        args = ["commit-tree", tree]
        for parent in parents:
            args += ["-p", parent]
        return self.git(self.source, *args, payload="harness commit\n").stdout.strip()

    def write(self, name, value):
        path = self.state / name
        path.write_text(json.dumps(value) + "\n")
        path.chmod(0o600)
        return path

    def config(self):
        return {"schema_version": 1, "repository_id": REPOSITORY_ID, "actor_id": ACTOR_ID,
                "repository_path": str(self.target), "protected_ref": PROTECTED,
                "git_executable": GIT, "event_log_max_bytes": 65536}

    def write_config(self, **changes):
        config = self.config()
        for name, value in changes.items():
            if value is MISSING:
                del config[name]
            else:
                config[name] = value
        self.write("config.json", config)

    def grant(self, head=None, tree=None, **overrides):
        head = head or self.head
        value = {"schema_version": 1, "repository_id": REPOSITORY_ID, "ref": PROTECTED,
                 "base": self.base, "head": head, "tested_tree": tree or self.head_tree,
                 "actor_id": ACTOR_ID, "pull_request_id": PULL_REQUEST_ID,
                 "activation_id": ACTIVATION_ID, "expires_at": int(time.time()) + 600}
        value.update(overrides)
        key = hashlib.sha256(f"{self.base} {head}\n".encode()).hexdigest()
        return self.write(f"grants/{key}.json", {name: item for name, item in value.items()
                                                 if item is not MISSING})

    def events(self):
        log = self.state / "events.jsonl"
        return [json.loads(line) for line in log.read_text().splitlines()] if log.exists() else []

    def log_size(self):
        return (self.state / "events.jsonl").stat().st_size

    def denied(self, result, category):
        """A refusal is exit 1, nothing on stdout and one identifier-free stderr line."""
        assert result.returncode == 1, result.stderr
        assert result.stdout == ""
        assert result.stderr == DENIED + category + "\n"

    def denied_push(self, category, oid=None, *extra):
        result = self.push(oid, *extra)
        assert result.returncode == 1, result.stderr
        assert remote_lines(result) == [DENIED + category]
        assert self.protected() == self.base
        return result

    def install_hook(self):
        hooks = self.target / "hooks"
        program = self.root / "harness" / "hook.py"
        program.write_text(HARNESS_HOOK)
        entry = hooks / "pre-receive.d" / "receive-guard"
        entry.parent.mkdir(exist_ok=True)
        parts = (PYTHON, "-I", "-B", str(program), str(GUARD), str(self.hook_state), str(self.overlap))
        entry.write_text("#!/bin/sh\nexec " + " ".join(shlex.quote(part) for part in parts) + "\n")
        dispatcher = hooks / "pre-receive"
        dispatcher.write_text(DISPATCHER.format(hooks=shlex.quote(str(hooks))))
        for path in (dispatcher, entry):
            path.chmod(0o755)

    def install_stand_in(self, body):
        """Install a shell stand-in for the git executable that records what it received."""
        recorder = self.root / "recorder"
        recorder.mkdir(exist_ok=True)
        stand_in = self.root / "git-stand-in"
        stand_in.write_text("#!/bin/sh\n" + body.format(recorder=shlex.quote(str(recorder)),
                                                        git=shlex.quote(GIT)))
        stand_in.chmod(0o755)
        self.write_config(git_executable=str(stand_in))
        return recorder


@pytest.fixture
def lab(tmp_path):
    assert GUARD.is_file(), "guard source is missing"
    return Lab(tmp_path.resolve())


# --- the qualified predicate, ported -------------------------------------------------

def test_valid_merge_is_admitted_by_a_real_push(lab):
    lab.grant()
    result = lab.push()
    assert result.returncode == 0, result.stderr
    assert remote_lines(result) == []
    assert lab.protected() == lab.merge
    assert lab.events() == [{"event": "validated"}, {"event": "admitted"}]
    names = json.loads((lab.overlap / "hook-environment.json").read_text())
    assert {"GIT_QUARANTINE_PATH", "GIT_OBJECT_DIRECTORY", "GIT_DIR"} <= set(names)


def test_missing_grant_denied(lab):
    lab.denied_push("authority")


def test_expired_grant_denied(lab):
    lab.grant(expires_at=int(time.time()) - 1)
    lab.denied_push("authority")


def test_wrong_actor_denied(lab):
    lab.grant()
    lab.env["GITEA_PUSHER_ID"] = "1"
    lab.denied_push("native-path")


def test_wrong_repository_denied(lab):
    lab.grant(repository_id=1)
    lab.denied_push("authority")


def test_wrong_pull_request_denied(lab):
    lab.grant(pull_request_id=1)
    lab.denied_push("authority")


def test_wrong_tree_with_matching_parents_denied(lab):
    lab.grant()
    lab.denied_push("objects", lab.commit(lab.base_tree, lab.base, lab.head))


def test_non_merge_commit_denied(lab):
    lab.grant()
    lab.denied_push("objects", lab.head)


def test_companion_update_denied(lab):
    lab.grant()
    result = lab.push(None, f"{lab.head}:{FEATURE}")
    assert remote_lines(result) == [DENIED + "batch"]
    assert lab.protected() == lab.base
    assert not lab.ref_exists(FEATURE)


def test_deletion_denied(lab):
    lab.grant()
    result = lab.push_to(f":{PROTECTED}")
    assert remote_lines(result) == [DENIED + "batch"]
    assert lab.protected() == lab.base


def test_world_writable_grant_denied(lab):
    lab.grant().chmod(0o666)
    lab.denied_push("authority")


def test_symlinked_grant_denied(lab):
    path = lab.grant()
    moved = path.with_name("moved.json")
    path.rename(moved)
    path.symlink_to(moved)
    lab.denied_push("authority")


def duplicate_key(path, key, value):
    """Append a second ``key`` to a JSON object file; prove the result is valid JSON with a repeat."""
    text = path.read_text().rstrip()
    path.write_text(text[:-1] + f',"{key}":{json.dumps(value)}}}')
    pairs = json.loads(path.read_text(), object_pairs_hook=list)
    assert [name for name, _ in pairs].count(key) == 2


def test_duplicate_json_key_denied(lab):
    duplicate_key(lab.grant(), "activation_id", ACTIVATION_ID)
    lab.denied_push("authority")


def test_unknown_grant_field_denied(lab):
    lab.grant(unexpected=True)
    lab.denied_push("authority")


def test_malformed_grant_denied(lab):
    lab.grant().write_text("{")
    lab.denied_push("authority")


def test_wrong_parent_order_denied(lab):
    lab.grant()
    lab.denied_push("objects", lab.commit(lab.head_tree, lab.head, lab.base))


def test_extra_parent_denied(lab):
    lab.grant()
    other = lab.commit(lab.tree("extra"), lab.base)
    lab.denied_push("objects", lab.commit(lab.head_tree, lab.base, lab.head, other))


def test_wrong_head_denied(lab):
    lab.grant()
    other_tree = lab.tree("other")
    other = lab.commit(other_tree, lab.base)
    lab.denied_push("authority", lab.commit(other_tree, lab.base, other))


def test_duplicate_protected_update_denied(lab):
    line = f"{lab.base} {lab.merge} {PROTECTED}\n"
    lab.denied(lab.direct((line * 2).encode()), "batch")


def test_protected_creation_denied(lab):
    lab.denied(lab.direct(f"{ZERO} {lab.merge} {PROTECTED}\n".encode()), "batch")


def test_malformed_batch_denied(lab):
    lab.denied(lab.direct(b"not an update\n"), "batch")


def test_oversized_batch_denied(lab):
    lab.denied(lab.direct(b"x" * 65537), "batch")


def test_missing_objects_denied(lab):
    lab.denied(lab.direct(f"{lab.base} {'f' * 40} {PROTECTED}\n".encode()), "objects")


def test_missing_native_trigger_denied(lab):
    lab.grant()
    del lab.env["GITEA_PUSH_TRIGGER"]
    lab.denied_push("native-path")


def test_missing_dependency_denied_internal(lab):
    lab.grant()
    lab.write_config(git_executable=str(lab.root / "missing-dependency"))
    lab.denied_push("internal")


def test_replacement_object_cannot_hide_wrong_tree(lab):
    lab.grant()
    bad = lab.commit(lab.base_tree, lab.base, lab.head)
    lab.push_to(f"{bad}:{FEATURE}/bad", f"{lab.merge}:{FEATURE}/good")
    lab.git(lab.target, "update-ref", f"refs/replace/{bad}", lab.merge)
    lab.denied(lab.direct(f"{lab.base} {bad} {PROTECTED}\n".encode()), "objects")


def test_graft_file_denied(lab):
    lab.grant()
    lab.upload()
    (lab.target / "info" / "grafts").write_text(lab.head + "\n")
    lab.denied(lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode()), "objects")


def test_symbolic_alias_to_protected_denied(lab):
    lab.grant()
    alias = "refs/heads/topic/alias"
    lab.git(lab.target, "symbolic-ref", alias, PROTECTED)
    lab.denied(lab.direct(f"{lab.base} {lab.merge} {alias}\n".encode()), "batch")


def test_invalid_ref_denied(lab):
    lab.denied(lab.direct(f"{lab.base} {lab.merge} refs/heads/topic/a..b\n".encode()), "batch")


def test_feature_only_update_admitted(lab):
    result = lab.push_to(f"{lab.head}:{FEATURE}")
    assert result.returncode == 0, result.stderr
    assert remote_lines(result) == []
    assert lab.protected() == lab.base
    assert lab.git(lab.target, "rev-parse", "--verify", FEATURE).stdout.strip() == lab.head
    assert lab.events() == []


def test_base_advance_after_validation_is_rejected_natively(lab):
    lab.grant()
    other_tree = lab.tree("other")
    other_head = lab.commit(other_tree, lab.base)
    other_merge = lab.commit(other_tree, lab.base, other_head)
    lab.grant(head=other_head, tree=other_tree)
    (lab.overlap / "control").write_text("hold the first push after its guard admits\n")
    command = [GIT, "--git-dir", str(lab.source), "push", str(lab.target), f"{lab.merge}:{PROTECTED}"]
    first = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=lab.env)
    try:
        wait_for(lab.overlap / "reached")
        assert lab.protected() == lab.base
        second = lab.push(other_merge)
        assert second.returncode == 0, second.stderr
        assert lab.protected() == other_merge
    finally:
        (lab.overlap / "release").write_text("release\n")
        try:
            output = first.communicate(timeout=30)[1]
        except subprocess.TimeoutExpired:
            first.kill()
            first.communicate()
            raise
    assert first.returncode == 1
    assert "lock ref" in output.lower()
    assert lab.protected() == other_merge
    assert lab.events() == [{"event": "validated"}, {"event": "admitted"}] * 2


# --- production rules ---------------------------------------------------------------

def test_fixture_marker_field_denied(lab):
    lab.grant(synthetic=True)
    lab.denied_push("authority")


@pytest.mark.parametrize("bad", [
    pytest.param("a" * 63, id="one-short"),
    pytest.param("a" * 65, id="one-long"),
    pytest.param(ACTIVATION_ID.upper(), id="uppercase"),
    pytest.param("g" * 64, id="non-hex"),
    pytest.param(ACTIVATION_ID[:-1] + "G", id="one-non-hex-character"),
    pytest.param("", id="empty"),
    pytest.param(7, id="not-a-string"),
    pytest.param(MISSING, id="missing"),
])
def test_activation_id_must_be_64_lowercase_hex(lab, bad):
    lab.grant(activation_id=bad)
    lab.denied_push("authority")


def test_unknown_config_field_denied(lab):
    lab.grant()
    lab.write_config(unexpected=True)
    lab.denied_push("authority")


@pytest.mark.parametrize("ref", ["refs/tags/v1", "heads/trunk", "refs/heads", "refs/heads/", ""])
def test_protected_ref_outside_heads_denied(lab, ref):
    lab.grant()
    lab.write_config(protected_ref=ref)
    lab.denied_push("authority")


def test_oversized_grant_denied(lab):
    path = lab.grant()
    path.write_text(path.read_text() + " " * 16385)
    lab.denied_push("authority")


@pytest.mark.parametrize("damage", ["mode", "missing", "symlink", "file"])
def test_grants_directory_custody_violations_denied(lab, damage):
    lab.grant()
    grants = lab.state / "grants"
    if damage == "mode":
        grants.chmod(0o755)
    else:
        grants.rename(lab.state / "renamed")
        if damage == "symlink":
            grants.symlink_to(lab.state / "renamed", target_is_directory=True)
        elif damage == "file":
            grants.write_text("not a directory\n")
    lab.denied_push("authority")


def test_symlinked_state_directory_denied(lab):
    lab.grant()
    real = lab.root / "real-state"
    lab.state.rename(real)
    lab.state.symlink_to(real, target_is_directory=True)
    lab.state = real
    lab.denied_push("authority")
    assert not (real / "events.jsonl").exists()


@pytest.mark.parametrize("damage", ["mode", "file"])
def test_state_directory_custody_violations_denied(lab, damage):
    lab.grant()
    if damage == "mode":
        lab.state.chmod(0o755)
    else:
        real = lab.root / "moved-state"
        lab.state.rename(real)
        lab.state.write_text("not a directory\n")
        lab.state = real
    lab.denied_push("authority")


def test_symlinked_ancestor_of_state_directory_denied(lab):
    lab.grant()
    real = lab.root / "real-parent"
    real.mkdir()
    lab.state.rename(real / "state")
    (lab.root / "linked-parent").symlink_to(real, target_is_directory=True)
    lab.state = real / "state"
    lab.hook_state = lab.root / "linked-parent" / "state"
    lab.install_hook()
    lab.denied_push("authority")
    assert lab.events() == []


@pytest.mark.parametrize("damage", ["mode", "symlink", "duplicate-key", "oversized", "missing", "directory"])
def test_config_custody_violations_denied(lab, damage):
    lab.grant()
    path = lab.state / "config.json"
    if damage == "mode":
        path.chmod(0o644)
    elif damage == "symlink":
        moved = path.with_name("config.moved")
        path.rename(moved)
        path.symlink_to(moved)
    elif damage == "duplicate-key":
        duplicate_key(path, "event_log_max_bytes", 65536)
    elif damage == "oversized":
        path.write_text(path.read_text() + " " * 16385)
    elif damage == "missing":
        path.unlink()
    else:
        path.unlink()
        path.mkdir()
    lab.denied_push("authority")


@pytest.mark.parametrize("changes", [
    pytest.param({"schema_version": 2}, id="unknown-version"),
    pytest.param({"schema_version": "1"}, id="version-string"),
    pytest.param({"schema_version": MISSING}, id="version-missing"),
    pytest.param({"repository_id": 0}, id="repository-zero"),
    pytest.param({"actor_id": 0}, id="actor-zero"),
    pytest.param({"repository_path": "relative/path"}, id="relative-repository"),
    pytest.param({"git_executable": "git"}, id="relative-dependency"),
    pytest.param({"event_log_max_bytes": 1023}, id="log-bound-low"),
    pytest.param({"event_log_max_bytes": 1048577}, id="log-bound-high"),
    pytest.param({"event_log_max_bytes": 4096.0}, id="log-bound-float"),
    pytest.param({"event_log_max_bytes": MISSING}, id="log-bound-missing"),
])
def test_config_field_violations_denied(lab, changes):
    lab.grant()
    lab.write_config(**changes)
    lab.denied_push("authority")


def test_repository_path_must_be_the_hook_working_directory(lab):
    lab.grant()
    lab.write_config(repository_path=str(lab.source))
    lab.denied_push("authority")


@pytest.mark.parametrize("where,field", [
    ("config", "schema_version"), ("config", "repository_id"), ("config", "actor_id"),
    ("config", "event_log_max_bytes"), ("grant", "schema_version"), ("grant", "repository_id"),
    ("grant", "actor_id"), ("grant", "pull_request_id"), ("grant", "expires_at"),
])
def test_boolean_where_an_integer_is_required_denied(lab, where, field):
    if where == "config":
        lab.write_config(**{field: True})
    else:
        # Identity 1 is the one integer a boolean equals, so a value check alone would pass.
        lab.write_config(repository_id=1, actor_id=1)
        lab.env.update(GITEA_REPO_ID="1", GITEA_PUSHER_ID="1", GITEA_PR_ID="1")
        overrides = dict(repository_id=1, actor_id=1, pull_request_id=1)
        overrides[field] = True
        lab.grant(**overrides)
    lab.denied_push("authority")


@pytest.mark.parametrize("overrides", [
    pytest.param({"ref": FEATURE}, id="ref"),
    pytest.param({"base": ZERO}, id="base"),
    pytest.param({"head": ZERO}, id="head"),
    pytest.param({"tested_tree": ZERO}, id="tested-tree"),
    pytest.param({"pull_request_id": 0}, id="pull-request-zero"),
    pytest.param({"schema_version": 2}, id="unknown-version"),
    pytest.param({"expires_at": "later"}, id="expiry-string"),
    pytest.param({"expires_at": MISSING}, id="expiry-missing"),
    pytest.param({name: MISSING for name in ("ref", "base", "head", "tested_tree", "actor_id",
                                             "pull_request_id", "schema_version")}, id="many-missing"),
])
def test_grant_field_violations_denied(lab, overrides):
    lab.grant(**overrides)
    lab.denied_push("authority")


def test_grant_expiry_ceiling_denied(lab):
    lab.grant(expires_at=int(time.time()) + 86400 + 5)
    lab.denied_push("authority")


@pytest.mark.parametrize("change", [
    pytest.param({"GITEA_REPO_ID": "1"}, id="repository"),
    pytest.param({"GITEA_REPO_ID": ""}, id="repository-empty"),
    pytest.param({"GITEA_PUSHER_ID": ""}, id="actor-empty"),
    pytest.param({"GITEA_PR_ID": "0"}, id="pull-request-zero"),
    pytest.param({"GITEA_PR_ID": "0550021"}, id="pull-request-leading-zero"),
    pytest.param({"GITEA_PR_ID": "-5"}, id="pull-request-negative"),
    pytest.param({"GITEA_PR_ID": "abc"}, id="pull-request-word"),
    pytest.param({"GITEA_PUSH_TRIGGER": "push"}, id="trigger-push"),
    pytest.param({"GITEA_PUSH_TRIGGER": "PR-MERGE-TO-BASE"}, id="trigger-case"),
    pytest.param(None, id="pull-request-missing"),
])
def test_native_binding_violations_denied(lab, change):
    lab.grant()
    if change is None:
        del lab.env["GITEA_PR_ID"]
    else:
        lab.env.update(change)
    lab.denied_push("native-path")


@pytest.mark.parametrize("shape", ["oversized", "empty", "blank", "unparsable", "trailing-blank",
                                   "extra-field", "short-id", "non-ascii", "control-character",
                                   "cr-line-ending", "33-updates"])
def test_batch_shape_violations_denied(lab, shape):
    line = f"{lab.base} {lab.merge} {PROTECTED}"
    feature = f"{ZERO} {lab.head} {FEATURE}"
    payloads = {
        "oversized": b"x" * 65537, "empty": b"", "blank": b"\n", "unparsable": b"not an update\n",
        "trailing-blank": (line + "\n\n").encode(),
        "extra-field": (line + " extra\n").encode(),
        "short-id": line.replace(lab.base, lab.base[:39], 1).encode() + b"\n",
        "non-ascii": (line + "é").encode("utf-8") + b"\n",
        "control-character": (line + "\x1c").encode() + b"\n",
        "cr-line-ending": (line + "\r\n").encode(),
        "33-updates": "".join(feature.replace(FEATURE, f"{FEATURE}{index}") + "\n"
                             for index in range(33)).encode(),
    }
    lab.denied(lab.direct(payloads[shape]), "batch")
    assert lab.protected() == lab.base


def test_thirty_two_feature_updates_admitted(lab):
    batch = "".join(f"{ZERO} {lab.head} {FEATURE}{index}\n" for index in range(32)).encode()
    result = lab.direct(batch)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert lab.events() == []


@pytest.mark.parametrize("name,damage", [
    ("shallow", "content"), ("shallow", "symlink"), ("info/grafts", "symlink"),
])
def test_ancestry_substitution_files_denied(lab, name, damage):
    lab.grant()
    lab.upload()
    path = lab.target / name
    elsewhere = lab.root / "substitute"
    elsewhere.write_text(lab.head + "\n")
    if damage == "content":
        path.write_text(lab.head + "\n")
    else:
        path.symlink_to(elsewhere)
    lab.denied(lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode()), "objects")


def test_empty_ancestry_substitution_files_are_ignored(lab):
    lab.grant()
    lab.upload()
    (lab.target / "shallow").write_text("")
    result = lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode())
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


def test_commit_size_bound_denied(lab):
    lab.grant()
    oversized = lab.git(lab.source, "commit-tree", lab.head_tree, "-p", lab.base, "-p", lab.head,
                        payload="harness commit\n\n" + "x" * 262144).stdout.strip()
    lab.install_object(oversized)
    lab.denied(lab.direct(f"{lab.base} {oversized} {PROTECTED}\n".encode()), "objects")


def test_commit_object_written_by_hand_is_admitted(lab):
    """Control for the crafted-header cases: the path itself is not what refuses them.

    A signature continuation line may begin with `` parent ``; it is neither
    counted as a parent nor allowed to break a real two-parent merge.
    """
    lab.grant()
    lab.upload()
    person = "Harness <harness@example.invalid> 0 +0000"
    oid = lab.crafted_commit([f"tree {lab.head_tree}", f"parent {lab.base}", f"parent {lab.head}",
                              f"author {person}", f"committer {person}", "encoding UTF-8",
                              "gpgsig -----BEGIN-----", f" parent {lab.base}", " -----END-----"])
    lab.install_object(oid)
    result = lab.direct(f"{lab.base} {oid} {PROTECTED}\n".encode())
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")


@pytest.mark.parametrize("variant", ["parent-after-author", "parent-after-encoding",
                                     "carriage-return-after-parent", "duplicate-tree", "tree-not-first",
                                     "long-parent", "upper-case-parent", "continuation-only-parent"])
def test_commit_headers_outside_the_git_layout_denied(lab, variant):
    """Only the two parent headers git itself derives count; look-alikes elsewhere do not."""
    lab.grant()
    lab.upload()
    person = "Harness <harness@example.invalid> 0 +0000"
    tree, base, head = f"tree {lab.head_tree}", f"parent {lab.base}", f"parent {lab.head}"
    people = [f"author {person}", f"committer {person}"]
    headers = {
        "parent-after-author": [tree, base, people[0], head, people[1]],
        "parent-after-encoding": [tree, base, "encoding UTF-8", head, *people],
        "carriage-return-after-parent": [tree, base, head + "\r junk", *people],
        "duplicate-tree": [tree, tree, base, head, *people],
        "tree-not-first": [base, head, tree, *people],
        "long-parent": [tree, base, head + "0", *people],
        "upper-case-parent": [tree, base, head.upper(), *people],
        "continuation-only-parent": [tree, base, people[0], people[1], "gpgsig -----BEGIN-----",
                                     f" parent {lab.head}", " -----END-----"],
    }[variant]
    oid = lab.crafted_commit(headers)
    lab.install_object(oid)
    lab.denied(lab.direct(f"{lab.base} {oid} {PROTECTED}\n".encode()), "objects")


def test_child_environment_is_an_explicit_allowlist():
    build = load().git_environment
    inherited = {
        "PATH": "/custom", "HOME": "/custom", "GIT_CONFIG_COUNT": "2", "GIT_CONFIG_KEY_0": "core.hooksPath",
        "GIT_CONFIG_VALUE_0": "/custom", "GIT_CONFIG_PARAMETERS": "'core.x=1'", "GIT_TRACE": "1",
        "GIT_GRAFT_FILE": "/custom/grafts", "GIT_NO_REPLACE_OBJECTS": "", "GIT_SHALLOW_FILE": "/custom/shallow",
        "GIT_AUTHOR_NAME": "Custom", "GIT_COMMITTER_NAME": "Custom", "PYTHONPATH": "/custom",
        "MADE_UP_SECRET": "harness-canary", "GIT_QUARANTINE_PATH": "/quarantine",
        "GIT_OBJECT_DIRECTORY": "/objects", "GIT_ALTERNATE_OBJECT_DIRECTORIES": "/first:/second",
        "GIT_DIR": "/repository",
    }
    before = dict(inherited)
    environment = build(inherited)
    assert environment == dict(FIXED_CHILD_ENVIRONMENT, GIT_QUARANTINE_PATH="/quarantine",
                               GIT_OBJECT_DIRECTORY="/objects", GIT_ALTERNATE_OBJECT_DIRECTORIES="/first:/second",
                               GIT_DIR="/repository")
    assert inherited == before
    assert build(inherited) == environment
    assert build({}) == FIXED_CHILD_ENVIRONMENT
    assert build({"PATH": "/custom", "GIT_CONFIG_COUNT": "1", "GIT_DIR": "", "GIT_QUARANTINE_PATH": ""}) == \
        FIXED_CHILD_ENVIRONMENT


def test_children_never_see_the_hook_environment(lab):
    lab.grant()
    lab.upload()
    recorder = lab.install_stand_in(RECORDING_STAND_IN)
    hostile = dict(lab.env, GIT_DIR=str(lab.target), GIT_CONFIG_COUNT="1",
                   GIT_CONFIG_KEY_0="core.hooksPath", GIT_CONFIG_VALUE_0=str(lab.root),
                   MADE_UP_SECRET="harness-canary-7f3a", PYTHONPATH=str(lab.root), GIT_TRACE="1",
                   GIT_GRAFT_FILE=str(lab.root / "grafts"), GIT_AUTHOR_NAME="Not The Harness",
                   HOME=str(lab.root), PATH=str(lab.root))
    result = lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode(), env=hostile)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    calls = [line.rstrip("\t").split("\t") for line in (recorder / "arguments").read_text().splitlines()]
    flag = "--no-replace-objects"
    assert calls == [[flag, "check-ref-format", PROTECTED], [flag, "symbolic-ref", "--quiet", PROTECTED],
                     [flag, "cat-file", "-s", lab.merge], [flag, "cat-file", "-t", lab.merge],
                     [flag, "cat-file", "commit", lab.merge], [flag, "cat-file", "-s", lab.head],
                     [flag, "cat-file", "-t", lab.head], [flag, "cat-file", "commit", lab.head],
                     [flag, "merge-base", "--is-ancestor", lab.base, lab.head]]
    # A POSIX shell exports its own PWD, SHLVL and _ before `env` runs; they are recorder noise.
    environment = dict(item.split("=", 1) for item in (recorder / "environment").read_text().splitlines()
                      if not item.startswith(("PWD=", "SHLVL=", "_=")))
    assert environment == dict(FIXED_CHILD_ENVIRONMENT, GIT_DIR=str(lab.target))


def test_hanging_child_is_bounded_by_the_call_budget(lab):
    """Takes five seconds by design: a child that never answers is killed at the per-call budget."""
    lab.install_stand_in("exec sleep 30\n")
    lab.grant()
    started = time.monotonic()
    result = lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode())
    elapsed = time.monotonic() - started
    lab.denied(result, "internal")
    assert 4 <= elapsed < 9


def test_admission_depends_on_preserved_quarantine_access(lab):
    lab.grant()
    lab.env["GUARD_HARNESS_DROP"] = "GIT_QUARANTINE_PATH GIT_OBJECT_DIRECTORY GIT_ALTERNATE_OBJECT_DIRECTORIES"
    result = lab.push()
    assert remote_lines(result) == [DENIED + "objects"]
    assert lab.protected() == lab.base
    names = json.loads((lab.overlap / "hook-environment.json").read_text())
    assert "GIT_QUARANTINE_PATH" in names


@pytest.mark.parametrize("prefill", [1023, 1024], ids=["one-byte-short", "at-the-bound"])
def test_event_log_stops_at_its_bound_without_changing_the_decision(lab, prefill):
    lab.write_config(event_log_max_bytes=1024)
    log = lab.state / "events.jsonl"
    line = '{"event":"denied","category":"batch"}'
    full = line + "\n"
    count, pad = divmod(prefill, len(full))
    log.write_text(full * count if not pad else full * (count - 1) + line + " " * pad + "\n")
    log.chmod(0o600)
    assert log.stat().st_size == prefill
    lab.denied_push("authority")
    last = log.read_text().splitlines()[-1]
    appended = len(last.encode()) + 1 if prefill < 1024 else 0
    assert lab.log_size() == prefill + appended
    assert json.loads(last) == {"event": "denied", "category": "batch" if not appended else "authority"}
    lab.grant()
    result = lab.push()
    assert result.returncode == 0, result.stderr
    assert lab.protected() == lab.merge
    assert lab.log_size() == prefill + appended


# --- event log and output discipline --------------------------------------------------

def test_event_log_records_categories_only(lab):
    lab.denied_push("authority")
    assert lab.events() == [{"event": "denied", "category": "authority"}]
    lab.grant()
    assert lab.push().returncode == 0
    assert lab.events() == [{"event": "denied", "category": "authority"},
                            {"event": "validated"}, {"event": "admitted"}]
    raw = (lab.state / "events.jsonl").read_text()
    for identifier in (lab.base, lab.merge, lab.head, lab.head_tree, ACTIVATION_ID, str(lab.state),
                       str(lab.target), str(REPOSITORY_ID), str(ACTOR_ID), str(PULL_REQUEST_ID)):
        assert identifier not in raw


def test_logging_failure_does_not_change_the_decision(lab):
    outside = lab.root / "outside.log"
    outside.write_text("untouched\n")
    (lab.state / "events.jsonl").symlink_to(outside)
    lab.denied_push("authority")
    lab.grant()
    assert lab.push().returncode == 0
    assert outside.read_text() == "untouched\n"


@pytest.mark.parametrize("text", [
    pytest.param("[]", id="array"),
    pytest.param("null", id="null"),
    pytest.param('{"schema_version":NaN}', id="not-a-number"),
    pytest.param('{"schema_version":1,"schema_version":1}', id="duplicate-key"),
    pytest.param('\ufeff{"schema_version":1}', id="byte-order-mark"),
    pytest.param('{"schema_version":1e0}', id="exponent"),
    pytest.param('{"schema_version":' + "[" * 2000 + "]" * 2000 + "}", id="deeply-nested"),
    pytest.param('{"schema_version":1}\n' + "{", id="trailing-garbage"),
])
def test_config_that_is_not_the_exact_schema_denied(lab, text):
    lab.grant()
    (lab.state / "config.json").write_text(text)
    lab.denied_push("authority")


@pytest.mark.parametrize("arguments", [[], ["state", "state"], [""], ["relative/state"]],
                         ids=["none", "two", "empty", "relative"])
def test_invocation_requires_one_absolute_state_directory(lab, arguments):
    if arguments == ["relative/state"]:
        # A real, fully valid copy: only the relative spelling can be what refuses it.
        shutil.copytree(lab.state, lab.target / "relative" / "state")
    result = lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode(), arguments=arguments)
    lab.denied(result, "authority")
    assert lab.events() == []


def test_unexpected_state_files_do_not_pause_or_redirect_the_guard(lab):
    lab.grant()
    (lab.state / "pause-request.json").write_text(json.dumps({"hold": True}))
    (lab.state / "pause").mkdir(mode=0o700)
    before = sorted(path.name for path in lab.state.iterdir())
    started = time.monotonic()
    result = lab.push()
    assert result.returncode == 0, result.stderr
    assert time.monotonic() - started < 8
    assert sorted(path.name for path in lab.state.iterdir()) == sorted(before + ["events.jsonl"])
    assert list((lab.state / "pause").iterdir()) == []


def test_source_parses_as_python_39_and_runs_without_executable_bit(lab):
    source = GUARD.read_bytes()
    ast.parse(source, feature_version=(3, 9))
    installed = lab.root / "installed-guard"
    installed.write_bytes(source)
    installed.chmod(0o600)
    lab.grant()
    lab.upload()
    result = lab.direct(f"{lab.base} {lab.merge} {PROTECTED}\n".encode(), guard=installed)
    assert (result.returncode, result.stdout, result.stderr) == (0, "", "")
    assert lab.events() == [{"event": "validated"}, {"event": "admitted"}]
