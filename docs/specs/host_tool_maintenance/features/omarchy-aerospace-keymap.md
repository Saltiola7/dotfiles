# AeroSpace keymap on Omarchy

## Domain and scope

Owner: dotfiles maintainer. Target: every Omarchy Linux host that receives
`private_dot_config/hypr/bindings.lua.tmpl` (mbp-omarchy, the Mac-primary desk,
the Try Omarchy guest). Risk: routine: a user-level Hyprland bind file, undone
by one revert. Delivery: draft PR into `main`; the file takes effect the next
time Hyprland starts.

Scope: the workspace chords of the mirrored AeroSpace keymap, MEH plus a
number and HYPER plus a number, on Omarchy 4.6's per-monitor workspaces. Out
of scope: the focus and swap chords, Omarchy's own Super chords, and the keyd
layers that produce MEH and HYPER ([MBP keyboard context](../../mbp_keyboard_layout/README.md)).

## Terms

| Term | Meaning |
|---|---|
| MEH / HYPER | Ctrl+Alt+Shift and Ctrl+Alt+Shift+Super; space-hold and Caps-hold on mbp-omarchy, firmware chords on the ZSA |
| block | Omarchy 4.6 gives every monitor workspaces 1–10 of its own; a monitor's block is `block × 10 + 1` to `block × 10 + 10` in Hyprland's global IDs |
| slot | A workspace number 1–10 as the operator sees it on the focused monitor |
| `o.workspaces` | Omarchy 4.6's dispatcher table that resolves a slot on the focused monitor's block (`default/hypr/monitor-workspaces.lua`) |

## Problem (2026-12-06)

On mbp-omarchy, MEH plus any number went to the last workspace instead of the
number pressed. The keyd chords reached Hyprland and fired the AeroSpace
binds. Those binds focused absolute workspace IDs 1–7, as written before
Omarchy 4.6. Omarchy 4.6.0 (installed 2026-12-05 15:24) had put the laptop
panel in block 1 (workspaces 11–20), so IDs 1–7 were guests outside the
laptop's block and were listed after it. Omarchy's own Super chords switch
through `o.workspaces.focus(slot)` and were unaffected.

## Behavior

| Given | When | Then |
|---|---|---|
| Omarchy 4.6 or later, focused monitor in block B | MEH plus number N | Workspace `B × 10 + N` is shown and the bar labels it N. |
| Omarchy 4.6 or later | HYPER plus number N | The active window moves to that slot and focus stays. |
| Omarchy before 4.6 (no `o.workspaces`) | Either chord | Workspace N by plain ID, as before. |
| Try Omarchy guest | Rendering | The loop covers 1–8; other Omarchy hosts 1–7. |

**Text Equivalent:** the mirrored keymap treats a number as a slot on the
focused monitor. It uses Omarchy's own dispatcher when available and the old
plain-ID dispatcher otherwise. Owner: dotfiles maintainer; revise the table
when Omarchy's workspace model or the shared keymap reference
(`docs/keymap.md`) changes.

## Contract

- `private_dot_config/hypr/bindings.lua.tmpl` defines, before the workspace
  loop, `local workspaces = o.workspaces or { ... }` whose fallback keeps
  `follow = false` for the move chord.
- The loop binds `CTRL + SHIFT + ALT + N` to `workspaces.focus(N)` and
  `SUPER + CTRL + SHIFT + ALT + N` to `workspaces.move_window(N, false)`.
- The file still runs after Omarchy's defaults: `replace` unbinds the default
  chord first.

## Validation

```bash
uv run --group test pytest tests/test_omarchy_try_profile.py   # both branches render with the wiring
```

On the host, after Hyprland restarts: MEH plus 3 shows the laptop's third
workspace, labelled 3, and HYPER plus 3 moves the window there and keeps
focus.

## Rollback

Revert the change and re-apply `~/.config/hypr/bindings.lua`. On Omarchy 4.6
that restores the mis-targeting; it touches no workspaces or windows.

## Gate Ledger

| Gate | Status | Evidence |
|---|---|---|
| Domain, Behavior, Spec, Contract | passed | Commit `6009bfe`. |
| Test-driven implementation, Refactor | passed | Commits `7817b44` and `187d18c`; render tests for both branches.
| Review/Integrate | passed | GitHub Tests workflow on every head; `main` merged twice (`84403b7`, `263f61a`) with the union of affected tests green. |
| Deploy | passed | `~/.config/hypr/bindings.lua` on mbp-omarchy equals this branch's render; Hyprland started after the apply and bound all 14 chords through `o.workspaces`; slot 3 of `eDP-1` resolves to workspace 13. |
| Operate | passed | Operator 2026-12-06 after a new session: MEH and HYPER work again. Repeated presses created only workspaces inside the laptop's block (11–20). |
| Maintain/Retire | passed | Plain-ID fallback kept for Omarchy before 4.6; rollback above. |
| Release | not applicable | No package or versioned executable is published. |

## Visual Evidence

| Concern | Decision |
|---|---|
| State | `required: transition table`: the behavior table fixes which workspace each chord addresses per Omarchy version. |
| Boundary, interaction, data/trust, schema, dependency/deployment, quantitative | `not_applicable`: one bind file and one Omarchy dispatcher, with no data transport, persistent schema or measured trade-off. |
