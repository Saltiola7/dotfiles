"""Try Omarchy reuses personal settings without taking over guest integration."""

import hashlib
import importlib.machinery
import importlib.util
import json
import os
import re
import shutil
import subprocess
import tarfile
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
RUSTDESK_MBP = "omarchy_try_rustdesk_mbp"
INPUT = "private_dot_config/hypr/input.lua.tmpl"
KEYMAP = ".config/xkb/keymap/tis.xkb"
KEYMAP_SOURCE = ROOT / "private_dot_config/xkb/keymap/tis.xkb"
DATA = {
    "machine_type": "omarchy-try",
    "name": "Test User",
    "email": "test@example.com",
    "atuin_sync_address": "https://api.atuin.sh",
    "chezmoi": {
        "os": "linux",
        "arch": "arm64",
        "homeDir": "/home/test",
        "hostname": "test",
    },
}
TARGETS = {
    ".bashrc",
    ".ssh/config",
    ".config/hypr/bindings.lua",
    ".config/hypr/input.lua",
    ".config/hypr/xdph.conf",
    ".config/xdg-terminals.list",
    ".config/omarchy-apps/recipes.json",
    ".config/omarchy-apps/repository.txt",
    ".config/rustdesk-client/server.json",
    ".local/bin/omarchy-apps",
    ".local/bin/omarchy-rustdesk-client-setup",
    ".local/bin/try-omarchy-update",
    ".local/bin/try-omarchy-efi-audit",
    ".local/lib/omarchy-apps/recipes/rustdesk-bin/PKGBUILD",
    ".local/lib/omarchy-apps/recipes/rustdesk-bin/rustdesk-bin.install",
    ".local/state/omarchy/indicators/stay-awake",
    "apply-omarchy-theme.sh",
    "install-omarchy-apps",
    "start-omarchy-deskflow.sh",
    "setup-blackarch.sh",
    "setup-tailscale.sh",
    "setup-proton-mail.sh",
    "setup-omarchy-podman.sh",
    ".local/bin/atuin-init-bash",
    ".local/bin/atuin-server-update",
    ".local/bin/herdr-pane-reconcile",
    ".local/bin/omarchy-herdr-recovery",
    ".local/bin/ungrab",
    ".local/bin/opencode-usage-fast.py",
    ".local/bin/agents-panel-guard-loop",
    ".local/bin/omarchy-agent-usage-update",
    ".config/systemd/user/herdr-pane-reconcile.service",
    ".config/systemd/user/omarchy-agents-guard.service",
    ".config/systemd/user/omarchy-agents-fast.service",
    ".config/systemd/user/omarchy-agents-fast.timer",
    ".config/systemd/user/default.target.wants/omarchy-agents-guard.service",
    ".config/systemd/user/graphical-session.target.wants/herdr-pane-reconcile.service",
    ".config/environment.d/50-path-order.conf",
    ".config/atuin/config.toml",
    "setup-shell-tooling.sh",
    ".config/deskflow/deskflow.conf",
    ".config/deskflow/deskflow-core.conf",
    ".config/systemd/user/omarchy-deskflow.service",
    ".config/systemd/user/citrix-ica-watch.service",
    ".config/systemd/user/citrix-ica-watch.path",
    ".local/bin/ica-autolaunch",
    ".local/share/mime/packages/ica.xml",
    ".config/systemd/user/herdr.service",
    ".config/systemd/user/graphical-session.target.wants/herdr.service",
    ".local/bin/omarchy-herdr-server",
    ".local/bin/omarchy-herdr-shell",
    ".config/autostart/chatgpt.desktop",
    "configure-desktop-startup.sh",
    ".local/share/applications/zen.desktop",
    ".config/foot/foot.ini",
    ".local/share/fonts/MonofurNerdFont-Regular.ttf",
    ".local/share/fonts/MonofurNerdFont-Bold.ttf",
    ".local/share/fonts/MonofurNerdFont-Italic.ttf",
    "install-nerd-fonts.sh",
    ".local/share/icons/hicolor/16x16/apps/zen-browser.png",
    ".local/share/icons/hicolor/32x32/apps/zen-browser.png",
    ".local/share/icons/hicolor/48x48/apps/zen-browser.png",
    ".local/share/icons/hicolor/64x64/apps/zen-browser.png",
    ".local/share/icons/hicolor/128x128/apps/zen-browser.png",
    ".local/lib/omarchy-apps/recipes/icaclient/PKGBUILD",
    ".local/lib/omarchy-apps/recipes/icaclient/citrix-client.install",
    ".local/lib/omarchy-apps/recipes/icaclient/citrix-configmgr.desktop",
    ".local/lib/omarchy-apps/recipes/icaclient/citrix-conncenter.desktop",
    ".local/lib/omarchy-apps/recipes/icaclient/citrix-wfica.desktop",
    ".local/lib/omarchy-apps/recipes/icaclient/citrix-workspace.desktop",
    ".local/lib/omarchy-apps/recipes/icaclient/ctxcwalogd.service",
    ".local/lib/omarchy-apps/recipes/icaclient/ctxusbd.service",
    ".local/lib/omarchy-apps/recipes/icaclient/wfica.sh",
    ".local/lib/omarchy-apps/recipes/icaclient/wfica_assoc.sh",
    # Guest toolchain: gcloud from the versioned ARM archive, Chrome accessibility.
    "bootstrap-gcloud.sh",
    ".local/bin/gcloud",
    "bootstrap-databricks.sh",
    ".config/chrome-flags.conf",
    ".config/uwsm/env.d/95-browser-accessibility",
}


def chezmoi(*args, data=None, text=None):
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
            json.dumps(data or DATA),
            *args,
        ],
        input=text,
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def render(path, data=None):
    return chezmoi("execute-template", data=data, text=(ROOT / path).read_text())


def managed_targets(data):
    return set(chezmoi("managed", "--include", "files,scripts,symlinks", data=data).splitlines())


def test_exact_guest_ownership_excludes_hardware_and_ai():
    assert managed_targets(DATA) == TARGETS


def test_shell_tooling_upgrades_existing_blesh_without_a_tty(tmp_path):
    home = tmp_path / "home"
    blesh = home / ".local/share/blesh"
    blesh.mkdir(parents=True)
    (blesh / "ble.sh").write_text("legacy")

    release = tmp_path / "fixture-release"
    integration = release / "contrib/integration"
    integration.mkdir(parents=True)
    (release / "ble.sh").write_text("new")
    (integration / "bash-preexec.bash").touch()
    archive = tmp_path / "release.tar.xz"
    with tarfile.open(archive, "w:xz") as tar:
        tar.add(release, arcname=release.name)

    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    for name, body in {"pacman": "exit 0", "curl": 'cp "$ARCHIVE" "$3"'}.items():
        stub = bin_dir / name
        stub.write_text(f"#!/bin/bash\n{body}\n")
        stub.chmod(0o755)
    env = {
        **os.environ,
        "HOME": str(home),
        "ARCHIVE": str(archive),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
    }
    script = render("run_onchange_after_setup-shell-tooling.sh.tmpl")
    checksum = hashlib.sha256(archive.read_bytes()).hexdigest()
    fixture_script = re.sub(
        r"^BLESH_SHA256='[a-f0-9]{64}'$",
        f"BLESH_SHA256='{checksum}'",
        script,
        flags=re.M,
    )

    def install(script):
        return subprocess.run(
            ["bash", "-c", script],
            stdin=subprocess.DEVNULL,
            env=env,
            capture_output=True,
            text=True,
            timeout=10,
        )

    current = blesh / "current"
    assert install(script).returncode != 0
    assert not current.exists()
    assert not list(blesh.glob(".install.*"))
    result = install(fixture_script)
    assert result.returncode == 0, result.stderr
    assert current.is_symlink()
    assert (current / "ble.sh").read_text() == "new"
    assert (current / "contrib/integration/bash-preexec.bash").is_file()
    assert (blesh / "ble.sh").read_text() == "legacy"

    archive.unlink()
    result = install(fixture_script)
    assert result.returncode == 0, result.stderr
    assert (current / "ble.sh").read_text() == "new"


def test_keyboard_is_finnish_without_replacing_try_devices():
    rendered = render(INPUT)
    assert 'kb_layout = "fi"' in rendered
    assert 'kb_variant = ""' in rendered
    assert "resolve_binds_by_sym = true" in rendered
    for forbidden in ("hl.device", "colemak_dh", "parallels", "dofile", "kb_model"):
        assert forbidden not in rendered


@pytest.mark.parametrize("espanso", [False, True])
def test_rustdesk_mbp_adds_only_one_keyboard_and_map(espanso):
    base = DATA | {"espanso_enabled": espanso, "omarchy_keyboard_layout": "se"}
    enabled = base | {RUSTDESK_MBP: True}
    assert managed_targets(enabled) == managed_targets(base) | {KEYMAP}
    lua = render(INPUT, enabled)
    assert 'kb_layout = "se"' in lua and 'kb_variant = ""' in lua
    assert "resolve_binds_by_sym = true" in lua and "kb_model" not in lua
    assert lua.count("hl.device(") == 1 and 'name = "rustdesk-uinput-keyboard"' in lua
    assert f'"/home/test/{KEYMAP}"' in lua and "kb_file" in lua


@pytest.mark.parametrize("role,system,arch,host,flag", [
    ("omarchy-try", "linux", "arm64", "guest", False),
    ("omarchy-try", "linux", "amd64", "guest", True),
    ("omarchy-try", "darwin", "arm64", "guest", True),
    ("omarchy", "linux", "arm64", "mbp-omarchy-test", True),
    ("omarchy", "linux", "amd64", "desk", True),
    ("mac-mini", "darwin", "arm64", "mini", True),
])
def test_rustdesk_mbp_preserves_other_keyboards(role, system, arch, host, flag):
    machine = DATA["chezmoi"] | {"os": system, "arch": arch, "hostname": host}
    base = DATA | {"machine_type": role, "chezmoi": machine}
    configured = base | {RUSTDESK_MBP: flag}
    assert managed_targets(configured) == managed_targets(base)
    assert render(INPUT, configured) == render(INPUT, base)


@pytest.mark.parametrize("flag", [True, False])
def test_rustdesk_mbp_config_round_trip(flag):
    output = chezmoi(
        "execute-template", "--init", "--file", str(ROOT / ".chezmoi.toml.tmpl"),
        data=DATA | {RUSTDESK_MBP: flag, "blackarch_enabled": False},
    )
    assert tomllib.loads(output)["data"][RUSTDESK_MBP] is flag
    example = (ROOT / "config.omarchy-try.example.toml").read_text()
    assert f"# {RUSTDESK_MBP} = true" in example
    assert RUSTDESK_MBP not in tomllib.loads(example)["data"]


@pytest.mark.parametrize("flag", ["false", "true", 1, 0, ""])
def test_rustdesk_mbp_rejects_non_boolean_opt_in(flag):
    data = DATA | {RUSTDESK_MBP: flag, "blackarch_enabled": False}
    for args in (
        ("managed",),
        ("execute-template", "--file", str(ROOT / INPUT)),
        ("execute-template", "--init", "--file", str(ROOT / ".chezmoi.toml.tmpl")),
    ):
        with pytest.raises(subprocess.CalledProcessError) as error:
            chezmoi(*args, data=data)
        assert RUSTDESK_MBP in error.value.stderr


def test_rustdesk_mbp_scoped_apply_conflict_and_opt_out(tmp_path):
    home = tmp_path / "guest"
    (home / ".config/hypr").mkdir(parents=True)
    data = DATA | {"chezmoi": DATA["chezmoi"] | {"homeDir": str(home)}}
    keymap, config = home / KEYMAP, home / ".config/hypr/input.lua"
    options = (
        "--destination", str(home), "--persistent-state", str(tmp_path / "state"),
        "--cache", str(tmp_path / "cache"),
    )

    def apply(target, enabled=True):
        parents = ["--parent-dirs"] if target == keymap else []
        chezmoi(
            *options, "apply", *parents, "--error-on-conflict", "--exclude", "scripts",
            str(target), data=data | {RUSTDESK_MBP: enabled},
        )

    apply(keymap)
    assert keymap.read_bytes() == KEYMAP_SOURCE.read_bytes()
    apply(config)
    assert str(keymap) in config.read_text()
    assert not chezmoi(*options, "diff", "--exclude", "scripts", str(keymap), str(config),
                       data=data | {RUSTDESK_MBP: True})
    for path in (keymap, config):
        before = path.stat().st_mtime_ns
        apply(path)
        assert path.stat().st_mtime_ns == before
    keymap.write_text("local edit")
    with pytest.raises(subprocess.CalledProcessError):
        apply(keymap)
    apply(config, enabled=False)
    assert config.read_text() == render(INPUT, DATA)
    assert keymap.read_text() == "local edit"


def test_rustdesk_mbp_loads_only_the_reviewed_compilable_map(tmp_path):
    if not (
        shutil.which("lua") and Path("/usr/bin/xkbcli").is_file()
        and Path("/usr/share/omarchy/default/hypr/helpers.lua").is_file()
    ):
        pytest.skip("requires the Omarchy Lua helpers and XKB tools")
    home = tmp_path / """guest's "quoted" $HOME"""
    keymap = home / KEYMAP
    keymap.parent.mkdir(parents=True)
    data = DATA | {RUSTDESK_MBP: True, "chezmoi": DATA["chezmoi"] | {"homeDir": str(home)}}
    lua = render(INPUT, data)
    # Exercise the packaged shell helpers; substitute only Hyprland's registration API.
    harness = """
package.path = "/usr/share/omarchy/?.lua;" .. package.path
require("default.hypr.helpers")
local devices = {}
hl = { config = function(c) assert(c.input.kb_layout == "fi") end,
       device = function(d) table.insert(devices, d) end }
"""
    checks = """
assert(#devices == tonumber(arg[1]))
if devices[1] then
    assert(devices[1].name == "rustdesk-uinput-keyboard" and devices[1].kb_file == arg[2])
end
"""
    reviewed = KEYMAP_SOURCE.read_bytes()
    stale = reviewed.replace(b"grave, backslash", b"backslash, grave")
    assert stale != reviewed
    for contents, expected in ((None, "0"), (b"invalid", "0"), (stale, "0"), (reviewed, "1")):
        if contents is not None:
            keymap.write_bytes(contents)
        if contents == stale:
            subprocess.run(["xkbcli", "compile-keymap", "--test", "--from-xkb", str(keymap)], check=True)
        subprocess.run(
            ["lua", "-", expected, str(keymap)], input=harness + lua + checks,
            text=True, check=True, timeout=5,
        )


def test_guest_workspace_bindings_do_not_capture_hp_at_macro():
    bindings = render("private_dot_config/hypr/bindings.lua.tmpl")
    assert "for workspace = 1, 8 do" in bindings
    assert "follow = false" in bindings
    assert "SUPER + CTRL + SHIFT + ALT + " in bindings
    assert "SUPER + SPACE" in bindings
    assert "pending_at" not in bindings
    assert "wtype" not in bindings
    hp = render(
        "private_dot_config/hypr/bindings.lua.tmpl", {**DATA, "machine_type": "omarchy"}
    )
    assert "pending_at" in hp
    assert "for workspace = 1, 7 do" in hp
    assert 'kb_variant = "colemak_dh_ortho,' in render(
        "private_dot_config/hypr/input.lua.tmpl", {**DATA, "machine_type": "omarchy"}
    )
    assert "natural_scroll = true" in render(
        "private_dot_config/hypr/input.lua.tmpl", {**DATA, "machine_type": "omarchy"}
    )


def test_workspace_chords_use_omarchy_per_monitor_slots():
    # Omarchy 4.6 numbers workspaces per monitor; a plain ID lands outside
    # the focused monitor's block and shows up as a trailing guest.
    for data, last in ((DATA, 8), ({**DATA, "machine_type": "omarchy"}, 7)):
        bindings = render("private_dot_config/hypr/bindings.lua.tmpl", data)
        assert f"for workspace = 1, {last} do" in bindings
        assert bindings.count("local workspaces = o.workspaces or {") == 1
        assert bindings.count("workspaces.focus(workspace))") == 1
        assert bindings.count("workspaces.move_window(workspace, false))") == 1
        assert "tostring(workspace)" not in bindings
        assert (
            "follow = false" in bindings
        )  # the pre-4.6 fallback still moves without following
    assert "natural_scroll = true" in render(
        "private_dot_config/hypr/input.lua.tmpl", {**DATA, "machine_type": "omarchy"}
    )


def test_recipes_select_native_architecture_and_essentials_only():
    # icaclient and zen are arm64-only recipes (x86_64 sources unverified/unpinned).
    expected_apps = {
        "arm64": {"pycharm", "rustdesk-bin", "icaclient", "zen"},
        "amd64": {"pycharm", "rustdesk-bin"},
    }
    for arch, native, suffix in [
        ("arm64", "aarch64", "-aarch64"),
        ("amd64", "x86_64", ""),
    ]:
        data = {**DATA, "chezmoi": {**DATA["chezmoi"], "arch": arch}}
        profile = json.loads(
            render("private_dot_config/omarchy-apps/recipes.json.tmpl", data)
        )
        assert profile["architecture"] == native
        assert {r["name"] for r in profile["apps"]} == expected_apps[arch]
        pycharm = next(r for r in profile["apps"] if r["name"] == "pycharm")
        assert f"pycharm-2026.2.3{suffix}.tar.gz" in pycharm["url"]
    packages = (
        (ROOT / "private_dot_config/omarchy-apps/repository.txt")
        .read_text()
        .splitlines()
    )
    assert {p for p in packages if p and not p.startswith("#")} == {
        "python",
        "curl",
        "git",
        "podman",
        "deskflow",
    }


def test_apply_hook_renders_as_a_script_only_for_try():
    path = "run_onchange_after_install-omarchy-apps.tmpl"
    script = render(path)
    assert script.startswith("#!/bin/bash\n")
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    assert not render(path, {**DATA, "machine_type": "omarchy"}).strip()
    assert "omarchy theme set catppuccin" in render(
        "run_onchange_after_apply-omarchy-theme.sh.tmpl"
    )
    routing = render("dot_local/bin/executable_omarchy-rustdesk-client-setup.tmpl")
    assert "omarchy pkg aur add" not in routing
    assert "omarchy-apps --install" in routing
    subprocess.run(["bash", "-n"], input=routing, text=True, check=True)


def load_installer():
    loader = importlib.machinery.SourceFileLoader(
        "omarchy_try_apps", str(ROOT / "dot_local/bin/executable_omarchy-apps")
    )
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


def test_current_guest_installer_does_not_require_legacy_kernel_holds(monkeypatch):
    module = load_installer()
    calls = []
    monkeypatch.setattr(module, "run", lambda command, **kwargs: calls.append(command))
    monkeypatch.setattr(module.platform, "machine", lambda: "aarch64")
    module.install_repository(["podman"])
    # Sync without --sysupgrade: Omarchy's pacman guard reserves upgrades for `omarchy update`.
    assert calls == [["sudo", "pacman", "-S", "--needed", "podman"]]


def test_community_build_keeps_its_scratch_only_after_failure(tmp_path, monkeypatch):
    module = load_installer()
    state, library = tmp_path / "state", tmp_path / "lib"
    state.mkdir()
    (library / "recipes" / "demo").mkdir(parents=True)
    monkeypatch.setattr(module, "STATE", state)
    monkeypatch.setattr(module, "LIB", library)

    def failing(fails):
        def run(command, **kwargs):
            if command[0] == "makepkg":
                (Path(kwargs["cwd"]) / "demo-1-1-aarch64.pkg.tar.zst").write_text(
                    "package"
                )
            done = subprocess.CompletedProcess(command, int(fails))
            if done.returncode:
                raise subprocess.CalledProcessError(done.returncode, command)
            return done

        return run

    monkeypatch.setattr(module, "run", failing(False))
    module.install_aur({"name": "demo", "recipe": "demo"})
    assert not list(state.iterdir())
    monkeypatch.setattr(module, "run", failing(True))
    with pytest.raises(subprocess.CalledProcessError):
        module.install_aur({"name": "demo", "recipe": "demo"})
    assert len(list(state.iterdir())) == 1


def test_release_checksum_failure_preserves_existing_command(tmp_path, monkeypatch):
    module = load_installer()
    monkeypatch.setattr(module, "LIB", tmp_path / "bundles")
    monkeypatch.setattr(module, "BIN", tmp_path / "bin")
    (tmp_path / "bin").mkdir()
    existing = tmp_path / "bin" / "pycharm"
    existing.write_text("existing application")

    def bad_download(recipe, directory):
        archive = directory / "release.download"
        archive.write_bytes(b"not the expected release")
        module.verify_digest(archive, recipe["sha256"])
        return archive

    monkeypatch.setattr(module, "download", bad_download)
    with pytest.raises(ValueError, match="checksum mismatch"):
        module.install_release(
            {
                "name": "pycharm",
                "command": "pycharm",
                "version": "test",
                "sha256": "0" * 64,
            }
        )
    assert existing.read_text() == "existing application"
    assert not list((tmp_path / "bundles").iterdir())


def test_native_share_picker_is_scoped_to_try_guest():
    picker = ROOT / "private_dot_config/hypr/xdph.conf"
    assert "custom_picker_binary = /usr/bin/hyprland-share-picker" in picker.read_text()
    for machine, os_name in [("omarchy", "linux"), ("mac-mini", "darwin")]:
        data = {
            **DATA,
            "machine_type": machine,
            "chezmoi": {**DATA["chezmoi"], "os": os_name},
        }
        assert (
            ".config/hypr/xdph.conf"
            not in chezmoi("managed", "--include", "files", data=data).splitlines()
        )


def test_espanso_is_an_explicit_guest_opt_in():
    # Unenrolled guests keep the exact ownership above; nothing contacts private Git.
    additions = {
        ".config/espanso/config/default.yml",
        ".config/systemd/user/espanso.service",
        ".config/systemd/user/graphical-session.target.wants/espanso.service",
        "start-espanso.sh",
        ".local/lib/omarchy-apps/recipes/espanso-wayland/PKGBUILD",
        ".local/lib/omarchy-apps/recipes/espanso-wayland/espanso-wayland.install",
    }
    enabled = chezmoi(
        "managed",
        "--include",
        "files,scripts,symlinks",
        data={**DATA, "espanso_enabled": True},
    )
    assert set(enabled.splitlines()) == TARGETS | additions
    config = render(
        "private_dot_config/espanso/config/default.yml.tmpl",
        {**DATA, "espanso_enabled": True},
    )
    assert "layout: fi\n" in config and "colemak" not in config
    start = render("run_after_start-espanso.sh.tmpl", {**DATA, "espanso_enabled": True})
    assert start.startswith("#!/bin/bash\n")
    subprocess.run(["bash", "-n"], input=start, text=True, check=True)


# CI trigger 202611-17: path-filtered test workflow must report on branch updates.

# CI trigger 202611-17b: re-run after 92 merge.

# CI trigger 20261117c

# CI nudge

# CI nudge

# CI nudge

# CI nudge

# CI trigger 20261118: path-filtered test run for blackarch fixes.

# CI trigger 20261118b: post-99 merge.

# CI trigger 20261118c.

# CI trigger 20261118d: omarchy-common herdr.

# CI trigger 20261118f.

# CI trigger 20261118h.

# CI trigger 20261118i.

# CI trigger 20261118j.

# CI trigger 20261118k.

# CI trigger 20261118l.

# CI trigger 20261118m.

# CI trigger 20261118r.

# CI trigger 20261118s.


def test_try_omarchy_uses_foot_only():
    source = "private_dot_config/xdg-terminals.list.tmpl"
    managed = managed_targets(DATA)
    assert "foot.desktop" in render(source)
    assert "kitty.desktop" not in render(source)
    assert not any("kitty" in target for target in managed), sorted(managed)
    assert ".config/foot/foot.ini" in managed
    bare_metal = DATA | {"machine_type": "omarchy"}
    assert "kitty.desktop" in render(source, bare_metal)
