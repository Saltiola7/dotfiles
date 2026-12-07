"""Neorg notes setup on mbp-omarchy: launcher, keybind, Neovim module and scope.

The setup lived only on the host before 2026-12-06. These tests keep it
managed on mbp-omarchy and nowhere else: the repository's own Neovim
configuration ships to other machine types and must not load this plugin.
"""
import json
import os
import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BINDING_REL = "private_dot_config/hypr/bindings.lua.tmpl"
LAUNCHER_REL = "dot_local/bin/executable_omarchy-notes"
MODULE = ("init.lua", "workspace.lua", "outline.lua", "graph.lua",
          "graph.py", "graph.js", "graph.html", "graph.css")
SOURCES = ["private_dot_config/nvim/lua/plugins/omarchy-notes.lua",
           *("private_dot_config/nvim/lua/omarchy_notes/" + name for name in MODULE)]
TARGETS = {".config/nvim/lua/plugins/omarchy-notes.lua",
           *(".config/nvim/lua/omarchy_notes/" + name for name in MODULE),
           ".local/bin/omarchy-notes"}
BIND = 'replace("SUPER + SHIFT + O", "Neorg notes", "omarchy-notes")'
CHEZMOI = {"os": "linux", "arch": "arm64", "homeDir": "/home/test"}
MBP = {"machine_type": "omarchy", "chezmoi": {**CHEZMOI, "hostname": "mbp-omarchy-tis"}}
OTHERS = (
    {"machine_type": "omarchy", "chezmoi": {**CHEZMOI, "hostname": "desk-tis"}},
    {"machine_type": "omarchy-try", "chezmoi": {**CHEZMOI, "hostname": "try-tis"}},
)


def chezmoi(*args, data, text=None):
    return subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data), *args],
        input=text, capture_output=True, text=True, check=True,
    ).stdout


def managed(data):
    return set(chezmoi("managed", "--include", "files,scripts,symlinks", data=data).splitlines())


def render(path, data):
    return chezmoi("execute-template", data=data, text=(ROOT / path).read_text())


def test_notes_setup_is_managed_on_mbp_and_nowhere_else():
    assert TARGETS <= managed(MBP)
    for data in OTHERS:
        assert not TARGETS & managed(data), data


def nvim_targets_of_tracked_sources():
    listed = subprocess.run(["git", "-C", str(ROOT), "ls-files", "private_dot_config/nvim"],
                            capture_output=True, text=True, check=True).stdout.split()
    targets = set()
    for source in listed:
        parts = [part[:-5] if part.endswith(".tmpl") else part
                 for part in source.removeprefix("private_dot_config/nvim/").split("/")]
        targets.add(".config/nvim/" + "/".join("." + part[4:] if part.startswith("dot_") else part
                                               for part in parts))
    return targets


def test_remote_workspace_still_receives_every_other_neovim_file():
    # chezmoi gives every ! pattern priority, so the remote profile re-includes
    # the nvim tree level by level. A new plugin spec must be listed there.
    remote = {"machine_type": "remote-workspace", "chezmoi": {**CHEZMOI, "arch": "x86_64", "hostname": "x"}}
    received = {target for target in managed(remote) if target.startswith(".config/nvim/")}
    assert received == nvim_targets_of_tracked_sources() - TARGETS


def test_notes_bind_replaces_obsidian_on_mbp_only():
    assert BIND in render(BINDING_REL, MBP)
    for data in OTHERS:
        assert BIND not in render(BINDING_REL, data)


def test_notes_launcher_opens_one_dedicated_notes_window():
    script = (ROOT / LAUNCHER_REL).read_text()
    assert script.startswith("#!/usr/bin/env bash\n")
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    assert "kitty --class omarchy-neorg-notes --title 'Neorg Notes' nvim +NotesHome" in script
    assert subprocess.run(["git", "-C", str(ROOT), "ls-files", "-s", "--", LAUNCHER_REL], capture_output=True,
                         text=True, check=True).stdout.split()[0] == "100755"  # a checkout applies the umask


def test_neovim_module_compiles_without_running():
    # loadfile only compiles; nothing from the notes module is executed here.
    lua = shutil.which("lua")
    if not lua:
        pytest.skip("needs a Lua interpreter")
    compile_only = "local chunk, err = loadfile(os.getenv('NOTES_LUA_FILE')); if not chunk then error(err) end"
    for source in SOURCES:
        if source.endswith(".lua"):
            subprocess.run([lua, "-e", compile_only], env={**os.environ, "NOTES_LUA_FILE": str(ROOT / source)},
                           capture_output=True, text=True, check=True, timeout=20)
    spec = (ROOT / SOURCES[0]).read_text()
    assert 'config = function()\n      require("omarchy_notes").setup()' in spec
