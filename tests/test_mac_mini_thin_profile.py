"""The thin macOS host deploys an explicit allowlist and nothing else."""

import json
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
DATA = {
    "machine_type": "mac-mini-thin",
    "name": "Test User",
    "email": "test@example.com",
    "atuin_sync_address": "https://api.atuin.sh",
    "blackarch_enabled": False,
    "chezmoi": {
        "os": "darwin",
        "arch": "arm64",
        "homeDir": "/Users/test",
        "hostname": "test",
    },
}
TARGETS = {
    ".bash_profile",
    ".bashrc",
    ".common_profile",
    ".profile",
    ".zshenv",
    ".zprofile",
    ".zshrc",
    ".gitconfig",
    ".gitignore_global",
    ".editorconfig",
    ".hushlogin",
    ".tmux.conf",
    ".config/atuin/config.toml",
    ".config/direnv/direnv.toml",
    ".config/kitty/kitty-query.py",
    ".config/kitty/kitty.conf",
    ".config/kitty/load-snapshot.py",
    ".config/kitty/quick-access-terminal.conf",
    ".config/kitty/mocha.conf",
    ".config/kitty/save-workspace.py",
    ".config/omniwm/init.luau",
    ".config/omniwm/settings.luau",
    ".config/starship.toml",
    ".config/yazi/package.toml",
    ".config/yazi/theme.toml",
    ".local/bin/kitty-workspace",
    "Brewfile",
    "brew-bundle.sh",
    "configure-menu-bar.sh",
    "create-kitty-socket-dir.sh",
    "install-kitty-terminfo.sh",
    "install-oh-my-zsh.sh",
}
HELD_FOR_OTHER_PROFILES = {
    ".ssh/config",
    ".ssh/id_rsa.age",
    ".databrickscfg",
    ".config/nvim/init.lua",
    ".config/karabiner/karabiner.json",
    ".config/samba/shares.json",
    ".config/homelab/targets.json",
    ".config/gh/config.yml",
    ".config/systemd/user/espanso.service",
    "Library/LaunchAgents/dev.dotfiles.smb-reconnect.plist",
    "Library/LaunchAgents/dev.dotfiles.synergy-login.plist",
    "Library/LaunchAgents/dev.dotfiles.deskflow-server.plist",
    "Library/LaunchAgents/dev.dotfiles.runtime-state.plist",
    "setup-tailscale.sh",
    "load-smb-reconnect.sh",
    "load-synergy-launchagents.sh",
    "load-deskflow-server.sh",
    "install-uv.sh",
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


def test_thin_host_owns_exactly_the_allowlist():
    assert managed_targets(DATA) == TARGETS


def test_thin_host_leaves_roles_and_credentials_to_other_profiles():
    assert managed_targets(DATA).isdisjoint(HELD_FOR_OTHER_PROFILES)


def test_shell_prerequisites_are_installed_because_zshrc_loads_them_unguarded():
    zshrc = render("dot_zshrc.tmpl")
    assert "source $ZSH/oh-my-zsh.sh" in zshrc
    assert 'eval "$(direnv hook zsh)"' in zshrc

    brewfile = render("Brewfile.tmpl")
    for required in (
        'brew "direnv"',
        'brew "git-lfs"',
        'cask "kitty"',
        'cask "font-monofur-nerd-font"',
        'cask "omniwm"',
        'brew "herdr"',
        'cask "herdr-app"',
        'cask "obsidian"',
        'cask "spotify"',
        'brew "lima"',
        'brew "podman"',
        'cask "1password"',
        'cask "1password-cli"',
    ):
        assert required in brewfile
    for absent in ("tailscale", "rustdesk", "mullvad", "mas ", "synergy", "deskflow"):
        assert absent not in brewfile
    # Homebrew has no oh-my-zsh cask; the installer script clones it instead.
    assert 'cask "oh-my-zsh"' not in brewfile

    installer = "run_onchange_before_install-oh-my-zsh.sh.tmpl"
    assert "git clone --depth=1 https://github.com/ohmyzsh/ohmyzsh.git" in render(installer)
    other_host = DATA | {"machine_type": "macbook"}
    assert render(installer, other_host).strip() == ""


def test_brew_bundle_hook_embeds_the_brewfile_for_first_applies():
    hook = render("run_onchange_before_brew-bundle.sh.tmpl")
    assert "<<'BREWFILE'" in hook
    assert 'brew bundle --file="$bundle"' in hook
    embedded = hook.split("<<'BREWFILE'")[1].split("\nBREWFILE")[0]
    assert 'cask "omniwm"' in embedded
    assert 'brew "git-lfs"' in embedded


def test_allowlist_does_not_change_existing_mac_profiles():
    macbook = DATA | {"machine_type": "macbook"}
    assert ".ssh/config" in managed_targets(macbook)
    assert ".config/omniwm/init.luau" not in managed_targets(macbook)
    assert ".ssh/config" not in managed_targets(DATA)
