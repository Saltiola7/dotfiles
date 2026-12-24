# dotfiles

Personal dotfiles managed with [chezmoi](https://www.chezmoi.io/).

## Repository privacy

Keep source, documentation, examples, filenames, commit messages, and pull request
titles and descriptions neutral. Client identities, project paths, accounts,
internal infrastructure, and operational evidence belong in ignored private
configuration or private storage outside this repository. Use synthetic examples
and private configuration inputs when describing integrations. Existing Git
history is retained.

macOS-focused configuration for development workstations. Secrets are managed via 1Password CLI and age encryption — nothing sensitive is stored in plain text in this repo.

## Not for direct use

This repository is not meant to be cloned or applied directly. It's published as a reference for how I structure my environment. Machine-specific differences are handled via chezmoi templates.

## What's in here

- Shell configuration (bash/zsh)
- Terminal emulator (kitty)
- Editors (neovim/AstroNvim, Zed)
- Window manager (OmniWM)
- Keyboard remapping (Karabiner)
- Tmux, starship prompt, atuin, direnv, git, ssh
- Homebrew dependencies (Brewfile)

## Thin macOS host (`mac-mini-thin`)

`machine_type = "mac-mini-thin"` is a thin macOS host that keeps everything on
its internal disk: the shell, Git and editor configuration, tmux, Kitty with
Catppuccin Mocha, OmniWM with the auto-hidden menu bar, and a small Brewfile
(shell tools, Kitty, OmniWM, Lima, Podman, Obsidian, Spotify, 1Password). Like `omarchy-try` it is
an allowlist profile: new macOS-wide entries do not reach it until they are
listed. It never deploys the Synergy/Deskflow desk servers, homelab roles, SMB
reconnect, the encrypted SSH key, remote-access tools or App Store items.

`.zshrc` loads oh-my-zsh and `direnv` without a guard: an installer script
clones oh-my-zsh (no package manager used by the Brewfiles provides it) and the
Brewfile installs `direnv`, plus `git-lfs`, which `.gitconfig` requires.
The gh configuration stays with `gh`, which rewrites it, and the tmux plugin
manager remains a one-time manual clone.

## Git identity and signing

Set local chezmoi `data.git_identity_routing_file` to the absolute path of an
operator-owned routing file under this checkout's ignored `local/git/` directory
to enable native Git identity profiles and required commit signing. Leaving the
setting absent or empty preserves the existing name/email configuration. Follow
the canonical [Git identity and signing guide](https://github.com/Saltiola7/dotfiles-ai/blob/main/docs/git-identity-signing.md)
for profile setup, 1Password signing, and verification.

## Graphify ownership

`dotfiles-ai` owns the global Graphify CLI, dependency recipe and matching
OpenCode skill. Use its canonical
[update runbook](https://github.com/Saltiola7/dotfiles-ai/blob/main/docs/UPDATES.md#graphify)
instead of a host package/skill installer here. Retiring these source declarations
does not uninstall an existing runtime or remove skills, graphs, caches or DKS.
Live changes still require their own reviewed apply plan.

## Zed

Zed stable is installed by the Brewfile (`brew install --cask zed`). Chezmoi
manages `~/.config/zed/settings.json` from `private_dot_config/zed/settings.json`.
Automatic update checks are disabled so Homebrew owns application updates;
run `brew upgrade --cask zed` to update it. Launch it with `zed .`.

To deploy only Zed settings after installing the cask:

```bash
chezmoi apply --exclude=scripts ~/.config/zed
```

The Brewfile also includes `age`, required to decrypt existing managed SSH files.

### Notes and appearance

Zed automatically installs Catppuccin, Catppuccin Icons, and Markdown Oxide.
Both the editor and icons use Catppuccin Mocha. Markdown uses the
Obsidian-inspired [Markdown Oxide](https://zed.dev/extensions/markdown-oxide)
language server, wraps at 100 columns, and does not reformat notes on save.
Open your notes folder as a project so the server can resolve links across files.

- `Cmd+Shift+B`: toggle the built-in outline panel.
- `Cmd+Shift+O`: navigate headings/symbols in the current file.
- Command palette: `markdown: open preview to the side`.
- Use Markdown links or `[[wiki links]]` for connected notes.

This provides a Markdown editing companion for a notes vault, not Logseq's
block database or the full Neorg environment. No Neorg/Norg extension was
listed in the Zed extension registry when checked on 2026-10-01.

### AI authentication

AI credentials are not stored in these dotfiles. Authentication remains a
per-machine setup:

- For Zed's native agent and inline assistant, run `agent: open settings`,
  then configure the desired LLM provider. API keys entered there are stored
  in the system keychain. Provider environment variables are also supported
  and take precedence over saved keys.
- For Codex, Claude, or OpenCode as an external agent, run `zed: acp registry`,
  install the agent, and start its thread. The agent owns its authentication
  and billing; follow its login prompt if needed. Native Zed provider keys
  do not automatically authenticate these external agents.
- Existing CLI credentials may be reused when the agent supports them and
  runs with the same configuration/home directory. Login reuse has not been
  verified on this machine. A shell's lazy `secret` command does not by itself
  inject credentials into an already-running Zed process.

References: [API access](https://zed.dev/docs/ai/use-api-access),
[external agents](https://zed.dev/docs/ai/external-agents).

## Private Samba shares on macOS

Pi400 and HP Omarchy share declarations live in `.chezmoidata/samba.json`.
Both server configurations render through `.chezmoitemplates/samba.conf`, with
their existing transport policies preserved. The Omarchy ARM VM is cataloged
as manual and unverified. This does not manage macOS native file-sharing exports.

Personal `mac-mini` and `macbook` profiles install `smb-shares` and the per-user
`dev.dotfiles.smb-reconnect` LaunchAgent. It retries both enabled shares
independently every 60 seconds when their Tailscale peers are available, without
password dialogs. Private endpoint/user bindings stay outside Git; passwords
remain in macOS-managed authentication. Enroll each canonical Tailscale hostname
once through Finder and save its credentials privately if needed.

```sh
smb-shares plan
smb-shares status
smb-shares reconnect
# Stop future retries while preserving mounted shares and saved credentials:
smb-shares disable
```

The helper reuses exact mounted identities and never forces an unmount. A
foreign-owned mount, including one created by Carbon Copy Cloner, produces
`identity-conflict` until its owning application releases it. Configuration,
enrollment, update and recovery details are in
[the Samba reconnect runbook](docs/specs/homelab_file_storage/SAMBA-RECONNECT.md).

## Omarchy desk profile

Set `[data].machine_type = "omarchy"` in the local chezmoi configuration.
This profile manages desktop input and shortcuts, Waynergy startup, Samba,
private RustDesk, Catppuccin Mocha, and Zen. It does not apply the
macOS shell, installers, encrypted SSH files, or AI configuration.

```bash
chezmoi apply --dry-run --verbose
chezmoi apply
hyprctl reload
hyprctl configerrors
omarchy-desk-setup smb
```

The SMB command installs Samba, validates the configuration, backs up any changed
system configuration, creates `~/Shared`, asks for an SMB password if needed, and
enables the service. Connect from Finder using `smb://<laptop-IP>/Shared` and your
Linux username. When UFW is installed, setup permits TCP port 445 on the
current private LAN interface/subnet and on Tailscale. Rerun setup if the LAN changes.

The built-in keyboard uses `us(colemak_dh_ortho)` for an unshifted Z X C D V
bottom row. A ZSA already mapping keys in hardware
must not receive another Colemak remapping. Finnish symbols and remote input
mapping need separate verification with the actual Mac input-sharing application.

Synergy licenses, activation state, Samba passwords, and runtime credentials stay
outside Git. `dotfiles-ai` remains an independent source and must not own the same
live files. Use its opt-in `linux_workstation` profile and `config.omarchy.example.toml`;
leave sandbox and guest VMs disabled.
The Omarchy `.bashrc` preserves the packaged shell integrations and routes
Codex, OpenCode, Herdr and Worktrunk to their user-local managed commands,
including after Mise updates PATH. Open a new terminal after applying it.

### Desktop login applications

The `omarchy` profile manages XDG autostart entries for ChatGPT and Kitty under
`~/.config/autostart/`. The desktop opens each installed application at login
using its normal launcher. `TryExec` skips an application if it is unavailable.
These entries use the existing graphical session startup and are excluded from
other machine profiles.

Herdr also starts in the background through the managed `herdr.service` user
unit. It waits for the graphical environment, leaves an existing server alone,
and keeps running when Kitty closes. The unit is not stopped with the graphical
session; its lifetime still depends on the user systemd manager. The installed
user-local Herdr takes precedence over the distribution binary.

On Try Omarchy, `herdr-pane-reconcile.service` fills missing layout at graphical
login. Fresh mapped Bash panes open their own OpenCode client; running the
service again does not type into existing terminals. See the
[guest recovery contract](docs/specs/host_tool_maintenance/features/omarchy-herdr-login.md).

Ordinary Kitty windows, tabs and panes attach to Herdr by default. Explicit
commands such as `kitty -- bash` still run directly. For a plain shell, launch
**Kitty (Plain)** from the application menu or run `kitty-plain`. Inside Kitty,
**Ctrl+Shift+Alt+Enter** opens a plain shell pane. The dispatcher preserves the
real `$SHELL`, forwards shell/environment queries, and avoids nested Herdr.

Apply with `chezmoi apply`; its scoped change hook reloads the user manager and
starts Herdr when a graphical session is active. The managed target symlink
enables subsequent logins.

### Input-sharing experiment

Run `omarchy-desk-setup input` in a terminal to install `synergy3-bin` and
the pinned, patched `waynergy-omarchy` package, plus `wl-clipboard` from the
Arch repositories. Waynergy is the active client on Hyprland.
Synergy activation and generated runtime state remain outside Git. Hyprland
support and interoperability with the Mac's Synergy version remain experimental.
The setup helper enables `omarchy-waynergy.service` for future desktop logins.
Chezmoi masks the native `synergy-3.service` and hides its desktop autostart,
so it cannot compete with Waynergy or repeatedly start an unsupported portal client.
Set `[data].waynergy_server` in chezmoi to override the default Mac LAN address,
and `waynergy_client_name` to match the Mac screen name.

Managed release `waynergy-omarchy 0.0.17-4` retains the fingerprint-file descriptor
fix and makes polling, idle-traffic and TLS handshake timeouts honor
`--fatal-timeout`. Systemd then starts a fresh client after five seconds. The
ten-second timeout is unchanged; TLS retries temporary library readiness results
within that deadline, and restart cancels any pending alarm. Receive diagnostics
distinguish peer closure, TLS errors and alarm expiry.
Clipboard commands wait for the initial screen-information acknowledgement
(`CIAK`), preserving queued text. Geometry updates wait for the server greeting,
and each new connection resets protocol state. This prevents normal local
updates from interrupting the initial handshake.

Chezmoi manages the pinned source, checksums, patches and C regression tests under
`~/.config/omarchy-host/waynergy-package`. Run `omarchy-waynergy-install` in Kitty
to rebuild, install and restart the managed service, or add `--build-only` to
verify the package without installing it. Package checks cover 20,000 configuration
reads under a 256-descriptor limit, ten network recovery cases and five handshake
ordering cases, without requiring the Mac or a compositor.

Verify screen-edge switching, Finnish symbols and modifiers on both keyboards.
Waynergy supports text clipboard; image clipboard is not available through this
client. Images and files can use SMB/LocalSend.
The Finnish Mac/ZSA `@` macro sends left Option+2 over Synergy. Hyprland intercepts
that chord, then inserts `@` through `wtype` when left Option is released,
explicitly clearing Alt in the generated event. The release listener remains
active after the chord and does not consume ordinary Option releases. The
wtype virtual keyboard cannot trigger desktop shortcuts. There is no fixed
sleep before insertion.
Option+letter navigation and Ctrl+Shift+Option+2 workspace selection
retain their existing bindings.

## Synergy recovery on Mac mini

Incoming RustDesk desktop sessions automatically pause Synergy on the Mac mini.
The separate `synergy-handoff` job queries authenticated incoming desktop count,
uses Synergy's native Pause/Resume controls and restores only sharing that was
enabled and running before its intervention. View-only desktops also suspend
sharing; file transfers and outgoing sessions do not. Two zero observations absorb
quick reconnects. A confirmed RustDesk host-process exit releases suspension after
five seconds; IPC failure while the host lives holds it and reports unknown state.

The restoration journal survives helper/service crashes. Existing Synergy startup
and narrow TLS recovery remain independent; native Pause stops the core so its
watchdog has nothing to restart. This adapter is qualified for RustDesk 1.5.0 and
Synergy 3.8.4 and fails visibly on incompatible versions. It uses existing
Homebrew Python 3.12, with no package installation. See the
[handoff contract](docs/specs/host_tool_maintenance/features/rustdesk-synergy-handoff.md).

Inspect current state with `synergy-handoff-setup status`; use
`/opt/homebrew/bin/python3.12 ~/.local/bin/synergy-handoff probe` for a read-only
live session/sharing snapshot. Status and a bounded event log live under
`~/Library/Application Support/dotfiles/synergy-handoff/` with private permissions.
Polling adds a short handoff delay. A manual pause made before the session survives;
another Pause click while automatically paused has no separately observable intent.
To retain a new manual pause, finish the remote session, wait for restoration,
disable the handoff job, then pause Synergy.

Set `[data].synergy_handoff_enabled=false` to disable after owned restoration has
finished, or override `synergy_handoff_python` for an existing Python 3.12+ runtime.
Apply only the handoff helper, setup helper, config, LaunchAgent and activation
hook from the intended source. Retain preimages; rollback unloads only
`gui/$(id -u)/dev.dotfiles.synergy-handoff` after disconnect and restoration, then
restores those files. Never remove a pending restoration journal to bypass recovery.

Chezmoi manages two current-user Aqua LaunchAgents for the Darwin `mac-mini`
profile. One opens Synergy once at desktop login; the other checks its core
every 60 seconds. Recovery requires two samples of the confirmed TLS cleanup
deadlock in the same owned core, rechecks process identity before signals, and
enforces a five-minute cooldown. Synergy's native supervisor replaces the core.
An offline Linux client or a deliberately closed Synergy app does not trigger
recovery. TLS, pairing, Pause, and login-screen settings remain owned by Synergy.

Use chezmoi 2.73.0 or later; CI pins the version validated on this Mac.
The scoped apply requires `--error-on-conflict` and the hook uses `shellQuote`.

Apply only the five managed files and their activation hook:

```bash
synergy_source="$(chezmoi source-path)"
chezmoi apply --error-on-conflict --parent-dirs --include=dirs,files,scripts --source-path \
  "$synergy_source/dot_local/bin/executable_synergy-recovery" \
  "$synergy_source/dot_local/bin/executable_synergy-setup" \
  "$synergy_source/private_dot_config/synergy-recovery/private_config.tmpl" \
  "$synergy_source/private_Library/LaunchAgents/dev.dotfiles.synergy-login.plist.tmpl" \
  "$synergy_source/private_Library/LaunchAgents/dev.dotfiles.synergy-recovery.plist.tmpl" \
  "$synergy_source/run_onchange_after_load-synergy-launchagents.sh.tmpl"
"$HOME/.local/bin/synergy-setup" status
```

Verify a fresh `checked-no-deadlock context=launchd` status with a current
timestamp and core identity. A successful Terminal-only sample does not verify
LaunchAgent sampling permissions. Fresh Mac desktop login,
intentional app quit, sleep/wake, and automatic recovery from another actual
deadlock still require runtime validation.

Mac deployment on 2026-10-19 passed all 58 Synergy tests. Both Aqua jobs loaded;
the scheduled 60-second run at 17:58:01 local produced a fresh
`checked-no-deadlock context=launchd` result. The recovery job exited with code 0,
and the scoped chezmoi diff was empty. These Mac changes merged in
[PR #42](https://github.com/Saltiola7/dotfiles/pull/42) as `fe9f1f4`.
A controlled restart of Linux release `0.0.17-4` also passed a 45.237-second
observation with continuing traffic in both directions. The user confirmed
pointer movement, typing and text clipboard in both directions afterward.
The subsequent laptop reboot also passed: Waynergy started automatically with
the graphical session, connected to the Mac, and maintained 45.263 seconds of
bidirectional traffic with zero restarts. The user confirmed input worked.

The default is enabled for `mac-mini`. Set `synergy_recovery_enabled = false`
under `[data]` in this Mac's chezmoi configuration and apply the same selection
to unload and disable both jobs. Set it to `true` and apply to enable again.
Override `synergy_app_path` for a nonstandard application location; the default
is `/Applications/Synergy.app`. Other profiles do not receive these files.

Private runtime observations and samples live under
`~/Library/Application Support/dotfiles/synergy-recovery/`. Persistent desired
configuration and job definitions live in this source. The SMB share is only
a transfer mechanism and is not needed at runtime.

## Tests

Unit tests for kitty workspace scripts (session serialization/deserialization):

```bash
python3 -m venv /tmp/dotfiles-test-venv
source /tmp/dotfiles-test-venv/bin/activate
pip install pytest
pytest tests/ -v
```

CI runs on push/PR via GitHub Actions.

### Private RustDesk server

`omarchy-desk-setup tailscale` installs the Arch package and enables `tailscaled`
at boot; enroll interactively in your existing tailnet. Then run
`omarchy-rustdesk-setup` to install the managed Podman Quadlet definitions and system
services. It runs before desktop login and publishes only native-client ports
21115–21117 on the Tailscale IPv4 address. Every client must join the tailnet
and use the printed ID server, relay address, and public server key.
Podman runs without a permanent daemon. A prior Docker deployment is stopped
only after migration preparation; server data is reused and Docker is disabled
only when no other workloads are running. The official OSS image is pinned to the 1.1.16 registry digest. Private keys and
database remain in `/var/lib/rustdesk-server`; never commit that directory.
The laptop must be awake for registration and relaying. No guest VMs are used.
The setup also runs `omarchy-rustdesk-firewall`, which adds persistent UFW
forwarding rules limited to Tailscale ingress, the discovered Podman bridge
and IPv4 subnet, and RustDesk TCP 21115–21117 / UDP 21116. This is required
when Omarchy’s existing Docker guard rejects traffic to container subnets
before Tailscale’s forwarding rule. To repair an already installed server,
run `omarchy-rustdesk-firewall` in a terminal. A local port check does not
exercise this forwarded path: verify connectivity from another tailnet peer.

### Mac-primary keyboard navigation

Waynergy maps Mac native wire keycodes to Linux evdev positions using a Finnish
Mac symbols map; the ZSA's firmware supplies Colemak DH. This avoids letter keys
colliding with Omarchy's physical number/media bindings. The built-in keyboard
continues using its separate Colemak-DH Ortholinear configuration. Shortcut
matching uses each keyboard’s actual symbols (`resolve_binds_by_sym`).
The managed Hyprland bindings mirror the shared [keymap reference](docs/keymap.md),
whose macOS side is the OmniWM configuration: Option+N/E/I/O
focuses left/down/up/right, Shift adds window movement, Ctrl+Shift+Option+1–7
selects workspaces, and Cmd adds silent window transfer. Option+Tab returns to
the previous workspace. Cmd+Space opens apps; Cmd+W or Cmd+Q closes a window.
Omarchy's app-aware Cmd+C/V clipboard shortcuts remain active; preinstalled
app/web shortcuts are disabled. Hyprland directional movement swaps tiles;
OmniWM's tab-group joining and layout rotation are not identical and
are not emulated by this core navigation profile.

### Mocha and Zen

The managed theme script selects Omarchy’s stock `catppuccin` (Mocha). The bar
uses `transparent=false`. Run `omarchy-zen-setup` in a terminal to install the
AUR browser, deploy the existing Mocha CSS to registered profiles, and install
Dark Reader through a browser policy. A pacman hook preserves that policy
after Zen upgrades while retaining packaged and unrelated policies. Restart
Zen after configuration changes.

The launcher pins `~/.zen/omarchy`. `omarchy-zen-profile` also registers that
existing directory as the default in Zen's profile registries, including
per-install defaults, so a plain `zen-browser` launch uses the same settings.
It preserves alternative profiles and backs up changed registry files under
`~/.local/state/omarchy-zen/`. It skips registry edits while Zen is running.
No bookmarks, sessions, preferences, or extension data are copied into Git.

Dark Reader does not consume managed theme settings. Its supported import
file lives at `~/.config/zen-managed/darkreader-mocha.json`: in the extension,
open Settings → Advanced → Import settings and select that file. It uses
Mocha background `#1e1e2e`, text `#cdd6f4`, and mauve selection `#cba6f7`.
Import again after changing the source file; browser sync is disabled so it
does not overwrite this machine’s managed preset.

### Rebuilding an Omarchy machine

1. Install chezmoi from Arch and authenticate GitHub to clone both repositories.
2. Initialize this source with `machine_type=omarchy`, then review the diff and
   apply. Use the Omarchy branch containing these changes until merged.
3. Run `omarchy-desk-setup input` and pair Synergy on the Mac. The native Linux
   service is masked automatically; Waynergy starts and reconnects by itself.
4. Run `omarchy-desk-setup tailscale`, enroll in the tailnet, then
   `omarchy-rustdesk-setup`. Configure clients with its printed public key.
5. Run `omarchy-desk-setup terminal`, `omarchy-desk-setup smb`, and
   `omarchy-zen-setup`. Import Dark Reader’s
   managed preset once.
   For an always-on desk host, run `omarchy-desk-setup always-on` as well.
6. Copy the AI repository’s Omarchy example config, substitute home and username
   paths, apply it, then run `dotfiles-ai-omarchy-setup`. Authenticate each AI
   provider separately.
7. Run `omarchy-espanso-setup` for the package, then set `espanso_enabled = true`
   in the chezmoi data and apply again for `config/`, the service and startup.
   Enroll the host in private Git when its rollout step is due, as described
   under Espanso configuration. Test on both built-in and remote keyboards. See
   `~/.config/omarchy-host/next-steps.md` for the interactive sign-ins, transfer,
   theme import, and access checks.

Configuration and installation are reproducible; authentication is interactive.
To preserve the RustDesk server’s identity across a wipe, securely back up
`/var/lib/rustdesk-server` outside the laptop before wiping and restore it
before starting its services. Otherwise it generates a new key and clients
need updating. Likewise, back up Synergy’s paired private certificate and
Waynergy trust hashes securely, or pair again. Never place these secrets,
Tailscale enrollment state, provider credentials or Samba passwords in Git.

### Kitty terminal

Try Omarchy uses `foot` only: it deploys neither Kitty nor its configuration.
The rest of this section describes the bare-metal profile.

Run `omarchy-desk-setup terminal` to install Arch’s Kitty package and
`ttf-monofur-nerd`, then select Kitty through Omarchy’s default-terminal command.
Chezmoi owns `~/.config/xdg-terminals.list`, the shared Kitty configuration,
Mocha palette, and portable snapshot scripts. macOS titlebar configuration
is rendered only on macOS; the Linux profile adds Cmd/Super+T for a new tab
and Cmd/Super+N for a new OS window.

Open Kitty with Cmd+Enter from the Mac or Super+Enter on the built-in keyboard,
or choose Kitty from the Cmd+Space app launcher. Cmd+C/V use Omarchy’s
terminal-aware copy/paste dispatch and Kitty’s explicit Insert mappings.
Ctrl+Shift+C/V remain available as direct terminal shortcuts. Drag to select
text before copying. Ctrl+Cmd+T now toggles floating/tiling; Cmd+T passes
through to the application instead.

Fonts use the Mac configuration’s Monofur Nerd Font at 14pt. The existing
macOS workspace session files contain project-specific paths and are not
deployed to this new laptop. The optional xonsh shortcut still requires
xonsh to be installed separately.

### Controlling this Omarchy desktop with RustDesk

Run `omarchy-rustdesk-client-setup` in a terminal. It installs `rustdesk-bin`
through Omarchy’s AUR workflow, enables the packaged `rustdesk.service` at boot,
and applies the managed private-server settings through RustDesk’s CLI.
It reads the local server’s current public key and Tailscale address when
available, so rebuilding that server does not leave this client pointed at
a stale key. The fallback routing preset is in
`~/.config/rustdesk-client/server.json`.

The client’s device identity and access credentials are runtime state and
stay outside Git. Open RustDesk from the app launcher, enter its displayed ID
on the Mac/iPhone, approve the incoming connection, and select the screen
when the Wayland portal asks. Set a permanent access password through
RustDesk’s Security settings if needed; never commit it.

The server’s boot readiness and the desktop client’s availability differ:
the standard RustDesk client has experimental Wayland support, and this
Hyprland profile does not provide remote login-screen access. Screen capture
and remote input must be verified in an active, logged-in desktop session.
The packaged root service handles input injection; do not make `/dev/uinput`
world-writable as a workaround.

### Encrypted recovery archive

Run `omarchy-recovery-backup` in Kitty after setup and copy the resulting
`~/Shared/Recovery/*.tar.gz.age` off this laptop. The helper briefly stops
active RustDesk and Samba services to copy their databases consistently,
encrypts directly with your configured chezmoi age recipient, and restarts
the services. It includes RustDesk identities, Samba password hashes,
Synergy certificates, Waynergy trust, local chezmoi configuration and available
Codex/OpenCode authentication. It never writes a plaintext archive.

Keep the matching age private identity safely on another device. Verify the
archive there before wiping, for example with
`chezmoi decrypt omarchy-YYYYMMDD-HHMMSS.tar.gz.age | tar -tzf -`.
To restore on a rebuilt machine with the same username, decrypt and extract
the archive into `/` while RustDesk and Samba are stopped, then rerun the
managed setup commands. Local configurations contain the original home and
state paths; update them if the username changes. Enroll Tailscale again.
The archive contains credentials: keep it encrypted and outside Git.

Zen's user desktop entry opens `~/.zen/omarchy` explicitly, so launching it
from the app menu or a link uses the managed profile instead of a profile picker.

### Always-on access

Run `omarchy-desk-setup always-on` in Kitty to install the managed logind
drop-in and enable Tailscale SSH. On external power, closing the lid does not
suspend the laptop; battery lid behavior remains unchanged. Automatic idle
suspension is disabled. Explicit sleep/shutdown and power loss still stop
network access. The existing five-minute desktop lock is retained and does
not stop the system services. RustDesk registration/relay, Samba and Tailscale
run at boot independently of the desktop session.

From another authenticated tailnet device, use `ssh tis@100.86.125.94` (substitute
the rebuilt host's username/IP). Tailscale supplies SSH authentication and
authorization, so no separate SSH daemon or public SSH port is required.
The tailnet policy must permit both network and SSH access; its default rule
allows access to your own devices and may require browser reauthentication.

RustDesk's current Wayland client does not guarantee access to the login screen
after logout. Screen capture and unlocking an idle-locked Hyprland session must
be tested from the actual remote client. Omarchy's existing desktop autologin
starts the session after boot, but the encrypted root disk must first unlock;
neither RustDesk nor ordinary SSH is available at that early disk prompt.
No disk-unlock or desktop-login security settings are changed by this helper.

For long-lived server availability, review this device's key expiry in the
Tailscale admin console and disable expiry there if that matches your policy.
Enrollment and expiry are tailnet state, not settings chezmoi can recreate.

### Espanso configuration

Espanso is an explicit per-machine opt-in. With `espanso_enabled = true` in the
chezmoi data, this source manages `config/default.yml` under the platform Espanso
config root, one graphical user service on Linux and its enablement. The ARM64
Try Omarchy guest builds a reviewed, checksum-pinned native package from source
through `omarchy-apps`. The HP keeps `espanso-wayland-bin`, which
`omarchy-espanso-setup` installs and verifies; the helper no longer writes config,
registers a service or copies anything into a private source. The daemon never
runs as root: the package grants `cap_dac_override+p` to the binary alone so it
can read input devices, and the start script refuses to launch an uncapped binary.
The first-run wxWidgets wizard, which crashes with the prebuilt Debian executable
on this Arch installation, is skipped. Search and forms still use that GUI library
and need separate verification.

Personal matches belong only to private Git. This source ignores every Espanso
`match/` tree in Git and chezmoi on Linux and macOS; never add snippet contents or
a configuration archive here. To enroll a machine, set `espanso_private_checkout`
(the private checkout path) and `espanso_private_origin` (its Git URL) in the
chezmoi data. A normal full `chezmoi apply` then runs `espanso-match-sync`, which
validates the checkout and its origin, fast-forwards it, accepts only top-level
YAML files, parses them and replaces changed match files once. Targeted applies,
`diff`, `status` and dry runs execute none of it; `diff` and `status` always list
the idempotent always-run scripts `start-espanso.sh` and, when enrolled,
`load-espanso-matches.sh`, and any other status line remains drift. The sync never pushes: publish an edit by committing and pushing
from the private checkout. A modified live match
file, a local file whose name arrives from private Git, a divergent checkout, an
offline origin or invalid YAML stops the whole sync with a reason code and leaves
live matches untouched. Replaced and removed files stay as owner-only preimages
under `~/.local/state/espanso-match-sync/preimages`; restore one only after
checking for newer edits. Removing the enrollment keys stops the sync and leaves
every match in place. Chezmoi does not delete a target that leaves the source:
after turning `espanso_enabled` off, the config, the unit and its enablement stay
as they were last applied, so the daemon keeps starting at login until you run
`systemctl --user disable espanso.service` and remove `config/default.yml`, the unit
and `~/.local/bin/espanso-match-sync` by hand.

Espanso's generated sample `match/base.yml` is never adopted. Enroll before the
first daemon start, or remove the sample before enrolling an existing
installation, because the sync refuses to overwrite it.

The recovery helper still includes the live Espanso configuration and the retired
local private source (`~/.config/chezmoi-private`, `~/.local/share/chezmoi-private`)
in its encrypted archive. Recreate and verify the off-machine backup after
changing those files. Wayland Espanso reads kernel input devices; expansions from
Waynergy's compositor-level virtual keyboard require separate verification and
are not guaranteed by installing Espanso.

### KVM virtualization on the HP

The HP ENVY 13 (`omarchy`, x86_64) gets its KVM/libvirt stack from
`hp-virtualization-setup`, which an interactive `chezmoi apply` runs on that
machine alone. It installs QEMU, libvirt, virt-manager, dnsmasq and swtpm
without a system upgrade, adds `tis` to the `libvirt` group, enables the daemon
and the default NAT network, and adds three `virbr0` rules so UFW's DROP forward
policy does not strand guests. No firewall default policy changes. With VT-x
still off in firmware the helper installs everything and then prints the BIOS
path; only you can enable Virtualization Technology and reboot
(`sudo systemctl reboot --firmware-setup` enters Setup directly). Run the helper
again afterwards until it prints Ready. Other machines, including the Try
Omarchy guest that shares the hostname `omarchy`, never receive it. See the
[virtualization contract](docs/specs/host_tool_maintenance/features/hp-virtualization.md).

### Proton Mail on Omarchy

Every Omarchy machine (`omarchy` and `omarchy-try`, ARM64 or x86_64) receives
`setup-proton-mail.sh` from an interactive `chezmoi apply`. It installs
`protonmail-bridge-core` and `thunderbird` when missing, without a system
upgrade, and enables the package's user unit, which runs the headless Bridge.
The Proton sign-in stays yours, once per machine: run `protonmail-bridge-core`,
then `login` and `info`, and create the Thunderbird account from the settings
and Bridge password that `info` shows (IMAP `127.0.0.1:1143`, SMTP
`127.0.0.1:1025`). The Bridge listens on loopback only; confirm with `ss -ltn`.
An apply without a terminal leaves a missing package pending and fails the
script, so the next interactive apply retries. See the
[Proton Mail contract](docs/specs/host_tool_maintenance/features/proton-mail-bridge.md).

## Headless Fedora / Pi400

The `fedora-server` profile manages shared terminal tools without desktop or
hardware configuration. Explicit `homelab_target=pi400` additionally manages public
homelab service inputs; private enrollment and data remain local. Dotfiles-ai owns
the separate native Linux Codex role. Follow the [reproduction and recovery runbook](docs/specs/homelab_topology/PI400-REPRODUCTION.md).
