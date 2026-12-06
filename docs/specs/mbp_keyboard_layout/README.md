# MBP Built-in Keyboard Layout

**Status:** [MKL-003](#upgrade-safe-keyboard-identity-mkl-003) implemented, deployed on mbp-omarchy 2026-12-05 and confirmed after a reboot; draft PR into `main`. MKL-001 deployed; MKL-002 trackpad qualification still needs a fresh-session typing check.
**Created:** 2026-11-18
**Last updated:** 2026-12-05

## Engineering Profile

Stable defaults and MKL-003 overrides live in [PROFILE.md](PROFILE.md).
Risk is `elevated`: selecting the wrong device at boot could take the trackpad
away from every application. Delivery intent is `draft_pr`, followed by a
scoped terminal apply and a physical check after reboot on mbp-omarchy.

## Overview

One software keyboard stack for the mbp-omarchy built-in keyboard: Colemak-DH
via XKB with Finnish ä/ö typed directly, displaced punctuation relocated to an
AltGr cluster, tap/hold layers (HYPER, MEH, arrows, backslash) via keyd, and a
Touch Bar default of media controls with F1–F12 on fn. Everything ships through
this chezmoi repository; no firmware or other machine changes.

Problem being solved:

- ä/ö today require holding Right-Alt to flip into a second Finnish XKB group
  (`grp:ralt_switch`), which also burns Right-Alt as a group switch.
- The `colemak_dh_ortho` variant maps both LSGT (`<>` key) and the z key to `z`
  on this ISO keyboard — a literal duplicate z.
- The AltGr level of the Finnish group carries never-used symbols
  (`¡ºª¢€ħðþ…`) while `[ ] { } '` need new homes after ä/ö take their keys.
- Hyper/Meh chords in `bindings.lua` exist but have no comfortable physical
  source; the Touch Bar shows the opposite of the wanted default layer.
- Brushing the trackpad while typing can move the pointer: the built-in
  keyboard reaches libinput through a virtual device, so enabling “disable
  while typing” in Hyprland alone does not identify the typing source.
- A kernel update can change keyd's device ID. Ordinary Colemak typing still
  works, but right-Cmd arrows, Hyper/Meh and punctuation holds disappear
  together when keyd no longer claims the physical keyboard.

## File Map

| Path | Purpose |
|------|---------|
| `private_dot_config/hypr/input.lua.tmpl` | mbp branch: built-in devices and keyd's virtual keyboard load the custom keymap via `kb_file` |
| `private_dot_config/xkb/keymap/tis.xkb` | Self-contained keymap source (`xkb_keymap` directives with `include` over system `us(colemak_dh_ortho)`); loaded directly by Hyprland, no compiled artifact or regen script |
| `run_always_mbp-keyboard-layers.sh.tmpl` | Installs keyd, the Fn bridge, the Touch Bar fn policy and the keyd identity resolver; owns the keyboard's libinput section and the managed keyd bindings; host- and terminal-gated |
| `tests/test_mbp_keyboard_layout.py` | Tests the rendered profile, input mappings and real append/adopt/conflict behavior on temporary files |

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary | `required: flowchart` — who identifies the physical device, maps its keys and controls the pointer? |
| Interaction | `required: ordered transition table` — [MKL-003](#upgrade-safe-keyboard-identity-mkl-003) orders identification, validation, activation and recovery. |
| State | `required: transition tables` — stale/current/ambiguous IDs and adopt/migrate/conflict below; create/adopt/conflict in the [trackpad contract](#trackpad-protection-while-typing). |
| Data/trust | `required: directional flowchart` — only device metadata crosses into privileged configuration; the keystroke path is separate. |
| Schema | `not_applicable: no persistent entities` |
| Dependency/deployment | `required: flowchart and transition table` — chezmoi installs the resolver once; hardware arrival on the running kernel triggers selection. |
| Quantitative | `not_applicable: no decision depends on measured data` |

```mermaid
flowchart LR
    accTitle: mbp-omarchy built-in keyboard remapping pipeline
    accDescr: For MKL-003, chezmoi installs a resolver script, a udev rule and a oneshot unit. When udev adds a keyboard-class input node the rule starts the unit, which joins sysfs keyboard metadata to the full ID keyd reports for the same event node. Only a validated exact ID goes into the keyd config. Key events flow separately through keyd, libinput and Hyprland; external keyboards bypass the resolver and keyd.
    INSTALL["MBP chezmoi installer"] -->|"installs script, udev rule and oneshot unit"| SELECT["MKL-003: root-owned identity resolver"]
    UDEV["udev: keyboard-class input node added"] -->|"starts the oneshot unit"| SELECT
    META["sysfs: name, bus, keyboard flag, vendor and product"] -->|"one candidate event node"| SELECT
    IDS["keyd monitor: device added records"] -->|"full ID and event node; key events dropped"| SELECT
    SELECT -->|"validated exact ID in mbp.conf"| KEYD
    HW["Built-in SPI keyboard"] --> KEYD["keyd tap/hold layers"]
    KEYD -->|"keyd virtual keyboard: internal"| LI["libinput"]
    PAD["Built-in SPI trackpad"] --> LI
    LI -->|"permitted pointer motion"| APPS["Applications via Hyprland"]
    LI -->|"keyboard events"| XKB["Hyprland: tis keymap"]
    XKB --> APPS
    XKB --> BINDS["MEH/HYPER window chords"]
    EXT["External ZSA keyboard"] -->|"bypasses keyd"| FI["Hyprland: global Finnish layout"]
    FI --> APPS
```

**Text Equivalent:** Under MKL-003, chezmoi installs a resolver script, a udev
rule and a oneshot unit. When udev adds a keyboard-class input node, the rule
starts the unit. The resolver finds the one candidate node from sysfs and udev
metadata, joins it to keyd's `device added:` records by event node, and gives
keyd a validated selector. The monitor's key-event records are dropped inside
that pipeline; keystrokes are never identity evidence. Built-in keyboard events
(device `apple-spi-keyboard`)
flow through keyd, which owns tap/hold resolution and modifier layers.
Libinput identifies keyd's virtual keyboard as internal and can suppress new
trackpad contacts during typing. It forwards allowed motion and keyboard events
to Hyprland, which applies the custom single-group XKB keymap (base
`us(colemak_dh_ortho)`, Finnish keys and AltGr cluster added, LSGT duplicate
fixed) before delivering symbols to applications. Hyprland keybinds consume
MEH/HYPER chords produced by keyd unchanged. External keyboards bypass keyd
(device-scoped) and keep the untouched global Finnish layout, since the ZSA
firmware already owns their Colemak-DH.

Source and owner: this context's keyboard installer and Hyprland input template.
Update the diagram when device selection, typing suppression or keymap ownership changes.

## Domain

### Bounded Context

Personal Linux input remapping for one laptop. Adjacent: `omarchy_try`
input template branch in the same file (must stay byte-identical), the macOS
AeroSpace keymap reference ([`docs/keymap.md`](../../keymap.md)), and the ZSA
Oryx firmware layout (external authority, see OD-1).

For trackpad protection, `mbp_keyboard_layout` owns the rule because it
introduces the virtual keyboard. [`host_tool_maintenance`](../host_tool_maintenance/features/omarchy-mbp-install.md#daily-driver-post-install-2026-11-16)
owns host installation and links here for input qualification. Libinput owns
the suppression algorithm; Hyprland supplies its existing “disable while typing”
setting. No pointer speed, palm thresholds, external keyboard mappings or guest
input settings change.

### Ubiquitous Language

| Term | Definition |
|------|-----------|
| built-in keyboards | The `apple-spi-keyboard` device (and `at-translated-set-2-keyboard` fallback) named in `input.lua.tmpl` |
| HYPER | Ctrl+Alt+Shift+Super chord; physical source: Caps Lock held |
| MEH | Ctrl+Alt+Shift chord; physical source: space held |
| arrows layer | keyd layer active while right Cmd is held |
| AltGr cluster | Level-3 bindings of the custom keymap, home for displaced punctuation |
| LSGT | ISO `<>` key left of left Shift |
| ZSA parity | Final pass aligning symbol placement with the Moonlander Oryx layout |
| full ID | keyd's `vendor:product:uid` string for one event node; the uid is an opaque hash keyd derives from the node |
| selector | The single `[ids]` entry of `/etc/keyd/mbp.conf`; the resolver owns it |
| resolver | `keyd-mbp-keyboard-identity`, the root script that looks up the full ID and installs the selector |

## Behavior Scenarios

### Feature: Finnish letters typed directly

**Scenario: ä and ö without group switching**
- Given the mbp built-in keyboard is active with the custom keymap
- When `[` is tapped, then `ä` is produced; with Shift, `Ä`
- When `'` is tapped, then `ö` is produced; with Shift, `Ö`
- When Right-Alt is held, it selects AltGr symbols, not a Finnish group

**Scenario: Swedish å is out of scope**
- Given any input
- Then no key or layer produces `å`; the operator never uses it

### Feature: Displaced punctuation on AltGr

**Scenario: cluster lookup**
- Given AltGr is held
- When `7 8 9 0` are tapped, then `{ [ ] }` are produced
- When `[` is tapped, then `[`; when `'` is tapped, then `'`
- And the AltGr number row never yields the legacy `¡ºª¢€ħðþ…` set

### Feature: Quote and pipe relocation

**Scenario: double quote moves to backslash key**
- With the MBP's tailored keymap, tapping the physical backslash key gives
  `"`; holding it past 200 ms gives `'`. Shift+ISO `<>` supplies `\`.
  This is the compatibility baseline for MKL-003.

**Scenario: ZSA-style grave key — pipe on tap, tilde on hold**
- Given keyd layers are active
- When the grave key is tapped, then `|`; the bare backtick lives on ISO `<>`
- When the grave key is held past 200 ms, then `~`
- And `|` also stays on AltGr+`\` in the keymap

### Feature: Markdown key on the ISO `<>` key

**Scenario: backtick tap, code fence hold**
- Given keyd layers are active
- When the `<>` key (LSGT) is tapped, then `` ` ``
- When it is held past 200 ms, then ``` ``` ``` is typed for a code fence
- And the letter `z` is untouched (one physical z key only)

### Feature: Displaced angle brackets on comma and dot

**Scenario: comma and dot hold**
- Given keyd layers are active
- When `,` is tapped, then `,`; held, `<`
- When `.` is tapped, then `.`; held, `>`

**Scenario: question mark from holding slash**
- When `/` is tapped, then `/`
- When `/` is held past 200 ms, then `?` (Shift+`/` tap also gives `?`)

### Feature: Modifier layers

**Scenario: Caps Lock is HYPER**
- Given Caps Lock is held
- Then all keys emit Ctrl+Alt+Shift+Super chords, driving the existing
  `SUPER+CTRL+SHIFT+ALT+<n>` move-window binds with zero bind edits

**Scenario: space hold is MEH**
- Given space is tapped and released quickly, then a space is emitted
- When space is held ≥ 200 ms, then keys emit Ctrl+Alt+Shift chords, driving
  the existing `CTRL+SHIFT+ALT+<n>` workspace-switch binds

**Scenario: right Cmd is the arrow layer**
- Given right Cmd is held
- When the keys at Colemak `n e i o` positions (raw keycodes `j k l ;`) are
  tapped, then ← ↓ ↑ → are produced in any focused application
- And left Cmd and Caps Lock remain the window Super keys

### Feature: Duplicate z removed

**Scenario: LSGT no longer z**
- Given the custom keymap is active
- When LSGT is tapped, then a backtick is produced; `<` and `>` remain
  available on comma/dot holds
- And exactly one physical key produces `z`

### Feature: Touch Bar default layer

**Scenario: media by default, F-keys on fn**
- Given the Touch Bar policy is applied
- Then the bar shows device/media controls by default
- When fn is held, the bar shows F1–F12

### Feature: The pointer stays still while typing (MKL-002)

- Given a fresh graphical session with “disable while typing” enabled, when
  the operator types ordinary letters on the built-in keyboard and **then**
  brushes the trackpad, the new touch does not move the pointer.
- When typing stops, the palm is lifted and the brief suppression interval
  passes, a deliberate new finger movement moves the pointer at its usual speed.

## Contracts & Invariants

### Custom keymap `tis` (XKB)

| Key (XKB code) | Level 1 | Level 2 (Shift) | Level 3 (AltGr) |
|---|---|---|---|
| `[` (AD11) | ä | Ä | `[` |
| `'` (AC11) | ö | Ö | `'` |
| `\` (BKSL) | `"` | `'` | `\|` |
| `` ` `` (TLDE) | `\|` | `~` | no explicit override |
| LSGT (`<>` key) | `` ` `` | `\` | no explicit override |
| `7`/`8`/`9`/`0` | unchanged | unchanged | `{` `[` `]` `}` |
| all other keys | inherit `us(colemak_dh_ortho)` | | |

- **Invariant:** letter map equals `colemak_dh_ortho` everywhere except LSGT;
  ZXCV positions are preserved.
- **Invariant:** no keycode produces `z` other than the z key.

### keyd `/etc/keyd/mbp.conf`

| Binding | Action |
|---|---|
| `[ids]` | Exactly the built-in SPI keyboard. MKL-001 pinned `05ac:0341:89b7fedc`; MKL-003 resolves the **current full ID** from the physical device. |
| `capslock` | `layer(hyper)`; `[hyper:C-M-A-S]` |
| `space` | `overloadt(meh, space, 200)`; `[meh:C-A-S]` |
| `rightmeta` | `layer(arrows)`; arrows layer maps `j k l ;` → left/down/up/right |
| `fn` | Explicit `fn = fn`; preserve the Fn bridge so holding Fn switches the Touch Bar to F1–F12 |
| `backslash` | `timeout(backslash, 200, S-backslash)` with the tailored BKSL levels above |
| `slash` | `timeout(slash, 200, S-slash)`: tap `/`, hold `?` |
| `grave` | `timeout(grave, 200, S-grave)`: tap `\|`, hold `~` |
| `102nd` (LSGT) | `timeout(102nd, 200, macro(102nd 102nd 102nd))`: tap `` ` ``, hold types ``` ``` ``` |
| `comma` / `dot` | `timeout(..., 200, S-...)`: tap `,`/`.`, hold `<`/`>` |

keyd re-emits all built-in keyboard events through its own `keyd virtual
keyboard` uinput device, so Hyprland's custom keymap must also bind that
device (see the template contract below).

### Upgrade-safe keyboard identity (MKL-003)

**Incident and scope.** Across the Aurora 7.2 → 7.3 kernel update the built-in
`Apple SPI Keyboard` retained its name and vendor/product, but keyd 2.6
reported a different suffix. Its config parsed and its service was active;
the previous boot matched the keyboard and the new boot ignored it. The suffix
depends on the input device's name and capabilities; it is not a serial number.
The target is the MBP's **physical keyboard only**. The SPI trackpad and its
Force Click node also report `05ac:0341`.

**Selection contract.** On initial apply and on keyboard arrival (including
boot or late enumeration), find exactly one physical input event node named
`Apple SPI Keyboard` with `ID_BUS=spi`, `ID_INPUT_KEYBOARD=1` and
vendor/product `05ac:0341`. Join its *current* event path to keyd's device
inventory (`device added:` records from `keyd monitor` on 2.6). Require one
well-formed full ID for that node and no other node with the same full ID.
On keyd 2.6 the ID is `vendor:product:uid` (4:4:8 hex digits); its first two
fields must agree with the kernel metadata.
`eventN` is a join key for this enumeration, not persistent identity. Never
infer the suffix, keep a list of past suffixes, or fall back to a wildcard or
vendor/product-only match. Key events are not inputs to the resolver: use
bounded metadata discovery; never log, store or forward typed input.

| Given | When | Required outcome |
|---|---|---|
| A unique keyboard, including one with an unseen suffix or renumbered event node | The device is available on the running kernel | Stage and `keyd check` the candidate, atomically install the exact selector, and load it at daemon start or reload the running daemon. No manual edit or repeat `chezmoi apply`. |
| The same exact selector and bindings are already active | Repeated add/apply | No file rewrite or reload. The installer must not overwrite the resolved selector with a literal. |
| No keyboard yet, multiple candidates, conflicting IDs, malformed inventory or timeout | Discovery cannot prove one safe target | Do not guess, replace a good config or reload an unverified match. Leave ordinary input usable; report the reason in the journal. Re-evaluate on the next device arrival or explicit retry. |
| Candidate validation, installation or reload fails | The change cannot be activated | Preserve/recover the previous known-good config and report failure. Only use it if its selector is still safe; otherwise leave the built-in unmapped. Do not restart unrelated input services. |
| An installed config whose bindings match either reviewed baseline | Apply | Adopt or migrate the bindings without discarding them; the selector follows the keyboard. |
| An installed config whose bindings match neither baseline | Apply | Report the conflict and keep the bindings; the selector is still repaired. |

**Text Equivalent:** The resolver publishes a validated change once, skips an
already-active result, and preserves recovery state on error. A device that
appears after keyd starts must work too. A post-package-update hook alone is
insufficient: before reboot it sees the *old* kernel. The installer and
runtime resolver must have one owner for the selector. This context owns the
table; revise it when discovery inputs, timing or recovery behavior change.

**Resolver interface.** The installer deploys one Bash script and the two units
that run it. Ownership: keyd computes the full ID, udev classifies the node,
the resolver owns the selector, the installer owns the managed bindings, and
`/etc/keyd/mbp.conf` carries both.

| Path | Role |
|---|---|
| `/usr/local/bin/keyd-mbp-keyboard-identity` | `lookup` prints the keyboard's current full ID. `ensure` makes the config select it. |
| `/etc/udev/rules.d/70-keyd-mbp-keyboard-identity.rules` | `ACTION=="add"`, `SUBSYSTEM=="input"`, `KERNEL=="event*"`, `ENV{ID_INPUT_KEYBOARD}=="1"`: `TAG+="systemd"` and `ENV{SYSTEMD_WANTS}+="keyd-mbp-keyboard-identity.service"`. Any keyboard-class node starts the resolver, which alone decides what matches. |
| `/etc/systemd/system/keyd-mbp-keyboard-identity.service` | `Type=oneshot`, `After=keyd.service`, `ExecStart=/usr/local/bin/keyd-mbp-keyboard-identity ensure`, no `[Install]` section. Explicit retry: `sudo systemctl start keyd-mbp-keyboard-identity.service`. |

`lookup` reads, and writes nothing:

1. Every `<sysfs>/event*/device/name` equal to `Apple SPI Keyboard` is a
   candidate. `udevadm info --query=property --name=/dev/input/eventN` must
   report that node as `DEVNAME`, with `ID_BUS=spi` and `ID_INPUT_KEYBOARD=1`,
   and the node's `device/id/vendor` and `device/id/product` must read `05ac`
   and `0341` (udev sets no `ID_VENDOR_ID` for SPI devices). Exactly one node
   may qualify.
2. `timeout 2 keyd monitor </dev/null` lists the devices keyd sees. A filter
   keeps only lines beginning `device added: `; each must read
   `device added: <4:4:8 hex> <name> (/dev/input/eventN)`. Exactly one record
   may carry the candidate node, its first two fields must equal the sysfs
   vendor and product, and no other record may carry the same full ID.

`ensure` takes `--conf`, `--sysfs`, `--lock` and `--monitor-timeout` only so the
tests can point it at fixtures; the units pass nothing. It creates the lock's
directory when a coldplug run precedes tmpfiles, holds
`/run/lock/keyd-mbp-keyboard-identity.lock`, and then:

1. Takes the selector from `lookup`. On failure it keeps the installed
   selector, or none, finishes the run and exits 1 with the reason.
2. Chooses the bindings body. Without `--bindings FILE` the body is the
   installed file, so only the selector can change. The installer passes the
   managed template there and merged `main`'s bindings as `--legacy FILE`:

   | Installed `/etc/keyd/mbp.conf` | Bindings body |
   |---|---|
   | Absent | Template |
   | Same bindings as the template, ignoring comments, blank lines and the `[ids]` entry | Installed file, adopted byte for byte |
   | Same bindings as the legacy file | Template |
   | Anything else | Installed file, and the conflict is reported |

   A conflict, like an unresolved keyboard, ends with exit 1 after the
   selector-only step.
3. Splices the selector into the body's `[ids]` section: that section's
   entries become the one ID and every other byte is kept. A file without
   exactly one `[ids]` section, or with a wildcard, partial or multiple
   selector, is refused and left untouched.
4. Returns without writing or reloading when the spliced result already equals
   the installed file.
5. Otherwise stages the result in a private directory beside the config, runs
   `keyd check` on it, sets mode `0644` and renames it over `/etc/keyd/mbp.conf`.
6. Runs `keyd reload` if `systemctl is-active keyd` succeeds; an inactive daemon
   reads the new file at start. If the reload fails, the previous file is
   renamed back, `keyd reload` is retried and `ensure` exits 1.

Reasons go to stderr as `[keyd-identity] …` lines and reach the journal through
the unit. The monitor's other records are key events: the filter drops them
before the resolver reads a line, and the resolver logs no raw inventory.
`keyd monitor` drains stdin and toggles terminal modes when stdin is a
terminal, which is why it gets `/dev/null`.

**Migration baseline.** Use merged `main` for MKL-002 trackpad protection
([PR #128](https://github.com/Saltiola7/dotfiles/pull/128)). A *different*
historical branch also used `MKL-002`: its [keyboard changelog at `b8f04ee4`](https://github.com/Saltiola7/dotfiles/blob/b8f04ee49538ceb3c91ae8295c039240dbaf1db4/docs/specs/mbp_keyboard_layout/CHANGELOG.md)
accounts for the live `fn = fn`, `keyd-fn-bridge`, quote timeout and matching
XKB levels. Reconcile those input behaviors in source before any apply. If
the installed mappings differ from both reviewed baselines, report a conflict
before writing rather than discarding a local edit. The resolver's adopt,
migrate and conflict rows apply this comparison to bindings only, never to the
selector. Other branch changes
(e.g. Kitty font), ZSA firmware, Espanso,
pointer tuning and display brightness are out of scope.

**Acceptance and handoff.**

1. In `tests/test_mbp_keyboard_layout.py`, replace the pinned-UID assertion
   with fixtures covering old, new and unseen IDs, event renumbering, early/late
   arrival, ambiguity, repeated discovery and activation failure. Include the
   trackpad, Force Click, Touch Bar, external and virtual keyboards as negative
   cases. Verify off-host renders install nothing and an ordinary apply
   preserves the adopted bindings and libinput section or reports a conflict.
2. One Build owner handles the installer, resolver, keymap compatibility and
   their tests because they share `/etc/keyd/mbp.conf`. After fixture checks,
   stage the candidate on the MBP; after a normal reboot, inspect the current
   boot's `journalctl -b -u keyd`: one keyboard matched, both SPI trackpad
   nodes ignored. A successful `keyd check` or `is-active` alone does not pass.
3. In a terminal or editor, verify right-Cmd+N/E/I/O gives ←/↓/↑/→, Caps
   and space holds still yield Hyper/Meh, and slash, quote and code-fence
   holds still work. Verify Fn switches the Touch Bar and releasing restores
   media keys; ordinary trackpad movement, clicking and typing suppression
   still work. Record physical results separately from fixture evidence.
4. For rollback, revert the installer change first so the next apply cannot
   reinstall, then retire the automatic trigger so it cannot rewrite recovery
   state: delete `70-keyd-mbp-keyboard-identity.rules`,
   `keyd-mbp-keyboard-identity.service` and
   `/usr/local/bin/keyd-mbp-keyboard-identity`, then run
   `sudo udevadm control --reload` and `sudo systemctl daemon-reload`.
   Restore the preserved bindings with an independently
   verified **current** exact keyboard ID (the `DEVICE: match` line of
   `journalctl -b -u keyd`), validate, reload and repeat the
   device/typing checks. Do not restore the stale suffix or remove the Fn
   bridge/libinput configuration to undo device selection.

**Deploy from a terminal.** On mbp-omarchy run
`chezmoi -S <checkout with this change> apply "$HOME/always_mbp-keyboard-layers.sh"`.
It installs the resolver, adopts the installed bindings and moves only the
`[ids]` entry. `sudo systemctl start keyd-mbp-keyboard-identity.service`
exercises the unit before the reboot check.

### Trackpad protection while typing

On the `omarchy` profile with a hostname starting `mbp-omarchy`, the keyboard
installer owns **one section** of `/etc/libinput/local-overrides.quirks`:

```ini
[MacBook remapped keyboard]
MatchUdevType=keyboard
MatchName=keyd virtual keyboard
AttrKeyboardIntegration=internal
```

The literal match is on keyd's **output**, not the physical SPI device, keyd
pointer, Espanso or other virtual keyboards. This is correct only while keyd's
`[ids]` selects the built-in keyboard alone; revisit the rule if that changes.

| Given | When the keyboard installer runs | Result |
|---|---|---|
| No local file, or only unrelated sections | Apply from a terminal | Create the directory/file if missing, or append the section once; preserve existing bytes, including an unterminated last line. |
| The same section was installed by hand or by a previous apply | Apply again | Adopt it without rewriting the file. Comments, blank lines and key order do not require replacement. |
| The named section differs or occurs twice | Apply from a terminal | Report the conflict and stop; leave the file intact for the operator to reconcile. |
| Another machine profile, or a noninteractive run | Apply | No libinput write; the existing host and terminal gates apply. |

**Text Equivalent:** The MBP keyboard installer adds a missing section, adopts
one matching section, and refuses to overwrite a conflict. Other profiles and
noninteractive runs skip it. Update this table when the installer's ownership or
conflict policy changes.

Preview with `chezmoi apply --dry-run "$HOME/always_mbp-keyboard-layers.sh"`.
From a terminal on the MBP, omit `--dry-run` to deploy. **Log out and back in**
to start a fresh libinput context. Check `hyprctl getoption input:touchpad:disable_while_typing`
is true and perform the two typing scenarios above. File presence and a passing
render test do not establish physical palm rejection.

To roll back, revert the installer change **first** so the next apply does not
restore it. Use `sudoedit /etc/libinput/local-overrides.quirks` to remove only
`[MacBook remapped keyboard]` and its settings, then log out and back in.

### Template contract

- **Pre:** `input.lua.tmpl` `omarchy-try` branch and the global Finnish base
  are byte-identical before and after this work; non-mbp Omarchy machines keep
  today's `us,fi` device entries.
- **Post:** the mbp branch references the custom keymap via `kb_file` for
  exactly three device entries — `apple-spi-keyboard`,
  `at-translated-set-2-keyboard`, and `keyd virtual keyboard`; `run_always`
  scripts are idempotent and no-op on other machines.

### Rollback

For MKL-003 use the [selector-only rollback](#upgrade-safe-keyboard-identity-mkl-003).
Retiring the entire MKL-001 layout instead means removing the keyd config,
keymap reference and Fn policy and restoring the earlier `us,fi` +
`grp:ralt_switch` configuration.

## Gate Ledger

**[MKL-003 applicability plan](MKL-003.plan.json)** (`elevated`, draft PR).
Gate commits `8aacec9`, `2466fd9`, `01baeb5` and the ledger commit; no gate
exceptions.

| Gate | Applicability | Status | Evidence |
|---|---|---|---|
| Domain | Required | Passed | Terms, boundaries and the selection contract in this README. |
| Behavior | Required | Passed | Transition table for selection, migration, recovery and conflict. |
| Spec | Required | Passed | Resolver interface: installed paths, `lookup` and `ensure`. |
| Contract | Required | Passed | Migration baselines, acceptance checks and rollback; 20 links and anchors resolve. |
| Test-driven implementation | Required | Passed | 48 keyboard tests red first (pinned ID, missing quote level, no resolver), then green; real `keyd check`; lookup and ensure run against the live system on a copy of the config. |
| Refactor | Required | Passed | Spec, installer, resolver and keymap agree; no pinned ID, no debug leftovers. |
| Review/Integrate | Required | Passed | GitHub Tests workflow 47614620379 on `01baeb5`; cycle diff inside the context; the resolver logs no monitor stream and writes only its staging directory and config. |
| Release | Not applicable | — | Chezmoi source; no versioned package. |
| Deploy | Required | Passed | Applied on mbp-omarchy 2026-12-05. After the reboot keyd matched `05ac:0341:dac4f95d` from `/etc/keyd/mbp.conf` and ignored both trackpads; deployed resolver, rule and unit equal the commit. Operator 2026-12-06: keyd functionality works. The same day the operator reported MEH plus a number landing on the last workspace: the chord reaches Hyprland and fires the AeroSpace bind, which still focuses absolute workspace IDs from before Omarchy 4.6's per-monitor workspace blocks. That belongs to `host_tool_maintenance`, not to this context. |
| Operate | Required | Passed | Three service runs (one explicit, two started by udev at boot), all finished, none refused, no rewrite; refusal and recovery paths proven by fixtures. |
| Maintain/Retire | Required | Passed | keyd matched 2.1 s before the resolver's first boot run finished, so retiring the trigger leaves selection intact; rollback and retry are specified above. |

**[MKL-002 trackpad applicability plan](MKL-002.plan.json)** (historical; routine, draft PR). No requested exceptions.

| Gate | Applicability | Status | Evidence / remaining check |
|---|---|---|---|
| Domain, Behavior, Spec, Contract | Required | Documented | Owner, typing scenarios, exact device match and shared-file contract above. |
| Test-driven implementation, Refactor | Required | Locally tested | Rendered shell and temporary-file tests for fresh install, adoption, repeated applies, conflicts and off-host isolation. |
| Review/Integrate | Required | Merged | [PR #128](https://github.com/Saltiola7/dotfiles/pull/128). |
| Release | Not applicable | — | Host configuration; no versioned package. |
| Deploy | Required | Pending | Terminal apply and physical typing check after a fresh login. |
| Operate | Not applicable | — | Libinput runs in the existing compositor; no new daemon or ongoing operator job. |
| Maintain/Retire | Required | Documented | Recheck keyd's device scope if its mapping changes; section-only rollback above. |

**MKL-001 historical results:**

| Gate | Capability | Applicability | Result | Authority/evidence | Exception | Owner |
|---|---|---|---|---|---|---|
| Development Kernel | required | required | passed | pytest (890-891 passed across rounds) + render contracts; gate commits `1c55820`, `85e93c8`, `2c5c8ff`, `4413434` | — | operator |
| Review | required | required | passed | diff coherence across rounds + full-suite evidence at final head; operator matrix acceptance | — | operator |
| Integrate | required | required | passed | base reconciliation merge with `origin/main` (clean auto-merge, union validation green); PR 3-way merge into `main` | — | operator |
| Release | not_applicable | not_applicable | — | no versioned artifact; chezmoi apply delivers | — | — |
| Deploy | required | required | passed | live on mbp: keyd matched the SPI keyboard, tis keymap active on keyd virtual keyboard, `configerrors` clean, `fnmode=3`, tiny-dfr `MediaLayerDefault=true`; operator matrix (ä/ö, brackets, HYPER/MEH, arrows, ```` ``` ````, `?`, Touch Bar) | — | operator |
| Operate | not_applicable | not_applicable | — | keyd/tiny-dfr are distro-packaged services | — | — |
| Maintain | required | required | passed | edit keymap source directly (no compiled artifact); OD-1 residue tracked in backlog for the Oryx parity pass | OD-1 deferred: LSGT AltGr slot + final ZSA sweep pending operator Oryx export | operator |
| Retire | not_applicable | not_applicable | — | rollback contract above | — | — |

## Artifact Review

- README: created (this document).
- BACKLOG: created; indexed in `docs/BACKLOG.md`.
- CHANGELOG: created; completion entry required at cycle close.

## Verification

```bash
# Static (repo root)
uv run --group test pytest tests/            # full suite, incl. other machines
chezmoi apply --dry-run --source .           # mbp data renders; omarchy-try diff empty

# Live (mbp-omarchy, after apply)
journalctl -b -u keyd            # check keyboard match and both trackpad exclusions
journalctl -b -u keyd-mbp-keyboard-identity   # in sync, or the reason it refused to write
hyprctl devices                 # built-ins + keyd virtual keyboard on the tis map
hyprctl configerrors            # clean
cat /sys/module/hid_apple/parameters/fnmode   # 3 (media first; 1 is F-keys first)
grep MediaLayerDefault /etc/tiny-dfr/config.toml   # true — tiny-dfr owns the strip
systemctl is-active keyd tiny-dfr
```

Manual matrix: ä Ä ö Ö on `[`/`'`; `{ [ ] }` and `'` on AltGr; tap/hold the
quote key, Shift+ISO `<>` for `\`, hold `/` for `?`; Caps+2 and
space-hold+2 move/switch workspace via existing binds; right-Cmd+`neio` arrows
in a terminal and a GUI editor; Touch Bar default vs fn-held layers; ZSA on the
mbp still types its firmware layout.

## Gotchas

- keyd resolves tap/hold below XKB: bind by raw keycode (`j k l ;`), not by
  Colemak glyph; the ZSA (firmware layout) equivalent would be `n e i o`.
- `overloadt` (timeout-resolved) is required for space — plain `overload` fires
  the layer the moment a rolled key press lands while space is down.
- Right Cmd is consumed by the arrows layer and no longer acts as Super;
  left Cmd and Caps Lock remain Super/HYPER sources.
- keyd runs as a system daemon: its conf is deployed via the sudo-gated
  `run_always` script pattern, not plain chezmoi files.
- keyd `[ids]` are literal prefix matches, not globs. A bare `05ac:0341`
  would also claim the SPI trackpad. A full ID is required at runtime, but
  its suffix is not stable across kernels; see the MKL-003 contract above.
- keyd actions emit KEYCODES, not glyphs: bind to the key whose XKB level
  carries the wanted symbol (`S-grave` → `~` because TLDE shift is `~`;
  the `grave` keycode no longer types a backtick after the remap — that is
  why LSGT's fence macro fires `102nd` three times).
- keyd has no tap-dance/double-tap detection; hold timeouts and two-key
  chords are the only multi-press primitives.
- Omarchy's Lua config tree parses at Hyprland start; `hyprctl reload`
  does not re-execute `input.lua`. Live preview without restarting the
  session: `hyprctl eval 'hl.device({...})'`; a fresh session picks the
  file up natively.
- `git hash-object` dereferences symlinks, so `dbsctrctl gate-commit`
  cannot carry symlink paths; base reconciliation therefore rides the
  PR 3-way merge (verified auto-mergeable) instead of a branch merge.

## Facts, Assumptions, Risks, Open Decisions

**Historical MKL-001 facts (verified 2026-11-18/19)**

- Current mbp template state: `us,fi` + `colemak_dh_ortho` + `grp:ralt_switch`.
- `colemak_dh` maps LSGT→z and the ortho override re-adds z on the z key
  (upstream comment: LSGT absent on ANSI boards) → duplicate on ISO.
- keyd 2.6.0-5 is in `extra` for aarch64; `xkbcli` present on the mbp.
- Touch Bar runs tiny-dfr 0.3.7 (active). Two independent layers, both
  live-verified: tiny-dfr's `MediaLayerDefault` decides the rendered strip
  (packaged default `false` = F-keys shown — the "stuck" symptom); fnmode
  only decides keycodes (`fnmode=1` is F-keys-first, `3` is media-first).
  Policy: `/etc/tiny-dfr/config.toml` with `MediaLayerDefault = true`
  (merged over the packaged template) plus `fnmode=3`, both persisted by
  the run script. tiny-dfr tracks fn through the DFR virtual input device,
  which keyd ignores, so fn-layer switching survives the keyboard grab.
- Built-in keyboard input ids: bus 001c, vendor 05ac, product 0341
  (`Apple SPI Keyboard`); no separate `at-translated` device exists on the mbp.
- Omarchy's Hyprland build forwards `kb_file` in `hl.device` (binary device
  field whitelist, alongside `keybinds`/`share_states` already used here).
- keyd re-emits events through its `keyd virtual keyboard` uinput device;
  `timeout(action1, T, action2)` is the hold-emits-keycode primitive (v2.6.0
  man page), and `[shift]` modifier-layer routing is supported.

**MKL-003 facts (keyd 2.6.0 source and mbp-omarchy, verified 2026-12-05)**

- keyd builds a device ID as `vendor:product:uid`. The uid is a djb2 hash of
  the node's key-bit count, its low ABS and REL bit bytes and its name
  (`src/device.c`, `generate_uid`), so one added or removed key bit changes it.
  That is how kernel 7.3.0 broke the 7.2.11 selector.
- `keyd reload` re-reads every config and re-matches every attached device, so
  a changed `[ids]` needs no restart.
- keyd matches `[ids]` by string prefix only. There is no name-based config
  matching, and the `k:` prefix does not protect the trackpads: both SPI
  trackpad nodes carry keys, which `k:` accepts.
- keyd's device log lines carry no event path. Only `keyd monitor` prints
  `device added: <id> <name> (<path>)`; it is a second event loop that opens the
  event nodes itself and also prints key events.
- udev reports `ID_BUS=spi` and `ID_INPUT_KEYBOARD=1` for the keyboard but no
  `ID_VENDOR_ID`. sysfs `device/id/` holds `05ac` and `0341`, shared with both
  trackpad nodes; only the uid separates them.
- tiny-dfr's packaged `99-touchbar-tiny-dfr.rules` starts its service from a
  Touch Bar input node through the same `SYSTEMD_WANTS` mechanism.

**Assumptions**

- 200 ms tap/hold default is acceptable (tunable without spec change).
- ZSA Oryx exports (screenshots/share link) will arrive for OD-1; the firmware
  `.bin` in Downloads is compressed and not a readable layout source.

**Risks**

- Typing-roll misfires on space-hold (mitigated by timeout variant; tunable).
- Hold-to-emit on `/` can misfire on slow deliberate `/` presses (isolated
  hold past 200 ms emits `\`); tunable, and rolls are protected because an
  intervening key resolves the tap.
- keyd char macros assume a US symbol table; all keyd emissions use raw
  keycodes (`backslash`, `S-backslash`) so the custom XKB levels stay authoritative.

**Historical MKL-001 decisions** (none block MKL-003)

- **OD-1 (partially applied 2026-11-19)** Final `~`/`|` placement and LSGT
  AltGr slot, from Moonlander Oryx screenshots (ZSA parity pass). Operator
  memory already applied: grave tap `|` / hold `~`, LSGT `` ` ``/``` fence,
  `,`/`.` holds for `<`/`>`. Screenshots still welcome to settle the LSGT
  AltGr slot and anything else.
- **OD-2 (resolved 2026-11-19)** Keymap delivery: `kb_file` via `hl.device` —
  the Omarchy Hyprland build forwards it (device field whitelist); fallback
  `~/.config/xkb` rules overlay not needed. Verified live at Deploy.
- **OD-3 (resolved 2026-11-19)** Shift+hold-/ emits `"` via
  `[shift] slash = timeout(slash, 200, S-backslash)`; `|` remains on
  AltGr+`` ` `` and AltGr+`\` in the keymap. Live `keyd monitor` walk at Deploy
  confirms timing feel.
