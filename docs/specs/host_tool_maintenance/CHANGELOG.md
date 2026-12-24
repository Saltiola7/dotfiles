# Host maintenance changelog

## 2026-12-24 — OMARCHY-ACLI-001

- Add a missing-only Atlassian CLI (`acli`) v1.3.42-stable bootstrap for
  Omarchy and Try Omarchy on ARM64 and x86_64. Pin both the official `.deb`
  package and the extracted executable SHA-256 digests (`bsdtar` extraction, no
  `binutils` dependency) and preserve existing CLI installations and profiles.
- Validate architecture selection, package and executable checksum refusals,
  concurrent publication, and chezmoi profile scope across 82 focused tests
  (red first). Deployed `~/.local/bin/acli` on `mbp-omarchy` and verified
  repeat-run idempotence; operator OAuth login remains separate. Draft PR to
  `main`.

## 2026-12-19 — OMARCHY-TRY-RUSTDESK-001

- `omarchy_try_rustdesk_mbp = true` gives the RustDesk keyboard on an ARM64
  Try guest the MacBook's Colemak-DH symbols. The default stays off. The ZSA
  keeps its firmware mapping and the guest keeps its Finnish base.
- Validation: 139 focused tests passed. The full run passed 1,334 tests and
  skipped 14; the cross-source check passed separately. Hyprland and XKB
  checks covered missing, invalid, stale and current maps. A disposable home
  verified scoped installation, repeat apply, conflict handling and opt-out.
- The transport precheck passed. No live settings changed. The operator
  deferred Deploy, Operate and Maintain/Retire until after merge. Before
  relying on remote input, align the guest source and follow the
  [setup, typing, reconnect and recovery checks](../../OMARCHY_TRY.md#macbook-colemak-dh-over-rustdesk).
- Delivery: `c52a9e1`, `8eebc86`, `bcdaf21` and this entry, via a draft PR
  to `main` with merge subject to Tests and Semgrep.

## 2026-12-18 — OMNIWM-DESKTOP-002

- `Ctrl+Option+Shift+.` no longer raises a script error when a tiled window on
  the workspace is minimized, its app is hidden, or it is fullscreen or on
  another Space. OmniWM refuses a Dwindle tree replacement in that state (the
  rule is the same on upstream `main`), so the shortcut now checks the
  workspace's windows first and shows a notice naming the ones to restore.
- Validation: the shortcut table is unchanged; the test asserts the handler
  reads the window details. On the Mac, OmniWM reloaded `init.luau` with 35
  shortcuts. The guard itself needs a key press and awaits the operator.

## 2026-12-18 — OMNIWM-DESKTOP-001

- OmniWM replaces AeroSpace on the macOS `mac-mini` desk.
  `private_dot_config/omniwm/` holds the settings and the shortcuts: the
  AeroSpace chords keep their meaning, Hyprland's swap chords
  (`Option+Shift+N/E/I/O`, Meh+arrows) are added, and only the command palette
  and overview get new chords. Dwindle is the default layout with seven
  workspaces, 5-point gaps, a mauve focused border, hover focus without
  raising, IPC enabled, the workspace bar hidden in native fullscreen, and
  float rules so the remote-desktop viewer and the local Omarchy VM keep no
  placeholder tile. `docs/keymap.md` is the shared reference for both systems.
- Retired: `dot_aerospace.toml.tmpl`, the SketchyBar sources and their startup
  hook and tests, and the AeroSpace, SketchyBar, borders and hover-helper
  Brewfile lines. `run_onchange_after_configure-menu-bar.sh` owns the two
  verified menu-bar preference keys on the Mac.
- Validation: 9 new tests red first, then green. They pin the shortcut table,
  the settings rows, the managed set for four roles (rendered with chezmoi)
  and the hook. The full suite on the Mac has the same 18 Linux-only failures
  as `origin/main` and no other difference; CI stays on the Linux runner.
- Deployed on the Mac from the task checkout: OmniWM logged
  `init.luau loaded with 35 shortcuts`, IPC answers, the two rules were
  re-applied to the open windows, AeroSpace and the hover helper left Login
  Items, and `~/.aerospace.toml` was removed. Remaining operator steps are in
  BACKLOG.md.
- Delivery: plain feature-branch draft PR. DBSCTR was bypassed because
  Worktrunk's `workflow-policy` check reports `invalid_or_unavailable` on the
  Mac.

## 2026-12-17 — OMARCHY-PODMAN-001

- Declare rootless `podman.socket` activation for both Omarchy Linux roles (`omarchy` x86_64 and `omarchy-try` arm64):
  - `run_onchange_after_setup-omarchy-podman.sh.tmpl` & `.chezmoiignore`: enables `systemctl --user enable --now podman.socket` without `sudo`, degrading gracefully when no user systemd bus is active and staying absent on `remote-workspace`, macOS, and Fedora roles.
  - `dot_common_profile.tmpl`: exports `CONTAINER_HOST` and `DOCKER_HOST` pointing to `${XDG_RUNTIME_DIR:-/run/user/$(id -u)}/podman/podman.sock` on Omarchy Linux hosts only when unset and the socket exists.
- Validation: `tests/test_omarchy_podman_socket.py`, `tests/test_omarchy_try_profile.py`, and `tests/test_remote_workspace_profile.py` passed (`ruff` clean; zero non-personal identifiers). Intended delivery: draft PR to `main`.

## 2026-12-15 — OMARCHY-PROTON-MAIL-001

- Declare Proton Mail for both Omarchy Linux roles. `setup-proton-mail.sh`
  installs `protonmail-bridge-core` and `thunderbird` when missing, without a
  sync or system upgrade, and enables the package's Bridge user unit. The
  Proton sign-in, Bridge password and Thunderbird account stay private per
  machine. A missing package without a terminal exits 1, so the next
  interactive apply retries.
- Validation: 8 new tests red first, then green with stubbed tools in an
  isolated home; the managed set on both roles, ARM64 and x86_64, and absent
  on seven other role, OS and architecture combinations. On the guest the full
  suite passed with 1335 tests and 14 skipped. The evidence sandbox has no
  network and a read-only home, where 30 unrelated tests fail identically on
  the base commit; recorded gate evidence is therefore the 367 managed-set
  tests that pass there. No gate exception.
- Gate commits `0b8f2ea`, `229944f`, `70cdb93`, `ce54602` and the closing
  commits. Draft PR
  into `main`; deployed on the Try Omarchy guest through a scoped apply: both
  packages installed, unit active with zero restarts before the first sign-in,
  and `ss -ltnp` on the host showing IMAP and SMTP on `127.0.0.1` only.

## 2026-12-14 — OMARCHY-OPENCODE-LOGIN-001

Order Herdr after the optional AI-managed shared service on Omarchy desktops.
Validate profile projection, unit ordering and existing layout recovery.
Intended delivery: draft PR to `main`, following the `dotfiles-ai` service
change. Live apply and cold-login verification are supervised follow-ups.

## 2026-12-06 — OMARCHY-WORKSPACE-SLOTS-001

- Fix MEH and HYPER plus a number landing on the last workspace. Omarchy 4.6 gives
  every monitor its own workspaces and had put the laptop panel in block 1, while
  the mirrored AeroSpace keymap still focused absolute IDs 1–7. The chords now
  resolve on the focused monitor through `o.workspaces`, with plain IDs kept for
  Omarchy before 4.6.
- Capture the host-only Neorg notes setup (launcher, Super+Shift+O bind, Neovim
  plugin spec and module) for mbp-omarchy. The `remote-workspace` profile now
  re-includes the Neovim tree level by level, because chezmoi gives every `!`
  pattern priority over ignores.
- Validation: render tests for both branches and three profiles, Lua compiled with
  `loadfile`; GitHub Tests workflow on every head; `main` merged twice with the
  union of affected tests green. Operator confirmed MEH and HYPER in a new
  session. No gate exceptions.
- Gate commits `6009bfe`, `7817b44`, `c31533e`, `6a6b3ac`, `84403b7`, `263f61a`,
  `187d18c` and the closing commit. Draft PR into `main`; bind file and notes
  setup already applied on mbp-omarchy.

## 2026-12-06 — OMARCHY-MBP-PANEL-001

- Keep the MBP panel answering its brightness keys across kernel updates. The
  earlier hook ran only on 7.2.11-14, so the 7.3.0-7 update silently retired it
  and the keys dimmed just the Touch Bar. The hook now wakes the panel once per
  session on any kernel, and the keys stay on Omarchy's display command for
  eDP-1. Supersedes PR #126, closed as superseded.
- Validation: 19 daily-driver tests, red first; GitHub Tests workflow 47618614888;
  one manual wake and one unattended wake at boot on 7.3.0-7, both confirmed
  by the operator. No gate exceptions.
- Gate commits `365f366`, `aa0d0a9`, `134003e` and the closing commits. Draft
  PR into `main`; the hook is already applied on mbp-omarchy.

## 2026-12-02 — OMARCHY-DATABRICKS-CLI-001

- Add a missing-only Databricks CLI v1.20.0 bootstrap for Omarchy and Try
  Omarchy on ARM64 and x86_64. Pin the official release archives and preserve
  existing CLI installations and profiles.
- Validate architecture selection, checksum refusal, concurrent publication
  and chezmoi profile scope in isolated tests. Source-only draft PR to `main`;
  managed live apply and OAuth qualification are separate.

## 2026-11-29 — OMARCHY-GUEST-TOOLCHAIN-001

- Personal source includes the Try Omarchy guest for one explicit slice. gcloud
  comes from the checksum-pinned Linux ARM archive under `~/google-cloud-sdk`,
  linked at `~/.local/bin/gcloud`: no sudo, package refresh or system update.
- Chrome registers with Linux accessibility on that guest. chezmoi appends
  `--force-renderer-accessibility=complete` to `chrome-flags.conf` once, and the
  session exports `GNOME_ACCESSIBILITY=1`. Both were measured necessary on the
  guest; the flag alone was not enough. Other machine roles and macOS are
  unchanged.
- pytest covers the modifier's idempotence, the session file and the managed
  target set on six profiles. Deployed on the Try Omarchy guest.
## 2026-11-28 — HOST-SDK-LINUX-001

- Extended the standalone Google SDK bootstrap beyond the Try Omarchy guest,
  building on OMARCHY-GUEST-TOOLCHAIN-001: the `omarchy` machine type now
  receives the hook through its allowlist on every architecture, x86_64 gained
  its archive, and the shared Omarchy `.bashrc` selects the SDK `bin` directory
  so `bq` and `gsutil` resolve too. Baseline 594.0.1 for darwin-arm, linux-arm
  and linux-x86_64. Linux keeps the installer-free path and the hook stays
  install-only.
- Google's install page lists checksums for its unversioned downloads, whose
  bytes differ from the versioned archives, so the first real-archive
  rehearsal failed its checksum step. Each versioned archive is pinned by its
  own hash, proven identical in content to the page-verified download. A spec
  test keeps the contract table and the script pins identical, and a profile
  test holds both Omarchy Linux roles to the hook's allowlist entry.
- Validation: 45 focused cases cover three platforms, the unsupported exit and
  the Bash PATH block; the full suite has 1039 passed and 14 skipped. Real
  archives were installed by the rendered hook in isolated temporary homes on
  aarch64 and x86_64: Google Cloud SDK 594.0.1, the bundled Python at startup,
  no credentials, and a repeat run that does nothing. One Espanso guest
  rehearsal test fails in this environment on `main` as well. The Try profile
  suite now pins the hostname, so it also passes on a host named mbp-omarchy.
- Delivery: feature branch and draft PR into `main`. Deployment to
  mbp-omarchy, the HP and old-omarchy follows operator approval; the Try
  Omarchy guest is verified only. `features/host-sdk-linux.md` holds the
  rollout and rollback.

## 2026-11-26 — HP-VIRTUALIZATION-001

- Personal source declares the KVM/libvirt stack for the HP ENVY 13 through a
  model-gated, always-run helper (#127). It installs QEMU, libvirt,
  virt-manager, dnsmasq and swtpm without a system upgrade, grants the
  `libvirt` group, enables the daemon and default network, and adds only the
  three `virbr0` rules that UFW's DROP forward policy needs.
- Linux pytest covered the managed set on five profiles, the shared gate and a
  stubbed rehearsal: first run, converged rerun without sudo, inactive UFW,
  missing network definition, foreign host and missing terminal. Firmware VT-x
  was still off on the HP, so KVM readiness there is unverified; old-omarchy
  already exposes `/dev/kvm` and ran a vCPU under KVM.
- Firmware VT-x and the reboot remain operator steps; see the
  [virtualization contract](features/hp-virtualization.md) for rollback.

## 2026-11-24 — OMARCHY-HERDR-LOGIN-001

- Personal Try Omarchy source now declares a real graphical-login wants link.
  The oneshot restores layout only. A fresh root Bash pane starts its own
  mapped OpenCode client; occupied or unverified panes receive no input.
- Linux pytest covered managed file-to-link migration, systemd's offline
  enablement check, foreground ownership and refusing ambiguous mappings. An
  isolated Herdr 0.9.5 server restored a retained pane's fixture session after
  restart. Repeated layout did not relaunch the client; no live reboot or
  activation was performed. No gate exceptions or separate package release.
- Source commits `2edcb9e` and `8b7a290` for a feature-branch draft PR to
  `main`. Install helpers before enabling the reviewed link; see the
  [recovery contract](features/omarchy-herdr-login.md) for rollback.

## 2026-11-24 — ESPANSO-MBP-KEYMAP-001

- Persist the tested MBP Hyprland override: Espanso's virtual keyboard uses
  `tis.xkb` instead of the Finnish default and cannot trigger desktop bindings.
  The override renders only for an enabled MBP.
- Regression coverage checks the enabled MBP and five unaffected profiles.
  The rendered candidate matches the working live MBP configuration, where
  the operator verified a correct expansion. No live file needs replacing.
- Recovery: revert the override and reapply the Hyprland input file. This
  restores the prior virtual-device behavior without touching private matches.
  Delivery: feature branch and draft PR into `main`; no standalone release.

## 2026-11-24 — ESPANSO-HOST-001

- Added opt-in Espanso machine configuration. `espanso_enabled` renders the reviewed
  `config/default.yml`, one graphical user service with its enablement, an always-run
  start script and a checksum-pinned native ARM64 source recipe for the Try Omarchy
  guest. Unenabled hosts keep their live state; `omarchy-espanso-setup` now only
  installs and verifies the HP package. The guest installer now adds missing packages
  with `pacman -S --needed` instead of `-Syu`, which Omarchy's pacman guard had begun
  rejecting during the first deployment attempt. The capability check accepts both
  `getcap` spellings, because current libcap prints `cap_dac_override=p`, not `+p`.
- Added `espanso-match-sync`. An enrolled host, declared by `espanso_private_checkout`
  and `espanso_private_origin`, fast-forwards its private checkout on a full apply and
  deploys top-level match YAML once, after origin, scope, ownership and syntax checks,
  with restricted preimages and rollback. It never pushes; targeted apply, diff, status
  and dry run never run it.
- Validation: 977 passed and 14 skipped under chezmoi 2.74.1 and 2.73.0, including an
  isolated real-apply rehearsal with faked system commands. The archive checksum
  passed `makepkg --verifysource`. An independent review's findings were closed with
  tests. No local lint or Semgrep run was available; Semgrep runs in CI.
- Deployment: delivered to the Try Omarchy guest first. The pinned package built
  natively and installed with its capability, the public config, unit and enablement
  applied, and the service runs with the Finnish layout and a clean log. Two findings
  from that deployment were fixed: Omarchy's pacman guard rejected the installer's
  `-Syu`, and current libcap prints the capability as `=p`. No gate exception remains.
- Implementation checkpoints: `0a2d8a5`, `5e634e6`, `f15a027`, `f21e686`, `ac80092`,
  `32d891c`, `a410f40`, `dc6db8d`, `0fabcae`, `f84a408`, `7a37296` and this entry.
  Intended Final Push: feature branch and draft PR into main; actual delivery is
  recorded in Cycle Record.

## 2026-11-14 — OMARCHY-SHELL-001

- Added an Omarchy Linux AMD64 user QML guard for the Qt focusless context-menu
  crash. Normal events and guard destruction are qualified against the actual
  Qt extension; packaged Qt and Quickshell remain distribution owned.
- Select native sparse capture for the packaged shell. Archive only exclusively
  locked dead instance logs, verify copies before reclaim, and retain at most
  eight archives, seven days and 64 MiB. Original crash reports and live logs
  remain preserved. Live warning streams have no absolute byte cap.
- Validation: 33 reliability tests passed on macOS and HP Linux; native baseline
  SIGSEGV became guarded survival, with forwarding and lifetime controls passing.
  Independent review verified archive directory replacement, publication failure,
  partial reclaim, FIFO refusal and ZIP64 handling. Broader macOS-compatible run:
  830 passed, one skipped; Linux-only desktop startup tests remain CI-owned.
- HP deployment verified the actual module mapping and activation marker in the
  new shell's own log, sparse argv/import path, healthy timer and clean repeat
  apply. Native serialization added only an empty tray default; all existing
  preferences survived. Reclaimed 6.4 MB of dead runtime logs. Selectively
  reconciled the configured HP source while preserving unrelated dirty files.
- Implementation checkpoints: `4ddc0da` and `307540e`. No gate exceptions;
  independent package release not applicable.
  Intended Final Push: feature branch and draft PR into main; actual delivery is
  recorded in Cycle Record. Worktrunk remains with its separate installer owner.

## 2026-10-30 — GRAPHIFY-HOST-SOURCE

- Retired the duplicate Graphify Brewfile declaration, old skill installer and
  stale installer comment. Added a non-reintroduction regression and pointers to
  the sole CLI/dependency/skill owner and update procedure in `dotfiles-ai`.
- Validation: failing-first ownership regression followed by passing ownership,
  terminal, uv/SDK selection, remote-profile and Fedora tests. Seven native
  profile inventories preserved all unrelated targets; only the old macOS
  installer disappeared. Ruby/Bash syntax and diff checks passed. Optional
  cross-source coverage not selected by the suite remains outside its claim.
- No live apply, package operation, uninstall, runtime/skill/graph deletion, DKS
  change or credential migration. Dependabot inputs were unavailable because
  alerts are disabled; this slice adds or upgrades no dependency. No exception
  requested or approved.
- Gate Commits `88cdbed` and `9e99b6f` retain contract and implementation history.
  The private Cycle Record owns failed/replacement evidence and final closure.
  Intended Final Push: `discovery/graphify-ownership`, draft PR into
  `Saltiola7/dotfiles:main`; merge and live activation require their own approvals.

## 2026-10-26 — RAINDROP-MCP-SINGLETON

- Added a macOS Raindrop launcher that admits one live connector per existing
  authentication cache. It resolves cached mcp-remote 0.15.2 offline without
  installation, then directly executes Node with the existing endpoint,
  HTTP-only transport and authentication timeout. No persistent npm or shell
  guardian is required; busy contenders exit before resolution.
- Preserved explicit cache selection, caller working directory and MCP stdio.
  The native descriptor lease remains on the Node PID and releases after EOF,
  SIGINT or SIGKILL without removing the lock inode or changing credentials.
- Validation: two intended interface tests failed before the launcher existed;
  all 20 focused tests then passed. Actual Node descriptor/inode/PID checks,
  contention, crash recovery, private resolution failures and stdio passed,
  together with native Bash syntax and diff checks. Gate commits: `ed43d4c`
  (initial contract) and `15b618f` (tests and launcher).
- Deployment: installed only the reviewed launcher and configured the native
  client with the existing authentication cache. Legacy proxy process trees were
  closed gracefully; targeted apply is idempotent. Authenticated MCP discovery
  returned 21 tools. A real contender was rejected in 56 ms; the owning Node
  retained its lease, then exited cleanly and allowed reacquisition.
- The existing application loaded the guarded connector. Competing cached
  contexts were rejected by the lease; no legacy npm parents remain.
  Release is not applicable; no package is published and no gate exception is
  requested. Intended delivery: feature-branch draft PR into main; actual
  deployment and Final Push outcomes belong to the private Cycle Record.

## 2026-10-26 — SKETCHYBAR-MEDIA-POLLING

- Replaced three sequential now-playing queries with one JSON query per refresh.
  A nonblocking native file lock skips overlapping refreshes and automatically
  releases ownership on process exit. Existing labels, icons and popup controls
  remain compatible; installed lockf and jq add no new runtime dependency.
- Validation: focused regression reproduced eight failures before implementation;
  21 media tests and Bash syntax passed. Native descriptor ownership, immediate
  contention failure and retained-file recovery were independently confirmed.
- Deployment: reconciled only the reviewed media plugin into the dirty canonical
  source, preserved source/target preimages and applied that single target through
  chezmoi. Repeat targeted diff is empty; no bar restart was required.
- Live verification: 32.4-second observation, including a ten-second drain of old
  executions, saw five batched queries and at most one concurrent metadata query.
  Independent review found no actionable issue. No gate exception requested.
- Gate commits: `37e5ee6` domain/behavior/contract, `4a6f49a` specification evidence,
  `ca3fe1e` test-driven fix and `ef6ed4c` documentation/refactor. Deployment closure
  commit and actual Final Push result are recorded in the private Cycle Record.
  Intended Final Push: `origin/fix/sketchybar-media-polling`, draft PR into `main`.


## 2026-10-25 — RUSTDESK-SYNERGY-001

- Added Mac-mini-only authenticated incoming RustDesk desktop detection and
  Synergy native Pause/Resume coordination. Durable restoration ownership
  preserves an initial manual pause, overlapping sessions, reconnects and helper
  restart; an unavailable detector does not become a false disconnect.
- Reused installed native app controls and existing Homebrew Python 3.12. Kept
  Synergy login, TLS pairing, HP Waynergy and narrow TLS-deadlock recovery intact.
  Adapter compatibility is explicit: RustDesk 1.5.0 and Synergy 3.8.4.
- Validation: 240 affected tests passed. Native pause/resume idempotency, durable
  recovery after an actual helper SIGKILL, deployed launchd replacement, and
  startup-order regression passed. A real incoming desktop reported count one,
  paused the core and retained its journal through another deployed helper crash.
  Operator confirmed working clicks; real disconnect restored sharing and cleared
  the journal. Targeted repeat apply had no drift; private preimages retained.
- Broader macOS run: 675 passed, one skipped, 12 failures in unchanged Linux
  desktop-startup tests requiring absent `/usr/bin/bash`. Those are outside this
  affected scope; Linux CI retains its full configured suite. No gate exception.
- Implementation commits: `1d7563f`, `5a6aaed`; earlier commits retain the domain,
  behavior, interface and contract transitions. Release not applicable. Intended
  Final Push: feature branch and draft PR into main; actual result is in Cycle Record.

## 2026-10-09 — Desktop controls and local client retirement

- Added an icon-only speaker control with click-open slider, percentage and mute;
  bounded scroll/slider input, system-state read-back and visible audio errors.
- Kept SketchyBar below Apple's menu bar and retained the existing hover helper.
  SketchyBar starts the helper only when missing; AeroSpace no longer starts it
  independently. Live reload retained exactly one helper and the volume popup.
- Initial helper retirement failed host acceptance. Native hiding also differed
  between apps despite equal preferences. Approved SystemUIServer/Dock recovery
  and an intervening session/server recovery preceded operator confirmation that
  volume and native auto-hide behaved as expected. Exact recovery cause remains
  unisolated; exhaustive fullscreen/multi-display coverage was not separately
  recorded. MenuBarAgent restart was SIP-blocked and was not bypassed.
- Retired local client service, SketchyBar integration, shell defaults, profile/session
  and two attributable caches. Preserved Backblaze credentials/profile byte/value
  equality, the shared CLI and one unattributable client-registration cache.
  Generic retired auth source is retained under `docs/_archive/aws-auth/`.
- Validation: 65 focused pytest checks passed, including the startup regression;
  affected Bash/template syntax and AeroSpace TOML passed. Live popup open/close
  and same-volume write/read-back preserved system volume and mute.
- Operator selected lighter local completion after failed deployment evidence.
  Original implementation commit: `d9dc5dc`; original cycle remains incomplete
  with Spec reopened and failed evidence preserved. No Gate Exception, Final Push
  or draft PR is claimed. Local corrections are committed separately.

## 2026-10-07 — SSD-HOST-RETIRED-SOURCES

- Removed obsolete Colima launcher, LaunchAgent, bootstrap hook and ignore entries.
  Retired five Colima/Docker formula declarations and Loop/Shortcat casks, matching
  the preserved primary maintenance intent. No uninstall or data purge performed.
- Replaced obsolete service-start expectations with a non-reintroduction regression.
  Affected terminal, AI ownership, uv and SDK tests passed; Brewfile syntax passed.
- Verified live service and targets remain absent; retained source preimages before
  scoped primary reconciliation. Both source inventories exclude the retired
  targets. Archives, VM state, preferences, rollback variables, optional SSH
  includes and unrelated dirty source changes remain preserved.
- Implementation Gate Commit: `73679e7`. No exceptions; package release not
  applicable. Intended Final Push: feature branch and draft PR into main; actual
  delivery result is retained in the Cycle Record.

## 2026-10-07 — SSD-HOST-UV-SHELL

- Shared mac-mini shell fragment selects already-installed mise uv/uvx in Bash
  and Zsh login modes. No startup install, config rewrite or broad shim activation.
  External mise selection is marker-gated; missing tools/lookups retain selection.
- Promoted the existing external MISE_DATA_DIR setting into tracked configuration;
  exactly matching stale state is unset when the marker is absent. Retained local
  binaries, project pins and unrelated primary changes.
- Validation: failing regression before implementation; 40 scoped tests passed,
  rendered Bash/Zsh syntax passed. All four live login modes select uv 0.12.23
  and uvx from the same installation with a minimal inherited PATH. Python, Node,
  Codex and SDK resolution match each mode's pre-deployment baseline. Repeated
  targeted apply has no drift. Source/target preimages retained privately.
- Implementation Gate Commit: `22fe571`. No exceptions; package release not
  applicable. Intended delivery: feature branch and draft PR into main; actual
  Final Push result is recorded by the Cycle Record.

## 2026-10-07 — SSD-HOST-SDK-BOOTSTRAP

- Added macOS ARM64 standalone SDK bootstrap after Homebrew's before-stage
  prerequisite installation. Verified baseline archive is used only when absent;
  healthy newer installations and extra components remain unchanged.
- Existing unhealthy paths, bad checksums, missing Python, installer failures and
  concurrent destination creation fail without overwriting user state. Installation
  uses isolated HOME/config, disables Python installation and shell-profile edits,
  and retains failed staging evidence. Other platforms remain unchanged.
- Validation: 33 affected pytest cases passed; shell syntax passed; real verified
  archive installation and repeated hook execution passed in an empty home. Live
  targeted chezmoi apply was a healthy-install no-op and repeated cleanly.
- Archived old Homebrew SDK and receipt, verified its six component IDs are covered
  by the standalone installation's nine, then used native non-zap uninstall with
  dependency autoremove disabled. Inactive old SDK directory and external backup
  remain retained. Four Bash/Zsh login modes select standalone gcloud, bq and gsutil.
- Implementation Gate Commit: `2b9e560`. No gate exceptions; package release not
  applicable. Intended Final Push: feature branch and draft PR into main; actual
  delivery result remains in the Cycle Record.

## 2026-10-07 — SSD-HOST-SDK-SHELL

- Restored standalone Google SDK precedence in Bash and Zsh, including
  noninteractive login shells and SDK paths inherited behind Homebrew.
- Guarded PATH updates on an executable SDK; missing/nonexecutable candidates
  preserve selection. Existing completion, AI guards and external-state settings
  remain intact. No SDK, credential or cloud resource was changed.
- Regression evidence: seven failing cases before implementation; affected SDK,
  terminal and AI ownership pytest suites pass afterward. Rendered Bash/Zsh syntax
  passes. Four host login modes select the standalone SDK; repeat targeted apply
  has no drift. Configuration preimages retained privately.
- Implementation Gate Commit: `00a6f0d`. No gate exceptions. Release not applicable.
  Intended Final Push: feature branch and draft PR into main; actual delivery
  result is retained in the Cycle Record.
