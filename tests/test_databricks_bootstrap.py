import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "run_onchange_after_bootstrap-databricks.sh"


@pytest.mark.parametrize(
    ("machine", "scenario", "success"),
    [
        ("aarch64", "install", True),
        ("x86_64", "install", True),
        ("aarch64", "existing", True),
        ("aarch64", "conflict", False),
        ("aarch64", "checksum", False),
        ("x86_64", "concurrent", False),
        ("armv7l", "unsupported", True),
    ],
)
def test_databricks_bootstrap(tmp_path, machine, scenario, success):
    home = tmp_path / "home with spaces"
    target = home / ".local/bin/databricks"
    target.parent.mkdir(parents=True)
    tools = tmp_path / "tools"
    tools.mkdir()
    for name in ("chmod", "env", "ln", "mkdir", "mktemp", "rm"):
        (tools / name).symlink_to(shutil.which(name))

    def tool(name, script):
        path = tools / name
        path.write_text("#!/bin/sh\n" + script)
        path.chmod(0o755)

    tool("uname", f'case "$1" in -s) echo Linux;; -m) echo {machine};; esac\n')
    tool("curl", 'printf "%s\\n" "$*" >> "$HOME/downloads"\n')
    digest = {
        "aarch64": "90c97617ce933a689fd7a91c7ca342ce14f693513fac3015f3a65eaebc4b5504",
        "x86_64": "6c3b48039956ee78033cc5de95680180fd467bb2f700da41b1b57f2913be2993",
    }.get(machine)
    tool("sha256sum", f'echo "{0 if scenario == "checksum" else digest}  archive"\n')
    tool(
        "tar",
        (
            'printf preserve > "$HOME/.local/bin/databricks"\n'
            if scenario == "concurrent"
            else ""
        ) + "printf '#!/bin/sh\\ntest -z \"${DATABRICKS_TOKEN:-}\" || exit 3\\necho Databricks CLI v1.33.0\\n'\n",
    )
    if scenario in ("existing", "conflict"):
        target.write_text("preserve")
        if scenario == "existing":
            target.chmod(0o755)

    env = {"HOME": str(home), "PATH": str(tools), "DATABRICKS_TOKEN": "fixture-only"}

    def run():
        return subprocess.run(
            ["/bin/sh", BOOTSTRAP], env=env, capture_output=True, text=True, timeout=10
        )

    result = run()
    assert (result.returncode == 0) == success, result.stderr
    if scenario == "install":
        assert os.access(target, os.X_OK)
        assert run().returncode == 0
        architecture = "arm64" if machine == "aarch64" else "amd64"
        downloads = (home / "downloads").read_text().splitlines()
        assert len(downloads) == 1
        assert downloads[0].endswith(f"/v1.33.0/databricks_cli_1.33.0_linux_{architecture}.tar.gz")
    elif scenario in ("existing", "conflict", "concurrent"):
        assert target.read_text() == "preserve"
    else:
        assert not target.exists()
    if scenario in ("existing", "conflict", "unsupported"):
        assert not (home / "downloads").exists()
    assert not (home / ".databrickscfg").exists()
