# Herdr Session Parker

Park a finished OpenCode conversation from its Herdr pane. The plugin saves
the native session ID and working directory, opens a marker in the same tab,
and closes the original pane after the marker displays the bookmark.
The marker shows the conversation title, full session ID and resume shortcut.

The `dotfiles-ai` Linux workstation profile supplies the bindings: press
`Ctrl+B`, release, then `i` to park or `u` in the marker to resume.
Parking is manual and discards unsent drafts. Pressing park again on the
marker leaves the bookmark in place. Resuming uses `opencode --session` in
the saved directory and relies on OpenCode's normal shared-service selection.

This directory is a native Herdr plugin package, installable from
`Saltiola7/dotfiles/herdr-plugins/session-parker` with `herdr plugin install`.
It keeps the upstream plugin and action IDs, so an existing parked-session
registry remains usable. Bookmarks, foreground command metadata and other
private session state belong in Herdr's plugin state directory.

Based on the [MIT-licensed Herdr Session Parker by Zach Hammer](https://github.com/iviaxpow3r/herdr-session-parker/tree/7c9c6a5b3d9152ad71ea024952be49a034f16f16).
The local changes preserve the visible bookmark and make repeated park and
resume actions on the same session predictable.
