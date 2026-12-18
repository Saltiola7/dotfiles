# Keymap Reference

**Updated:** 2026-12-18

Navigation uses NEIO (left/down/up/right) on every machine: Colemak on the
Omarchy hosts and on the mac-mini desk, where the keyboard firmware supplies
Colemak DH and macOS supplies Finnish symbols.

This reference is implemented by two managed files: OmniWM's
`private_dot_config/omniwm/init.luau` on the Mac and
`private_dot_config/hypr/bindings.lua.tmpl` on Omarchy. `tests/test_omniwm_config.py`
keeps the OmniWM shortcuts equal to this table.

---

## Kitty Terminal

| Shortcut | Action |
|---|---|
| `Ctrl+Space` | Toggle quick-access dropdown terminal |
| `kitty_mod+Enter` | New window (same cwd) |
| `kitty_mod+T` | New tab (same cwd) |
| `kitty_mod+X` | New tab running xonsh |
| `F16` | Save workspace |

---

## OmniWM (mac-mini)

OmniWM is the macOS window manager, with every workspace on the Dwindle layout.
`init.luau` holds each shortcut below except the two marked ¹, which live in
`settings.luau`. No other OmniWM default is assigned, so applications keep
receiving those chords (on the Finnish layout `Option+2` types `@`).

| Shortcut | Action | Also on Hyprland |
|---|---|---|
| `Option+N/E/I/O` | Focus left/down/up/right | yes |
| `Option+Shift+N/E/I/O`, `Meh+arrows` | Swap the focused window or tab group with its neighbour | yes |
| `Ctrl+Option+Shift+N/E/I/O` | Join the focused window into the neighbouring tab group, or pull it out of its own | no |
| `Ctrl+Option+Shift+1-7` (Meh+number) | Switch to workspace 1-7 | yes, as a slot on the focused monitor |
| `Ctrl+Option+Shift+Cmd+1-7` (Hyper+number) | Move the focused window to workspace 1-7 without following it | yes |
| `Option+Tab` | Previous workspace | yes |
| `Option+Shift+Tab` | Move the workspace to the next display | yes |
| `Ctrl+Option+Shift+.` | Rotate every split on the workspace between side by side and stacked. Skipped, with a notice naming them, while a tiled window is minimized, its app is hidden, or it is fullscreen or on another Space | no |
| `Option+Shift+R` | Reset every split size | no |
| `Ctrl+Cmd+T` | Toggle the focused window floating | yes |
| `Ctrl+Option+Space` ¹ | Command palette | no |
| `Ctrl+Option+O` ¹ | Overview: every workspace's windows on one screen | no |

Meh is Ctrl+Option+Shift and Hyper adds Cmd. The ZSA keyboard sends both as
firmware chords, so OmniWM needs no Hyper trigger of its own.

Not carried over from AeroSpace:

- The accordion toggle (`Ctrl+Option+Shift+,`). Dwindle has no tabbed-column
  switch; the join chord stacks windows instead.
- Smart resize (`Option+-` and `Option+=`), unbound since it was disabled for
  debugging. Hyprland keeps its resize chords.
- Service mode. Floating is `Ctrl+Cmd+T`, reset is `Option+Shift+R`, volume
  uses the Mac's own keys and settings reload when saved.

## Hyprland (Omarchy)

The shared chords above, plus Omarchy's own: `Super+Space` opens the app
launcher, `Super+Q` and `Super+Shift+Q` close the window, and `Option+-` and
`Option+=` resize. The MEH and HYPER workspace chords resolve per monitor on
Omarchy 4.6 ([contract](specs/host_tool_maintenance/features/omarchy-aerospace-keymap.md)).
Join, the layout rotation, reset and service mode are not emulated on Hyprland.
