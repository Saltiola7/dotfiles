# Proton Mail on Omarchy: headless Bridge and Thunderbird

Scope: the Omarchy-family Linux roles (`omarchy` and `omarchy-try`) on ARM64
and x86_64. Personal chezmoi owns one change-triggered setup script and its
allowlist entries. The distribution owns the two packages, the user unit and
the Bridge binary. The Proton account, its sign-in, the Bridge password and the
Thunderbird profile stay operator-owned, one sign-in per machine. No
credential, mailbox content or machine path lives in this source.

## Behavior and contract

| Given | When | Result |
|---|---|---|
| Role is `omarchy` or `omarchy-try` on Linux ARM64 or x86_64 | Source is applied | `setup-proton-mail.sh` is managed. No other role, OS or architecture receives it. |
| A package is missing and stdin is a terminal | Script runs | `omarchy pkg add` installs the missing ones among `protonmail-bridge-core` and `thunderbird`. No database refresh, system upgrade or reboot. |
| No package is missing | Script runs | No install command runs, with or without a terminal. |
| Any state | Script gets past the package step | `systemctl --user enable --now protonmail-bridge.service`. |
| A package is missing and stdin is not a terminal | Script runs | Nothing privileged. The missing packages are named on stderr and the script exits 1, so chezmoi runs it again on the next apply. |
| Everything converged | Script runs | No sudo. One `ready` line. |
| Package install or unit enable fails | Script runs | Exit non-zero at that step and no `ready` line. A rerun repeats only what is missing. |
| Script has run | It ends | It names the one-time Bridge sign-in. It never signs in, reads, stores or prints a credential, or configures Thunderbird. |

The script is `run_onchange_after_setup-proton-mail.sh.tmpl`. chezmoi runs it
after the other targets when its rendered content changes, and records it as
done only after a successful run; that is what keeps a noninteractive first
apply from silently skipping the install.

## Trust and security

- **Privilege.** The only privileged call is Omarchy's own package helper. It
  receives two package names and installs only what is missing, without a sync
  or a system upgrade.
- **Credentials.** The Bridge asks for the Proton sign-in itself and keeps it
  in the session keyring. The script passes nothing to it and reads nothing
  back. Revoking a machine is a session revocation in the Proton account.
- **Listeners.** The package unit runs the headless Bridge with
  `--noninteractive`. Its IMAP (port 1143) and SMTP (port 1025) listeners must
  stay on loopback; this source never exposes them to a network.
- **Data at rest.** The Bridge caches decrypted mail and its vault under the
  user's configuration, cache and data directories. Retiring a host removes
  them.
- **Unit.** The unit file is the package's own, with its hardening. This source
  enables it and changes nothing in it.

## Rollout and rollback

Apply interactively on each Omarchy host. The script installs and enables the
unit, then prints the per-machine step:

1. `protonmail-bridge-core`, then `login` with the Proton address, password
   and second factor, then `info`.
2. In Thunderbird, create the account from the settings and the Bridge password
   that `info` shows: IMAP `127.0.0.1:1143` and SMTP `127.0.0.1:1025`. The
   first mailbox sync starts after the sign-in.

Check before relying on it: `systemctl --user is-active protonmail-bridge.service`
prints `active`, and `ss -ltn` lists ports 1143 and 1025 on `127.0.0.1` only.
The unit already runs before the first sign-in: on the first host it stayed
active with zero restarts and both listeners on loopback, and it logs that it
generates a new vault key. Whether that key reached the keyring is confirmed
only by the first `login`.
Each host runs its own Bridge and keeps its own sign-in, local cache and Bridge
password; mail stays in step through Proton's servers. IMAP message numbers are
local to each Bridge, so scripts and agents key on Message-ID.

To retire on one host: `systemctl --user disable --now protonmail-bridge.service`,
remove the two packages if nothing else needs them, delete the three
`protonmail/bridge-v3` directories under `~/.config`, `~/.cache` and
`~/.local/share` to erase the vault and the decrypted cache, and revoke the
session in the Proton account. Then remove the two declarations.

## Visual Evidence

State: required, the transition table above. Boundary and data/trust: required,
the diagram below. **Text equivalent:** the setup script installs two packages
through Omarchy's package helper and enables the package's user unit. The
Bridge signs in to Proton, stores its credentials in the session keyring and
caches decrypted mail under the user's data directory. It serves IMAP and SMTP
on `127.0.0.1` only, to Thunderbird and local agents. Nothing enters Git.
Interaction, schema, deployment diagram and quantitative chart:
not_applicable; the script has no retry, approval handoff or persistent schema,
no topology beyond one host, and no measured value.

```mermaid
flowchart LR
    accTitle: Proton Mail trust boundaries on one Omarchy host
    accDescr: The setup script installs two packages through Omarchy's package helper and enables the package's user unit. The Bridge signs in to Proton, stores credentials in the session keyring and caches decrypted mail in the user's data directory. It serves IMAP and SMTP on 127.0.0.1 to Thunderbird and local agents.
    S[setup-proton-mail.sh] -->|omarchy pkg add| P[protonmail-bridge-core and thunderbird]
    S -->|systemctl --user enable --now| U[protonmail-bridge.service]
    U --> B[Bridge]
    B -->|sign-in over HTTPS| PR[Proton]
    B -->|credentials| K[Session keyring]
    B -->|decrypted mail| D[User data directory]
    B -->|IMAP 1143 and SMTP 1025 on 127.0.0.1| C[Thunderbird and local agents]
```

Canonical source: this file. Owner: dotfiles maintainer. Change trigger: the
package set, the unit, the keyring, the listener scope or the retirement steps.
