# Neorg notes on mbp-omarchy

## Domain and scope

Owner: dotfiles maintainer. Target: `mbp-omarchy` only. Risk: routine: user-level
files that already run on the host, captured verbatim. Delivery: draft PR into
`main`, carried by OMARCHY-WORKSPACE-SLOTS-001 because it adds a bind to the
same Hyprland bind file.

Scope: the `omarchy-notes` launcher, the `SUPER + SHIFT + O` bind that
replaces Obsidian, and the Neovim plugin spec and `omarchy_notes` module. Out
of scope: the notes themselves (`~/Documents/Neorg`, private), the Omarchy
Neovim distribution and its lock file, and every other machine.

## Terms

| Term | Meaning |
|---|---|
| notes workspace | `~/Documents/Neorg`, created on first use; `workspace.open` requires owner-only permissions |
| launcher | `~/.local/bin/omarchy-notes`: focus the existing notes window or start `kitty --class omarchy-neorg-notes nvim +NotesHome` |
| `NotesHome` | Neovim user command that opens the workspace index |
| `omarchy_notes` | Neovim module: workspace scan, outline operations, a local link graph and the `<leader>n` menu |

## History (2026-12-06)

The setup was built on the host on 2026-12-01 and existed only there: no
source file, nothing chezmoi-managed, and the bind only in the deployed
`~/.config/hypr/bindings.lua`. An apply from `main` would have dropped the
bind. The operator chose to keep the setup, so it is captured verbatim.

## Behavior

| Given | When | Then |
|---|---|---|
| mbp-omarchy | chezmoi applies | Launcher, plugin spec, module and bind are managed, byte-equal to what ran on the host on 2026-12-01. |
| Any other machine type or hostname | chezmoi applies | None of it is managed; the repository's own Neovim configuration does not load the plugin. |
| No notes window | `SUPER + SHIFT + O` | A Kitty window of class `omarchy-neorg-notes` opens Neovim on `NotesHome`. |
| A notes window exists | `SUPER + SHIFT + O` | That window is focused and nothing else starts. |
| No notes workspace yet | `NotesHome` first runs | `~/Documents/Neorg` is created with owner-only permissions and seeded with `index.norg`, `inbox.norg` and `practice.norg`. |

**Text Equivalent:** only mbp-omarchy receives the notes setup, unchanged
from the host. The bind opens or focuses one dedicated notes window, and
Neovim seeds a private workspace on first use. Owner: dotfiles maintainer;
revise the table when the launcher, the module or the scope changes.

## Contract

- Sources: `dot_local/bin/executable_omarchy-notes` (mode `755`),
  `private_dot_config/nvim/lua/plugins/omarchy-notes.lua`, and
  `private_dot_config/nvim/lua/omarchy_notes/` with `init.lua`,
  `workspace.lua`, `outline.lua`, `graph.lua`, `graph.py`, `graph.js`,
  `graph.html` and `graph.css`.
- `.chezmoiignore` re-includes them for `machine_type` `omarchy` with a
  `mbp-omarchy` hostname and ignores them everywhere else. chezmoi gives every
  `!` pattern priority over ignores, so the `remote-workspace` profile, which
  also manages this repository's Neovim tree, now re-includes that tree level
  by level and lists its plugin specs by name instead of `!.config/nvim/**`.
  A new plugin spec must be added to that list; a test fails until it is.
- `private_dot_config/hypr/bindings.lua.tmpl` replaces `SUPER + SHIFT + O` on
  mbp-omarchy only; other Omarchy hosts keep Obsidian on that chord.
- The plugin spec pins Neorg and its dependencies by commit and builds two
  Tree-sitter grammars with `cc` and `c++`. Those tools, Neovim, Kitty and
  `jq` come from the Omarchy install.
- The notes workspace holds private content and is never a chezmoi target.

## Validation

`uv run --group test pytest tests/test_omarchy_mbp_notes.py` checks the managed
set on three profiles, the bind on mbp-omarchy only, the launcher's syntax and
mode, and compiles each Lua file with `loadfile` (never executed) where a Lua
interpreter exists. On the host, `chezmoi apply --dry-run` reports nothing to
change and `SUPER + SHIFT + O` focuses the notes window.

## Rollback

Revert the change. The host keeps the files; they only stop being managed.

## Gate Ledger

| Gate | Status | Evidence |
|---|---|---|
| Test-driven implementation, Refactor | passed | Commits `c31533e` and `6a6b3ac`; managed set on three profiles, bind, launcher, Lua compiled with `loadfile`. |
| Review/Integrate | passed | Carried by OMARCHY-WORKSPACE-SLOTS-001; GitHub Tests workflow on every head. |
| Deploy | passed | Ten files on mbp-omarchy are byte-equal to the sources and under management since 2026-12-06; the apply changed nothing. |
| Maintain/Retire | passed | Rollback above; the plugin list for `remote-workspace` is guarded by a test. |
| Release | not applicable | No package or versioned executable is published. |

## Visual Evidence

| Concern | Decision |
|---|---|
| Boundary, interaction, state, data/trust, schema, dependency/deployment, quantitative | `not_applicable`: a verbatim capture with a scope rule, fixed by the behavior table and the contract list; no transport, stored schema or measured trade-off. |
