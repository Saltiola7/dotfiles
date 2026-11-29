import hashlib
import io
import shutil
import subprocess
import tarfile
from pathlib import Path

import pytest


SCRIPT = Path(__file__).parents[1] / "run_onchange_after_bootstrap-gcloud.sh.tmpl"
# SHA-256 of each versioned archive; features/host-sdk-linux.md records how they were established.
BASELINE = {
    ("Darwin", "arm64"): ("594.0.1-darwin-arm", "2e51f02d41d0d5f405e64f4db55f75dbc71de0c92ee4172c67a3d418427775a1"),
    ("Linux", "aarch64"): ("594.0.1-linux-arm", "ab9d36381e5e1de6efb4969ffa71d5c9b4765b7d4a534542dcb0360c062fbbe6"),
    ("Linux", "x86_64"): ("594.0.1-linux-x86_64", "8fc798fd0638428551f80277a568112d08afcf9cafd967d1cf39ae0918df2a1d"),
}
# Linux archives bundle Python and run no installer, so those scenarios exist on macOS only.
SCENARIOS = {
    "Darwin": ["install", "newer", "checksum", "missing-python", "unhealthy", "installer-failure", "concurrent"],
    "Linux": ["install", "newer", "checksum", "unhealthy", "concurrent"],
}
CASES = [(platform, scenario) for platform in BASELINE for scenario in SCENARIOS[platform[0]]]


def executable(path, text):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("#!/bin/sh\n" + text)
    path.chmod(0o755)


def tool(name):
    found = shutil.which(name)
    if found is None and Path("/usr/bin/core_perl", name).exists():  # Arch keeps shasum beside perl.
        found = f"/usr/bin/core_perl/{name}"
    return found


@pytest.mark.parametrize("platform,scenario", CASES)
def test_bootstrap_boundaries(tmp_path, platform, scenario):
    system, machine = platform
    artifact, expected = BASELINE[platform]
    source = SCRIPT.read_text()
    assert f"artifact={artifact}\n        expected={expected}" in source, "baseline archive is not pinned for this platform"
    linux = system == "Linux"
    home = tmp_path / "home with spaces"
    home.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    # Only the platform's own checksum tool is exposed: Linux has no shasum, macOS no sha256sum.
    checksum_tool, python_tool = ("sha256sum", None) if linux else ("shasum", "python3.12")
    for name in ["env", "mktemp", "mkdir", checksum_tool, "tar", "gzip", "mv", "rm", "dirname", "cat"]:
        (tools / name).symlink_to(tool(name))
    executable(tools / "uname", f'case "$1" in -s) echo {system};; *) echo {machine};; esac\n')
    if scenario != "missing-python" and python_tool:
        (tools / python_tool).symlink_to(tool("python3"))
    sdk = home / "google-cloud-sdk"
    if scenario == "newer":
        executable(sdk / "bin/gcloud", 'echo "Google Cloud SDK 999.0.0"\n')
        (sdk / "extra-component").write_text("preserve")
    elif scenario == "unhealthy":
        sdk.mkdir()
        (sdk / "keep").write_text("user work")

    archive = tmp_path / "sdk.tar.gz"
    # On Linux the installer must never run; on macOS it must see neither credentials nor overrides.
    install = 'exit 42\n' if linux else (
        'test -z "${GOOGLE_APPLICATION_CREDENTIALS:-}" || exit 40\n'
        'test -z "${CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE:-}" || exit 41\n'
        'case "$*" in *--install-python=false*) ;; *) exit 42;; esac\n')
    if scenario == "installer-failure":
        install += 'exit 43\n'
    gcloud = 'test -z "${GOOGLE_APPLICATION_CREDENTIALS:-}" || exit 40\n'
    gcloud += 'test -z "${CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE:-}" || exit 41\n'
    gcloud += 'echo "Google Cloud SDK fixture"\n'
    if scenario == "concurrent":
        # Linux runs no installer, so there the competing destination appears during validation.
        concurrent = f'mkdir -p "{sdk}"\necho preserve > "{sdk}/concurrent"\n'
        if linux:
            gcloud += concurrent
        else:
            install += concurrent
    with tarfile.open(archive, "w:gz") as tar:
        for name, body in [("install.sh", install), ("bin/gcloud", gcloud)]:
            data = ("#!/bin/sh\n" + body).encode()
            info = tarfile.TarInfo("google-cloud-sdk/" + name)
            info.size = len(data)
            info.mode = 0o755
            tar.addfile(info, io.BytesIO(data))
    digest = hashlib.sha256(archive.read_bytes()).hexdigest()
    executable(tools / "curl", f'echo called >> "{tmp_path}/downloads"\n'
               'while [ "$1" != "--output" ]; do shift; done\n'
               f'cat "{archive}" > "$2"\n'
               f'printf "%s\\n" "$3" >> "{tmp_path}/urls"\n')
    script = tmp_path / "bootstrap.sh"
    script.write_text(source.replace(expected, "0" * 64 if scenario == "checksum" else digest))
    env = {"HOME": str(home), "PATH": str(tools), "TMPDIR": str(tmp_path),
           "GOOGLE_APPLICATION_CREDENTIALS": "must-not-reach-installer",
           "CLOUDSDK_AUTH_CREDENTIAL_FILE_OVERRIDE": "must-not-reach-installer"}
    run = lambda: subprocess.run(["/bin/sh", str(script)], env=env, capture_output=True, text=True)
    result = run()
    if scenario in {"install", "newer"}:
        assert result.returncode == 0, result.stderr
        assert run().returncode == 0
        if scenario == "install":
            assert (sdk / "bin/gcloud").is_file()
            assert (tmp_path / "downloads").read_text().splitlines() == ["called"]
            assert (tmp_path / "urls").read_text().splitlines() == [
                f"https://dl.google.com/dl/cloudsdk/channels/rapid/downloads/google-cloud-cli-{artifact}.tar.gz"]
        else:
            assert not (tmp_path / "downloads").exists()
            assert (sdk / "extra-component").read_text() == "preserve"
    else:
        assert result.returncode != 0
        if scenario == "unhealthy":
            assert (sdk / "keep").read_text() == "user work"
        elif scenario == "concurrent":
            assert (sdk / "concurrent").read_text().strip() == "preserve"
            assert not (sdk / "google-cloud-sdk").exists()
        else:
            assert not sdk.exists()
    assert not (home / ".config/gcloud").exists()


@pytest.mark.parametrize("system,machine", [("Darwin", "x86_64"), ("Linux", "armv7l"), ("FreeBSD", "amd64")])
def test_unsupported_platform_changes_nothing(tmp_path, system, machine):
    home = tmp_path / "home"
    home.mkdir()
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ["env"]:
        (tools / name).symlink_to(tool(name))
    executable(tools / "uname", f'case "$1" in -s) echo {system};; *) echo {machine};; esac\n')
    result = subprocess.run(["/bin/sh", str(SCRIPT)], env={"HOME": str(home), "PATH": str(tools)},
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stderr
    assert list(home.iterdir()) == []
