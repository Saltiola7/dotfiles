# Standalone Google SDK on Omarchy Linux hosts

Scope: personal Omarchy-family Linux roles. `omarchy` (bare metal, aarch64 and
x86_64) and the `omarchy-try` guest receive the standalone Google Cloud SDK
bootstrap hook and PATH selection in the shared Omarchy `.bashrc`. Personal
chezmoi owns the hook, the PATH entry and both allowlist entries. This slice
builds on OMARCHY-GUEST-TOOLCHAIN-001, which delivered the guest's archive and
its `~/.local/bin/gcloud` symlink; that symlink stays. Authentication, extra
components and updates stay operator-owned. macOS keeps its delivered
bootstrap; this slice only moves the shared baseline archive.

## Behavior and contract

| Given | When | Result |
|---|---|---|
| Platform is not `Darwin:arm64`, `Linux:aarch64` or `Linux:x86_64` | Hook runs | No installation or removal; the existing route is unchanged |
| Healthy SDK under `HOME/google-cloud-sdk` | Hook runs | Return without download, update or configuration writes; newer versions and extra components remain |
| Existing directory without an executable `bin/gcloud`, or one that fails its isolated `version` probe | Hook runs | Fail visibly; preserve the directory and the probe evidence |
| Absent SDK on a supported platform | Hook runs | Download the pinned archive, verify its SHA-256, extract into an isolated staging directory, validate with an isolated HOME and `CLOUDSDK_CONFIG`, then publish under `HOME/google-cloud-sdk`. No sudo |
| Absent SDK on Linux | Hook runs | No installer runs and no Python is declared: each Linux archive bundles its interpreter |
| Absent SDK on macOS without the Brewfile's `python3.12` | Hook runs | Fail with prerequisite guidance. Afterwards the official installer runs with usage reporting, PATH edits, completion and Python installation all disabled |
| Download, checksum or validation fails | Hook runs | Preserve existing state and the staging directory; publish nothing |
| Destination appears during staging | Hook runs | Refuse to publish; keep both |
| Checksum step | Hook runs | `sha256sum` on Linux, where the guest has no `shasum`; `shasum` on macOS |
| `HOME/google-cloud-sdk/bin/gcloud` is executable | Omarchy `.bashrc` starts, interactive or not | The SDK `bin` directory is prepended after `~/.local/bin` and ahead of every other entry, including when inherited later in PATH |
| No executable `HOME/google-cloud-sdk/bin/gcloud` | Omarchy `.bashrc` starts | PATH is untouched |
| `omarchy` or `omarchy-try` source is applied | Ignore rules render | `bootstrap-gcloud.sh` is delivered on every architecture; nothing else in either allowlist changes |

## Baseline

| Archive | `uname` | Version | SHA-256 of the versioned archive |
|---|---|---|---|
| `google-cloud-cli-594.0.1-darwin-arm.tar.gz` | `Darwin:arm64` | 594.0.1 | `2e51f02d41d0d5f405e64f4db55f75dbc71de0c92ee4172c67a3d418427775a1` |
| `google-cloud-cli-594.0.1-linux-arm.tar.gz` | `Linux:aarch64` | 594.0.1 | `ab9d36381e5e1de6efb4969ffa71d5c9b4765b7d4a534542dcb0360c062fbbe6` |
| `google-cloud-cli-594.0.1-linux-x86_64.tar.gz` | `Linux:x86_64` | 594.0.1 | `8fc798fd0638428551f80277a568112d08afcf9cafd967d1cf39ae0918df2a1d` |

Source: each versioned archive downloaded from `dl.google.com` on 2026-11-29;
`linux-arm` is Google's name for 64-bit ARM. Google's install page publishes
checksums for its unversioned downloads, whose bytes differ from the versioned
objects by eight bytes. Each unversioned download matched the page, and each
versioned archive's extracted content was identical to it. Before pinning a
new release, repeat both checks and compute the pin from the versioned
archive; never copy it from the page.

## Decisions

- One baseline for every archive. A fresh install is the same version on every
  host. The macOS change is the baseline number only; an existing macOS SDK is
  adopted exactly as before.
- Apply installs only when the SDK is absent. It never upgrades, downgrades or
  replaces a healthy SDK. `gcloud components update`, run by the operator,
  remains the update owner, so added components are never dropped by chezmoi.
- Linux runs no installer and declares no Python, following
  OMARCHY-GUEST-TOOLCHAIN-001. The archive's bundled interpreter is what
  `gcloud` reports at startup on both architectures.
- The `omarchy` machine type is an allowlisted profile. Its hook arrives by one
  explicit entry, the same class of fix as the guest allowlist, and a test
  holds both profiles to it.
- The guest's `~/.local/bin/gcloud` symlink stays. The PATH entry is what makes
  `bq`, `gsutil` and later components resolve on every Omarchy Linux host.
- Not pacman: Arch's `google-cloud-cli` is x86_64-only, and a second route would
  give hosts different versions and component sets.
- Non-goals: authentication and ADC, extra components (`kubectl`,
  `gke-gcloud-auth-plugin`), shell completion, `USE_GKE_GCLOUD_AUTH_PLUGIN`,
  automatic latest tracking, and removing the guest's symlink.

## Rollout and rollback

Each host gets a scoped apply of `.bashrc` and `bootstrap-gcloud.sh` after its
dotfiles source is synced to the merged commit. Preview with scripts excluded:
a chezmoi dry run does not sandbox script effects.

1. Try Omarchy guest (aarch64): already served by
   OMARCHY-GUEST-TOOLCHAIN-001. Verify only that `gcloud`, `bq` and `gsutil`
   resolve and that the hook is a no-op.
2. mbp-omarchy (aarch64), then the HP and old-omarchy (x86_64). Reconcile each
   configured chezmoi source, then apply. One download per host (about 91 MB on
   ARM, 95 MB on x86_64).
3. On every host, check that `gcloud`, `bq` and `gsutil` resolve under
   `google-cloud-sdk/bin`, that `gcloud version` reports the baseline, and that
   a second scoped apply reports no diff and downloads nothing.

macOS hosts need no deployment: existing SDKs are adopted, and only fresh
installs use the new baseline.

To retire: remove the `omarchy` allowlist entry, the PATH block and the two
Linux archive branches, then re-apply the same two targets. The installed SDK
directory is left in place for the operator to delete. Credentials under
`.config/gcloud` are never read or written by either path. The guest keeps the
state OMARCHY-GUEST-TOOLCHAIN-001 delivered.

## Visual Evidence

State: required, the transition table above. Interaction: required, the numbered
rollout above. Boundary, data/trust, schema, dependency/deployment and
quantitative: not_applicable; the owner, the isolation constraints and the
single vendor archive answer those concerns without another diagram.

**Text equivalent:** apply installs the pinned, checksummed baseline only where
the SDK is absent and otherwise leaves a healthy SDK alone; Omarchy Bash selects
that SDK whenever its `gcloud` is executable; updates stay with the operator.
Owner: dotfiles maintainer. Update on installer, prerequisite, baseline or
rollout-policy changes.
