"""The Linux SDK contract and the bootstrap hook agree on the baseline."""
import re
from pathlib import Path

ROOT = Path(__file__).parents[1]
SPEC = ROOT / "docs/specs/host_tool_maintenance/features/host-sdk-linux.md"
SCRIPT = ROOT / "run_onchange_after_bootstrap-gcloud.sh.tmpl"


def test_contract_and_script_pin_the_same_archives():
    spec = {name: digest for name, digest in re.findall(
        r"^\| `(google-cloud-cli-[\d.]+-[a-z0-9_-]+\.tar\.gz)` \| `[^`]+` \| [\d.]+ \| `([0-9a-f]{64})` \|$",
        SPEC.read_text(), re.M)}
    script = SCRIPT.read_text()
    version = re.search(r"^version=([\d.]+)$", script, re.M).group(1)
    pins = {f"google-cloud-cli-{version}-{archive}.tar.gz": digest for archive, digest in re.findall(
        r"^        archive=([a-z0-9_-]+)\n        expected=([0-9a-f]{64})$", script, re.M)}
    assert len(pins) == 3, "one baseline archive per supported platform"
    assert pins == spec, "contract table and script pins diverged"


def test_contract_records_provenance_retirement_and_visual_evidence():
    text = SPEC.read_text()
    for required in (
        "SHA-256 of the versioned archive",
        "never copy it from the page",
        "## Behavior and contract",
        "## Rollout and rollback",
        "To retire:",
        "## Visual Evidence",
        "**Text equivalent:**",
    ):
        assert required in text, required


def test_contract_names_no_machine_path_or_private_host():
    assert not re.search(r"/home/|/Users/|/Volumes/|\.ts\.net|ssh://", SPEC.read_text())
