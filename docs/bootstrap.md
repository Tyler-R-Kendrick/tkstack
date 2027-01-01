# Install and reconcile a destination

Run the trusted checkout's `install.sh` from any directory. With no arguments it installs personal defaults into your home. For a repository, pass `--target /absolute/repo --scope project`. Setup prints both paths. The checkout supplies shared package code and generated discovery views. The destination owns its steering, startup instructions and `.tkstack/tkstack` runner.

Setup creates an ignored `.tkstack/.scratch/` for task drafts and notes. Use the `scratch` skill to isolate, promote, and clean up. Promote durable artifacts to their tracked path; never commit scratch. Other `.tkstack` namespaces stay with their helpers.

Run setup again to refresh [PR evidence defaults](harnesses.md#pr-evidence-defaults) for existing installations.

## Lifecycle

1. Preview with `--dry-run`, then run the same command to apply. A home install fetches current upstream sources and provisions tool runtimes before linking the catalog. It needs network and Git. Node.js, uv, and Python use isolated environments, and each Python environment selects an interpreter compatible with those packages.
2. Verify with `--check`. `--status` reports prerequisites and integration status, and on an adopted project also runs the workspace policy. Elsewhere run `~/.tkstack/tkstack status`, with `--project /absolute/path` before `status` for one workspace. Reload the agent to see native discovery.
3. Repeat setup to refresh upstream versions, sources, and tools. The receipt records profile, hosts, generations, and links. An implicit personal profile moves to the catalog; `--profile personal` keeps the smaller set. Repeat `--harness` for more hosts. Reapplying reconciles owned links and keeps unrelated commands. A failed update restores what it can and reports the rest. An online rerun rebuilds a deleted generation; uninstall removes that generation's remaining links.
4. Remove one target with `--target /absolute/repo --uninstall`. Foreign instructions, modified foreign hooks, project-owned constraints, and durable learning state stay. The source checkout and other consumers keep their configuration.

A foreign destination or a manually edited owned instruction section stops setup. Read the reported path, reconcile the owners, and rerun. A nonempty Codex override can shadow the startup file. Moving the source breaks absolute links; uninstall from the original location first. Use a separate checkout to test a new revision.

`TKSTACK_OFFLINE=1` skips update checks and uses the saved generation, or the bundled snapshots when none exists. A first offline install cannot provision missing tool runtimes. Project setup links the selected skills without fetching or changing project dependencies.

## Home and project ownership

Codex loads user instructions from `$CODEX_HOME/AGENTS.md` or `~/.codex/AGENTS.md`. Claude reads `~/.claude/CLAUDE.md`. Home pointers use absolute paths so the active project can live anywhere. In project scope, setup maintains an owned block in `AGENTS.md` and a Claude import if selected. The rest of each file remains project-owned. The [harness table](harnesses.md) gives skill directory placement.

A project catalog install exposes the bundled skill catalog to Codex and Muse, including Cursor-origin skills. Both hosts share the project skill directory and the same Codex views, so either can reconcile those links. Home installs keep each source's host placement. Skill instructions are portable; host tools, agents, hooks, and credentials need their own configuration.

## Pstack in Codex

After installation, start a fresh Codex session and invoke `$poteto-mode`, or `$create-formal-verification-skill`, `$maintain-formal-verification-skill`, and `$statechart`. The Pstack 0.15.51 snapshot keeps upstream bytes. `teach` and `unslop` install as `pstack-teach` and `pstack-unslop`; generated views use `pstack-teach` and keep the personal `unslop`.

Treat Cursor subagent and model names as roles, using only tools and models the session offers when delegation is authorized. `setup-pstack`, Cursor Custom Modes, and `/loop` have no Codex equivalent. Skill links do not register Cursor agents or rules as Codex plugins. Statechart needs Node, Bun or Deno, Java 11 or later, and pinned TLC via mise or `TLA2TOOLS`. Its Lean extraction runs project Lean code; point it only at a trusted tree. Network, credentials, and Benny automation stay separate; installation starts none.

External Git project roots receive exact link paths and exclude the local `.tkstack/` directory in `info/exclude`. `.gitignore` ignores `.scratch/`. Team instructions stay visible. Do not commit machine-specific symlinks, scratch, or runtime state. Setup refuses existing instruction blocks, link destinations, and hook managers.

## Adopt team constraints

For the typed checker and hook, [provision the locked runner dependencies](runner.md#execution-contract). `./install.sh --target /absolute/project --adopt` seeds `.constrain/config.json` and an empty review inventory, with zero approved Python tests and a small policy-file budget. Set budgets, globs, and reviews for real risks before committing. Existing policies stay with the team. Check with `.tkstack/tkstack skills constrain -- native check --repo .`. Serena indexing needs a project target outside your home and this checkout. See [constraint selection](../skills/constrain/SKILL.md).

Add `--constraint-hook` to install the staged gate in Git's default hooks directory. If a team owns that hook, call `.tkstack/tkstack skills constrain -- native check --repo . --staged` from its manager, or run the checker in CI at a reviewed revision. Switching managers removes the original hook when its contents still match. Stage the project policy with the change. Maintainers can opt in with native Git configuration. See [the documentation gate](documentation.md).

## Bootstrap integrity

The default bootstrap clones the current Git branch and fast-forwards a matching checkout. `TKSTACK_REV` selects a checkout and must match the origin, revision, and clean tree. A local checkout is updated by its owner or dotfiles host; home setup refreshes its bundled upstream tools.

Without Git, supply `TKSTACK_TARBALL_SHA256` from a trusted channel and either the full `TKSTACK_REV` or an HTTPS `TKSTACK_TARBALL`. The script checks downloaded bytes, archive paths, and symlinks. A trusted tarball refresh keeps local state. `TKSTACK_HOME` selects the source. An unrelated checkout requires `TKSTACK_TRUST_HOME=1`.

Use Python 3.11+ or `TKSTACK_PYTHON`. Otherwise the bootstrap downloads the current uv release, checks its published checksum, and installs current stable Python 3. A separately downloaded bootstrap acquires its source before the checkout preview reads local files.

## Automatic updates

Dependabot groups weekly Actions, Evalify and Lintify npm, and pip only where `requirements.txt` exists (maf, copier). ESLint majors stay ignored ([lintify](lintify.md)). It skips `requirements.in` and hash locks.

`vendor-sync.yml` runs weekly and on dispatch as a draft. It updates only an open PR from `automation/vendor-sync` to the default branch. After a merge it opens a new draft. Lock notes show review notices first and truncate after 12,000 characters. A maintainer marks the draft ready after CI. A license change exits non-zero and opens nothing. `integrations/refresh_locks.py` relaxes direct `==` pins, runs `uv pip compile --upgrade` (hash-pinned uv 0.14.0), writes those pins, and recompiles with the header and `--generate-hashes`. The shared skillify and codify header is compiled once and copied. Rebuild a snapshotted `workflow.lock.json` first. Aliases stay in ignored `.tkstack/`.

A `GITHUB_TOKEN` push starts no other workflow. Publish runs `gh workflow run skills.yml --ref automation/vendor-sync`; checks attach to that head. Allow Actions to create pull requests. Devcontainer updates are off (no Dockerfile; a feature tag drops `@sha256`). Change the Lean URL, archive, and `sha256sum --check` pin in `skills.yml` together.
