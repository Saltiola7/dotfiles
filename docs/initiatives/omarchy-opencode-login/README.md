# OpenCode ready before Herdr on Omarchy

The desktop operator should get the same saved conversations in the same
panes after graphical login, without starting the shared service manually.
Observed failure: Herdr resumes before the service exists; guarded clients
return 75. The same clients attach after service startup. This establishes
an ordering defect, not proof that all layout loss has the same cause.

## Approved ownership and contract

1. `dotfiles-ai` / `dotfiles_ai_distribution` supplies the workstation
   `opencode-shared.service` and its readiness semantics. Extend support for
   this feature specifically to both native and Try Omarchy managed Linux
   workstation profiles on supported architectures. Keep remote and headless
   selection separate. Use the existing native foreground service under
   the user manager, outside Herdr, with the same managed binary, user state,
   discovery and loopback policy as interactive clients. Do not import remote
   idle policy, lingering, fixed port policy or remote install hooks.
2. `dotfiles` / `host_tool_maintenance` owns graphical activation for both
   `omarchy` and `omarchy-try`. Herdr wants and starts after the AI unit.
   Pull it in through the Herdr start transaction; no second enablement
   requirement, shell launcher or dependency on graphical login completing
   first. Keep Herdr independently usable without the AI installation.
   Require no service restart on dependency failure or recovery.

**Interface:** success of the AI start job means an ordinary guarded client
can attach. Process execution, a listening socket or a successful status
exit alone are insufficient. Prefer native readiness when available; otherwise
reuse the client admission checks in a bounded startup step (within the
user manager's finite startup timeout). Check the private native registration,
authenticated loopback API, process identity and compatible version without
launching a client. Do not duplicate the protocol in personal configuration.
Preserve an existing compatible instance without taking it over. On conflict,
unavailability or mismatch report failure without replacing an existing
process or bypassing admission. Do not make readiness a continuous monitor.

## Visual Evidence

**Which owner allows resume?** Boundary, interaction, state, data/trust and
dependency/deployment: required, this ordered transition table for desktop
login. Schema: not applicable, no persistence change. Quantitative: not
applicable, no performance comparison.

| Given | When | Then |
|---|---|---|
| Managed desktop, saved layout, cold service | Graphical login requests Herdr | User manager starts the AI unit once; pending readiness holds Herdr startup. |
| Native registration is private and API identity matches | AI start succeeds | Herdr starts; native resume opens each mapped view once in place. Plain shells stay shells. |
| AI absent or readiness fails | Ordering wait ends | Herdr remains usable; existing client guards still apply. Operator handles exceptional recovery manually. |
| Healthy clients or active shells | Configuration reapplied | Preserve processes, database, layout and private mappings. Never send terminal input. |
| Normal logout with both units managed | Both stop jobs run | Stop Herdr before the backend; do not close clients first. Check saved bindings on the next login. |

**Text Equivalent:** The desktop asks systemd for Herdr. The AI owner alone
uses private service information to confirm readiness before releasing
normal resume. Failure leaves Herdr available without forced attachment;
reapply preserves work. Shutdown reverses ordering when both units stop.
The two maintainers update this table with changes to the service contract,
`herdr.service`, or the existing Omarchy Herdr login feature.

## Validation and rollout

- Distribution: render both workstation examples plus remote, headless,
  unrelated Linux and macOS controls. Exercise absent, delayed, already
  healthy, incompatible and failed startup with isolated state. Verify no
  second backend, no state-root drift, no leaked registration or session data,
  and unchanged remote service tests. Keep existing maintenance guards.
- Host: render both desktop roles and unrelated controls. Check unit syntax
  and transaction ordering including graphical target cycles. Run
  `tests/test_herdr_server.py` and `tests/test_omarchy_herdr_login.py`.
  In disposable systemd login tests use synthetic saved splits, duplicate
  views and unmapped shells. Compare pane-to-session identity and foreground
  clients, not just counts; check no exit 75 on healthy cold and slow starts.
  Test missing AI unit and failed readiness without blocking desktop login
  indefinitely. Confirm no automatic input or concurrent fallback launches.
- Both: use repository CI pytest groups (frozen environment in distribution),
  affected shell syntax, chezmoi diff and applicable public-content checks.
  No new suppressions. Recheck both upstream bases and profile selection
  before Build. Source tests cannot establish live acceptance.
- Draft PRs in dependency order. After review, supervised targeted apply
  of AI then host configuration and user manager reload without restarting
  active work. At an operator-selected normal login per role compare private
  pre-shutdown bindings with actual clients, confirm readiness before resume
  and separate service ownership, then repeat a cold login. Record only
  sanitized results. If bindings still disappear, investigate separately
  before extending scope. Roll back host ordering first, then withdraw the
  desktop AI projection at a safe maintenance window; preserve native state.

## Build handoff and gate ledger

The service slice delivered source in `dotfiles-ai` draft PR #483
(`89779b42c8acc4ba698fdef935e6b924e56b4112`). Desktop login can now be built
against that contract. Both changes still require review and supervised
integration before live activation.

Elevated reliability risk, managed deployment. Use existing committed
`docs/specs/host_tool_maintenance/PROFILE.md` and distribution's
`docs/specs/dotfiles_ai_distribution/PROFILE.md` and `PRODUCT.md` in their
respective repositories. Extend the existing Omarchy login feature and
distribution service documentation; clarify the desktop scope in both
profiles without expanding unrelated platform support. Review each context
README and CHANGELOG. Modules: systemd user units, chezmoi, shell, Python
and security where admission changes. No new UI, package or data model.

For both Build plans require domain, behavior, spec, contract,
test_driven_implementation, refactor, review_integrate, deploy, operate and
maintain_retire. Release not applicable: source-managed configuration, no
independent binary release. All results pending; no exceptions.

Distribution can start first; host render fixtures can be designed in
parallel. Serialize integration and rollout behind proven readiness.
One coordinator maintains the shared contract. Build must verify cross-repo
artifact availability, publication checks, receipts and preflight before
requesting registration. Neither live restart nor rollout is authorized by
this document.
