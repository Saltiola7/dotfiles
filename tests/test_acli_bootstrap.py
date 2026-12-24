import os
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[1]
BOOTSTRAP = ROOT / "run_onchange_after_bootstrap-acli.sh"


@pytest.mark.parametrize(
    ("machine", "scenario", "success"),
    [
        ("aarch64", "install", True),
        ("x86_64", "install", True),
        ("aarch64", "existing", True),
        ("aarch64", "conflict", False),
        ("aarch64", "deb_checksum", False),
        ("x86_64", "bin_checksum", False),
        ("x86_64", "concurrent", False),
        ("armv7l", "unsupported", True),
    ],
)
def test_acli_bootstrap(tmp_path, machine, scenario, success):
    home = tmp_path / "home with spaces"
    target = home / ".local/bin/acli"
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
    deb_digest = {
        "aarch64": "68013fedc5c5954f29b0bc2dae8d7ab1fcadef39a2901e59e37a9d5ac9a8819c",
        "x86_64": "2cfde821918cf2648abfc1ad086f57662091f5a73958398d3030b792dd49543b",
    }.get(machine)
    bin_digest = {
        "aarch64": "0c867fdaf96397ccace04ee67e9557f0dd9bdd870626d7916dfda261a0070c1a",
        "x86_64": "51e554964e5f1272dcdd3587af91434c6a06bb059801fb58941a081a1813bdb8",
    }.get(machine)
    tool(
        "sha256sum",
        f"""case "$1" in
*.deb) echo "{0 if scenario == "deb_checksum" else deb_digest}  $1" ;;
*) echo "{0 if scenario == "bin_checksum" else bin_digest}  $1" ;;
esac
""",
    )
    tool(
        "bsdtar",
        'case "$3" in\n'
        'data.tar.gz) printf payload ;;\n'
        './usr/bin/acli)\n'
        + ('printf preserve > "$HOME/.local/bin/acli"\n' if scenario == "concurrent" else "")
        + "printf '#!/bin/sh\\ntest -z \"${ATLASSIAN_API:-}\" || exit 3\\necho acli version 1.3.42-stable\\n' ;;\n"
        "esac\n",
    )
    if scenario in ("existing", "conflict"):
        target.write_text("preserve")
        if scenario == "existing":
            target.chmod(0o755)

    env = {"HOME": str(home), "PATH": str(tools), "ATLASSIAN_API": "fixture-only"}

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
        assert downloads[0].endswith(
            f"/linux/deb/pool/stable/a/ac/acli_1.3.42-stable_linux_{architecture}.deb"
        )
    elif scenario in ("existing", "conflict", "concurrent"):
        assert target.read_text() == "preserve"
    else:
        assert not target.exists()
    if scenario in ("existing", "conflict", "unsupported"):
        assert not (home / "downloads").exists()
    assert not (home / ".config/acli").exists()
