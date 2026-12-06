# MBP panel brightness on mbp-omarchy

## Domain and scope

Owner: dotfiles maintainer. Target: `mbp-omarchy` (MacBookPro17,1, J293) on
Omarchy for Apple Silicon. Risk: elevated — the boot hook powers the only
display down and up, and a failed re-enable would leave a blank screen.
Delivery: draft PR into `main`, then a targeted chezmoi apply on the host.

Scope: the brightness keys, the Omarchy post-boot hook that makes the panel
answer them, and the documents that explain both. Out of scope: keyboard and
Touch Bar backlight levels, tiny-dfr's button layout, the kernel and DCP
drivers, and every other machine role. This contract supersedes the open
[PR #126](https://github.com/Saltiola7/dotfiles/pull/126), whose hook was
pinned to one kernel release.

Adjacent: the [MBP keyboard context](../../mbp_keyboard_layout/README.md)
owns the Touch Bar's layer policy through `/etc/tiny-dfr/config.toml`. Omarchy
owns `omarchy-brightness-display`, `omarchy-hw-display` and the hook runner.

## Terms

| Term | Meaning |
|---|---|
| panel | The built-in Retina display: Hyprland monitor `eDP-1`, backlight `apple-panel-bl` (0–509) |
| stored level | `apple-panel-bl/brightness`; `actual_brightness` echoes requests and proves nothing about light |
| Touch Bar backlight | Backlight `228600000.dsi.0` on kernel 7.3 (`panel-summit`, DT `apple,j293-summit`); `display-pipe` on earlier Aurora 14 builds |
| panel wake | One DPMS disable and enable of `eDP-1`, after which light output follows the stored level |
| stamp | `$XDG_RUNTIME_DIR/mbp-panel-backlight-ready`, which marks one wake per session |

## Problem and root cause (2026-12-05)

The brightness keys dimmed the Touch Bar and left the screen unchanged.

1. The keys run `omarchy-brightness-display --monitor eDP-1`, which selects
   `apple-panel-bl` and wrote the stored level down to 1%.
2. On J293 the panel accepts those writes without changing its light output
   until DCP has powered it down and up once. The stored level and
   `actual_brightness` moved; the panel did not.
3. The workaround hook only acted on kernel `7.2.11-14-1-ARCH`. The Aurora
   update of 2026-12-05 15:24 installed `7.3.0-7-1-ARCH`, so the hook had been
   a no-op in both boots since.
4. tiny-dfr's packaged `AdaptiveBrightness = true` copies the stored level onto
   the Touch Bar backlight (`sqrt(level / 509) × 128 + 1`), which made each
   press visibly dim the strip instead of the screen.

Neither the same day's `sys upgrade` (chromium and yt-dlp only) nor the
[MBP keyboard deployment](../../mbp_keyboard_layout/README.md) of that evening
(unchanged tiny-dfr config) is a cause. A kernel update disabling a
release-pinned workaround is the same failure class that broke keyd's device
selection, so the hook below carries no kernel condition.

## Behavior

| Given | When | Then |
|---|---|---|
| An mbp-omarchy session, `eDP-1` on, no stamp | The post-boot hook runs | The panel is powered down for two seconds and back up, and the stamp is written. |
| A stamp | The hook runs again | Nothing happens. |
| `eDP-1` absent or off | The hook runs | Nothing happens and no stamp is written. |
| Disabling or re-enabling fails | The hook runs | Re-enable is retried from the `EXIT` trap, no stamp is written, and the failure reaches the hook runner. |
| Any kernel release | The machine boots | The hook behaves the same; no release is pinned. |
| A brightness key on the Touch Bar or keyboard | Pressed after a panel wake | Omarchy sets `apple-panel-bl` and shows the OSD; the light output follows. |
| Another machine role | chezmoi applies | The hook is not managed. |

**Text Equivalent:** the hook wakes the panel once per session, only while the
internal display is on, and never leaves it off without trying to re-enable it.
Brightness keys always go through Omarchy's display command for `eDP-1`. This
context owns the table; revise it when the hook's trigger or recovery changes.

## Contract

- `private_dot_config/omarchy/hooks/post-boot.d/mbp-panel-backlight` (mode
  `755` in the repository): Omarchy runs `omarchy-hook post-boot` two seconds
  after startup config, and the runner executes each non-`.sample` file in
  `~/.config/omarchy/hooks/post-boot.d/` with `bash`, so the deployed mode does
  not matter. The hook takes no arguments, reads no input and writes only the
  stamp.
- The hook contains no `uname`, hostname or release test. The mbp-omarchy
  allowlist in `.chezmoiignore` is its only scope.
- `private_dot_config/hypr/bindings.lua.tmpl` (mbp-omarchy branch) keeps
  `XF86MonBrightnessUp` and `XF86MonBrightnessDown` on
  `omarchy-brightness-display --monitor eDP-1`, which shows the OSD. The
  command needs `omarchy-hw-display` to answer `apple-panel-bl`;
  `omarchy-mac` 0.2.13 ships that rule in
  `/usr/share/omarchy-platform/displays.conf` (`backlight-skip 228600000.dsi.0`,
  `backlight-prefer apple-panel-bl`).

## Risks and recovery

- **Blank panel after login.** If re-enabling fails twice, switch to a TTY,
  remove `~/.config/omarchy/hooks/post-boot.d/mbp-panel-backlight` and reboot.
  The hook was exercised on `7.2.11-14-1-ARCH` and `7.3.0-7-1-ARCH`.
- **Omarchy selects the Touch Bar backlight again.** Pressing brightness then
  dims only the strip and the OSD tracks a false level. Check
  `omarchy-hw-display`; until it answers `apple-panel-bl`, fall back to the
  direct binding `brightnessctl -d apple-panel-bl set +5%`, which has no OSD.
- **Hook runs before `eDP-1` is on.** It exits without a stamp, and the panel
  stays unwake for that session. A reboot runs it again.

## Validation

```bash
uv run --group test pytest tests/test_mbp_omarchy_daily_driver.py   # hook fixtures, binding, managed set
bash -n ~/.config/omarchy/hooks/post-boot.d/mbp-panel-backlight
```

On the host, press the Touch Bar brightness keys: the screen changes and the
OSD appears. After a reboot, `ls "$XDG_RUNTIME_DIR/mbp-panel-backlight-ready"`
shows the stamp and brightness still works without a manual step.

Confirmed on `7.3.0-7-1-ARCH` 2026-12-06: one manual wake restored visible
control, and the operator confirmed the Touch Bar brightness keys change the
screen.

## Rollback

Revert this change first so the next apply cannot restore the hook, then delete
the hook file. Brightness keys keep changing the stored level; the panel
answers them only after a manual wake:
`hyprctl dispatch 'hl.dsp.dpms({ action = "disable", monitor = "eDP-1" })'`,
two seconds, then the same dispatch with `action = "enable"`.

## Gate Ledger

| Gate | Status | Evidence |
|---|---|---|
| Domain, Behavior, Spec, Contract | passed | Commit `365f366`. |
| Test-driven implementation, Refactor | passed | Commit `aa0d0a9`; 19 tests, red first. |
| Review/Integrate | passed | GitHub Tests workflow 47618614888 on `aa0d0a9`. |
| Deploy | passed | Hook applied on mbp-omarchy 2026-12-06 and identical to the commit; the operator confirmed the wake. |
| Operate | passed | Reboot 2026-12-06 13:43: Omarchy's runner woke the panel unattended about four seconds after login and stamped the session; a stamped re-run exits at once without calling `hyprctl`; a failed re-enable is retried from the `EXIT` trap (fixture). |
| Maintain/Retire | passed | The hook carries no kernel or host condition; blank-panel recovery and rollback are specified above; PR #126 closed as superseded. |
| Release | not applicable | No package or versioned executable is published. |

See the [applicability plan](../OMARCHY-MBP-PANEL-001.plan.json).

## Visual Evidence

| Concern | Decision |
|---|---|
| State | `required: transition table` — the behavior table orders wake, skip and recovery. |
| Boundary, interaction, data/trust, schema, dependency/deployment, quantitative | `not_applicable`: one hook, one binding and one Omarchy command, with no data transport, persistent schema or choice that depends on measured values. |
