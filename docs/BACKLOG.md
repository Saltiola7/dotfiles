# Project Backlog

**Last updated:** 2026-12-05

Cross-cutting work tracker for the dotfiles project. Per-spec backlogs live in their respective `docs/specs/{context}/BACKLOG.md` files.

## Active

| # | Task | Spec | Priority | Status | Notes |
|---|------|------|----------|--------|-------|
| 1 | Add Behavior Scenarios to astrovim.md | astrovim | low | backlog | Stable, two files customized, minimal benefit |
| 2 | Periodic auto-snapshot for kitty workspaces | kitty_pycharm | low | pending | launchd plist calling save-workspace.py |
| 3 | Aerospace auto-route for kitty workspace windows | kitty_pycharm | low | pending | `on-window-detected` rules |
| 4 | Keep MBP built-in keyboard macros working after kernel upgrades | [mbp_keyboard_layout](specs/mbp_keyboard_layout/README.md#upgrade-safe-keyboard-identity-mkl-003) | high | ready for implementation | MKL-003 extends the deployed MKL-001 layers; preserve the Fn/quote mappings and MKL-002 trackpad protection. |

## Spec Index

| Spec | Format | Status |
|------|--------|--------|
| [aws_creds](specs/aws_creds/) | Directory (README + BACKLOG + CHANGELOG) | Stable |
| [kitty_pycharm](specs/kitty_pycharm/) | Directory (README + BACKLOG + CHANGELOG) | Experimental |
| [mbp_keyboard_layout](specs/mbp_keyboard_layout/) | Directory (README + PROFILE + BACKLOG + CHANGELOG) | Draft |
| [astrovim](specs/astrovim.md) | Flat file | Stable |
