# Host maintenance backlog

- OMNIWM-DESKTOP-001: OmniWM replaces AeroSpace on the macOS `mac-mini` desk and
  the managed configuration is applied there. Remaining: the operator presses
  each chord in `docs/keymap.md` and checks workspace 1 for leftover
  placeholder tiles; then `brew uninstall --cask aerospace`, and
  `sudo port uninstall autoraise` once hover focus is confirmed. The primary
  checkout still carries the retired sources until it is fast-forwarded.

- OMARCHY-PROTON-MAIL-001: declared for both Omarchy Linux roles and deployed
  on the Try Omarchy guest (both packages, unit active before the first
  sign-in, listeners on loopback). Remaining: the operator's one-time Bridge
  `login`, which also confirms the generated vault key reached the keyring, and
  the Thunderbird account; then rollout to the other Omarchy hosts and merge of
  the draft PR. Thunderbird profile management waits for a per-machine secret
  path. Final Push tracked in Cycle Record.

- OMARCHY-MBP-PANEL-001: done 2026-12-06. Hook deployed on mbp-omarchy; the
  operator confirmed the keys after a manual wake, and the next reboot woke
  the panel unattended. Remaining: merge the draft PR; PR #126 is closed as
  superseded. Final Push tracked in Cycle Record.

- OMARCHY-WORKSPACE-SLOTS-001: done 2026-12-06. MEH and HYPER workspace
  chords resolve on the focused monitor's block; the host-only Neorg notes setup
  is managed. Operator confirmed the chords in a new session. Remaining: merge
  the draft PR, then bring the primary checkout up to the merged `main` before
  the next apply from it. Final Push tracked in Cycle Record.

- OMARCHY-GUEST-TOOLCHAIN-001: deployed on the guest (gcloud archive, Chrome
  accessibility flag and session variable). Remaining: Chrome picks both up only
  when it starts in a session that has them, so after the next sign-in the
  operator restarts Chrome and confirms `work-auth login` still confirms the
  account. Final Push tracked in Cycle Record.

- HP-VIRTUALIZATION-001: declared and rehearsed off-host (#127). Remaining: the
  operator enables Virtualization Technology in BIOS Setup, reboots, reruns
  `hp-virtualization-setup` until it reports Ready, then confirms a first guest
  reaches the network. Update the homelab topology note afterwards.

- ESPANSO-HOST-001: deployed on the guest (package, config, service) ahead of
  delivery. Remaining: the operator's typed guest-only expansion, then adopt the Mac
  matches in private Git, enroll the guest and verify the shared match and offline
  behavior. Final Push tracked in Cycle Record.

- OMARCHY-SHELL-001: deployed and qualified on HP; guard the null-focus crash,
  select sparse capture and safely retain dead logs. Final Push tracked in Cycle Record.

- RUSTDESK-SYNERGY-001: deployed and live-qualified on Mac mini, including helper
  SIGKILL/restart during an incoming desktop; Final Push tracked in Cycle Record.

- SSD-HOST-SDK-SHELL: implemented and host-qualified; Final Push tracked in Cycle Record.
- SSD-HOST-SDK-BOOTSTRAP: implemented and host-qualified; Homebrew duplicate
  ownership retired without zap, installation backups retained.
- SSD-HOST-UV-SHELL: installed mise uv/uvx selected consistently and host-qualified.
- SSD-HOST-RETIRED-SOURCES: retired startup and package declarations reconciled;
  configured source inventory no longer includes Colima startup targets.
- Remaining Initiative lanes: classified upgrades and runtime migration.

- MBP-ARCHIVE-RECONCILE-001: reconcile MBP MGM and github archives landed at
  /Volumes/ext/git/Work/MGM/mbp-archive-2026-11-15 and
  /Volumes/ext/git/Personal/mbp-archive-2026-11-15; MGM/git/seo-data-science
  carries 32 unpushed commits (bundle preserved alongside) and several github
  repos hold uncommitted changes. Decide per-tree: merge, remote-push, or keep
  as cold archive.

- MBP-IBKR-LINUX-001: programmatic IBKR access from Omarchy. TWS/IB Gateway
  official Linux builds are x86_64-only; interim path is ib_async from Linux
  against Trader Workstation kept on the macOS thin client (allowlist Omarchy
  IP in TWS); alternative is IB Gateway in an x86_64 container under qemu.

- DOTFILES-AI-AARCH64-001: dotfiles-ai's herdr data declares linux x86_64 only
  (`linux_amd64_asset_url`) but upstream v0.9.5 ships `herdr-linux-aarch64`;
  the install script selects by fixed URL, so the omarchy profile would install
  a broken binary on ARM hosts. Add `linux_aarch64_asset_url` and make the
  installer arch-aware, then run `dotfiles-ai-omarchy-setup` on mbp-omarchy
  (state root /var/lib/dotfiles-ai/tis; provider logins interactive). mbp-omarchy
  runs herdr 0.9.5 aarch64 via a manual install + /usr/local/bin shim until then.

- SYNERGY-MBP-TRY-001: add mbp-omarchy (and/or the Try Omarchy VM) to the
  mini's Synergy 3 server. The GUI rejects every add path and regenerates
  its server config from an opaque database; client side (waynergy aarch64,
  TLS trust, service) is complete and waiting. Full state and avenues in
  features/synergy-mbp-handoff.md.

- HOST-SDK-LINUX-001: implemented on its branch, building on
  OMARCHY-GUEST-TOOLCHAIN-001. Remaining: the rollout to mbp-omarchy, the HP
  and old-omarchy, and verification on the Try Omarchy guest.

- HOST-SDK-FOLLOWUPS: the macOS contract in dotfiles-ai's Initiative
  (HOST-SDK-BOOTSTRAP.md) still names baseline 588.0.0 after the shared pin
  moved; add a superseded note. The `macbook` Brewfile branch no longer
  declares python@3.12, which the macOS bootstrap requires on a fresh thin
  client. The test workflow's path filter omits the bootstrap hook, so a
  hook-only change runs no CI.
