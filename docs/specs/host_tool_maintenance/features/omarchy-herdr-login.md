# Omarchy: start Herdr after OpenCode readiness

Personal chezmoi owns `herdr.service` on native and Try Omarchy. The user
manager owns the startup transaction. `dotfiles-ai` owns
`opencode-shared.service`, including its startup readiness checks.
The private pane map and interactive Bash recovery below remain Try
Omarchy-only. Remote-server services are a different profile.

## Behavior and contract

| Given | When | Result |
|---|---|---|
| Managed OpenCode and Herdr, saved sessions | Graphical login requests `herdr.service` | `Wants=` requests the AI unit and `After=` waits for its startup job, including readiness. Herdr then performs native resume in the saved panes. |
| OpenCode unit absent or unable to start | Herdr's ordering wait ends | Herdr still starts. The existing client guard handles incompatible or unavailable service; recover manually after repair. |
| Both units managed | Both stop jobs are queued | The user manager stops Herdr before the OpenCode backend. |
| Previous login entry is a managed regular file | The reviewed guest targets are applied | `graphical-session.target.wants/herdr-pane-reconcile.service` becomes a relative symlink to `../herdr-pane-reconcile.service`. Applying it does not run the oneshot. |
| Graphical login, mapped layout | The oneshot runs after `herdr.service` | Fill missing tabs/splits in uniquely identified workspaces. Never send keys, signal clients, or run commands inside existing terminals, even on repeat invocation. |
| Fresh interactive Herdr Bash in the default session | Its own startup child proves the root shell PID, foreground terminal, unique workspace/tab, pane ordinal, working directory and a valid local session mapping | Start the existing direct OpenCode binary with the exact session ID as an argument. On exit Bash continues. No terminal input, agent prompt or automatic permissions. |
| Occupied pane, nested shell, noninteractive shell, unknown layout, missing map, unmapped/external directory or ambiguous identity | Login or shell startup | Leave the running program or shell alone. A failed lookup must not fall back to the focused pane, a guessed workspace ID or another directory. |

An already-interactive shell does not need to surrender its terminal for recovery.
Herdr 0.9.5 implements `pane run` as text plus Enter, not an atomic idle check.
The service therefore owns layout only; the first interactive Bash startup owns
its own optional client launch. The map stays private and the source owns no
session IDs or per-machine absolute paths. Missing clients and unsupported shells
remain usable as shells. This is graphical-login recovery, not headless boot.

## Rollout and rollback

Review and apply the AI service from its own source first. Apply the personal
`herdr.service` target and reload the user manager without restarting Herdr
or OpenCode. At an operator-selected cold login on each profile, verify the
service finished startup before Herdr resumed, compare exact saved pane-to-
conversation bindings with the live clients, and repeat after a normal
shutdown. If mappings still disappear, investigate separately. Roll back the
personal dependency first; withdraw the AI projection only at an appropriate
maintenance window.

For the separate Try Omarchy layout fallback, preview the helper, compatibility command, guest Bash
file, oneshot and login link together. Install the safe executables and unit
before enabling the link. Reload the Linux user manager without starting the
oneshot or restarting Herdr. Check the link with `readlink` and the dependency
with `systemctl --user show graphical-session.target -p Wants`. Verify a real
login separately when the operator chooses; never trigger it to test a patch.
To retire recovery, remove the login dependency and the guest Bash hook before
retiring helpers. Do not restore the former input-sending helper to an enabled
unit. Preserve the private map, Herdr state and all OpenCode sessions.

## Visual Evidence

State, boundary, interaction and dependency/deployment: required, the
transition table above. **Text Equivalent:** The personal user unit requests
and waits for the AI-managed backend before native Herdr resume, while a
failed or missing backend leaves Herdr usable. The Try Omarchy fallback
repairs layout and only a newly starting, identified root shell can launch
its mapped client; other panes retain their contents. Data/trust: required,
the local map stays private and no session data crosses the ownership boundary.
Schema and quantitative: not applicable; no map format or metric changes.
The host-maintenance owner updates the table when the unit or startup changes.
