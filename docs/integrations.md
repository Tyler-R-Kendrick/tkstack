# Integration readiness

A fresh dotfiles installation verifies selected links, launcher, steering and instruction ownership. Host trust, hook activation, service authorization and live tool calls have separate lifecycles. Use `~/.tkstack/tkstack status` from another project, or the project launcher after local setup. A standalone marketplace package follows its own client's activation rules.

| Integration | What TKStack supplies | Activation and observable check |
| --- | --- | --- |
| Serena | Current local runtime and project stdio command | `install.sh --target /repo --serena-command` prints its argv. Register it in the client project config and inspect the active project. `--index-serena` runs only on that directory. |
| Playwright and Firecrawl | Current Node runtimes and portable MCP definitions | Open the host MCP inventory. Playwright browser setup is separate. Pass Firecrawl credentials through the host. |
| Vercel | Portable HTTP MCP endpoint | Enable the plugin, finish client OAuth, and inspect the tools. |
| Graphify | Current runtime, catalog skills, Cursor rule, and portable MCP definition | Put a graph at the client-owned plugin data path and query it. [Graphify](graphify.md). |
| Caveman, Ponytail, Impeccable, RTK, Headroom | Current source, selected skills or agents, and RTK and Headroom runtimes | Enable an adapter only in a chosen host and check a benign event. Proxy activation stays separate. [Caveman](caveman.md). |
| fal, OpenDesign, Higgsfield, Stitch | Profile design and media procedures, plus the Higgsfield runtime | Authenticate the provider and inspect a test result. OpenDesign needs its application; Stitch needs project access. |
| OpenWiki, WikiSkill, SkillOpt | Current source, catalog procedures, and the OpenWiki runtime | Configure the model or host connection when required. [OpenWiki](openwiki.md) and [evaluation](skill-evolution.md). |
| Lever and GitHub Copilot | Catalog skills and repository dial examples | Owners choose dials and native automations. [Lever](lever.md). |
| Constrain | Personal skill and project policy initializer | Review the policy, run the public checker, and fail a staged change with the selected Git hook or CI job. [Bootstrap](bootstrap.md). |
| Landmines | Current published plugin and Oxlint runtime | Run its recommended config on selected JS/TS files. [Landmines setup](#landmines). |
| TokenEconomizer | Current default-branch clone at `.tkstack/runtime/integrations/tokeneconomizer` | Home setup registers present harnesses. [TokenEconomizer](#tokeneconomizer). |

Native Claude, Cursor, and Codex do not load the portable MCP document from the dotfiles installer alone. Check the client (`codex mcp list`). Plugin hosts load it on their own route. Keep secrets in client credentials or the environment. The installer does not sign in or make a network smoke call. See [agent plugins](agent-plugins.md).

For a Claude project, register Serena in that project's local configuration from its root:

```sh
claude mcp add-json --scope local tkstack-serena "$(~/.local/share/tkstack/install.sh --target "$PWD" --serena-command)"
claude mcp get tkstack-serena
```

For Cursor, put the executable and arguments in the project's MCP settings. For Codex, use `[mcp_servers.tkstack-serena]` and `codex mcp get tkstack-serena`. `TKSTACK_SERENA` selects another executable. Absolute paths stay in local settings.

On November 18, 2026, local stdio probes listed 25 Playwright, 28 Firecrawl, and 11 Graphify tools. Serena, launched from a third directory, reported the requested project in two disposable Git repos. No provider account or live browser was used.

## Landmines

Home setup installs the latest `@interfere/landmines` and Oxlint packages. The [bundled source](../vendor/landmines/README.md) is pinned at 0.4.0; refresh it with `python3 integrations/vendor_sync.py`. The lock keeps the previous license until that change is accepted. Setup also provisions the current Node runtime.

Run the recommended rules as a separate pass from the target project, replacing
`src` with the files to inspect:

```sh
cd /absolute/path/to/project
~/.tkstack/bin/landmines src
```

This uses upstream's recommended configuration, not the project's Oxlint config, and does not change project files or enable a gate. The December 4, 2026 probe of release 0.4.0 found correctness and suspicious rules (fixed sleeps, conditional assertions). Comment, file-name, and return-annotation policies were optional. Review the installed rules before project CI.

## TokenEconomizer

Home setup clones the latest default branch over HTTPS from the hardcoded URL `https://github.com/microsoft/TokenEconomizer` and runs that upstream build and the host hooks as the user. A revision is recorded only when local HEAD matches that URL. A foreign origin is skipped. Kimi and Muse are unsupported. T3 Code inherits Claude Code, Codex, Grok, or opencode. Windows skips host registration. Uninstall removes only installer-owned CLI rows, the opencode symlink it created, and a Cursor plugin it built. A pre-existing or replaced path stays. The Cursor marketplace is backed up unless the receipt sha256 matches; uninstall restores or removes it only on a sha256 match and keeps a later edit. A failed build restores the prior file.
