"""Exact-base receive guard for one Forgejo repository.

Invocation is exactly ``python3 -I -B <this file> <state-dir>``: the installed
wrapper never executes this file directly and it carries no executable bit.
The guard reads the complete incoming update batch, never changes a ref, never
writes to standard output and either admits the batch (exit 0) or refuses it
with one line on standard error, ``exact-base guard denied: <category>``, which
carries no identifier. Only the standard library is used, in Python 3.9 syntax.

Order of evaluation:

1. The state directory and its private configuration pass custody checks.
2. The whole batch is parsed and every ref is checked with git.
3. A batch without the protected ref is admitted.
4. A protected update must be the only update, be bound to the native
   merge-to-base environment, and match the raw merge commit exactly.
5. One unexpired grant in owner-only custody names that exact update.

Every git child runs with replacement and grafts disabled, inside a fixed time
budget and with an explicit allowlisted environment, and receives nothing from
the candidate but the object identifiers it is asked to inspect.
"""
import hashlib
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

OID = re.compile(r"[0-9a-f]{40}\Z")
ACTIVATION_ID = re.compile(r"[0-9a-f]{64}\Z")
REF = re.compile(r"refs/[A-Za-z0-9/_+.-]+\Z")
PROTECTED_REF = re.compile(r"refs/heads/[A-Za-z0-9/_+.-]+\Z")
POSITIVE_DECIMAL = re.compile(r"[1-9][0-9]*\Z")
ZERO = "0" * 40
CATEGORIES = ("authority", "batch", "native-path", "objects", "internal")

BATCH_MAX_BYTES = 65536
BATCH_MAX_UPDATES = 32
JSON_MAX_BYTES = 16384
COMMIT_MAX_BYTES = 262144
EXPIRY_MAX_SECONDS = 86400
LOG_MIN_BYTES = 1024
LOG_MAX_BYTES = 1048576
LOG_DEFAULT_BYTES = 65536
TOTAL_BUDGET_SECONDS = 10.0
CALL_BUDGET_SECONDS = 5.0

CONFIG_FIELDS = frozenset({"schema_version", "repository_id", "actor_id", "repository_path",
                           "protected_ref", "git_executable", "event_log_max_bytes"})
GRANT_FIELDS = frozenset({"schema_version", "repository_id", "ref", "base", "head", "tested_tree",
                          "actor_id", "pull_request_id", "activation_id", "expires_at"})

# A child needs the quarantine variables to see incoming objects. Everything else
# is dropped so that no inherited setting can alter what the child reports.
PASSTHROUGH = ("GIT_QUARANTINE_PATH", "GIT_OBJECT_DIRECTORY", "GIT_ALTERNATE_OBJECT_DIRECTORIES",
               "GIT_DIR")
FIXED_ENVIRONMENT = {
    "PATH": "/usr/bin:/bin",
    "LC_ALL": "C",
    "LANG": "C",
    "TZ": "UTC",
    "GIT_NO_REPLACE_OBJECTS": "1",
    "GIT_GRAFT_FILE": "/dev/null",
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_CONFIG_GLOBAL": "/dev/null",
    "GIT_ATTR_NOSYSTEM": "1",
    "GIT_TERMINAL_PROMPT": "0",
}
STARTED = time.monotonic()


class Refusal(Exception):
    """A refusal carries one category and nothing that identifies the update."""

    def __init__(self, category):
        if category not in CATEGORIES:
            category = "internal"
        super().__init__(category)


def git_environment(inherited):
    """Build the only environment a child git may receive from the hook's.

    ``inherited`` is read, never mutated. The four quarantine or directory
    variables pass through only when present with a non-empty value; every
    other inherited variable is dropped and the fixed values always win.
    """
    environment = dict(FIXED_ENVIRONMENT)
    for name in PASSTHROUGH:
        value = inherited.get(name)
        if isinstance(value, str) and value:
            environment[name] = value
    return environment


def is_integer(value):
    return type(value) is int  # a bool is refused wherever an integer is required


def unexpired(expires_at):
    now = time.time()
    return type(expires_at) is int and now < expires_at <= now + EXPIRY_MAX_SECONDS


def real_directories(path):
    """Refuse unless every component of an absolute path is a real directory."""
    current = os.sep
    for part in path.split(os.sep):
        if part:
            current = os.path.join(current, part)
            if not stat.S_ISDIR(os.lstat(current).st_mode):
                raise Refusal("authority")


def private_directory(path):
    """Directory owned by the running uid, mode 0700, no symlink anywhere in its path."""
    try:
        real_directories(path)
        info = os.lstat(path)
    except OSError:
        raise Refusal("authority") from None
    if not stat.S_ISDIR(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o700:
        raise Refusal("authority")


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            raise Refusal("authority")
        result[key] = value
    return result


def private_json(path):
    """Read an owner-only regular file of at most 16 KiB and return its JSON object.

    The file is opened without following a symlink and is inspected through
    the descriptor before anything is read, so neither a link nor a special
    file can stand in for it.
    """
    try:
        descriptor = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        try:
            info = os.fstat(descriptor)
            if not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid() or stat.S_IMODE(info.st_mode) != 0o600:
                raise Refusal("authority")
            chunks = []
            size = 0
            while True:
                chunk = os.read(descriptor, JSON_MAX_BYTES + 1 - size)
                if not chunk:
                    break
                size += len(chunk)
                chunks.append(chunk)
                if size > JSON_MAX_BYTES:
                    raise Refusal("authority")
        finally:
            os.close(descriptor)
        value = json.loads(b"".join(chunks).decode("utf-8"), object_pairs_hook=unique_object)
    except Refusal:
        raise
    except (OSError, ValueError, RecursionError):
        raise Refusal("authority") from None
    if not isinstance(value, dict):
        raise Refusal("authority")
    return value


def is_working_directory(repository_path):
    try:
        return Path(repository_path).resolve() == Path.cwd()
    except (OSError, RuntimeError):
        return False


def load_config(state):
    config = private_json(os.path.join(state, "config.json"))
    if set(config) != CONFIG_FIELDS:
        raise Refusal("authority")
    if not (is_integer(config["schema_version"]) and config["schema_version"] == 1
            and is_integer(config["repository_id"]) and config["repository_id"] >= 1
            and is_integer(config["actor_id"]) and config["actor_id"] >= 1
            and is_integer(config["event_log_max_bytes"])
            and LOG_MIN_BYTES <= config["event_log_max_bytes"] <= LOG_MAX_BYTES
            and type(config["protected_ref"]) is str and PROTECTED_REF.fullmatch(config["protected_ref"])
            and type(config["git_executable"]) is str and os.path.isabs(config["git_executable"])
            and type(config["repository_path"]) is str and os.path.isabs(config["repository_path"])
            and is_working_directory(config["repository_path"])):
        raise Refusal("authority")
    return config


def read_batch():
    """Parse the complete hook input: bounded ASCII lines of ``<old> <new> <ref>``."""
    raw = sys.stdin.buffer.read(BATCH_MAX_BYTES + 1)
    if not raw or len(raw) > BATCH_MAX_BYTES:
        raise Refusal("batch")
    try:
        lines = raw.decode("ascii").split("\n")
        if lines[-1] == "":
            lines.pop()
        if len(lines) > BATCH_MAX_UPDATES:
            raise ValueError
        updates = []
        for line in lines:
            old, new, ref = line.split(" ")
            if not (OID.fullmatch(old) and OID.fullmatch(new) and REF.fullmatch(ref)):
                raise ValueError
            updates.append((old, new, ref))
    except ValueError:
        raise Refusal("batch") from None
    return updates


def git_result(config, *arguments):
    """Run one bounded git child; its exit status is reported, not raised."""
    remaining = TOTAL_BUDGET_SECONDS - (time.monotonic() - STARTED)
    if remaining <= 0:
        raise Refusal("internal")
    return subprocess.run([config["git_executable"], "--no-replace-objects", *arguments],
                          stdin=subprocess.DEVNULL, capture_output=True,
                          env=git_environment(os.environ), timeout=min(CALL_BUDGET_SECONDS, remaining))


def git(config, *arguments):
    result = git_result(config, *arguments)
    if result.returncode:
        raise Refusal("objects")
    return result.stdout


def check_refs(config, updates):
    for _, _, ref in updates:
        if git_result(config, "check-ref-format", ref).returncode:
            raise Refusal("batch")
        if git_result(config, "symbolic-ref", "--quiet", ref).returncode != 1:
            raise Refusal("batch")


def commit_headers(config, oid):
    """Return the tree and the ordered parents read from the raw headers of a small commit."""
    try:
        size = int(git(config, "cat-file", "-s", oid))
        if not 1 <= size <= COMMIT_MAX_BYTES or git(config, "cat-file", "-t", oid).strip() != b"commit":
            raise Refusal("objects")
        lines = git(config, "cat-file", "commit", oid).split(b"\n\n", 1)[0].split(b"\n")
        tree_ids = [line[5:] for line in lines if line.startswith(b"tree ")]
        parent_lines = [index for index, line in enumerate(lines) if line.startswith(b"parent ")]
        # The tree comes first and the parents follow it contiguously, which is
        # exactly how git itself derives them; a header hidden elsewhere counts for nothing.
        if len(tree_ids) != 1 or not lines[0].startswith(b"tree ") or parent_lines != list(range(1, len(parent_lines) + 1)):
            raise Refusal("objects")
        tree = tree_ids[0].decode("ascii")
        parents = [lines[index][7:].decode("ascii") for index in parent_lines]
        if not OID.fullmatch(tree) or any(not OID.fullmatch(parent) for parent in parents):
            raise Refusal("objects")
        return tree, parents
    except (ValueError, UnicodeError):
        raise Refusal("objects") from None


def native_binding(config, inherited):
    """Bind the update to the configured repository and actor; return the native pull request id."""
    pull_request = inherited.get("GITEA_PR_ID")
    if (inherited.get("GITEA_REPO_ID") != str(config["repository_id"])
            or inherited.get("GITEA_PUSHER_ID") != str(config["actor_id"])
            or not isinstance(pull_request, str) or not POSITIVE_DECIMAL.fullmatch(pull_request)
            or inherited.get("GITEA_PUSH_TRIGGER") != "pr-merge-to-base"):
        raise Refusal("native-path")
    return int(pull_request)


def refuse_ancestry_substitution():
    for name in ("info/grafts", "shallow"):
        path = Path.cwd() / name
        if path.is_symlink() or (path.exists() and path.stat().st_size):
            raise Refusal("objects")


def load_grant(config, state, ref, old, head, tree, pull_request_id):
    private_directory(os.path.join(state, "grants"))
    key = hashlib.sha256((old + " " + head + "\n").encode("ascii")).hexdigest()
    grant = private_json(os.path.join(state, "grants", key + ".json"))
    if set(grant) != GRANT_FIELDS:
        raise Refusal("authority")
    expected = {"schema_version": 1, "repository_id": config["repository_id"], "ref": ref, "base": old,
                "head": head, "tested_tree": tree, "actor_id": config["actor_id"],
                "pull_request_id": pull_request_id}
    for field, value in expected.items():
        if type(grant[field]) is not type(value) or grant[field] != value:
            raise Refusal("authority")
    if type(grant["activation_id"]) is not str or not ACTIVATION_ID.fullmatch(grant["activation_id"]):
        raise Refusal("authority")
    if not unexpired(grant["expires_at"]):
        raise Refusal("authority")
    return grant


class EventLog:
    """Append-only record of event kinds; a full or unusable log never changes a decision."""

    def __init__(self):
        self.state = None
        self.limit = LOG_DEFAULT_BYTES

    def attach(self, state):
        """Bind the log to a state directory that has passed custody."""
        self.state = state

    def append(self, kind, category=None):
        try:
            if self.state is None:
                return
            private_directory(self.state)
            record = {"event": kind}
            if category is not None:
                record["category"] = category
            line = json.dumps(record, sort_keys=True, separators=(",", ":")) + "\n"
            descriptor = os.open(os.path.join(self.state, "events.jsonl"),
                                 os.O_WRONLY | os.O_APPEND | os.O_CREAT | os.O_NOFOLLOW | os.O_NONBLOCK,
                                 0o600)
            with os.fdopen(descriptor, "ab", buffering=0) as stream:
                info = os.fstat(stream.fileno())
                if (not stat.S_ISREG(info.st_mode) or info.st_uid != os.getuid()
                        or stat.S_IMODE(info.st_mode) != 0o600 or info.st_size >= self.limit):
                    return
                os.set_blocking(stream.fileno(), True)
                stream.write(line.encode("ascii"))
        except Exception:
            return


def evaluate(argument, inherited, log):
    """Raise ``Refusal`` to deny; return to admit."""
    if not os.path.isabs(argument):
        raise Refusal("authority")
    state = os.path.normpath(argument)
    private_directory(state)
    log.attach(state)
    config = load_config(state)
    log.limit = config["event_log_max_bytes"]
    updates = read_batch()
    check_refs(config, updates)
    protected = [update for update in updates if update[2] == config["protected_ref"]]
    if not protected:
        return
    if len(protected) != 1 or len(updates) != 1 or ZERO in protected[0][:2]:
        raise Refusal("batch")
    old, new, ref = protected[0]
    pull_request_id = native_binding(config, inherited)
    refuse_ancestry_substitution()
    tree, parents = commit_headers(config, new)
    if len(parents) != 2 or parents[0] != old:
        raise Refusal("objects")
    head = parents[1]
    if head == old or new in (old, head):
        raise Refusal("objects")
    if commit_headers(config, head)[0] != tree:
        raise Refusal("objects")
    git(config, "merge-base", "--is-ancestor", old, head)
    grant = load_grant(config, state, ref, old, head, tree, pull_request_id)
    log.append("validated")
    # The last check before admitting: the grant must still be unexpired now.
    if not unexpired(grant["expires_at"]):
        raise Refusal("authority")
    log.append("admitted")


def main(argv, inherited):
    log = EventLog()
    try:
        if len(argv) != 2:
            raise Refusal("authority")
        evaluate(argv[1], inherited, log)
    except Refusal as error:
        category = str(error)
    except Exception:
        category = "internal"
    else:
        return 0
    log.append("denied", category)
    try:
        sys.stderr.write("exact-base guard denied: " + category + "\n")
        sys.stderr.flush()
    except Exception:
        pass
    return 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv, os.environ))
