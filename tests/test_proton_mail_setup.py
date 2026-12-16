"""Proton Mail on Omarchy: managed-set isolation and an off-host rehearsal."""
from pathlib import Path
import json
import os
import pty
import shutil
import subprocess
from types import SimpleNamespace

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "run_onchange_after_setup-proton-mail.sh.tmpl"
CHEZMOI = shutil.which("chezmoi")
TARGET = "setup-proton-mail.sh"
PACKAGES = ["protonmail-bridge-core", "thunderbird"]
UNIT = "protonmail-bridge.service"
ENABLE = f"systemctl --user enable --now {UNIT}"

# Every privileged or state-changing command is a stub that records itself.
STUBS = {
    "omarchy": """\
case "$1 $2" in
  "pkg missing")
    shift 2
    for package in "$@"; do
      grep -qx -- "$package" "$STUB_STATE/installed" || exit 0
    done
    exit 1 ;;
  "pkg add")
    shift 2
    # --needed: an installed package is neither recorded nor installed again.
    for package in "$@"; do
      grep -qx -- "$package" "$STUB_STATE/installed" && continue
      echo "omarchy pkg add $package" >>"$STUB_STATE/calls"
      printf '%s\\n' "$package" >>"$STUB_STATE/installed"
    done ;;
  *) exit 2 ;;
esac
""",
    "systemctl": """\
[ "$*" = "--user enable --now protonmail-bridge.service" ] || exit 2
echo "systemctl $*" >>"$STUB_STATE/calls"
[ ! -e "$STUB_STATE/unit_fails" ]
""",
}


def profile(machine_type, os_name, arch):
    return {"machine_type": machine_type, "name": "Test User", "email": "test@example.com",
            "atuin_sync_address": "https://api.atuin.sh",
            "chezmoi": {"os": os_name, "arch": arch, "homeDir": "/home/test", "hostname": "omarchy"}}


def render(data):
    return subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), "execute-template"], input=TEMPLATE.read_text(),
        capture_output=True, text=True, check=True).stdout


def managed(data):
    result = subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), "managed", "--include", "files,scripts,symlinks"],
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return set(result.stdout.splitlines())


@pytest.fixture
def host(tmp_path):
    home = tmp_path / "home with spaces"
    state = tmp_path / "state"
    tools = tmp_path / "tools"
    for path in (home, state, tools):
        path.mkdir()
    (state / "installed").touch()
    (state / "calls").touch()
    for name, body in STUBS.items():
        (tools / name).write_text("#!/bin/sh\n" + body)
        (tools / name).chmod(0o755)
    (tools / "grep").symlink_to(shutil.which("grep"))
    env = {"HOME": str(home), "PATH": str(tools), "STUB_STATE": str(state)}
    script = render(profile("omarchy-try", "linux", "arm64"))
    bash = shutil.which("bash")

    def calls():
        return (state / "calls").read_text().splitlines()

    def run(tty):
        if not tty:
            return subprocess.run([bash, "-c", script], stdin=subprocess.DEVNULL, env=env,
                                  capture_output=True, text=True, timeout=10)
        master, slave = pty.openpty()
        try:
            return subprocess.run([bash, "-c", script], stdin=slave, env=env,
                                  capture_output=True, text=True, timeout=10)
        finally:
            os.close(master)
            os.close(slave)

    return SimpleNamespace(state=state, run=run, calls=calls,
                           install=lambda *names: (state / "installed").write_text("\n".join(names) + "\n"))


def test_first_run_installs_both_packages_and_enables_the_unit(host):
    result = host.run(tty=True)
    assert result.returncode == 0, result.stderr
    assert host.calls() == ["omarchy pkg add protonmail-bridge-core", "omarchy pkg add thunderbird", ENABLE]
    assert "[proton-mail] ready" in result.stdout
    assert "protonmail-bridge-core" in result.stdout and "login" in result.stdout  # The one-time sign-in is named.


def test_converged_rerun_installs_nothing(host):
    host.run(tty=True)
    (host.state / "calls").write_text("")
    result = host.run(tty=True)
    assert result.returncode == 0, result.stderr
    assert host.calls() == [ENABLE]


def test_only_the_missing_package_is_installed(host):
    host.install("thunderbird")
    result = host.run(tty=True)
    assert result.returncode == 0, result.stderr
    assert host.calls() == ["omarchy pkg add protonmail-bridge-core", ENABLE]


def test_missing_package_without_a_terminal_stays_pending(host):
    result = host.run(tty=False)
    assert result.returncode == 1
    assert host.calls() == []
    assert "terminal" in result.stderr


def test_converged_host_needs_no_terminal(host):
    host.run(tty=True)
    (host.state / "calls").write_text("")
    result = host.run(tty=False)
    assert result.returncode == 0, result.stderr
    assert host.calls() == [ENABLE]


def test_unit_failure_is_not_reported_ready(host):
    (host.state / "unit_fails").touch()
    result = host.run(tty=True)
    assert result.returncode != 0
    assert "[proton-mail] ready" not in result.stdout


def test_script_renders_only_for_omarchy_linux_hosts():
    for machine in ("omarchy", "omarchy-try"):
        for arch in ("arm64", "amd64"):
            script = render(profile(machine, "linux", arch))
            assert script.startswith("#!/bin/bash\n")
            subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    assert not render(profile("omarchy", "linux", "arm")).strip()
    assert not render(profile("mac-mini", "darwin", "arm64")).strip()


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi renders the host profile")
def test_script_is_managed_only_on_omarchy_linux_hosts():
    for machine in ("omarchy", "omarchy-try"):
        for arch in ("arm64", "amd64"):
            assert TARGET in managed(profile(machine, "linux", arch))
        assert TARGET not in managed(profile(machine, "linux", "arm"))
    for other in ("mac-mini", "macbook", "fedora-server", "fedora-workstation", "remote-workspace"):
        assert TARGET not in managed(profile(other, "darwin" if other.startswith("mac") else "linux", "arm64")), other
