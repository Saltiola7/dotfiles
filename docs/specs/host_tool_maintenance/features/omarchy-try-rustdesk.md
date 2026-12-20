# Colemak-DH over RustDesk into Try Omarchy

**OMARCHY-TRY-RUSTDESK-001 · Discovery.** The operator wants the same keys
when typing on the MacBook's built-in keyboard over RustDesk and on the
local ZSA at the Mac mini. The receiver is the **Try Omarchy guest** on the
mini. Only the guest changes. Both paths must work without a layout switch.

## Why the bar can stay as it is

The [guest profile](../../../OMARCHY_TRY.md) uses a Finnish base. The ZSA
firmware already arranges the letters as Colemak-DH. RustDesk can forward
physical key positions, so the same guest interprets the E position as `e`
where the MacBook types `f`. Omarchy's `omarchy.keyboard-layout` widget
hides with one layout and one input method. Adding a second global layout
would require the operator to switch back for the ZSA.

The guest exposes RustDesk as a separate keyboard. Give that device the
[MacBook's existing symbol map](../../mbp_keyboard_layout/README.md#custom-keymap-tis-xkb).
The standard `us(colemak_dh_ortho)` variant alone lacks the direct Finnish
letters and custom punctuation. The sender retains its keyd tap/hold layers.
Leave macOS, the sender, other receivers, RustDesk settings, the bar, shortcuts,
Fcitx and [Espanso](espanso.md) unchanged.

**Assumption to verify:** this sender forwards key positions. The device name
identifies the guest's input path, never the remote peer. Every sender using
that device would get the same mapping. Revisit the opt-in before adding a
second sender or switching to translated text.

## Behavior

| Given | When | Then |
|---|---|---|
| The guest is opted in and receives MBP key positions | The operator types remotely | Letters, Shift, direct ä/ö, brackets and punctuation match the MBP, with one Colemak conversion. |
| The same session is open | The operator alternates between the ZSA and the MBP | Both type as expected immediately. The local base stays Finnish. No bar click is needed. |
| RustDesk disconnects or the guest starts without it | The same device appears later | Local input never changes. The remote map applies on arrival without a helper or manual reload. |
| A different device name appears | The operator types | It retains its previous mapping. A renamed or ambiguous RustDesk device requires investigation before acceptance. |
| The opt-in is absent or false, or the host is outside scope | The profile renders | Existing input bytes and managed files remain unchanged, including the MBP's own keyboard setup. |
| The map is missing, invalid or conflicts with local work | An installation is attempted | Stop before activating the rule. Preserve working input and report the failed check. |

**Text Equivalent:** Only the enrolled guest's matching RustDesk keyboard
receives the MBP symbols, including on reconnect. Every other keyboard keeps
its own mapping even during the session. Other profiles and disabled guests
retain their defaults. Failed prerequisites block activation.

## Configuration and ownership

- The machine-local `[data]` boolean `omarchy_try_rustdesk_mbp` defaults to
  `false`. Only literal `true` on Linux `arm64`, `machine_type = "omarchy-try"`,
  enables it. Reject incorrectly typed opt-ins on that profile. Preserve the
  value through `.chezmoi.toml.tmpl` and document it commented out in
  `config.omarchy-try.example.toml`. Keep `omarchy_keyboard_layout` independent.
- `.chezmoiignore` currently excludes `.config/xkb/` outside the MBP. Allow
  only the parents and `.config/xkb/keymap/tis.xkb` for the enrolled guest.
  Reuse `private_dot_config/xkb/keymap/tis.xkb` unchanged. The MBP context
  owns its symbols. No other XKB files, hardware scripts, services or keyd
  configuration enter the guest.
- `private_dot_config/hypr/input.lua.tmpl` owns `~/.config/hypr/input.lua`.
  Add one `hl.device` rule matching `rustdesk-uinput-keyboard` exactly, with
  `kb_file` set to the safely quoted absolute path under the guest's home.
  Preserve the global layout, model, options and `resolve_binds_by_sym`.
  No wildcard, input capture, polling, connection hook or global switch.
  A first apply can write Lua before XKB: keep the base usable if the file
  is absent and complete activation only after the map is present and checked.

## Validation and rollout

1. **Offline.** Extend `tests/test_omarchy_try_profile.py` with isolated
   chezmoi inventories and renders. Check enabled, absent, false, wrong type,
   wrong architecture/OS, native Omarchy (including MBP), macOS, Espanso on
   and off, and a non-default base. Check config regeneration, the exact
   device and path, and the single added file. Preserve existing default
   assertions. Exercise fresh installation, missing and invalid maps, local
   conflicts, repeat apply and opt-out in a disposable home.
   Run `uv run --group test pytest tests/` per CI; focused
   suites also include `test_mbp_keyboard_layout.py`,
   `test_mbp_omarchy_daily_driver.py` and `test_espanso_host_config.py`.
   Check the rendered Lua with `Hyprland --verify-config --config FILE`
   and the shared map with `xkbcli compile-keymap --test --from-xkb FILE`.
   Record missing native checks separately; a successful render alone cannot
   qualify a host. Review the PR's Tests and Semgrep results.
2. **Before live changes.** Get approval and ensure an independent recovery
   path. In an empty editor, compare the physical E position locally on the
   MBP (`f`) and remotely on the unmodified guest (expected `e`). If either
   result differs or the device cannot be identified uniquely with
   `hyprctl -j devices`, stop and investigate the transport.
   Do not layer a second translation on composed text.
3. **Source and apply.** Verify the effective guest config, source revision,
   destination and state file. The configured source may differ from the
   reviewed checkout, including punctuation in `tis.xkb`. Preview with
   explicit config and source. Resolve drift before persistent enrollment;
   the next normal apply must use the reviewed rules and map. Preserve private
   preimages, links and file identities. Set the boolean only in the intended
   guest's private config. Apply the keymap first, verify its bytes and
   compilation, then apply the input file. Exclude scripts and stop
   on conflicts. Use `hyprctl reload` then `hyprctl configerrors` in the
   correct session. Confirm the active keymap per device and an empty second
   scoped diff. A layout label alone cannot establish custom symbols.
4. **End to end.** In a blank editor, check physical E → `f`, the four
   positions starting at J → `neio`, direct `äö` and `ÄÖ`, AltGr+7/8/9/0 →
   `{[]}`, quote, pipe, ISO backtick and Shift+ISO backslash against the
   sender. Verify an ordinary shortcut and local ZSA typing before, during
   and after remote use. Reconnect and repeat. Check a harmless guest
   Espanso expansion when enabled.
   Record pass/fail only. Keep keystrokes, clipboard, peer identifiers,
   machine paths and session logs out of Git and test fixtures.

**Recovery and retirement.** On a regression, check for newer edits before
restoring the previous input file, opt-in state and any pre-existing keymap.
Reload, check errors and verify both original paths. Remove a newly installed
map only after the reference is gone and only if unchanged and unshared.
For normal retirement disable the opt-in and reapply the input file first. Recheck
device identity and symbols after RustDesk, Hyprland, XKB or MBP map changes.

## Engineering Profile and handoff

[Host tool maintenance](../PROFILE.md) owns this guest configuration.
Modules: chezmoi templates, Hyprland Lua, XKB, Python contract tests and
host operations. Risk: **elevated** because remote typing is a live control
path. Delivery intent: draft PR to `main`, then supervised deployment to
this guest only. No fleet rollout or package release.

One writer owns the configuration, tests and [guest guide](../../../OMARCHY_TRY.md)
because the allowlist and device rule must agree. Start with failing opt-in
tests. Static keymap review can run independently. Deployment waits for
reviewed source, offline checks, operator approval and the typing precheck.
Reopen Discovery if the transport requires sender changes.

**Gate ledger** ([applicability plan](../OMARCHY-TRY-RUSTDESK-001.plan.json)):

| Gates | Applicability | Result |
|---|---|---|
| Domain, Behavior, Spec, Contract | Required | Pending Build review of this contract |
| Test-driven implementation, Refactor, Review/Integrate | Required | Pending implementation, affected tests, CI and review |
| Deploy, Operate, Maintain/Retire | Required | Pending scoped apply, typing, reconnection and recovery evidence |
| Release | Not applicable: managed configuration only | No versioned package |

No gate exceptions. No live deployment is claimed.

## Visual Evidence

Which part of each input path maps the letters in the guest?

```mermaid
flowchart LR
    accTitle: Two independent keyboard paths into Try Omarchy
    accDescr: The MacBook sends key positions through RustDesk to a guest virtual keyboard using the shared MBP keymap. The ZSA maps in firmware and uses the guest Finnish base. Both reach the same application.
    M[MacBook built-in keyboard] -->|key positions via RustDesk| R[Guest RustDesk keyboard]
    R -->|per-device mapping| X[Shared MBP keymap]
    Z[ZSA firmware] -->|already mapped| F[Guest Finnish base]
    X --> A[Guest application]
    F --> A
```

**Text Equivalent:** RustDesk carries the MacBook's key positions to the
guest virtual keyboard. Hyprland applies the shared MBP map there. The ZSA
maps letters in firmware and reaches the same application through the
unchanged Finnish base.

| Concern | Decision |
|---|---|
| Boundary, data/trust | `required: directional flowchart` above for ownership and incoming input |
| State | `required: behavior table` for enrollment, absence, reconnection and failure |
| Interaction | `not_applicable`: the ordered rollout lists the checks and stop conditions |
| Schema | `not_applicable`: one local boolean, no new data model |
| Dependency/deployment | `not_applicable`: the two-file order is explicit in rollout |
| Quantitative | `not_applicable`: no numerical comparison informs the choice |

The dotfiles maintainer owns both visuals. Update them with the behavior
and configuration contracts above when the input paths or enrollment change.
