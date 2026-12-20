# Host tool maintenance Engineering Profile

Owner: dotfiles maintainer. Deliverable: internal chezmoi-managed host configuration.
Languages: Bash, Zsh, Go templates and Python tests. Supported scope: existing
macOS machine roles, plus the Omarchy Try Linux guest for the explicitly scoped
toolchain slice that installs gcloud from a versioned archive and enables Chrome
accessibility for local automation, plus the Omarchy Linux `omarchy` role for
HOST-SDK-LINUX-001's Google SDK bootstrap and PATH selection. Other Linux/guest behavior must remain
unchanged unless explicitly included in a later slice. No new product UI or
public service is introduced.

The [Herdr login contract](features/omarchy-herdr-login.md) covers managed
OpenCode startup ordering on native and Try Omarchy Linux desktops.

The [RustDesk keyboard contract](features/omarchy-try-rustdesk.md) covers an
opted-in ARM64 Try Omarchy guest. Hyprland Lua selects an existing XKB map
for one virtual keyboard. Validate the compiled map, device selection and
operator-confirmed typing. Keep input events and typed content out of diagnostics.

Compatibility: preserve managed target paths, user credentials and histories,
external-state routing, Python minor pins, project dependency constraints and
guarded AI launchers. Package updates require consumer classification; production
environments and example-project are excluded. Other guest work is deferred.

Trust boundaries: shell environment selects executables; chezmoi source must not
overwrite unrelated user work or copy credentials into tests. Existing native
installers own binaries. Local fixtures use isolated HOME and no cloud credentials.

Authorities: pytest configured in pyproject.toml, affected shell syntax checks,
chezmoi rendering/diff and targeted apply, executable-resolution probes. Existing
terminal and AI ownership tests remain required for shared shell changes.

Lifecycle: kernel and Review/Integrate required; Deploy, Operate and Maintain/Retire
required for managed shell deployment. Release not applicable: no package or
versioned executable is published. Normal feature-branch draft PR into main;
preserve dirty primary checkout and reconcile only owned hunks after delivery.

## Visual Evidence

Boundary, interaction, state, data/trust, schema, dependency/deployment and
quantitative: not_applicable; this profile declares defaults, while each feature
contract owns its behavior and ordering evidence.
