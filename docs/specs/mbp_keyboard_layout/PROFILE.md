# MBP Keyboard Layout Engineering Profile

| Concern | Default |
|---|---|
| Deliverable and owner | Owner-only personal input remapping for mbp-omarchy, shipped as chezmoi templates and run scripts; operator owned |
| Languages and modules | XKB keymap directives, Lua (Hyprland `input.lua.tmpl`), INI (keyd), Bash (`run_always` scripts), udev/systemd device lifecycle, Python contract tests |
| Runtime and platform | mbp-omarchy only: Arch Linux ARM aarch64, Hyprland (Omarchy Lua bridge), libinput, keyd ≥ 2.6, xkeyboard-config, tiny-dfr, `xkbcli` |
| Interfaces | Physical SPI keyboard metadata and keyd's current full device ID → `/etc/keyd/mbp.conf`; `input.lua.tmpl` selects `tis.xkb` via `kb_file`; one owned section of `/etc/libinput/local-overrides.quirks`; `hid_apple`, the Fn bridge and tiny-dfr own Touch Bar layer switching |
| Compatibility | Global Finnish base for external keyboards, the `omarchy-try` template branch, and every existing Hyprland MEH/HYPER chord remain unchanged; ZSA firmware untouched |
| Trust/data | Privileged configuration may select physical input devices. Identity evidence is device metadata only; no key events, typed content or raw monitor streams in logs, fixtures or artifacts |
| Delivery | `chezmoi apply` on mbp-omarchy; sudo-gated `run_always` script for system files; no release artifact |
| Operations | keyd and tiny-dfr are packaged services. This context owns the MBP matching policy, the compatibility contract with the live Fn bridge, and recovery of its generated selector |
| Maintenance | Edit the include-based keymap source directly (no compiled artifact); ZSA-parity pass when Oryx exports arrive; retire by applying the rollback contract |
| Authorities | `uv run --group test pytest tests/` (affected scope: `tests/test_mbp_keyboard_layout.py`, `tests/test_mbp_omarchy_daily_driver.py`); chezmoi render diff (`omarchy-try` branch byte-identical); `keyd check`, current-boot match/ignore journal, `hyprctl configerrors`, physical keyboard, Touch Bar and trackpad checks |

## Current-cycle overrides

- MKL-003: restore the built-in keyboard's keyd layers after an ID change
  and select only that device on future boots. Preserve the deployed keyd/XKB
  mappings, Fn behavior and `main`'s trackpad typing protection on reapply.
- Risk: `elevated` — an incorrect privileged device grab can break ordinary
  input; ambiguous identity must leave the keyboard and trackpad usable.
- Delivery: `draft_pr` into `main`, then a scoped terminal apply and a
  post-reboot physical check on mbp-omarchy. Discovery is not deployment.
- Gates: [MKL-003 plan](MKL-003.plan.json) and [ledger](README.md#gate-ledger).
  Operate is required for unattended device arrival and failure recovery.
  Release alone is not applicable (no versioned package).
