"""MBP built-in keyboard: XKB keymap, keyd layers, fn policy and trackpad DWT.

Contract tests against docs/specs/mbp_keyboard_layout/README.md: direct ä/ö,
AltGr punctuation cluster, duplicate-z fix, keyd tap/hold layers scoped to the
built-in keyboard, Touch Bar fn policy, zero drift on other machines, and the
resolver that keeps keyd's [ids] entry on the built-in keyboard across kernel
updates (MKL-003).
"""
import os
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).parents[1]
KEYMAP_REL = "private_dot_config/xkb/keymap/tis.xkb"
SCRIPT_REL = "run_always_mbp-keyboard-layers.sh.tmpl"
INPUT_REL = "private_dot_config/hypr/input.lua.tmpl"

CHEZMOI = {"os": "linux", "arch": "arm64", "homeDir": "/home/test"}
MBP = {"machine_type": "omarchy", "chezmoi": {**CHEZMOI, "hostname": "mbp-omarchy-tis"}}
DESK = {"machine_type": "omarchy", "chezmoi": {**CHEZMOI, "hostname": "desk-tis"}}
TRY = {"machine_type": "omarchy-try", "chezmoi": {**CHEZMOI, "hostname": "try-tis"}}


def chezmoi(*args, data=None, text=None):
    import json
    return subprocess.run(
        ["chezmoi", "-S", str(ROOT), "--config", "/dev/null", "--config-format", "toml",
         "--override-data", json.dumps(data or MBP), *args], input=text,
        capture_output=True, text=True, check=True,
    ).stdout


def render(path, data=None):
    return chezmoi("execute-template", data=data, text=(ROOT / path).read_text())


def keyd_conf():
    script = render(SCRIPT_REL)
    block = re.search(r"<< 'KEYD'\n(.*?)\nKEYD\n", script, re.S)
    assert block, "keyd heredoc missing from run script"
    return block.group(1)


# --- Template contract ------------------------------------------------------


def test_mbp_devices_load_custom_keymap_and_drop_group_switching():
    lua = render(INPUT_REL, MBP)
    assert lua.count('kb_file = "/home/test/.config/xkb/keymap/tis.xkb"') == 3
    for name in ("at-translated-set-2-keyboard", "apple-spi-keyboard",
                 "keyd virtual keyboard"):
        assert f'name = "{name}"' in lua
    # Single-group layout: no Finnish group switch, no shared us,fi pair.
    for gone in ("grp:ralt_switch", "us,fi", "colemak_dh_ortho"):
        assert gone not in lua, gone
    # Chord binds must still resolve through the global config.
    assert "resolve_binds_by_sym = true" in lua


def test_other_machines_keep_today_s_layout():
    desk = render(INPUT_REL, DESK)
    assert "kb_file" not in desk
    assert 'kb_layout = "us,fi"' in desk
    assert 'kb_options = "grp:ralt_switch"' in desk
    assert 'kb_variant = "colemak_dh_ortho,' in desk
    # Non-mbp machines keep today's template untouched (both legacy entries).
    guest = render(INPUT_REL, TRY)
    assert "kb_file" not in guest
    assert 'kb_layout = "fi"' in guest


# --- Keymap contract --------------------------------------------------------


def test_keymap_inherits_colemak_dh_ortho_and_binds_altgr():
    keymap = (ROOT / KEYMAP_REL).read_text()
    assert 'include "pc+us(colemak_dh_ortho)+inet(evdev)+level3(ralt_switch)"' in keymap
    overrides = {
        "AD11": ["adiaeresis", "Adiaeresis", "bracketleft"],
        "AC11": ["odiaeresis", "Odiaeresis", "apostrophe"],
        # The quote key: " on tap, ' on hold through the keyd backslash timeout.
        "BKSL": ["quotedbl", "apostrophe", "bar"],
        "TLDE": ["bar", "asciitilde"],
        "LSGT": ["grave", "backslash"],
        "AE07": ["7", "ampersand", "braceleft"],
        "AE08": ["8", "asterisk", "bracketleft"],
        "AE09": ["9", "parenleft", "bracketright"],
        "AE10": ["0", "parenright", "braceright"],
    }
    for code, symbols in overrides.items():
        block = re.search(rf"key <{code}> \{{([^}}]*)\}}", keymap)
        assert block, f"<{code}> override missing"
        for symbol in symbols:
            assert re.search(rf"\b{symbol}\b", block.group(1)), (code, symbol)
    # Invariants: one z source only (LSGT must not repeat it), no å anywhere.
    lsgt = re.search(r"key <LSGT> \{([^}]*)\}", keymap).group(1)
    assert not re.search(r"\bz\b", lsgt)
    assert "aring" not in keymap


# --- keyd contract ----------------------------------------------------------


def test_keyd_layers_match_spec_table():
    conf = keyd_conf()
    # The installer pins no ID: [ids] is empty until the resolver writes the
    # keyboard's current full ID, and no partial or wildcard selector exists.
    assert conf.split("[ids]\n", 1)[1].split("\n[", 1)[0].strip() == ""
    assert not re.search(r"^[0-9a-f]{4}:", conf, re.M)
    assert "capslock = layer(hyper)" in conf
    assert "space = overloadt(meh, space, 200)" in conf
    assert "rightmeta = layer(arrows)" in conf
    # fn = fn keeps KEY_FN flowing to tiny-dfr through the virtual keyboard.
    assert "fn = fn" in conf
    # Tap/hold symbol keys: hold emits shift+key resolved through the keymap.
    assert "slash = timeout(slash, 200, S-slash)" in conf        # / tap, ? hold
    assert "grave = timeout(grave, 200, S-grave)" in conf        # | tap, ~ hold
    assert "102nd = timeout(102nd, 200, macro(102nd 102nd 102nd))" in conf  # ` tap, ``` hold
    assert "backslash = timeout(backslash, 200, S-backslash)" in conf  # " tap, ' hold
    assert "comma = timeout(comma, 200, S-comma)" in conf        # , tap, < hold
    assert "dot = timeout(dot, 200, S-dot)" in conf              # . tap, > hold
    assert "[shift]" not in conf  # Shift+/ tap already gives ? via the keymap
    assert "[hyper:C-M-A-S]" in conf  # Ctrl+Super+Alt+Shift
    assert "[meh:C-A-S]" in conf      # Ctrl+Alt+Shift
    arrows = re.search(r"\[arrows\]\n((?:[^\[]\n?)*)(?:\n|$)", conf).group(1)
    for binding in ("j = left", "k = down", "l = up", "; = right"):
        assert binding in arrows


def test_run_script_installs_keyd_and_persists_fn_policy():
    script = render(SCRIPT_REL)
    assert script.startswith("#!/bin/bash\n")
    subprocess.run(["bash", "-n"], input=script, text=True, check=True)
    subprocess.run(["bash", "-n"], input=resolver_script(), text=True, check=True)
    assert "pacman -S --needed --noconfirm keyd" in script
    assert "/etc/keyd/mbp.conf" in script
    assert "systemctl enable --now keyd" in script
    # A kernel update changes keyd's ID for the built-in keyboard, so nothing
    # pins a literal: a resolver writes the current full ID on apply and at
    # device arrival, and keyd is reloaded only when that selector changes.
    assert "/usr/local/bin/keyd-mbp-keyboard-identity" in script
    assert "/etc/udev/rules.d/70-keyd-mbp-keyboard-identity.rules" in script
    assert 'ENV{ID_INPUT_KEYBOARD}=="1", TAG+="systemd", ENV{SYSTEMD_WANTS}+="keyd-mbp-keyboard-identity.service"' in script
    assert "/etc/systemd/system/keyd-mbp-keyboard-identity.service" in script
    assert "ExecStart=/usr/local/bin/keyd-mbp-keyboard-identity ensure" in script
    assert "keyd-mbp-keyboard-identity ensure --bindings" in script
    assert "sudo systemctl restart keyd\n" not in script
    assert "05ac:0341:89b7fedc" not in script
    # keyd re-emits KEY_FN (464) as its internal keycode 254 on the virtual
    # keyboard; a tiny bridge daemon re-emits it as real KEY_FN for tiny-dfr.
    assert "keyd-fn-bridge" in script
    assert "KEYD_FN = 254" in script
    assert "UI_DEV_SETUP = 0x405C5503" in script
    assert "keyd-fn-bridge.service" in script
    assert 'rm -f /etc/udev/rules.d/90-keyd-virtual-fn.rules' in script
    assert "options hid_apple fnmode=3" in script
    # tiny-dfr owns the rendered strip; MediaLayerDefault=true = media keys
    # by default, F1-F12 while fn is held (fnmode only picks keycodes).
    assert 'MediaLayerDefault = true' in script
    assert 'systemctl restart tiny-dfr' in script
    assert "/sys/module/hid_apple/parameters/fnmode" in script


QUIRK = (
    b"[MacBook remapped keyboard]\n"
    b"MatchUdevType=keyboard\n"
    b"MatchName=keyd virtual keyboard\n"
    b"AttrKeyboardIntegration=internal\n"
)


def apply_libinput_section(path):
    # Run the rendered installer body on a temporary overrides file, without sudo.
    if sys.platform != "linux" and not shutil.which("flock"):
        pytest.skip("MBP Linux installer uses util-linux flock")
    body = re.search(
        r"sudo sh -s -- /etc/libinput/local-overrides\.quirks <<'LIBINPUT'\n(.*?)\nLIBINPUT\n",
        render(SCRIPT_REL), re.S,
    )
    assert body, "missing MBP libinput installer"
    return subprocess.run(["sh", "-s", "--", str(path)], input=body[1], text=True,
                          capture_output=True)


@pytest.mark.parametrize("prior", [None, b"", b"# Other device\n[Other]\nMatchName=other"])
def test_trackpad_rule_installs_once_and_preserves_other_rules(tmp_path, prior):
    path = tmp_path / "libinput" / "local-overrides.quirks"
    if prior is not None:
        path.parent.mkdir()
        path.write_bytes(prior)
    apply_libinput_section(path).check_returncode()
    expected = ((prior + b"\n") if prior else b"") + QUIRK
    assert path.read_bytes() == expected
    mtime = path.stat().st_mtime_ns
    apply_libinput_section(path).check_returncode()
    assert path.read_bytes() == expected
    assert path.stat().st_mtime_ns == mtime


@pytest.mark.parametrize("existing", [
    QUIRK,
    b"[MacBook remapped keyboard]\n# local note\nAttrKeyboardIntegration=internal\n"
    b"MatchName=keyd virtual keyboard\nMatchUdevType=keyboard\n",
])
def test_adopts_manual_trackpad_rule_between_unrelated_sections(tmp_path, existing):
    path = tmp_path / "local-overrides.quirks"
    original = b"# keep this comment\n" + existing + b"\n[Other]\nMatchName=other\n"
    path.write_bytes(original)
    path.chmod(0o640)
    before = path.stat()
    apply_libinput_section(path).check_returncode()
    assert path.read_bytes() == original
    assert (path.stat().st_mtime_ns, path.stat().st_mode) == (before.st_mtime_ns, before.st_mode)


@pytest.mark.parametrize("conflict", [QUIRK.replace(b"=internal", b"=external"), QUIRK + QUIRK])
def test_conflicting_or_duplicate_owned_sections_are_left_for_the_operator(tmp_path, conflict):
    path = tmp_path / "local-overrides.quirks"
    path.write_bytes(conflict)
    result = apply_libinput_section(path)
    assert result.returncode != 0 and "MacBook remapped keyboard" in result.stderr
    assert path.read_bytes() == conflict


def test_run_script_noops_off_mbp():
    for data in (DESK, TRY, {**MBP, "machine_type": "omarchy-try"}):
        script = render(SCRIPT_REL, data)
        assert script.strip().splitlines()[-1] == "exit 0"
        assert "pacman" not in script
        assert "/etc/keyd" not in script
        assert "/etc/libinput" not in script
        assert "/etc/udev" not in script
        assert "/etc/systemd" not in script
        assert "/usr/local/bin" not in script
        assert "fnmode" not in script


# --- chezmoi managed-set contract -------------------------------------------


def test_artifacts_scoped_to_mbp_in_managed_set():
    mbp = set(chezmoi("managed", "--include", "files,scripts,symlinks").splitlines())
    assert ".config/xkb/keymap/tis.xkb" in mbp
    assert "always_mbp-keyboard-layers.sh" in mbp
    for data in (DESK, TRY):
        other = set(chezmoi("managed", "--include", "files,scripts,symlinks", data=data).splitlines())
        assert ".config/xkb/keymap/tis.xkb" not in other
        assert "always_mbp-keyboard-layers.sh" not in other
        assert ".config/hypr/input.lua" in other


# --- keyd identity resolver (MKL-003) ----------------------------------------


def resolver_script():
    body = re.search(r"<< 'RESOLVER'\n(.*?)\nRESOLVER\n", render(SCRIPT_REL), re.S)
    assert body, "resolver heredoc missing from run script"
    return body[1]


def added(uid, name, event):
    return f"device added: {uid} {name} (/dev/input/{event})"


FAKE_TOOLS = {
    # udevadm info --query=property --name=/dev/input/eventN
    "udevadm": r"""#!/bin/bash
[ "$1 $2" = "info --query=property" ] || exit 2
node=${3#--name=}
echo "DEVNAME=$node"
cat "$KEYD_LAB/udev/${node##*/}.props"
""",
    "keyd": r"""#!/bin/bash
echo "keyd $1" >> "$KEYD_LAB/calls"
case "$1" in
    monitor)
        cat "$KEYD_LAB/monitor.lines"
        [ ! -e "$KEYD_LAB/monitor.linger" ] || sleep 5
        ;;
    check) grep -q '^\[ids\]' "$2" && [ ! -e "$KEYD_LAB/check.rejects" ] || exit 1 ;;
    reload) [ ! -e "$KEYD_LAB/reload.fails" ] || exit 1 ;;
    *) exit 2 ;;
esac
""",
    "systemctl": r"""#!/bin/bash
echo "systemctl $1" >> "$KEYD_LAB/calls"
[ "$1 $2 $3" = "is-active --quiet keyd" ] || exit 2
[ -e "$KEYD_LAB/keyd.active" ]
""",
}

# The two reviewed baselines of /etc/keyd/mbp.conf, each with the stale ID a
# kernel update left behind. Bindings match the managed template; comments differ.
DEPLOYED = """\
# mbp built-in keyboard tap/hold layers; deployed by chezmoi (MKL-001).
# External keyboards (ZSA over USB) never match [ids] and stay untouched.
# ids are PREFIX matches (no globs): the :89b7fedc uid pins the keyboard node.
[ids]
05ac:0341:89b7fedc

[main]
capslock = layer(hyper)
space = overloadt(meh, space, 200)
rightmeta = layer(arrows)
# Explicit KEY_FN passthrough for tiny-dfr.
fn = fn
slash = timeout(slash, 200, S-slash)                          # / tap, ? hold
grave = timeout(grave, 200, S-grave)                          # | tap, ~ hold
102nd = timeout(102nd, 200, macro(102nd 102nd 102nd))         # ` tap, ``` hold
backslash = timeout(backslash, 200, S-backslash)              # " tap, ' hold
comma = timeout(comma, 200, S-comma)                          # , tap, < hold
dot = timeout(dot, 200, S-dot)                                # . tap, > hold

[hyper:C-M-A-S]

[meh:C-A-S]

[arrows]
j = left
k = down
l = up
; = right
"""

# merged main's installer output (MKL-001): no fn passthrough, no quote timeout.
MERGED_MAIN = DEPLOYED.replace("# Explicit KEY_FN passthrough for tiny-dfr.\nfn = fn\n", "").replace(
    'backslash = timeout(backslash, 200, S-backslash)              # " tap, \' hold\n', "")

CURRENT = "05ac:0341:dac4f95d"
UNSAFE_SELECTORS = ["*", "05ac:0341", "k:05ac:0341", "05ac:0341:89b7fedc\n05ac:0341:dac4f95d"]


class Lab:
    """Fake /sys/class/input plus keyd, udevadm and systemctl stand-ins."""

    def __init__(self, root, script):
        self.root = root
        self.conf = root / "etc" / "keyd" / "mbp.conf"
        self.conf.parent.mkdir(parents=True)
        self.log = root / "calls"
        tools = root / "bin"
        tools.mkdir()
        for name, body in FAKE_TOOLS.items():
            path = tools / name
            path.write_text(body)
            path.chmod(0o755)
        (root / "resolver").write_text(script)

    def node(self, event, name, vendor="05ac", product="0341", bus="spi", keyboard=True):
        device = self.root / "sys" / event / "device"
        (device / "id").mkdir(parents=True)
        (device / "name").write_text(name + "\n")
        for key, value in (("vendor", vendor), ("product", product), ("bustype", "001c")):
            (device / "id" / key).write_text(value + "\n")
        flags = ["ID_INPUT=1", "ID_SERIAL=noserial"] + (["ID_INPUT_KEYBOARD=1"] if keyboard else [])
        (self.root / "udev").mkdir(exist_ok=True)
        (self.root / "udev" / f"{event}.props").write_text(f"ID_BUS={bus}\n" + "\n".join(flags) + "\n")

    def monitor(self, *lines, linger=False):
        (self.root / "monitor.lines").write_text("".join(line + "\n" for line in lines))
        if linger:
            (self.root / "monitor.linger").touch()

    def flag(self, name):
        (self.root / name).touch()

    def run(self, *args):
        # The lock directory does not exist yet, as at early boot before tmpfiles.
        return subprocess.run(
            ["bash", str(self.root / "resolver"), *args, "--conf", str(self.conf),
             "--sysfs", str(self.root / "sys"), "--lock", str(self.root / "run" / "lock" / "identity.lock"),
             "--monitor-timeout", "0.5"],
            env={**os.environ, "KEYD_LAB": str(self.root),
                 "PATH": f"{self.root / 'bin'}{os.pathsep}{os.environ.get('PATH', '')}"},
            capture_output=True, text=True,
        )

    def calls(self):
        return self.log.read_text().splitlines() if self.log.exists() else []


@pytest.fixture
def lab(tmp_path):
    if sys.platform != "linux" and not shutil.which("flock"):
        pytest.skip("resolver uses util-linux flock and GNU timeout")
    return Lab(tmp_path, resolver_script())


def standard_devices(lab, keyboard="event1", uid="dac4f95d"):
    """The mbp's SPI nodes, its Touch Bar and the usual virtual and USB keyboards."""
    lab.node("event0", "Apple USB-C DisplayPort HDMI/DP", keyboard=False)
    lab.node(keyboard, "Apple SPI Keyboard")
    lab.node("event2", "Apple SPI Trackpad Force Click", keyboard=False)
    lab.node("event3", "Apple SPI Trackpad", keyboard=False)
    lab.node("event4", "MacBookPro17,1 Touch Bar", vendor="0000", product="0000", keyboard=False)
    lab.node("event6", "keyd virtual keyboard", vendor="0fac", product="0ade", bus="usb")
    lab.node("event9", "ZSA Moonlander", vendor="3297", product="1969", bus="usb")
    lab.monitor(
        added(f"05ac:0341:{uid}", "Apple SPI Keyboard", keyboard),
        added("05ac:0341:ce89825d", "Apple SPI Trackpad Force Click", "event2"),
        added("05ac:0341:0dd00711", "Apple SPI Trackpad", "event3"),
        added("0000:0000:2f6d020d", "MacBookPro17,1 Touch Bar", "event4"),
        added("0fac:0ade:22222222", "keyd virtual keyboard", "event6"),
        added("3297:1969:33333333", "ZSA Moonlander", "event9"),
    )
    lab.flag("keyd.active")


def selector_of(text):
    return text.split("[ids]\n", 1)[1].split("\n[", 1)[0].strip()


def managed(selector=CURRENT):
    """The installer's template as written to disk, with the given selector."""
    body = keyd_conf().replace("[ids]\n", f"[ids]\n{selector}\n") if selector else keyd_conf()
    return body + "\n"


@pytest.fixture
def installer(lab):
    """The installer's ensure call: managed template plus merged main as legacy."""
    standard_devices(lab)
    template = lab.root / "template"
    template.write_text(keyd_conf())
    legacy = lab.root / "legacy"
    legacy.write_text("".join(line for line in keyd_conf().splitlines(True)
                              if not line.startswith(("fn = fn", "backslash = timeout"))))
    return ["--bindings", str(template), "--legacy", str(legacy)]


@pytest.mark.parametrize("event,uid", [
    ("event1", "89b7fedc"),   # the ID merged main pinned
    ("event1", "dac4f95d"),   # the ID kernel 7.3.0 produced
    ("event7", "1a2b3c4d"),   # an unseen suffix on a renumbered node
])
def test_lookup_joins_the_one_keyboard_node_to_keyds_current_full_id(lab, event, uid):
    standard_devices(lab, keyboard=event, uid=uid)
    result = lab.run("lookup")
    assert (result.returncode, result.stdout.strip()) == (0, f"05ac:0341:{uid}")
    assert lab.calls() == ["keyd monitor"]


@pytest.mark.parametrize("case,reason", [
    ("trackpads_only", "no Apple SPI Keyboard"),
    ("two_keyboards", "refusing to choose"),
    ("wrong_product", "no Apple SPI Keyboard"),
    ("usb_bus", "no Apple SPI Keyboard"),
    ("not_a_keyboard", "no Apple SPI Keyboard"),
    ("not_in_inventory", "0 records"),
    ("listed_twice", "2 records"),
    ("id_shared", "shared with another node"),
    ("foreign_vendor", "not the expected"),
    ("malformed", "malformed"),
    ("empty_inventory", "listed no devices"),
])
def test_lookup_refuses_anything_but_one_provable_keyboard(lab, case, reason):
    standard_devices(lab)
    if case == "trackpads_only":
        shutil.rmtree(lab.root / "sys" / "event1")
    elif case == "two_keyboards":
        lab.node("event5", "Apple SPI Keyboard")
    elif case == "wrong_product":
        (lab.root / "sys" / "event1" / "device" / "id" / "product").write_text("0342\n")
    elif case == "usb_bus":
        (lab.root / "udev" / "event1.props").write_text("ID_BUS=usb\nID_INPUT=1\nID_INPUT_KEYBOARD=1\n")
    elif case == "not_a_keyboard":
        (lab.root / "udev" / "event1.props").write_text("ID_BUS=spi\nID_INPUT=1\n")
    elif case == "not_in_inventory":
        lab.monitor(added("05ac:0341:0dd00711", "Apple SPI Trackpad", "event3"))
    elif case == "listed_twice":
        lab.monitor(*(lab.root / "monitor.lines").read_text().splitlines()
                     + [added("05ac:0341:feedbeef", "Apple SPI Keyboard", "event1")])
    elif case == "id_shared":
        lab.monitor(added(CURRENT, "Apple SPI Keyboard", "event1"), added(CURRENT, "Cloned keyboard", "event5"))
    elif case == "foreign_vendor":
        lab.monitor(added("05ac:9999:dac4f95d", "Apple SPI Keyboard", "event1"))
    elif case == "malformed":
        lab.monitor(added(CURRENT, "Apple SPI Keyboard", "event1"), "device added: nonsense")
    else:
        lab.monitor()
    result = lab.run("lookup")
    assert result.returncode != 0, result.stdout
    assert reason in result.stderr


def test_ensure_replaces_a_stale_selector_and_reloads_the_running_daemon(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED)
    result = lab.run("ensure")
    assert (result.returncode, selector_of(lab.conf.read_text())) == (0, CURRENT)
    # Only the selector moves: every other byte of the adopted file is kept.
    assert lab.conf.read_text() == DEPLOYED.replace("05ac:0341:89b7fedc", CURRENT)
    calls = lab.calls()
    assert calls.index("keyd check") < calls.index("keyd reload")  # validated, then activated
    assert not list(lab.conf.parent.glob(".mbp.conf.*"))  # staging directory removed


def test_ensure_rewrites_and_reloads_nothing_when_already_in_sync(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED.replace("05ac:0341:89b7fedc", CURRENT))
    before = lab.conf.stat().st_mtime_ns
    result = lab.run("ensure")
    assert (result.returncode, selector_of(lab.conf.read_text())) == (0, CURRENT)
    assert lab.conf.stat().st_mtime_ns == before
    assert lab.calls() == ["keyd monitor"]  # no check, no reload, no daemon query


def test_ensure_leaves_an_inactive_daemon_to_load_the_file_at_start(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED)
    (lab.root / "keyd.active").unlink()
    result = lab.run("ensure")
    assert (result.returncode, selector_of(lab.conf.read_text())) == (0, CURRENT)
    assert "keyd reload" not in lab.calls()


def test_ensure_restores_the_previous_config_when_activation_fails(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED)
    lab.flag("reload.fails")
    result = lab.run("ensure")
    assert result.returncode != 0 and "previous config restored" in result.stderr
    assert lab.conf.read_text() == DEPLOYED
    assert lab.calls().count("keyd reload") == 2  # the failed reload, then the restored file


def test_ensure_keeps_the_installed_config_when_keyd_check_rejects_the_candidate(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED)
    lab.flag("check.rejects")
    result = lab.run("ensure")
    assert result.returncode != 0 and "keyd check rejected" in result.stderr
    assert lab.conf.read_text() == DEPLOYED
    assert "keyd reload" not in lab.calls()


@pytest.mark.parametrize("ids", UNSAFE_SELECTORS + [None])
def test_ensure_refuses_a_selector_it_does_not_own(lab, ids):
    standard_devices(lab)
    text = DEPLOYED.replace("[ids]\n05ac:0341:89b7fedc", "[ids]\n" + ids) if ids else DEPLOYED.replace(
        "[ids]\n05ac:0341:89b7fedc\n", "")
    lab.conf.write_text(text)
    result = lab.run("ensure")
    assert result.returncode != 0
    assert lab.conf.read_text() == text
    assert "keyd reload" not in lab.calls()


def test_ensure_reports_an_ambiguous_keyboard_and_leaves_the_config_alone(lab):
    standard_devices(lab)
    lab.conf.write_text(DEPLOYED)
    lab.node("event5", "Apple SPI Keyboard")
    result = lab.run("ensure")
    assert result.returncode != 0 and "refusing to choose" in result.stderr
    assert lab.conf.read_text() == DEPLOYED
    assert "keyd reload" not in lab.calls()


def test_key_events_from_the_monitor_stream_never_reach_the_resolver(lab):
    standard_devices(lab)
    typed = "Apple SPI Keyboard\t05ac:0341:dac4f95d\tleftshift down"
    lab.monitor(added(CURRENT, "Apple SPI Keyboard", "event1"), typed, linger=True)
    lab.conf.write_text(DEPLOYED)
    started = time.monotonic()
    result = lab.run("ensure")
    assert (result.returncode, selector_of(lab.conf.read_text())) == (0, CURRENT)
    assert "leftshift" not in result.stdout + result.stderr
    assert time.monotonic() - started < 4  # the lingering monitor is cut off


def test_installer_writes_the_managed_bindings_with_the_resolved_selector(lab, installer):
    result = lab.run("ensure", *installer)
    assert (result.returncode, result.stderr) == (0, "")
    assert lab.conf.read_text() == managed()


def test_installer_adopts_equivalent_bindings_and_only_moves_the_selector(lab, installer):
    lab.conf.write_text(DEPLOYED)
    result = lab.run("ensure", *installer)
    assert (result.returncode, result.stderr) == (0, "")
    assert lab.conf.read_text() == DEPLOYED.replace("05ac:0341:89b7fedc", CURRENT)


def test_installer_migrates_the_merged_main_bindings(lab, installer):
    lab.conf.write_text(MERGED_MAIN)
    result = lab.run("ensure", *installer)
    assert (result.returncode, result.stderr) == (0, "")
    assert lab.conf.read_text() == managed()


def test_installer_reports_unknown_bindings_and_still_repairs_the_selector(lab, installer):
    edited = DEPLOYED.replace("capslock = layer(hyper)", "capslock = layer(hyper)\nescape = capslock")
    lab.conf.write_text(edited)
    result = lab.run("ensure", *installer)
    assert result.returncode != 0 and "neither managed" in result.stderr
    assert lab.conf.read_text() == edited.replace("05ac:0341:89b7fedc", CURRENT)


def test_installer_carries_the_previous_selector_when_the_keyboard_is_unresolved(lab, installer):
    lab.conf.write_text(DEPLOYED)
    lab.node("event5", "Apple SPI Keyboard")
    result = lab.run("ensure", *installer)
    assert result.returncode != 0
    assert lab.conf.read_text() == DEPLOYED
    assert "keyd reload" not in lab.calls()


def test_installer_writes_unmapped_bindings_when_no_keyboard_can_be_proved_yet(lab, installer):
    lab.node("event5", "Apple SPI Keyboard")
    result = lab.run("ensure", *installer)
    assert result.returncode != 0
    assert lab.conf.read_text() == managed("")  # template with an empty [ids]


SUDO_STUB = r"""#!/bin/bash
printf '%s\n' "$*" >> "$SUDO_DIR/calls"
if [ "$1 $2 $3 $5" = "keyd-mbp-keyboard-identity ensure --bindings --legacy" ]; then
    cp "$4" "$SUDO_DIR/bindings"
    cp "$6" "$SUDO_DIR/legacy"
    [ ! -e "$SUDO_DIR/ensure.fails" ] || exit 1
fi
"""


@pytest.mark.parametrize("ensure_fails", [False, True])
def test_installer_hands_the_resolver_its_bindings_and_reports_failure(tmp_path, ensure_fails):
    # The installer's own shell flow, run without a terminal or root: sudo logs.
    tools = tmp_path / "bin"
    tools.mkdir()
    (tools / "sudo").write_text(SUDO_STUB)
    (tools / "sudo").chmod(0o755)
    if ensure_fails:
        (tmp_path / "ensure.fails").touch()
    script = render(SCRIPT_REL).replace(
        '[[ -t 0 ]] || { echo "[mbp-keyboard] Run from a terminal so sudo can prompt." >&2; exit 0; }\n', "")
    result = subprocess.run(
        ["bash", "-c", script],
        env={**os.environ, "SUDO_DIR": str(tmp_path), "TMPDIR": str(tmp_path),
             "PATH": f"{tools}{os.pathsep}{os.environ.get('PATH', '')}"},
        capture_output=True, text=True,
    )
    assert result.returncode == (1 if ensure_fails else 0), result.stderr
    bindings = (tmp_path / "bindings").read_text()
    assert bindings == keyd_conf() + "\n"
    # merged main's set: the same bindings without the Fn passthrough and quote timeout.
    assert (tmp_path / "legacy").read_text() == "".join(
        line for line in bindings.splitlines(True)
        if not line.startswith(("fn = fn", "backslash = timeout")))
    calls = (tmp_path / "calls").read_text().splitlines()
    assert calls[-1].startswith("keyd-mbp-keyboard-identity ensure --bindings ")
    for installed in ("tee /usr/local/bin/keyd-mbp-keyboard-identity",
                      "tee /etc/udev/rules.d/70-keyd-mbp-keyboard-identity.rules",
                      "tee /etc/systemd/system/keyd-mbp-keyboard-identity.service",
                      "udevadm control --reload", "systemctl daemon-reload"):
        assert any(installed in call for call in calls), installed
    assert not list(tmp_path.glob("mbp-keyd-bindings.*"))  # temp files removed
