"""Owner-only exact-base receive guard harness, exercised on a synthetic Forgejo tree."""
import calendar
import hashlib
import io
import json
import os
import re
import shlex
import shutil
import stat
import subprocess
import sys
import time
from dataclasses import dataclass
from importlib.machinery import SourceFileLoader
from importlib.util import module_from_spec, spec_from_loader
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
COMMAND = ROOT / "dot_local/bin/executable_pi-forgejo-guard"
GIT = shutil.which("git")
REPOSITORY = "developer/handbook"
HOOK = "zz-dbsctr-exact-base-guard"
GENERATED = ("hooks/pre-receive", "hooks/pre-receive.d/gitea")
SECRET = "configuration-value-that-must-never-be-printed"
BASE, HEAD, TREE, ACTIVATION = "ab" * 20, "cd" * 20, "ef" * 20, "0a" * 32
PLAN_FIELDS = {"actor_id", "config_sha256", "generated_hooks", "guard_path", "guard_sha256", "hook_mode", "hook_path",
               "interpreter_path", "owner_uid", "plan_sha256", "protected_ref", "repository_id", "repository_path", "state_dir"}
HEALTHY = {"config": True, "generated_hooks": True, "guard": True, "wrapper": True}
GUARD_SOURCE = ROOT / "dot_local/lib/homelab-git-hosting/private_forgejo-receive-guard.py"
ISOLATED = {"PATH": os.defpath, "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_CONFIG_SYSTEM": "/dev/null",
            "GIT_CONFIG_NOSYSTEM": "1", "GIT_AUTHOR_NAME": "Guard Test",
            "GIT_AUTHOR_EMAIL": "guard-test@localhost.invalid", "GIT_COMMITTER_NAME": "Guard Test",
            "GIT_COMMITTER_EMAIL": "guard-test@localhost.invalid"}
# A stand-in for the generated dispatcher: every entry of the chain sees the same batch, in name order.
DISPATCHER = """#!/bin/sh
batch=$(cat)
status=0
for entry in "$(dirname "$0")/pre-receive.d"/*; do
    [ -f "$entry" ] && [ -x "$entry" ] || continue
    printf '%s\\n' "$batch" | "$entry" || status=1
done
exit "$status"
"""

pytestmark = pytest.mark.skipif(GIT is None or os.geteuid() == 0, reason="exercises a non-root owner with Git")


def load():
    loader = SourceFileLoader("pi_forgejo_guard", str(COMMAND))
    module = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(module)
    return module


def git(*arguments, data=None):
    """Fixture Git calls, isolated from the real user's configuration and identity."""
    return subprocess.run([GIT, *arguments], input=data, capture_output=True, check=True, env=ISOLATED).stdout.decode().strip()


def private_mkdir(path):
    """Create every missing level owner-only, like the provisioned layout."""
    for missing in reversed([candidate for candidate in (path, *path.parents) if not candidate.exists()]):
        missing.mkdir(mode=0o700)


def digest(data):
    return hashlib.sha256(data).hexdigest()


@dataclass
class Tree:
    base: Path
    home: Path
    repository_path: Path
    guard_path: Path
    interpreter: Path
    uid: int

    @property
    def state_dir(self):
        return self.home / ".local/share/forgejo/private/dbsctr-guard" / REPOSITORY

    @property
    def hook_path(self):
        return self.repository_path / "hooks/pre-receive.d" / HOOK

    @property
    def wrapper(self):
        return f"#!/bin/sh\nexec {self.interpreter} -I -B {self.guard_path} {self.state_dir}\n".encode()

    def generated(self, name):
        path = self.repository_path / name
        path.write_text(f"#!/bin/sh\n# generated hook {name}\n")
        path.chmod(0o755)


def build(base, home_name="home"):
    """A synthetic Forgejo tree: configuration, bare repository, generated hooks, guard and interpreter."""
    home = base / home_name
    private_mkdir(home / ".local/share/forgejo/private")
    repositories = base / "elsewhere/repositories"
    private_mkdir(repositories)
    app = home / ".local/share/forgejo/private/app.ini"
    app.write_text(f"[repository]\nROOT = {repositories}\n[security]\nSECRET_KEY = {SECRET}\n")
    app.chmod(0o600)
    repository_path = repositories / f"{REPOSITORY}.git"
    private_mkdir(repository_path.parent)
    git("init", "--quiet", "--bare", "--initial-branch=main", str(repository_path))
    repository_path.chmod(0o755)
    (repository_path / "hooks").chmod(0o755)
    (repository_path / "hooks/pre-receive.d").mkdir(mode=0o700)
    guard_path = home / ".local/lib/homelab-git-hosting/forgejo-receive-guard.py"
    private_mkdir(guard_path.parent)
    guard_path.write_text("# guard placeholder\n")
    guard_path.chmod(0o600)
    interpreter = base / "bin/python3"
    private_mkdir(interpreter.parent)
    interpreter.write_text("#!/bin/sh\n")
    interpreter.chmod(0o755)
    tree = Tree(base, home, repository_path, guard_path, interpreter, os.getuid())
    for name in GENERATED:
        tree.generated(name)
    blob = git("--git-dir", str(repository_path), "hash-object", "-w", "--stdin", data=b"handbook\n")
    tree_id = git("--git-dir", str(repository_path), "mktree", data=f"100644 blob {blob}\tREADME\n".encode())
    commit = git("--git-dir", str(repository_path), "commit-tree", tree_id, "-m", "initial")
    git("--git-dir", str(repository_path), "update-ref", "refs/heads/main", commit)
    return tree


@pytest.fixture
def tree(tmp_path):
    return build(tmp_path.resolve())


def snapshot(base):
    """Every path below base with its kind, mode and content digest."""
    state = {}
    for path in sorted(base.rglob("*")):
        info = path.lstat()
        if stat.S_ISLNK(info.st_mode):
            entry = ("link", os.readlink(path))
        elif stat.S_ISDIR(info.st_mode):
            entry = ("dir", stat.S_IMODE(info.st_mode))
        else:
            entry = ("file", stat.S_IMODE(info.st_mode), digest(path.read_bytes()))
        state[str(path.relative_to(base))] = entry
    return state


@dataclass
class Result:
    code: int
    out: str
    err: str

    def json(self):
        return json.loads(self.out)


def run(monkeypatch, capsys, tree, *arguments, stdin=b"", prepare=None, **injection):
    """Run one action in-process with the system identity and every path injected."""
    system, xdg = injection.pop("system", "Linux"), injection.pop("xdg", str(tree.home / ".config"))
    module = load()
    monkeypatch.setattr(module.platform, "system", lambda: system)
    monkeypatch.setenv("XDG_CONFIG_HOME", xdg)
    source = io.TextIOWrapper(io.BytesIO(stdin), encoding="utf-8")
    monkeypatch.setattr(sys, "stdin", source)
    if prepare:
        prepare(module)
    mask = os.umask(0o077)
    git_executable = injection.pop("git", injection.pop("git_executable", GIT))
    try:
        code = module.main([str(argument) for argument in arguments], home=tree.home,
                           uid=injection.pop("uid", tree.uid), git_executable=git_executable,
                           interpreter=str(injection.pop("interpreter", tree.interpreter)), **injection)
    finally:
        os.umask(mask)
        source.close()
    captured = capsys.readouterr()
    assert SECRET not in captured.out + captured.err
    return Result(code, captured.out, captured.err)


def planning():
    return ("plan", "--repository", REPOSITORY, "--repository-id", "7", "--actor-id", "11")


def installing(approve):
    return ("install", "--repository", REPOSITORY, "--repository-id", "7", "--actor-id", "11", "--approve", approve)


def operating(action):
    return (action, "--repository", REPOSITORY)


def refused(result):
    """A refusal is a nonzero exit, nothing on standard output and one bounded line on standard error."""
    assert result.code == 1 and result.out == "", (result.code, result.out, result.err)
    lines = result.err.splitlines()
    assert len(lines) == 1 and len(lines[0]) <= 240 and "Traceback" not in result.err, result.err
    return lines[0]


def approve(monkeypatch, capsys, tree):
    result = run(monkeypatch, capsys, tree, *planning())
    assert result.code == 0, result.err
    return result.json()["plan_sha256"]


def install(monkeypatch, capsys, tree):
    return run(monkeypatch, capsys, tree, *installing(approve(monkeypatch, capsys, tree)))


def grant_bytes(**changes):
    value = {"schema_version": 1, "repository_id": 7, "ref": "refs/heads/main", "base": BASE, "head": HEAD,
             "tested_tree": TREE, "actor_id": 11, "pull_request_id": 3, "activation_id": ACTIVATION,
             "expires_at": int(time.time()) + 600}
    for key, entry in changes.items():
        if entry is None:
            del value[key]
        else:
            value[key] = entry
    return json.dumps(value).encode()


def grant_path(tree, base=BASE, head=HEAD):
    return tree.state_dir / "grants" / (digest(f"{base} {head}\n".encode()) + ".json")


def reseal(receipt):
    """Give a hand-edited receipt a self-consistent plan digest."""
    body = {key: value for key, value in receipt["plan"].items() if key != "plan_sha256"}
    receipt["plan"]["plan_sha256"] = digest(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    return receipt


# ---- plan -------------------------------------------------------------------------------------


def test_plan_prints_one_deterministic_object_and_writes_nothing(tree, monkeypatch, capsys):
    before = snapshot(tree.base)
    first = run(monkeypatch, capsys, tree, *planning())
    assert first.code == 0 and first.err == ""
    plan = first.json()
    assert first.out == json.dumps(plan, sort_keys=True) + "\n" and list(plan) == sorted(plan)
    assert run(monkeypatch, capsys, tree, *planning()).out == first.out
    assert set(plan) == PLAN_FIELDS
    body = {key: value for key, value in plan.items() if key != "plan_sha256"}
    assert plan["plan_sha256"] == digest(json.dumps(body, sort_keys=True, separators=(",", ":")).encode())
    assert plan["hook_path"] == str(tree.hook_path) and plan["hook_mode"] == "0700"
    assert plan["owner_uid"] == tree.uid and plan["interpreter_path"] == str(tree.interpreter)
    assert plan["guard_path"] == str(tree.guard_path) and plan["guard_sha256"] == digest(tree.guard_path.read_bytes())
    # The repository and the state directory follow the configured root; neither is a fixed path.
    assert plan["repository_path"] == str(tree.repository_path) and plan["state_dir"] == str(tree.state_dir)
    assert (plan["repository_id"], plan["actor_id"], plan["protected_ref"]) == (7, 11, "refs/heads/main")
    assert [hook["path"] for hook in plan["generated_hooks"]] == [str(tree.repository_path / name) for name in GENERATED]
    assert all(set(hook) == {"path", "mode", "sha256"} and hook["mode"] == "0755"
               and hook["sha256"] == digest(Path(hook["path"]).read_bytes()) for hook in plan["generated_hooks"])
    assert snapshot(tree.base) == before


def test_plan_digest_follows_every_identity_input(tree, monkeypatch, capsys):
    def current(*arguments):
        result = run(monkeypatch, capsys, tree, *(arguments or planning()))
        assert result.code == 0, result.err
        return result.json()["plan_sha256"]

    native = tree.repository_path / GENERATED[1]
    digests = [current(),
               current("plan", "--repository", REPOSITORY, "--repository-id", "8", "--actor-id", "11"),
               current("plan", "--repository", REPOSITORY, "--repository-id", "7", "--actor-id", "12")]
    tree.guard_path.write_text("# a different guard\n")
    digests.append(current())
    native.write_text("#!/bin/sh\n# regenerated by the forge\n")
    digests.append(current())
    native.chmod(0o700)
    digests.append(current())
    assert len(set(digests)) == len(digests) == 6


@pytest.mark.parametrize("scope", ["local", "home", "xdg"])
def test_plan_refuses_a_hooks_path_override_from_any_configuration_scope(tree, monkeypatch, capsys, scope):
    override = f"[core]\n\thooksPath = {tree.base / 'elsewhere/hooks'}\n"
    xdg = str(tree.home / ".config")
    if scope == "local":
        git("--git-dir", str(tree.repository_path), "config", "core.hooksPath", str(tree.base / "elsewhere/hooks"))
    elif scope == "home":
        (tree.home / ".gitconfig").write_text(override)
    else:
        xdg = tree.base / "elsewhere/xdg"
        (xdg / "git").mkdir(parents=True)
        (xdg / "git" / "config").write_text(override)
    before = snapshot(tree.base)
    assert "core.hooksPath is set" in refused(run(monkeypatch, capsys, tree, *planning(), xdg=str(xdg)))
    assert snapshot(tree.base) == before


def test_the_callers_git_environment_is_not_the_forgejo_view(tree, monkeypatch, capsys):
    override = {"GIT_CONFIG_COUNT": "1", "GIT_CONFIG_KEY_0": "core.hooksPath", "GIT_CONFIG_VALUE_0": "/elsewhere",
                "GIT_CONFIG_NOSYSTEM": "1", "GIT_CONFIG_GLOBAL": "/dev/null", "GIT_DIR": str(tree.base / "elsewhere")}
    for name, value in override.items():
        monkeypatch.setenv(name, value)
    # The caller's variables neither inject an override nor hide a real one.
    assert run(monkeypatch, capsys, tree, *planning()).code == 0
    (tree.home / ".gitconfig").write_text("[core]\n\thooksPath = /elsewhere\n")
    assert "core.hooksPath is set" in refused(run(monkeypatch, capsys, tree, *planning()))


def test_plan_refuses_a_symlinked_repository_or_state_ancestor(tree, monkeypatch, capsys):
    real = tree.base / "elsewhere/real.git"
    tree.repository_path.rename(real)
    tree.repository_path.symlink_to(real, target_is_directory=True)
    assert "symbolic link" in refused(run(monkeypatch, capsys, tree, *planning()))
    tree.repository_path.unlink()
    real.rename(tree.repository_path)
    elsewhere = tree.base / "elsewhere/guard-state"
    elsewhere.mkdir(mode=0o700)
    tree.state_dir.parents[1].symlink_to(elsewhere, target_is_directory=True)
    assert "symbolic link" in refused(run(monkeypatch, capsys, tree, *planning()))


@pytest.mark.parametrize("mode", [0o602, 0o620, 0o606, 0o666], ids=["other-writable", "group-writable", "both", "open"])
def test_plan_refuses_a_guard_writable_by_group_or_others(tree, monkeypatch, capsys, mode):
    tree.guard_path.chmod(mode)
    line = refused(run(monkeypatch, capsys, tree, *planning()))
    assert "guard file" in line and "writable by group or others" in line


def test_plan_refuses_a_missing_or_symlinked_guard(tree, monkeypatch, capsys):
    real = tree.base / "elsewhere/guard.py"
    tree.guard_path.rename(real)
    assert "the guard file is missing" in refused(run(monkeypatch, capsys, tree, *planning()))
    tree.guard_path.symlink_to(real)
    assert "symbolic link" in refused(run(monkeypatch, capsys, tree, *planning()))


def test_plan_refuses_an_existing_hook_destination_or_state_directory(tree, monkeypatch, capsys):
    tree.hook_path.write_text("#!/bin/sh\n")
    assert "the hook destination already exists" in refused(run(monkeypatch, capsys, tree, *planning()))
    tree.hook_path.unlink()
    private_mkdir(tree.state_dir)
    assert "the state directory already exists" in refused(run(monkeypatch, capsys, tree, *planning()))


def test_plan_refuses_a_uid_mismatch_root_and_other_systems(tree, monkeypatch, capsys):
    assert "uid differs from the owner" in refused(run(monkeypatch, capsys, tree, *planning(), uid=tree.uid + 1))
    assert "root is not permitted" in refused(run(monkeypatch, capsys, tree, *planning(), uid=0))
    assert "Linux is required" in refused(run(monkeypatch, capsys, tree, *planning(), system="Darwin"))


@pytest.mark.parametrize("damage, reason", [
    ("missing", "generated hook hooks/pre-receive.d/gitea is missing"),
    ("group-writable", "generated hook hooks/pre-receive.d/gitea is writable by group or others"),
    ("writable-by-others", "generated hook hooks/pre-receive.d/gitea is writable by group or others"),
    ("symlink", "a Forgejo path is a symbolic link"),
])
def test_plan_refuses_a_generated_hook_that_is_missing_or_unsafe(tree, monkeypatch, capsys, damage, reason):
    path = tree.repository_path / GENERATED[1]
    real = tree.base / "elsewhere/native-entry"
    if damage == "missing":
        path.unlink()
    elif damage == "group-writable":
        path.chmod(0o775)
    elif damage == "writable-by-others":
        path.chmod(0o664)
    else:
        path.rename(real)
        path.symlink_to(real)
    assert reason in refused(run(monkeypatch, capsys, tree, *planning()))


@pytest.mark.parametrize("damage, reason", [
    ("missing-repository", "the repository is missing"),
    ("not-bare", "not a bare repository"),
    ("no-protected-ref", "the protected ref is missing"),
    ("missing-interpreter", "the interpreter is missing"),
    ("missing-git", "the Git executable could not be run"),
    ("public-private-directory", "the private Forgejo directory is accessible"),
    ("group-writable-hooks", "the hooks directory is writable"),
    ("group-writable-repository", "the repository is writable"),
])
def test_plan_refuses_an_unusable_repository_or_runtime(tree, monkeypatch, capsys, damage, reason):
    injection = {}
    if damage == "missing-repository":
        shutil.rmtree(tree.repository_path)
    elif damage == "not-bare":
        git("--git-dir", str(tree.repository_path), "config", "core.bare", "false")
    elif damage == "no-protected-ref":
        git("--git-dir", str(tree.repository_path), "update-ref", "-d", "refs/heads/main")
    elif damage == "missing-interpreter":
        tree.interpreter.unlink()
    elif damage == "missing-git":
        injection["git"] = str(tree.base / "elsewhere/missing-git")
    elif damage == "public-private-directory":
        (tree.home / ".local/share/forgejo/private").chmod(0o755)
    elif damage == "group-writable-hooks":
        (tree.repository_path / "hooks").chmod(0o775)
    else:
        tree.repository_path.chmod(0o775)
    assert reason in refused(run(monkeypatch, capsys, tree, *planning(), **injection))


@pytest.mark.parametrize("text, reason", [
    ("[security]\nSECRET_KEY = SENSITIVE\n", "does not declare [repository] ROOT"),
    ("[repository]\nROOT = relative/SENSITIVE\n", "must be an absolute path"),
    ("[repository]\nROOT = /missing/SENSITIVE\n", "the repository root is missing"),
    ("RUN_USER = someone\nAPP_NAME = Personal Forgejo\n[security]\nSECRET_KEY = SENSITIVE\n", "does not declare [repository] ROOT"),
])
def test_plan_refuses_a_configuration_without_a_usable_repository_root(tree, monkeypatch, capsys, text, reason):
    app = tree.home / ".local/share/forgejo/private/app.ini"
    text = text.replace("SENSITIVE", "sensitive-fragment")
    app.write_text(text)
    app.chmod(0o600)
    line = refused(run(monkeypatch, capsys, tree, *planning()))
    assert reason in line and "sensitive-fragment" not in line
    assert app.read_text() == text


def test_plan_reads_the_configuration_exactly_as_the_setup_command_writes_it(tree, monkeypatch, capsys):
    """The setup command writes keys before the first section; that real layout must read like the simplified one."""
    loader = SourceFileLoader("pi_forgejo_setup", str(ROOT / "dot_local/bin/executable_pi-forgejo-setup"))
    setup = module_from_spec(spec_from_loader(loader.name, loader))
    loader.exec_module(setup)
    repositories = tree.base / "elsewhere/repositories"
    text = setup.make_config(tree.home, "node.private.ts.net", {"secret": "s", "internal": "i", "lfs": "l"})
    text = text.replace(f"ROOT = {tree.home / '.local/share/forgejo/repositories'}", f"ROOT = {repositories}")
    assert not text.startswith("[") and "\n[" in text  # keys really precede the first section
    app = tree.home / ".local/share/forgejo/private/app.ini"
    app.write_text(text)
    app.chmod(0o600)
    plan = json.loads(run(monkeypatch, capsys, tree, *planning()).out)
    assert plan["repository_path"] == str(tree.repository_path)


@pytest.mark.parametrize("repository", ["../handbook", "developer", "developer/", "a/b/c", ".hidden/handbook",
                                        "developer/hand book", "developer//handbook", "", "developer/../developer"])
def test_a_repository_that_is_not_exactly_owner_name_is_refused(tree, monkeypatch, capsys, repository):
    assert "owner/name" in refused(run(monkeypatch, capsys, tree, "plan", "--repository", repository,
                                       "--repository-id", "7", "--actor-id", "11"))


def test_identifiers_that_are_not_positive_integers_are_usage_errors(tree, monkeypatch, capsys):
    for value in ("0", "-1", "1_0", " 7", "seven", "true", "1.0"):
        with pytest.raises(SystemExit) as caught:
            run(monkeypatch, capsys, tree, "plan", "--repository", REPOSITORY, "--repository-id", value, "--actor-id", "11")
        assert caught.value.code == 2
    with pytest.raises(SystemExit) as caught:
        run(monkeypatch, capsys, tree, "plan", "--repository", REPOSITORY)
    assert caught.value.code == 2


# ---- install ----------------------------------------------------------------------------------


def test_install_with_a_wrong_or_missing_approval_is_refused_and_writes_nothing(tree, monkeypatch, capsys):
    before = snapshot(tree.base)
    correct = approve(monkeypatch, capsys, tree)
    for approval in ("0" * 64, correct.upper(), correct[:-1] + ("0" if correct[-1] != "0" else "1"), "not-a-digest", "é" * 64, None):
        arguments = ("install", "--repository", REPOSITORY, "--repository-id", "7", "--actor-id", "11")
        result = run(monkeypatch, capsys, tree, *arguments, *(["--approve", approval] if approval is not None else []))
        assert "the approval differs from the recomputed plan" in refused(result)
    assert snapshot(tree.base) == before


def test_install_with_the_approved_digest_creates_exactly_the_planned_files(tree, monkeypatch, capsys):
    before = snapshot(tree.base)
    plan = run(monkeypatch, capsys, tree, *planning()).json()
    result = run(monkeypatch, capsys, tree, *installing(plan["plan_sha256"]))
    assert result.code == 0 and result.err == ""
    receipt = {"dispatch_verified": False, "plan": plan}
    assert result.out == json.dumps(receipt, sort_keys=True) + "\n"
    after = snapshot(tree.base)
    assert all(after[key] == value for key, value in before.items())
    owner_dir, state_root = tree.state_dir.parent, tree.state_dir.parents[1]
    created = {state_root, owner_dir, tree.state_dir, tree.state_dir / "config.json", tree.state_dir / "grants",
               tree.state_dir / "installation.json", tree.hook_path}
    assert {tree.base / key for key in after} - {tree.base / key for key in before} == created
    for path in (state_root, owner_dir, tree.state_dir, tree.state_dir / "grants", tree.hook_path):
        assert stat.S_IMODE(path.lstat().st_mode) == 0o700
    for path in (tree.state_dir / "config.json", tree.state_dir / "installation.json"):
        assert stat.S_IMODE(path.lstat().st_mode) == 0o600
    # Exactly two lines, one link, and nothing left staging beside the chain.
    lines = tree.hook_path.read_bytes().split(b"\n")
    assert lines == [b"#!/bin/sh", f"exec {tree.interpreter} -I -B {tree.guard_path} {tree.state_dir}".encode(), b""]
    assert tree.hook_path.stat().st_nlink == 1
    assert [path.name for path in (tree.repository_path / "hooks").iterdir() if path.name.startswith(".")] == []
    assert json.loads((tree.state_dir / "config.json").read_text()) == {
        "schema_version": 1, "repository_id": 7, "actor_id": 11, "repository_path": str(tree.repository_path),
        "protected_ref": "refs/heads/main", "git_executable": GIT, "event_log_max_bytes": 262144}
    assert digest((tree.state_dir / "config.json").read_bytes()) == plan["config_sha256"]
    assert json.loads((tree.state_dir / "installation.json").read_text()) == receipt


def test_wrapper_quotes_paths_that_a_shell_would_split(tmp_path, monkeypatch, capsys):
    tree = build(tmp_path.resolve(), home_name="forgejo owner")
    assert " " in str(tree.state_dir) and " " in str(tree.guard_path)
    assert install(monkeypatch, capsys, tree).code == 0
    lines = tree.hook_path.read_bytes().split(b"\n")
    assert len(lines) == 3 and lines[0] == b"#!/bin/sh" and lines[2] == b"" and lines[1].startswith(b"exec ")
    assert shlex.split(lines[1].decode())[1:] == [str(tree.interpreter), "-I", "-B", str(tree.guard_path), str(tree.state_dir)]
    assert run(monkeypatch, capsys, tree, *operating("health")).json() == {"checks": HEALTHY, "status": "ok"}


def test_a_second_install_is_refused_and_changes_nothing(tree, monkeypatch, capsys):
    digest = approve(monkeypatch, capsys, tree)
    assert run(monkeypatch, capsys, tree, *installing(digest)).code == 0
    before = snapshot(tree.base)
    assert "already exists" in refused(run(monkeypatch, capsys, tree, *installing(digest)))
    assert "already exists" in refused(run(monkeypatch, capsys, tree, *planning()))
    assert snapshot(tree.base) == before


def test_failure_before_activation_leaves_no_wrapper_and_no_state(tree, monkeypatch, capsys):
    before = snapshot(tree.base)
    digest = approve(monkeypatch, capsys, tree)

    def unavailable(module):
        def fail(*arguments):
            raise OSError(28, "No space left on device")
        monkeypatch.setattr(module, "stage_wrapper", fail)

    line = refused(run(monkeypatch, capsys, tree, *installing(digest), prepare=unavailable))
    assert "nothing was activated" in line and "No space" not in line
    assert snapshot(tree.base) == before
    assert run(monkeypatch, capsys, tree, *installing(digest)).code == 0


def test_a_write_that_fails_midway_leaves_no_incomplete_file(tree, monkeypatch, capsys):
    armed = []

    def fail(fd):
        if armed:
            raise OSError(28, "No space left on device")

    def patch(module):
        monkeypatch.setattr(module.os, "fsync", fail)

    digest = approve(monkeypatch, capsys, tree)
    before = snapshot(tree.base)
    armed.append(True)
    assert "nothing was activated" in refused(run(monkeypatch, capsys, tree, *installing(digest), prepare=patch))
    armed.clear()
    assert snapshot(tree.base) == before
    assert run(monkeypatch, capsys, tree, *installing(digest)).code == 0
    before = snapshot(tree.base)
    armed.append(True)
    refused(run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()))
    armed.clear()
    assert snapshot(tree.base) == before
    assert run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()).code == 0


def test_failure_after_activation_reports_the_exact_state_and_is_never_retried(tree, monkeypatch, capsys):
    digest = approve(monkeypatch, capsys, tree)

    def no_space_for_the_receipt(module):
        original = module.private_write

        def failing(path, data):
            if path.name == "installation.json":
                raise OSError(28, "No space left on device")
            original(path, data)
        monkeypatch.setattr(module, "private_write", failing)

    result = run(monkeypatch, capsys, tree, *installing(digest), prepare=no_space_for_the_receipt)
    assert result.code == 1 and result.out == "" and "No space" not in result.err
    lines = result.err.splitlines()
    assert len(lines) == 1
    assert json.loads(lines[0]) == {
        "config": True, "grants": True, "hook": True, "hook_path": str(tree.hook_path),
        "reason": "the activated installation could not be completed", "receipt": False, "staging": False,
        "state": True, "state_dir": str(tree.state_dir), "status": "incomplete"}
    before = snapshot(tree.base)
    assert tree.hook_path.read_bytes() == tree.wrapper and not (tree.state_dir / "installation.json").exists()
    assert "already exists" in refused(run(monkeypatch, capsys, tree, *installing(digest)))
    assert "the installation receipt is missing" in refused(run(monkeypatch, capsys, tree, *operating("health")))
    assert "the installation receipt is missing" in refused(run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()))
    assert snapshot(tree.base) == before


# ---- health -----------------------------------------------------------------------------------


def test_health_reports_ok_then_drift_once_the_wrapper_is_touched(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    ok = run(monkeypatch, capsys, tree, *operating("health"))
    assert ok.code == 0 and ok.err == "" and ok.json() == {"checks": HEALTHY, "status": "ok"}
    with tree.hook_path.open("ab") as stream:
        stream.write(b"# touched\n")
    before = snapshot(tree.base)
    drift = run(monkeypatch, capsys, tree, *operating("health"))
    assert drift.code == 0 and drift.err == ""
    assert drift.json() == {"checks": {**HEALTHY, "wrapper": False}, "status": "drift"}
    assert snapshot(tree.base) == before


@pytest.mark.parametrize("label, check", [("guard", "guard"), ("config", "config"), ("generated-hook", "generated_hooks"),
                                          ("generated-hook-mode", "generated_hooks"), ("wrapper-mode", "wrapper")])
def test_health_names_the_drifted_component_and_writes_nothing(tree, monkeypatch, capsys, label, check):
    assert install(monkeypatch, capsys, tree).code == 0
    if label == "guard":
        tree.guard_path.write_text("# a newer guard\n")
    elif label == "config":
        with (tree.state_dir / "config.json").open("ab") as stream:
            stream.write(b" ")
    elif label == "generated-hook":
        (tree.repository_path / GENERATED[1]).write_text("#!/bin/sh\n# regenerated by the forge\n")
    elif label == "generated-hook-mode":
        (tree.repository_path / GENERATED[0]).chmod(0o700)
    else:
        tree.hook_path.chmod(0o755)
    before = snapshot(tree.base)
    result = run(monkeypatch, capsys, tree, *operating("health"))
    assert result.code == 0 and result.err == ""
    assert result.json() == {"checks": {**HEALTHY, check: False}, "status": "drift"}
    assert snapshot(tree.base) == before


def test_health_refuses_a_tampered_or_foreign_receipt(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    path = tree.state_dir / "installation.json"
    original = path.read_bytes()
    def foreign(receipt):
        receipt["plan"]["state_dir"] = str(tree.base / "elsewhere/other-state")
        return reseal(receipt)

    edits = [
        (lambda receipt: receipt["plan"].__setitem__("guard_sha256", "0" * 64), "is inconsistent"),
        (lambda receipt: receipt.__setitem__("dispatch_verified", "yes"), "is inconsistent"),
        (lambda receipt: receipt.__setitem__("plan", receipt["plan"]["hook_path"]), "is inconsistent"),
        (lambda receipt: receipt["plan"].__setitem__("hook_path", str(tree.base / "elsewhere/other-hook")), "is inconsistent"),
        (foreign, "describes a different installation"),
    ]
    for edit, reason in edits:
        receipt = json.loads(original)
        edit(receipt)
        path.write_text(json.dumps(receipt))
        path.chmod(0o600)
        before = snapshot(tree.base)
        assert reason in refused(run(monkeypatch, capsys, tree, *operating("health")))
        assert reason in refused(run(monkeypatch, capsys, tree, *operating("uninstall")))
        assert reason in refused(run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()))
        assert snapshot(tree.base) == before


def test_health_uninstall_and_grant_are_refused_when_nothing_is_installed(tree, monkeypatch, capsys):
    before = snapshot(tree.base)
    for arguments in (operating("health"), operating("uninstall"), operating("grant")):
        assert "the guard state root is missing" in refused(run(monkeypatch, capsys, tree, *arguments, stdin=grant_bytes()))
    assert snapshot(tree.base) == before


# ---- grant ------------------------------------------------------------------------------------


def test_grant_creates_one_private_file_and_prints_only_its_path(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    before = snapshot(tree.base)
    result = run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes())
    assert result.code == 0 and result.err == ""
    path = grant_path(tree)
    assert path.name == digest(f"{BASE} {HEAD}\n".encode()) + ".json" and path.parent == tree.state_dir / "grants"
    assert result.out == f"{path}\n"
    assert stat.S_IMODE(path.stat().st_mode) == 0o600 and stat.S_IMODE(path.parent.stat().st_mode) == 0o700
    assert json.loads(path.read_text()) == json.loads(grant_bytes())
    assert {tree.base / key for key in snapshot(tree.base)} - {tree.base / key for key in before} == {path}
    # One immutable file per merge submission: another head is another file.
    assert run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes(head="56" * 20)).out == f"{grant_path(tree, head='56' * 20)}\n"
    assert len(list((tree.state_dir / "grants").iterdir())) == 2


def test_grant_refuses_malformed_unbound_or_repeated_input_and_writes_nothing(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    assert run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()).code == 0
    before = snapshot(tree.base)
    cases = {
        "duplicate": (grant_bytes(), "already exists"),
        "unknown-field": (grant_bytes(note="extra"), "exact field set"),
        "fixture-marker": (grant_bytes(synthetic=True), "exact field set"),
        "missing-field": (grant_bytes(tested_tree=None), "exact field set"),
        "missing-expiry": (grant_bytes(expires_at=None), "exact field set"),
        "wrong-repository": (grant_bytes(repository_id=8), "differs from the guard configuration"),
        "wrong-actor": (grant_bytes(actor_id=12), "differs from the guard configuration"),
        "wrong-ref": (grant_bytes(ref="refs/heads/master"), "differs from the guard configuration"),
        "expired": (grant_bytes(expires_at=int(time.time()) - 1), "expired or exceeds"),
        # 30 s past the ceiling, as the accept side is 30 s inside it: the guard
        # reads the clock after this process, and one second was not enough.
        "beyond-ceiling": (grant_bytes(expires_at=int(time.time()) + 86400 + 30), "expired or exceeds"),
        "boolean-pull-request": (grant_bytes(pull_request_id=True), "must be an integer"),
        "boolean-schema": (grant_bytes(schema_version=True), "schema version"),
        "boolean-actor": (grant_bytes(actor_id=False), "must be an integer"),
        "string-actor": (grant_bytes(actor_id="11"), "must be an integer"),
        "float-expiry": (grant_bytes(expires_at=int(time.time()) + 600.5), "must be an integer"),
        "zero-pull-request": (grant_bytes(pull_request_id=0), "pull request identifier"),
        "negative-pull-request": (grant_bytes(pull_request_id=-3), "pull request identifier"),
        "schema-2": (grant_bytes(schema_version=2), "schema version"),
        "uppercase-object": (grant_bytes(base=BASE.upper()), "object identifier"),
        "short-object": (grant_bytes(head=HEAD[:-1]), "object identifier"),
        "object-with-space": (grant_bytes(tested_tree=TREE[:39] + " "), "object identifier"),
        "short-activation": (grant_bytes(activation_id=ACTIVATION[:-1]), "activation identity"),
        "uppercase-activation": (grant_bytes(activation_id=ACTIVATION.upper()), "activation identity"),
    }
    raw = {
        "duplicate-key": (grant_bytes().replace(b"{", b'{"schema_version":1,', 1), "unique keys"),
        "nested-duplicate-key": (grant_bytes().replace(b"{", b'{"note":{"a":1,"a":2},', 1), "unique keys"),
        "not-an-object": (b"[]", "exact field set"),
        "invalid-json": (b"{", "not JSON"),
        "empty": (b"", "empty or exceeds"),
        "not-utf8": (b"\xff\xfe", "not JSON"),
        "nan": (grant_bytes().replace(b'"expires_at": ', b'"expires_at": NaN, "note": ', 1), "not JSON"),
        "oversized": (b" " * 16385 + grant_bytes(), "exceeds 16 KiB"),
        "too-deep": (b"[" * 8000 + b"]" * 8000, ("not JSON", "exact field set")),
    }
    for label, (data, reason) in {**cases, **raw}.items():
        result = run(monkeypatch, capsys, tree, *operating("grant"), stdin=data)
        line = refused(result)
        accepted = reason if isinstance(reason, tuple) else (reason,)
        assert line.startswith("pi-forgejo-guard refused: ") and any(part in line for part in accepted), label
        # The reason names neither a field nor a value of the rejected grant.
        assert not any(word in line for word in ("note", "extra", "synthetic", "master", "NaN")), label
        assert snapshot(tree.base) == before, label


def test_grant_accepts_the_expiry_ceiling_and_the_full_size_bound(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    edge = int(time.time()) + 86400 - 30
    padded = b" " * (16384 - len(grant_bytes(expires_at=edge))) + grant_bytes(expires_at=edge)
    assert len(padded) == 16384
    result = run(monkeypatch, capsys, tree, *operating("grant"), stdin=padded)
    assert result.code == 0 and result.err == "" and result.out == f"{grant_path(tree)}\n"


def test_grant_is_refused_when_the_installed_configuration_or_custody_has_drifted(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    config = tree.state_dir / "config.json"
    original = config.read_bytes()
    config.write_bytes(original.replace(b'"actor_id": 11', b'"actor_id": 12'))
    config.chmod(0o600)
    assert "the guard configuration differs" in refused(run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()))
    config.write_bytes(original)
    (tree.state_dir / "grants").chmod(0o755)
    assert "the grants directory is accessible" in refused(run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()))


# ---- uninstall --------------------------------------------------------------------------------


def test_uninstall_removes_only_the_wrapper_and_retains_the_state_as_evidence(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    assert run(monkeypatch, capsys, tree, *operating("grant"), stdin=grant_bytes()).code == 0
    before = snapshot(tree.base)
    result = run(monkeypatch, capsys, tree, *operating("uninstall"))
    assert result.code == 0 and result.err == ""
    retained = Path(result.json()["retained_state_dir"])
    assert result.json() == {"status": "removed", "retained_state_dir": str(retained)}
    pattern = re.escape(tree.state_dir.name) + r"\.removed-(\d{8}T\d{6}Z)"
    assert retained.parent == tree.state_dir.parent and re.fullmatch(pattern, retained.name)
    stamp = calendar.timegm(time.strptime(re.fullmatch(pattern, retained.name).group(1), "%Y%m%dT%H%M%SZ"))
    assert -5 <= time.time() - stamp < 60
    old, new = str(tree.state_dir.relative_to(tree.base)), str(retained.relative_to(tree.base))
    hook = str(tree.hook_path.relative_to(tree.base))
    expected = {(new + key[len(old):] if key.startswith(old + "/") else key): value
                for key, value in before.items() if key != hook}
    expected[new] = expected.pop(old)
    # The state directory moved intact, the wrapper is gone, everything else is byte-identical.
    assert snapshot(tree.base) == expected
    assert not os.path.lexists(tree.hook_path) and (retained / "grants" / grant_path(tree).name).is_file()
    for action in ("health", "uninstall", "grant"):
        assert "the guard state directory is missing" in refused(run(monkeypatch, capsys, tree, *operating(action), stdin=grant_bytes()))


@pytest.mark.parametrize("damage, reason", [
    ("appended", "the hook wrapper differs from the installation receipt"),
    ("replaced", "the hook wrapper differs from the installation receipt"),
    ("mode", "the hook wrapper does not have mode 0700"),
    ("missing", "the hook wrapper is missing"),
    ("generated-hook", "the generated hooks differ from the installation receipt"),
])
def test_uninstall_is_refused_without_a_change_after_tampering(tree, monkeypatch, capsys, damage, reason):
    assert install(monkeypatch, capsys, tree).code == 0
    if damage == "appended":
        tree.hook_path.write_bytes(tree.wrapper + b"# tampered\n")
    elif damage == "replaced":
        tree.hook_path.write_bytes(b"#!/bin/sh\nexit 0\n")
    elif damage == "mode":
        tree.hook_path.chmod(0o755)
    elif damage == "missing":
        tree.hook_path.unlink()
    else:
        (tree.repository_path / GENERATED[0]).write_text("#!/bin/sh\n")
    before = snapshot(tree.base)
    assert reason in refused(run(monkeypatch, capsys, tree, *operating("uninstall")))
    assert snapshot(tree.base) == before


def test_uninstall_still_works_after_the_managed_guard_was_replaced(tree, monkeypatch, capsys):
    assert install(monkeypatch, capsys, tree).code == 0
    tree.guard_path.write_text("# a newer managed guard\n")
    assert run(monkeypatch, capsys, tree, *operating("health")).json() == {"checks": {**HEALTHY, "guard": False}, "status": "drift"}
    assert run(monkeypatch, capsys, tree, *operating("uninstall")).code == 0


# ---- the managed guard ------------------------------------------------------------------------


@pytest.mark.skipif(not GUARD_SOURCE.is_file(), reason="the managed guard source is absent from this checkout")
def test_installed_wrapper_runs_the_managed_guard_on_a_real_push(tree, monkeypatch, capsys):
    python = "/usr/bin/python3" if os.path.isfile("/usr/bin/python3") else sys.executable
    # The managed guard as the dotfiles manager installs it, and a generated dispatcher that runs the chain.
    tree.guard_path.write_bytes(GUARD_SOURCE.read_bytes())
    tree.guard_path.chmod(0o600)
    dispatcher = tree.repository_path / "hooks/pre-receive"
    dispatcher.write_text(DISPATCHER)
    dispatcher.chmod(0o755)

    def accepted(*arguments, stdin=b""):
        result = run(monkeypatch, capsys, tree, *arguments, stdin=stdin, interpreter=python)
        assert result.code == 0 and result.err == "", result.err
        return result

    plan = accepted(*planning()).json()
    accepted(*installing(plan["plan_sha256"]))
    repository = tree.repository_path
    base = git("--git-dir", str(repository), "rev-parse", "refs/heads/main")
    # A real clone takes one feature commit; a real no-fast-forward merge of it into main is the candidate.
    work = tree.base / "work"
    git("clone", "--quiet", "--no-hardlinks", str(repository), str(work))
    git("-C", str(work), "checkout", "--quiet", "-b", "feature")
    (work / "FEATURE").write_text("feature\n")
    git("-C", str(work), "add", "FEATURE")
    git("-C", str(work), "commit", "--quiet", "-m", "feature")
    head = git("-C", str(work), "rev-parse", "feature")
    git("-C", str(work), "checkout", "--quiet", "main")
    git("-C", str(work), "merge", "--no-ff", "--no-edit", "--quiet", "feature")
    merge = git("-C", str(work), "rev-parse", "HEAD")
    tested = git("-C", str(work), "rev-parse", "HEAD^{tree}")
    assert git("-C", str(work), "rev-list", "--parents", "-n", "1", merge).split() == [merge, base, head]
    assert git("-C", str(work), "rev-parse", f"{head}^{{tree}}") == tested

    def push():
        """A real push with the native environment Forgejo hands a merge to the base branch."""
        environment = {**ISOLATED, "GITEA_REPO_ID": "7", "GITEA_PUSHER_ID": "11", "GITEA_PR_ID": "3",
                       "GITEA_PUSH_TRIGGER": "pr-merge-to-base"}
        return subprocess.run([GIT, "-C", str(work), "push", "origin", f"{merge}:refs/heads/main"],
                              capture_output=True, text=True, env=environment)

    def main_ref():
        return git("--git-dir", str(repository), "rev-parse", "refs/heads/main")

    # Without a grant the installed wrapper refuses the protected update through the real receive-pack.
    denied = push()
    assert denied.returncode != 0 and "pre-receive hook declined" in denied.stderr
    assert "exact-base guard denied: authority" in denied.stderr
    assert main_ref() == base
    # One grant for exactly that base, head and tree turns the same push into an admission.
    grant = grant_bytes(base=base, head=head, tested_tree=tested, pull_request_id=3)
    assert accepted(*operating("grant"), stdin=grant).out == f"{grant_path(tree, base, head)}\n"
    admitted = push()
    assert admitted.returncode == 0, admitted.stderr
    assert main_ref() == merge
    assert accepted(*operating("health")).json() == {"checks": HEALTHY, "status": "ok"}


# ---- entry point ------------------------------------------------------------------------------


def test_entry_point_refuses_with_one_bounded_line(tmp_path):
    result = subprocess.run([sys.executable, str(COMMAND), *planning()], capture_output=True, text=True,
                            env={"HOME": str(tmp_path), "PATH": "/usr/bin:/bin"})
    assert result.returncode == 1 and result.stdout == ""
    lines = result.stderr.splitlines()
    assert len(lines) == 1 and lines[0].startswith("pi-forgejo-guard refused: ") and len(lines[0]) <= 240


@pytest.mark.skipif(sys.platform != "linux" or not all(os.path.isfile(path) for path in ("/usr/bin/git", "/usr/bin/python3")),
                    reason="exercises the fixed production defaults")
def test_entry_point_plans_with_the_production_defaults(tmp_path, monkeypatch, capsys):
    tree = build(tmp_path.resolve())
    before = snapshot(tree.base)
    result = subprocess.run([sys.executable, str(COMMAND), *planning()], capture_output=True, text=True,
                            env={"HOME": str(tree.home), "PATH": "/usr/bin:/bin"})
    assert result.returncode == 0 and result.stderr == "", result.stderr
    plan = json.loads(result.stdout)
    assert plan["interpreter_path"] == "/usr/bin/python3" and plan["owner_uid"] == os.getuid()
    # The real process and the injected harness agree byte for byte on the same defaults.
    same = run(monkeypatch, capsys, tree, *planning(), git_executable="/usr/bin/git", interpreter="/usr/bin/python3")
    assert same.code == 0 and same.out == result.stdout
    assert SECRET not in result.stdout and snapshot(tree.base) == before
