# Integration readiness

A fresh dotfiles installation verifies selected links, launcher, steering and instruction ownership. Host trust, hook activation, service authorization and live tool calls have separate lifecycles. Use `~/.tkstack/tkstack status` from another project, or the project launcher after local setup. A standalone marketplace package follows its own client's activation rules.

| Integration | What TKStack supplies | Activation and observable check |
| --- | --- | --- |
| Serena | Current local runtime and project-specific stdio command | Run `install.sh --target /repo --serena-command` for its argv, register it in the client's project configuration, then inspect the active project. `--index-serena` runs only against that explicit directory. |
| Playwright and Firecrawl | Current Node runtimes and portable MCP definitions | Open the host's MCP tool inventory. Playwright browser provisioning is separate. Supply Firecrawl credentials through the host for operations that require them. |
| Vercel | Portable HTTP MCP endpoint | Enable the plugin, complete client OAuth and inspect available tools. |
| Graphify | Current runtime, catalog skills, Cursor rule and portable MCP definition | Supply a graph at the client-owned plugin data path and query it. [Graphify](graphify.md). |
| Caveman, Ponytail, Impeccable, RTK, Headroom | Current source material, selected skills or agents, plus RTK and Headroom runtimes | Enable an adapter only in a host you choose. Verify a benign event in that host. Proxy activation remains a separate operation. [Caveman](caveman.md). |
| fal, OpenDesign, Higgsfield, Stitch | Design/media procedures in their applicable profiles, plus the Higgsfield runtime | Select and authenticate the provider, then inspect a test result. OpenDesign needs its application; Stitch needs project access. |
| OpenWiki, WikiSkill, SkillOpt | Current source and procedures in catalog placement, plus the OpenWiki runtime | Configure the relevant model or host connection where required. [OpenWiki](openwiki.md) and [evaluation](skill-evolution.md). |
| Lever and GitHub Copilot | Catalog skills and repository-specific dial examples | Project owners choose their dials and native automations. [Lever](lever.md). |
| Constrain | Personal skill and project policy initializer | Adopt and review project policy, run the public checker, then exercise a failing staged change with the selected Git hook or CI job. [Bootstrap](bootstrap.md). |
| Landmines | Current published plugin and Oxlint runtime | Run its recommended config against selected JS/TS files. [Landmines setup](#landmines). |
| TokenEconomizer | Current default-branch clone at `.tkstack/runtime/integrations/tokeneconomizer`, with the observed revision in that directory's `sources.json` | Home setup registers each present supported harness, then `<clone>/plugin/scripts/te --host <host> status` prints host status. [TokenEconomizer](#tokeneconomizer). |

Native Claude, Cursor and Codex do not acquire the portable MCP document merely by running the dotfiles installer. Inspect the client's actual registration (for example, `codex mcp list`). Plugin-capable hosts load the portable document through their own plugin route. Keep secrets in client-managed credentials or its environment. The installer performs no provider sign-in or network smoke call. The [portable specification and client packaging notes](agent-plugins.md) describe the distribution boundaries.

For a Claude project, register Serena in that project's local configuration from its root:

```sh
claude mcp add-json --scope local tkstack-serena "$(~/.local/share/tkstack/install.sh --target "$PWD" --serena-command)"
claude mcp get tkstack-serena
```

For Cursor, use the returned executable and argument array under a named entry in the project's MCP settings. For Codex, use the same values under `[mcp_servers.tkstack-serena]` in trusted project configuration and inspect `codex mcp get tkstack-serena`. Set `TKSTACK_SERENA` to an executable path to select a different installation explicitly. Absolute paths belong in local settings. A native tools listing verifies registration; exercising a project-local query verifies the selected workspace.

On November 18, 2026, local stdio probes initialized the current runtimes and listed 25 Playwright, 28 Firecrawl and 11 Graphify tools. A host-provisioned Serena launched from a third directory reported the requested active project through its initial instructions in two different disposable Git projects. These probes used no provider account or live browser task.

## Landmines

Home dotfiles setup installs the latest published `@interfere/landmines` and
Oxlint packages. The [bundled source](../vendor/landmines/README.md) is the
pinned 0.4.0 snapshot; home setup still installs the latest published packages.
Refresh a bundled snapshot with
`python3 integrations/vendor_sync.py`. The lock keeps the previous license
identity until that change is accepted. Dotfiles setup provisions the current Node runtime.

Run the recommended rules as a separate pass from the target project, replacing
`src` with the files to inspect:

```sh
cd /absolute/path/to/project
~/.tkstack/bin/landmines src
```

This selects upstream's recommended configuration, not the project's existing
Oxlint configuration. Installation does not change project files or enable a
gate. In the December 4, 2026 probe, release 0.4.0's recommended config included
correctness and suspicious rules, including fixed sleeps and conditional
assertions. Policies for comments, file names and return annotations were in
separate optional configurations, not the recommended config. Review the
installed release's rules before adopting them in a project-owned config or CI.

## TokenEconomizer

Home setup clones the latest default branch of [microsoft/TokenEconomizer](https://github.com/microsoft/TokenEconomizer) over HTTPS from that URL into `.tkstack/runtime/integrations/tokeneconomizer` and records `repository` and `revision` in `.tkstack/runtime/integrations/sources.json`. Upstream requires Python 3.10 or newer. Nothing is pinned or copied into `vendor/`. Project setup does not clone or register it. `--dry-run` prints the plan. `TKSTACK_OFFLINE=1` skips the clone and registration. `--status` and `--check` print the recorded revision. Foreign origins print one line and are not recorded; setup continues. Network failure keeps that URL's clone. A revision is recorded only when local HEAD matches that URL.

Per-harness commands are in [Harness preferences](harnesses.md#tokeneconomizer). The check is `<clone>/plugin/scripts/te --host <host> status`, run from a temporary directory, so this checkout is not stored as a learned repository. Setup does not write `~/.tokeneconomizer/bin/te`. The build script and host commands receive `PATH`, `HOME`, `LANG`, and `TMPDIR` only, never secret-like variables. Defaults stay as shipped: tool pruning and the loop guard on, micro-skills off. Setup writes no API key and no setting that adds a model call.

Kimi Code and Muse Code have no install route. Pi, Hermes, Antigravity, and Droid are not tkstack harnesses. T3 Code inherits the plugin of the harness it launches ([t3code](t3code.md)). Windows skips host registration; Cursor plugins and symlinks are POSIX-only. `--uninstall` removes only installer-owned rows in `~/.tkstack/tokeneconomizer.json`: CLI entries it added, an opencode symlink it created, and a Cursor plugin it built. A pre-existing path stays. A missing or failing CLI keeps that host and continues. An existing marketplace is backed up unless the receipt sha256 matches. Uninstall restores or removes it only on a sha256 match and keeps a later edit. A failed build restores the prior file. Bad JSON is ignored after one line. The clone and `~/.tokeneconomizer` stay. The package is a host hook plugin, so `mcp.json`, `EXPECTED_SERVERS`, `plugin.json`, and `skills/skills.json` omit it ([Agent Plugins](agent-plugins.md#host-hook-plugins)).
