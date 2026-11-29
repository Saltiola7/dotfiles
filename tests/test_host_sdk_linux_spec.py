"""The Linux SDK contract, the bootstrap hook and the profile allowlists agree."""
import json
import re
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
SPEC = ROOT / "docs/specs/host_tool_maintenance/features/host-sdk-linux.md"
SCRIPT = ROOT / "run_onchange_after_bootstrap-gcloud.sh.tmpl"


def test_contract_and_script_pin_the_same_archives():
    spec = {name: digest for name, digest in re.findall(
        r"^\| `(google-cloud-cli-[\d.]+-[a-z0-9_-]+\.tar\.gz)` \| `[^`]+` \| [\d.]+ \| `([0-9a-f]{64})` \|$",
        SPEC.read_text(), re.M)}
    pins = {f"google-cloud-cli-{artifact}.tar.gz": digest for artifact, digest in re.findall(
        r"^        artifact=([\d.]+-[a-z0-9_-]+)\n        expected=([0-9a-f]{64}) ;;$", SCRIPT.read_text(), re.M)}
    assert len(pins) == 3, "one baseline archive per supported platform"
    assert pins == spec, "contract table and script pins diverged"


def test_contract_records_provenance_retirement_and_visual_evidence():
    text = SPEC.read_text()
    for required in (
        "SHA-256 of the versioned archive",
        "never copy it from the page",
        "OMARCHY-GUEST-TOOLCHAIN-001",
        "## Behavior and contract",
        "## Rollout and rollback",
        "To retire:",
        "## Visual Evidence",
        "**Text equivalent:**",
    ):
        assert required in text, required


def test_contract_names_no_machine_path_or_private_host():
    assert not re.search(r"/home/|/Users/|/Volumes/|\.ts\.net|ssh://", SPEC.read_text())


def managed(machine_type, arch, hostname):
    data = {"machine_type": machine_type, "name": "Test User", "email": "test@example.com",
            "atuin_sync_address": "https://api.atuin.sh",
            "chezmoi": {"os": "linux", "arch": arch, "homeDir": "/home/test", "hostname": hostname}}
    return set(subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), "managed", "--include", "files,scripts"],
        capture_output=True, text=True, check=True).stdout.splitlines())


# Both roles are allowlisted profiles: a missing entry there silently skips the hook.
@pytest.mark.parametrize("machine_type,arch,hostname", [
    ("omarchy", "arm64", "mbp-omarchy"), ("omarchy", "amd64", "omarchy"), ("omarchy-try", "arm64", "omarchy-1"),
])
def test_every_omarchy_linux_profile_receives_the_hook_and_bashrc(machine_type, arch, hostname):
    targets = managed(machine_type, arch, hostname)
    assert {"bootstrap-gcloud.sh", ".bashrc"} <= targets
