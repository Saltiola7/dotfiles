"""Omarchy Try guest toolchain: gcloud from a versioned archive and Chrome accessibility for automation."""
import json
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
CHEZMOI = shutil.which("chezmoi")
FLAG = "--force-renderer-accessibility=complete"
MODIFIER = ROOT / "private_dot_config/modify_chrome-flags.conf"
ENVIRONMENT = ROOT / "private_dot_config/uwsm/env.d/private_95-browser-accessibility"
CHROME = {".config/chrome-flags.conf", ".config/uwsm/env.d/95-browser-accessibility"}
GCLOUD = {"bootstrap-gcloud.sh", ".local/bin/gcloud"}


def profile(machine_type, os_name, arch):
    return {"machine_type": machine_type, "name": "Test User", "email": "test@example.com",
            "atuin_sync_address": "https://api.atuin.sh",
            "chezmoi": {"os": os_name, "arch": arch, "homeDir": "/home/test", "hostname": "test-host"}}


def managed(data):
    result = subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), "managed", "--include", "files,scripts,symlinks"],
        capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    return set(result.stdout.splitlines())


def modify(existing):
    return subprocess.run(["sh", str(MODIFIER)], input=existing, capture_output=True, text=True, check=True).stdout


def test_chrome_flags_modifier_appends_the_accessibility_flag_once():
    existing = "--ozone-platform=wayland\n--password-store=basic\n"
    assert modify(existing) == existing + FLAG + "\n"
    assert modify(existing + FLAG + "\n") == existing + FLAG + "\n"
    assert modify("--ozone-platform=wayland") == "--ozone-platform=wayland\n" + FLAG + "\n"
    assert modify("") == ""  # No desktop file to modify: nothing is created.


def test_the_session_environment_exports_accessibility():
    assert ENVIRONMENT.read_text().strip().endswith("export GNOME_ACCESSIBILITY=1")
    subprocess.run(["sh", "-n", str(ENVIRONMENT)], check=True)
    subprocess.run(["sh", "-n", str(MODIFIER)], check=True)


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi renders the host profile")
def test_guest_targets_are_managed_only_on_the_try_omarchy_guest():
    assert CHROME | GCLOUD <= managed(profile("omarchy-try", "linux", "arm64"))
    assert CHROME <= managed(profile("omarchy-try", "linux", "amd64"))
    assert {"bootstrap-gcloud.sh"} <= managed(profile("mac-mini", "darwin", "arm64"))  # The macOS bootstrap stays.
    assert ".local/bin/gcloud" not in managed(profile("mac-mini", "darwin", "arm64"))  # macOS selects it by PATH.
    # HOST-SDK-LINUX-001: the hook reaches every Omarchy Linux role and architecture;
    # the symlink stays on the guest ARM64 profile and macOS selects the SDK by PATH.
    for other in (profile("omarchy-try", "linux", "amd64"), profile("omarchy", "linux", "arm64"),
                  profile("omarchy", "linux", "amd64")):
        assert {"bootstrap-gcloud.sh"} <= managed(other), other["machine_type"]
        assert ".local/bin/gcloud" not in managed(other), other["machine_type"]
    for other in (profile("omarchy", "linux", "arm64"), profile("omarchy", "linux", "amd64"),
                  profile("mac-mini", "darwin", "arm64"), profile("macbook", "darwin", "arm64")):
        assert not CHROME & managed(other), other["machine_type"]


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi renders the host profile")
@pytest.mark.parametrize("machine", ["omarchy", "omarchy-try"])
@pytest.mark.parametrize(
    ("system", "arch", "included"),
    [("linux", "amd64", True), ("linux", "arm64", True),
     ("linux", "arm", False), ("darwin", "arm64", False)],
)
def test_databricks_bootstrap_is_scoped_to_supported_omarchy_hosts(machine, system, arch, included):
    assert ("bootstrap-databricks.sh" in managed(profile(machine, system, arch))) == included
    assert "bootstrap-databricks.sh" not in managed(profile("mac-mini", "darwin", "arm64"))


@pytest.mark.skipif(CHEZMOI is None, reason="chezmoi renders the host profile")
@pytest.mark.parametrize("machine", ["omarchy", "omarchy-try"])
@pytest.mark.parametrize(
    ("system", "arch", "included"),
    [("linux", "amd64", True), ("linux", "arm64", True),
     ("linux", "arm", False), ("darwin", "arm64", False)],
)
def test_acli_bootstrap_is_scoped_to_supported_omarchy_hosts(machine, system, arch, included):
    assert ("bootstrap-acli.sh" in managed(profile(machine, system, arch))) == included
    assert "bootstrap-acli.sh" not in managed(profile("mac-mini", "darwin", "arm64"))
