# Host tool maintenance

[Omarchy Herdr login](features/omarchy-herdr-login.md) orders Herdr after
OpenCode readiness and documents the Try Omarchy layout repair fallback.

The [HP KVM virtualization contract](features/hp-virtualization.md) defines the
model-gated libvirt stack installer, its `virbr0` firewall exception and the
manual firmware step.

The [Espanso machine contract](features/espanso.md) defines desktop installation, settings and optional private shortcut synchronization.

The [Try Omarchy RustDesk keyboard contract](features/omarchy-try-rustdesk.md)
keeps Colemak-DH consistent between a MacBook sending key positions and a
local ZSA that already maps its keys in firmware. Only the opted-in guest
receives a device override.

The [Omarchy shell reliability contract](features/omarchy-shell-reliability.md)
explicitly extends this context to the Linux x86_64 Omarchy profile for a native
context-menu guard, sparse diagnostic capture and safe dead-log retention.

The [incoming RustDesk/Synergy handoff](features/rustdesk-synergy-handoff.md)
defines temporary Mac input ownership, prior-state preservation and recovery.

The [Raindrop connector contract](features/raindrop-mcp.md) defines one live
connector per authentication cache, offline resolution of the existing pinned
proxy, and direct Node ownership of its native lease.

The [media polling contract](features/media-polling.md) was retired with
SketchyBar; it is kept for history.

The [MBP panel brightness contract](features/omarchy-mbp-panel-backlight.md)
keeps the built-in display answering its brightness keys with one
kernel-independent panel wake per session.

The [AeroSpace keymap on Omarchy](features/omarchy-aerospace-keymap.md) resolves
MEH and HYPER workspace chords per monitor on Omarchy 4.6.

The [OmniWM contract](features/omniwm.md) replaces AeroSpace on the mac-mini
desk with the same shortcuts, and retires SketchyBar and the window borders.

The [Neorg notes contract](features/omarchy-mbp-notes.md) keeps the mbp-omarchy
notes launcher, bind and Neovim module managed, and nowhere else.

The [Linux standalone SDK contract](features/host-sdk-linux.md) defines the
shared baseline archive, the Linux bootstrap branches, Omarchy Bash PATH selection
and the rollout to every Omarchy-family Linux host.

The [Proton Mail contract](features/proton-mail-bridge.md) installs the headless
Bridge and Thunderbird on the Omarchy-family Linux roles and leaves sign-in to
the operator, one per machine.

Engineering Profile: [PROFILE.md](PROFILE.md). Authority: SSD toolchain recovery
Initiative in dotfiles-ai, INT-003, INT-012 and INT-022. Current slice:
HOST-SDK-LINUX-001. Risk: elevated; delivery: draft PR and targeted host
deployment to the Omarchy-family Linux hosts.

## Outcome and scope

Select the already-installed standalone Google Cloud SDK consistently in fresh
Bash and Zsh interactive and noninteractive login shells. The standalone SDK owns
the invoked commands; chezmoi owns PATH declarations. The primary's uncommitted
changes are independent evidence and must not be overwritten.

The shell-resolution slice wrote only dot_common_profile.tmpl, dot_zprofile.tmpl,
affected tests, and this context's documentation. It does not install, uninstall or update either
SDK, modify cloud accounts, contact cloud services, change uv selection, alter AI
launcher guards, remove Colima hooks or activate guests. Those remain later work.

HOST-SDK-LINUX-001 explicitly includes the Omarchy Linux roles (`omarchy` and
`omarchy-try`) for SDK bootstrap and PATH selection only; the profile's Linux and
guest deferral stays in force for everything else. It writes the bootstrap hook,
the Omarchy branch of dot_bashrc.tmpl, the guest allowlist in .chezmoiignore,
affected tests and this context's documentation. It does not authenticate, add
components, replace an existing SDK or touch installed macOS SDKs.

On Linux ARM64 and x86_64, the `omarchy` and `omarchy-try` roles also manage
`bootstrap-databricks.sh` and `bootstrap-acli.sh`. Each bootstrap owns only its
portable CLI (`databricks` and `acli`); workspace/site bindings, profiles, and
OAuth remain private.

OMARCHY-PROTON-MAIL-001 also includes both Omarchy Linux roles for
`setup-proton-mail.sh`. It installs `protonmail-bridge-core` and `thunderbird`
when missing and enables the package's Bridge user unit. The Proton sign-in, the
Bridge password and the Thunderbird account remain private per machine; see
features/proton-mail-bridge.md.

## Behavior and contract

| Given | When | Required outcome |
|---|---|---|
| Healthy SDK under HOME/google-cloud-sdk | Fresh Bash or Zsh login shell starts, interactive or not | gcloud resolves to that SDK before Homebrew |
| SDK bin already occurs later in inherited PATH | Shell initializes | Standalone precedence is restored, not skipped because the entry exists |
| No executable standalone gcloud | Shell initializes | No nonexistent SDK directory is introduced and existing selection survives |
| Shell initializes repeatedly | PATH is evaluated | Effective SDK selection remains stable; no network or installer runs |
| Managed AI guards and external state | SDK PATH changes | Existing OpenCode/Codex guards and state variables retain their behavior |
| Omarchy Linux host, standalone SDK executable | Omarchy `.bashrc` starts, interactive or not | `HOME/google-cloud-sdk/bin` is selected after `~/.local/bin` and ahead of every other entry, including when inherited later in PATH |
| Omarchy Linux host, SDK absent | Hook runs | The pinned archive for that architecture is verified, staged in isolation and published; see features/host-sdk-linux.md |
| Omarchy Try ARM64 guest | `bootstrap-gcloud.sh` | gcloud resolves to the checksum-pinned versioned Linux ARM archive under HOME/google-cloud-sdk through `~/.local/bin/gcloud`; no sudo, package refresh or system update |
| Supported Omarchy host with no Databricks CLI | `bootstrap-databricks.sh` runs | Verify the official v1.20.0 archive against the pinned architecture-specific SHA-256, probe the staged CLI in an isolated home, and publish `~/.local/bin/databricks` only if the path is still absent |
| Existing Databricks CLI or conflicting destination | Bootstrap runs | Preserve an existing executable; fail without replacement on a conflicting non-executable path |
| Supported Omarchy host with no Atlassian CLI | `bootstrap-acli.sh` runs | Verify the official v1.3.42-stable package and extracted executable against their pinned architecture-specific SHA-256 digests, probe the staged CLI in an isolated home, and publish `~/.local/bin/acli` only if the path is still absent |
| Existing Atlassian CLI or conflicting destination | Bootstrap runs | Preserve an existing executable; fail without replacement on a conflicting non-executable path |
| Download, integrity check, or staging fails | Bootstrap runs | Return failure, leave the destination unchanged, and discard the private staging directory |
| Omarchy Try guest | chezmoi applies | `chrome-flags.conf` gains `--force-renderer-accessibility=complete` once, and the session exports `GNOME_ACCESSIBILITY=1`; Chrome then registers with Linux accessibility when it starts |
| Omarchy Try guest | The flag is already present, or another machine role applies | The flags file and the session environment are left unchanged |
| Omarchy-family Linux host, a mail package missing | `setup-proton-mail.sh` runs in a terminal | `omarchy pkg add` installs only the missing packages among `protonmail-bridge-core` and `thunderbird`, then `systemctl --user enable --now protonmail-bridge.service` |
| Same host, a package missing, no terminal | `setup-proton-mail.sh` runs | Nothing privileged; the script exits 1 so the next apply retries |
| Same host, no package missing | `setup-proton-mail.sh` runs | No install command; the unit is enabled and started; one `ready` line |
| Other Linux/guest overlay | Configuration renders | No SDK activation; the existing route remains unchanged |

Databricks and Atlassian CLI bootstrap rollouts use a scoped chezmoi apply
after source review. Check `databricks version` and `acli --version`; an
existing CLI should need no download. The maintainer updates each release and
its architecture-specific hashes together. Updates to existing CLIs stay with
their existing owner. To retire a bootstrap, remove the hook from the managed
source; the binary and user profile remain in place.

Proton Mail rollout applies the reviewed script interactively on one Omarchy
host at a time; the per-machine sign-in and the loopback check are in
features/proton-mail-bridge.md.

Use native PATH assignment guarded by executable presence. Avoid adding aliases,
functions, wrappers or installing dependencies. Do not source the full interactive
common profile merely to fix noninteractive Zsh; limit its login-file change to
the SDK path. Preserve existing completion setup. A bare non-login shell inherits
its caller's environment; do not introduce BASH_ENV or Zsh global startup hooks.

## Validation and deployment

Before implementation, reproduce the inherited-PATH failure using fake executable
directories and isolated HOME, without real cloud credentials. Cover both shells,
present/absent SDK, and repeated initialization. Run affected pytest suites:
tests/test_terminal_environment.py and tests/test_ai_config_ownership.py plus the
focused regression. Validate rendered Bash/Zsh syntax. Real host validation checks
command resolution only; do not invoke kubectl or cloud authentication.

Deploy only reviewed common-profile and Zsh-profile targets after reconciling the
existing MISE_DATA_DIR hunk; preserve it even though it is outside this slice.
Retain preimages before targeted apply. A second targeted apply must be empty.
Rollback restores only those configuration preimages after checking for newer
edits; no credentials, databases, SDK installations or sessions are replaced.

## Gate ledger

Domain, Behavior, Spec, Contract, Test-driven implementation, Refactor,
Review/Integrate, Deploy, Operate and Maintain/Retire: required, pending.
Release: not_applicable; no published package. No gate exception is requested.

## Visual Evidence

State: required; the behavior transition table above is canonical.
Boundary, interaction, data/trust, schema, dependency/deployment, quantitative:
not_applicable; bounded source ownership and ordered validation are explicit prose,
with no new data transport, persistent schema or runtime topology.

**Text Equivalent:** when a healthy standalone SDK exists, shell initialization
gives it precedence even if inherited PATH already contains it. When absent,
initialization preserves existing selection. No installer or cloud operation runs.
Linux hosts follow [the Linux standalone SDK contract](features/host-sdk-linux.md).
Owner: dotfiles maintainer. Update this table when shell or selection scope changes.

## Graphify source handoff

Global Graphify CLI/dependencies and its matching OpenCode skill belong to
`dotfiles-ai`; its [update runbook](https://github.com/Saltiola7/dotfiles-ai/blob/main/docs/UPDATES.md#graphify)
is the single procedure owner. This host source no longer declares the package
or runs a Graphify installer. Declaration retirement does not uninstall or remove
an existing CLI, skill, graph/cache, disabled DKS runtime or cycle receipt.

The focused ownership and direct-downstream suites passed. A seven-profile native
chezmoi inventory showed only the old macOS installer target disappearing, with
no new or unrelated target changes. `GRAPHIFY-HOST-SOURCE` owns exact gates and
delivery evidence; this source-only handoff is not live activation approval.
