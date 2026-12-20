"""OmniWM contract: the AeroSpace chords that were kept, plus the Hyprland chords AeroSpace lacked."""
import json
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).parents[1]
INIT = ROOT / "private_dot_config/omniwm/init.luau"
SETTINGS = ROOT / "private_dot_config/omniwm/settings.luau"
STARTUP_HOOK = ROOT / "run_onchange_after_configure-menu-bar.sh"

NEIO = {"N": "left", "E": "down", "I": "up", "O": "right"}
ARROWS = {"Left Arrow": "left", "Down Arrow": "down", "Up Arrow": "up", "Right Arrow": "right"}
SHORTCUTS = {
    **{f"Option+{key}": f'wm.cmd.focus("{direction}")' for key, direction in NEIO.items()},
    **{f"Option+Shift+{key}": f'wm.cmd.moveColumn("{direction}")' for key, direction in NEIO.items()},
    **{f"Control+Option+Shift+{key}": f'wm.cmd.move("{direction}")' for key, direction in NEIO.items()},
    **{f"Control+Option+Shift+{key}": f'wm.cmd.moveColumn("{direction}")' for key, direction in ARROWS.items()},
    **{f"Control+Option+Shift+{number}": f"wm.cmd.switchWorkspace({number})" for number in range(1, 8)},
    **{f"Control+Option+Shift+Command+{number}": f"wm.cmd.moveToWorkspace({number})" for number in range(1, 8)},
    "Option+Tab": 'wm.cmd.switchWorkspace("back-and-forth")',
    "Option+Shift+R": "wm.cmd.balanceSizes()",
    "Control+Command+T": "wm.cmd.toggleFocusedWindowFloating()",
}
# Shortcut -> action is a function: rotate every Dwindle split; move the workspace to the next display.
FUNCTION_SHORTCUTS = {"Control+Option+Shift+Period", "Option+Shift+Tab"}
# The only shortcuts assigned in settings.luau: features AeroSpace never had.
SETTINGS_SHORTCUTS = {
    "openCommandPalette": "Control+Option+Space",
    "toggleOverview": "Control+Option+O",
    # OmniWM keeps its own undo and redo chords when they are omitted.
    "undo": "Unassigned",
    "redo": "Unassigned",
}
FLOATING = ('bundleId = "com.citrix.receiver.icaviewer.mac"', 'appNameSubstring = "Try Omarchy"')
OMNIWM = {".config/omniwm/init.luau", ".config/omniwm/settings.luau"}
# Managed only on the macOS mac-mini role: the OmniWM files and the menu-bar hook.
MAC_MINI_ONLY = OMNIWM | {"configure-menu-bar.sh"}


def data(machine_type, os_name):
    return {
        "machine_type": machine_type,
        "name": "Test User",
        "email": "test@example.com",
        "atuin_sync_address": "https://api.atuin.sh",
        "chezmoi": {"os": os_name, "arch": "arm64", "homeDir": "/home/test", "hostname": "test"},
    }


def chezmoi(*args, data):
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
            *args,
        ],
        capture_output=True,
        text=True,
        check=True,
    ).stdout


def test_init_shortcuts_are_exactly_the_reconciled_keymap():
    rows = re.findall(r'\{ chord = "([^"]+)", action = ([^,]+), label = "[^"]*" \}', INIT.read_text())
    assert dict(rows) == SHORTCUTS


def test_function_shortcuts_are_exactly_the_reconciled_keymap():
    source = INIT.read_text()
    chords = set(re.findall(r'wm\.keymap\.set\("([^"]+)", function', source))
    assert chords == FUNCTION_SHORTCUTS
    # Rotation needs the workspace's window details to name what blocks it.
    rotate = source.split('"Control+Option+Shift+Period"', 1)[1].split("end, { reads", 1)[1]
    assert '"workspaceWindows"' in rotate and '"details"' in rotate


def test_settings_assign_only_the_new_feature_shortcuts():
    rows = re.findall(r'\{ binding = "([^"]+)", id = "([^"]+)" \}', SETTINGS.read_text())
    assert {identifier: binding for binding, identifier in rows} == SETTINGS_SHORTCUTS


def test_fullscreen_apps_float_and_the_bar_hides():
    settings = SETTINGS.read_text()
    assert "hideInNativeFullscreen = true" in settings
    for matcher in FLOATING:
        rule = settings.split(matcher, 1)[1].split("},", 1)[0]
        assert 'layout = "float"' in rule


def test_seven_dwindle_workspaces_live_on_the_main_display():
    block = SETTINGS.read_text().split("workspaces = {", 1)[1]
    rows = re.findall(
        r'\{ id = "[^"]+", layoutType = "([^"]+)", monitorAssignment = \{ type = "([^"]+)" \}, name = "([^"]+)" \}',
        block,
    )
    assert rows == [("dwindle", "main", str(number)) for number in range(1, 8)]


def test_hover_focus_ipc_and_desk_look():
    settings = SETTINGS.read_text()
    for fragment in (
        "followsMouse = true",
        "raiseOnMouseFocus = false",
        "ipcEnabled = true",
        'defaultLayoutType = "dwindle"',
        "fullscreenUsesOuterGaps = true",
        "size = 5",
        "width = 5",
        "blue = 247 / 255",
        "green = 166 / 255",
        "red = 203 / 255",
    ):
        assert fragment in settings


def test_keymap_reference_lists_every_shortcut():
    keymap = (ROOT / "docs/keymap.md").read_text()
    for chord in (
        "Option+N/E/I/O",
        "Option+Shift+N/E/I/O",
        "Meh+arrows",
        "Ctrl+Option+Shift+N/E/I/O",
        "Ctrl+Option+Shift+1-7",
        "Ctrl+Option+Shift+Cmd+1-7",
        "Option+Tab",
        "Option+Shift+Tab",
        "Ctrl+Option+Shift+.",
        "Option+Shift+R",
        "Ctrl+Cmd+T",
        "Ctrl+Option+Space",
        "Ctrl+Option+O",
    ):
        assert chord in keymap, chord
    assert "AeroSpace - Main Mode" not in keymap
    assert "SketchyBar Click Actions" not in keymap


def test_omniwm_and_its_hook_are_managed_only_on_the_mac_mini():
    roles = (("mac-mini", "darwin"), ("macbook", "darwin"), ("omarchy", "linux"), ("omarchy-try", "linux"))
    for machine_type, os_name in roles:
        managed = set(chezmoi("managed", "--include", "files,scripts,symlinks", data=data(machine_type, os_name)).splitlines())
        expected = MAC_MINI_ONLY if (machine_type, os_name) == ("mac-mini", "darwin") else set()
        assert managed & MAC_MINI_ONLY == expected, (machine_type, os_name)
        assert ".aerospace.toml" not in managed


def test_menu_bar_hook_keeps_the_verified_preferences():
    script = STARTUP_HOOK.read_text()
    subprocess.run(["sh", "-n"], input=script, text=True, check=True)
    assert "defaults write NSGlobalDomain _HIHideMenuBar -bool true" in script
    assert "defaults write NSGlobalDomain AppleMenuBarVisibleInFullscreen -bool false" in script
    assert "defaults delete NSGlobalDomain _HIHideMenuBar" not in script
    assert "sketchybar" not in script.lower()
