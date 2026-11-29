# Standalone Google SDK on Omarchy Linux hosts

Scope: personal Omarchy-family Linux roles. `omarchy` (bare metal, aarch64 and
x86_64) and the `omarchy-try` guest receive the standalone Google Cloud SDK
bootstrap and its PATH selection. Personal chezmoi owns the after-stage hook,
the Bash PATH entry and the guest allowlist entry. Authentication, extra
components and updates stay operator-owned. macOS keeps its delivered
bootstrap; this slice only moves the shared baseline archive.

## Behavior and contract

| Given | When | Result |
|---|---|---|
| Platform is not `Darwin:arm64`, `Linux:aarch64` or `Linux:x86_64` | Hook runs | No installation or removal; the existing route is unchanged |
| Healthy SDK under `HOME/google-cloud-sdk` | Hook runs | Return without download, update or configuration writes; newer versions and extra components remain |
| Existing directory without an executable `bin/gcloud`, or one that fails its isolated `version` probe | Hook runs | Fail visibly; preserve the directory and the probe evidence |
| Absent SDK on a supported platform | Hook runs | Download the pinned archive for that platform, verify its SHA-256, stage in an isolated HOME and `CLOUDSDK_CONFIG`, run the official installer, validate, then publish under `HOME/google-cloud-sdk`. No sudo |
| Declared Python missing (`python3` on Linux, `python3.12` from the Brewfile on macOS) | Hook runs | Fail with prerequisite guidance; the installer never downloads Python |
| Download, checksum, installer or validation fails | Hook runs | Preserve existing state and the staging directory; publish nothing |
| Destination appears during staging | Hook runs | Refuse to publish; keep both |
| Linux checksum step | Hook runs | `sha256sum` (coreutils) is used; the guest has no `shasum` |
| `HOME/google-cloud-sdk/bin/gcloud` is executable | Omarchy `.bashrc` starts, interactive or not | The SDK `bin` directory is prepended after `~/.local/bin` and ahead of every other entry, including when inherited later in PATH |
| No executable `HOME/google-cloud-sdk/bin/gcloud` | Omarchy `.bashrc` starts | PATH is untouched |
| `omarchy-try` source is applied | Ignore rules render | `bootstrap-gcloud.sh` is delivered; the rest of the guest allowlist is unchanged |

## Baseline

| Archive | `uname` | Version | SHA-256 |
|---|---|---|---|
| `google-cloud-cli-594.0.1-darwin-arm.tar.gz` | `Darwin:arm64` | 594.0.1 | `be292eb43820dbf4b2641f33e225a4ddc0255fe980a91d6fcb93f75e6a7d3e63` |
| `google-cloud-cli-594.0.1-linux-arm.tar.gz` | `Linux:aarch64` | 594.0.1 | `af2086c0b506282003f2392d9387d909201d0f64854900f3143f843347528814` |
| `google-cloud-cli-594.0.1-linux-x86_64.tar.gz` | `Linux:x86_64` | 594.0.1 | `c6fdba4cb1551b0da7c1d744eb0dfaf68b59861238d6a6b5ef6bad1ba596b567` |

Source: Google's install page, read on 2026-11-28; `linux-arm` is Google's name
for 64-bit ARM. Re-read that page before implementation: it lists checksums for
the current release only, so a newer release changes the version and all three
values together.

## Decisions

- One baseline for every archive. A fresh install is the same version on every
  host. The macOS change is the baseline number only; an existing macOS SDK is
  adopted exactly as before.
- Apply installs only when the SDK is absent. It never upgrades, downgrades or
  replaces a healthy SDK. `gcloud components update`, run by the operator,
  remains the update owner, so added components are never dropped by chezmoi.
- `shasum` is replaced by `sha256sum` on Linux only; macOS is unchanged.
- Linux requires `python3` on PATH, and the isolated install exposes only that
  interpreter and system tools, mirroring the macOS declared-Python rule.
  Google's installer is the single authority for the supported range (3.10 to
  3.15 on 2026-11-28); the Linux archives also ship a bundled interpreter. The
  rehearsal records which interpreter each host reports at startup.
- The guest's hand-installed SDK is renamed by the operator at deploy time, so
  the hook installs the managed baseline. The hook gains no replacement logic
  and no managed-install marker.
- Not pacman: Arch's `google-cloud-cli` is x86_64-only, and a second route would
  give hosts different versions and component sets.
- Non-goals: authentication and ADC, extra components (`kubectl`,
  `gke-gcloud-auth-plugin`), shell completion, `USE_GKE_GCLOUD_AUTH_PLUGIN`,
  automatic latest tracking, and removing the guest's hand-made
  `~/.local/bin/gcloud` symlink.

## Rollout and rollback

Each host gets a scoped apply of `.bashrc` and `bootstrap-gcloud.sh` after its
dotfiles source is synced to the merged commit. Preview with scripts excluded:
a chezmoi dry run does not sandbox script effects.

1. Try Omarchy guest (aarch64). The operator first renames the hand-installed
   `google-cloud-sdk` directory, then applies. Expect one archive download of
   about 91 MB.
2. mbp-omarchy (aarch64), then the HP and old-omarchy (x86_64). Reconcile each
   configured chezmoi source, then apply. One download per host (about 91 MB on
   ARM, 95 MB on x86_64).
3. On every host, check that `gcloud`, `bq` and `gsutil` resolve under
   `google-cloud-sdk/bin`, that `gcloud version` reports the baseline, and that
   a second scoped apply reports no diff and downloads nothing.

macOS hosts need no deployment: existing SDKs are adopted, and only fresh
installs use the new baseline.

To retire: remove the Linux branches, the PATH block and the allowlist entry,
then re-apply the same two targets. The installed SDK directory is left in place
for the operator to delete. Credentials under `.config/gcloud` are never read or
written by either path. On the guest, the renamed directory restores the
previous state.

## Visual Evidence

State: required, the transition table above. Interaction: required, the numbered
rollout above. Boundary, data/trust, schema, dependency/deployment and
quantitative: not_applicable; the owner, the five isolation constraints and the
single vendor archive answer those concerns without another diagram.

**Text equivalent:** apply installs the pinned, checksummed baseline only where
the SDK is absent and otherwise leaves a healthy SDK alone; Omarchy Bash selects
that SDK whenever its `gcloud` is executable; updates stay with the operator.
Owner: dotfiles maintainer. Update on installer, prerequisite, baseline or
rollout-policy changes.
