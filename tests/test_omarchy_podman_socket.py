"""Rootless Podman socket setup on Omarchy: managed-set isolation and off-host rehearsal."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
TEMPLATE = ROOT / "run_onchange_after_setup-omarchy-podman.sh.tmpl"
PROFILE_TMPL = ROOT / "dot_common_profile.tmpl"
CHEZMOI = shutil.which("chezmoi")
TARGET = "setup-omarchy-podman.sh"


def profile(machine_type: str, os_name: str, arch: str) -> dict:
    return {
        "machine_type": machine_type,
        "name": "Test User",
        "email": "test@example.com",
        "atuin_sync_address": "https://api.atuin.sh",
        "chezmoi": {
            "os": os_name,
            "arch": arch,
            "homeDir": "/home/test",
            "hostname": "omarchy",
        },
    }


def render(template: Path, data: dict) -> str:
    return subprocess.run(
        [
            "chezmoi",
            "-S",
            str(ROOT),
            "--config",
            "/dev/null",
            "--config-format",
            "toml",
            "--override-data",
            json.dumps(data),
            "execute-template",
        ],
        input=template.read_text(),
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def managed(data: dict) -> set[str]:
    result = subprocess.run(
        [
            "chezmoi",
            "-S",
            str(ROOT),
            "--config",
            "/dev/null",
            "--config-format",
            "toml",
            "--override-data",
            json.dumps(data),
            "managed",
            "--include",
            "files,scripts,symlinks",
        ],
        capture_output=True,
        check=False,
        text=True,
    )
    assert result.returncode == 0, result.stderr
    return set(result.stdout.splitlines())


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi not installed")
@pytest.mark.parametrize(
    ("role", "arch"),
    [
        ("omarchy", "amd64"),
        ("omarchy", "arm64"),
        ("omarchy-try", "arm64"),
        ("omarchy-try", "amd64"),
    ],
)
def test_omarchy_roles_manage_and_render_rootless_podman_socket(
    role: str, arch: str
) -> None:
    data = profile(role, "linux", arch)
    assert TARGET in managed(data)
    rendered = render(TEMPLATE, data)
    assert "systemctl --user enable --now podman.socket" in rendered
    assert "sudo" not in rendered

    common = render(PROFILE_TMPL, data)
    assert "CONTAINER_HOST=" in common and "DOCKER_HOST=" in common
    assert "podman/podman.sock" in common


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi not installed")
@pytest.mark.parametrize(
    ("role", "os_name", "arch"),
    [
        ("remote-workspace", "linux", "amd64"),
        ("macbook", "darwin", "arm64"),
        ("mac-mini", "darwin", "arm64"),
        ("fedora-server", "linux", "amd64"),
        ("fedora-workstation", "linux", "amd64"),
        ("lmsh", "linux", "amd64"),
    ],
)
def test_non_omarchy_roles_exclude_omarchy_podman_socket(
    role: str, os_name: str, arch: str
) -> None:
    data = profile(role, os_name, arch)
    assert TARGET not in managed(data)
    assert render(TEMPLATE, data).strip() == ""
    assert "podman/podman.sock" not in render(PROFILE_TMPL, data)


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi not installed")
def test_script_rehearsal_enables_user_socket_without_sudo_and_handles_missing_bus(
    tmp_path: Path,
) -> None:
    state = tmp_path / "state"
    tools = tmp_path / "tools"
    state.mkdir()
    tools.mkdir()
    (state / "calls").touch()
    (tools / "podman").write_text("#!/bin/sh\nexit 0\n")
    (tools / "podman").chmod(0o755)
    (tools / "systemctl").write_text(
        "#!/bin/sh\n"
        'echo "systemctl $*" >>"$STUB_STATE/calls"\n'
        '[ ! -e "$STUB_STATE/no_bus" ]\n'
    )
    (tools / "systemctl").chmod(0o755)
    script = render(TEMPLATE, profile("omarchy-try", "linux", "arm64"))
    env = {"HOME": str(tmp_path), "PATH": str(tools), "STUB_STATE": str(state)}
    bash = shutil.which("bash")
    assert bash is not None

    ok = subprocess.run(
        [bash, "-c", script], check=False, env=env, capture_output=True, text=True
    )
    assert ok.returncode == 0, ok.stderr
    assert (state / "calls").read_text().splitlines() == [
        "systemctl --user enable --now podman.socket"
    ]

    # When user systemd bus is absent (e.g., headless chroot/apply), exits 0 with guidance.
    (state / "no_bus").touch()
    no_bus = subprocess.run(
        [bash, "-c", script], check=False, env=env, capture_output=True, text=True
    )
    assert no_bus.returncode == 0
    assert "user systemd bus unavailable" in no_bus.stderr
