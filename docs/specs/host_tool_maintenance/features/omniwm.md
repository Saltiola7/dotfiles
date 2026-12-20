# OmniWM replaces AeroSpace on the mac-mini desk

## Domain and scope

Owner: dotfiles maintainer. Target: the macOS `mac-mini` role, the only machine
that runs a window manager. Risk: elevated: the daily-driver window manager
changes and OmniWM's local IPC socket is enabled. Delivery: feature-branch draft
PR into `main` and a targeted apply on the Mac. DBSCTR was not used: Worktrunk's
`workflow-policy` storage check reported `invalid_or_unavailable` on the Mac, so
the operator's bypass rule applied.

Scope: the OmniWM settings and shortcuts, the app rules, the menu-bar preference
hook, the Brewfile and ignore entries, and retirement of the AeroSpace template,
the SketchyBar sources, their tests and their startup hook. Out of scope: the
Hyprland bindings (unchanged), OmniShell widgets, and the macOS thin-client role
beyond dropping the retired packages.

## Terms

| Term | Meaning |
|---|---|
| NEIO | N/E/I/O: left, down, up, right |
| Meh, Hyper | Ctrl+Option+Shift, and the same with Cmd; firmware chords on the ZSA keyboard |
| swap | OmniWM `moveColumn`: swaps the focused window or tab group with its neighbour |
| join | OmniWM `move`: pulls the focused window into the neighbouring tab group, or out of its own |

## Behavior

| Given | When | Then |
|---|---|---|
| Any workspace, Dwindle layout | A chord in the OmniWM table of `docs/keymap.md` | The listed action runs. No other OmniWM default chord is assigned. |
| A tiled window on the workspace is minimized, its app is hidden, or it is fullscreen or on another Space | `Ctrl+Option+Shift+.` | No split rotates. A notice names the windows to restore, and no script error is shown. |
| One lone window on a workspace | The layout settles | It fills the workspace inside the 5-point gaps. |
| A remote-desktop session window or the local Omarchy VM window | OmniWM starts managing it | The window floats, so it holds no tile. |
| A native-fullscreen Space is active on a display | The workspace bar is drawn | The bar is hidden on that display and returns on exit. |
| The pointer enters a managed window | No key is pressed | The window receives focus and is not raised. |
| One display | `Option+Shift+Tab` | Nothing happens. |
| Two or more displays | `Option+Shift+Tab` | The active workspace moves to the next display in display order, wrapping at the end. |
| Any role other than macOS `mac-mini` | `chezmoi apply` | No `~/.config/omniwm` file is written. |

**Text Equivalent:** the AeroSpace chords keep their meaning, Hyprland's swap
chords are added, and only the command palette and overview get new chords.
Owner: dotfiles maintainer; revise the table when `docs/keymap.md` or
`init.luau` changes.

## Contract

- `private_dot_config/omniwm/init.luau`: one `SHORTCUTS` table of `chord`,
  `action` and `label`, plus two function shortcuts (rotate every Dwindle
  split; move the workspace to the next display). It owns no settings.
- `private_dot_config/omniwm/settings.luau`: Dwindle by default, seven
  workspaces named 1–7 on the main display, 5-point gaps, a 5-point mauve
  focused border, hover focus without raising, IPC enabled,
  `hideInNativeFullscreen`, float rules for the remote-desktop viewer (by
  bundle ID) and the local Omarchy VM (by app name, because its window reports
  no bundle ID), and four hotkey rows only (palette, overview, undo and redo
  unassigned).
- IPC is a local socket that any process under the user can use to read window
  state and drive windows. Nothing leaves the host.
- `run_onchange_after_configure-menu-bar.sh`: managed on the macOS `mac-mini`
  role only. It writes `_HIHideMenuBar=true` and
  `AppleMenuBarVisibleInFullscreen=false`, and never deletes `_HIHideMenuBar`
  (on macOS 27 deleting it decodes as "In Full Screen Only" and the menu bar
  stays visible).
- `.chezmoiignore` ignores `.config/omniwm` and the menu-bar hook everywhere
  except macOS `mac-mini`.
- `Brewfile.tmpl` declares `cask "omniwm"` on full hosts. AeroSpace, SketchyBar,
  the window borders and the hover helper are gone from both branches and
  cannot return (`test_retired_host_tools_cannot_be_reintroduced`).
- OmniWM's Settings window writes the same `settings.luau`. Such an edit lasts
  until the next apply.

## Validation

```bash
uv run --group test pytest tests/test_omniwm_config.py tests/test_terminal_environment.py
```

The tests pin the shortcut table, the settings rows, the ignore rule for four
roles (rendered with chezmoi) and the hook. They run on the Linux CI runner;
nothing macOS-specific runs in CI.

On the Mac, after the targeted apply: OmniWM shows no load notice,
`omniwmctl ping` answers, and each chord in `docs/keymap.md` runs its action.

## Rollback

Revert the change, then reinstall the retired manager with
`brew install --cask nikitabobko/tap/aerospace` and restore its template from
Git history. `~/.config/omniwm` can stay: without the two managed files OmniWM
runs on its defaults.

## Visual Evidence

| Concern | Decision |
|---|---|
| State | `required: transition table`: the behavior table fixes what each chord and rule produces. |
| Boundary, interaction, data/trust, schema, dependency/deployment, quantitative | `not_applicable`: one host and one application's configuration files, a local IPC socket named in the contract, and no persistent schema or measured trade-off. |
