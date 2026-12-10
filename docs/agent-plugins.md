# Agent Plugins package

This checkout is an [Agent Plugins 1.0.0](https://agent-plugins.org/specification)
package. Clients that implement the spec load root `plugin.json`, discover
immediate `skills/*/SKILL.md` directories, and read root `mcp.json`. The
published schemas are vendored at `evals/repo-quality/schemas/` and checked by
`evals/repo-quality/checks.py` (`agent_plugins_conformance`).

```text
plugin.json
mcp.json
skills/<name>/SKILL.md
.claude-plugin/          Claude marketplace, outside the portable spec (§4.2, §11.3)
.cursor/rules/           Cursor-native rules, outside the portable spec (§4.2, §11.3)
.agents/                 Installer links, outside the portable spec (§4.2, §11.3)
```

`plugin.json` declares schema
`https://agent-plugins.org/schemas/1.0.0/plugin.schema.json` and the name
`tkstack`. It does not list skills or MCP servers. Those locations are fixed.

## Skills

Agent Plugins discovers an immediate child of `skills/` whose `SKILL.md`
resolves to a file inside the plugin root. An in-root symlink is included
(§4.1). A link that resolves outside the root is rejected. Learn's subskills
stay inside `skills/learn/skills/` and are not separate plugins.
`skills/skills.json` is the placement registry the
installer reads. It is a file, so discovery ignores it. `src/runner.json` is
the workflow runner registry. Runners are outside the v1 component types, so
it stays next to `src/tkstack.py`.

Each `SKILL.md` uses Agent Skills fields `name`, `description`, `license`, `compatibility`, `metadata`, and `allowed-tools`; `name` matches the directory. `hill-climb` and `sdlc` keep `disable-model-invocation` inside `metadata`. The Agent Skills validator rejects that top-level key, and §7.1 skips a non-conforming skill. Agent Plugins v1 has no skill-level extension (§8 is manifest-level), so the portable file cannot keep Claude Code's top-level gate. Claude Code treats `metadata` as an opaque map (checked 2026-11-05), so those two skills can still be auto-invoked. Descriptions say to invoke them for an explicit measured-improvement or SDLC request. SDLC can route qualifying feature work through `hill-climb` as its measured subworkflow. The host uses its own tools and authorized delegation and does not add another runtime or provider.

`.agents/skills/` (`fal-ai`, `headroom`, `open-design`, `rtk`) stays on the
Claude marketplace and the installer. Those packages are not immediate
children of `skills/`, so an Agent Plugins client does not discover them.

## MCP servers

The portable document declares Playwright, Firecrawl, Vercel, and Graphify. Node servers and Graphify use the runtime under `${PLUGIN_ROOT}/.tkstack/runtime/current` from home dotfiles setup. Graphify reads `${PLUGIN_DATA}/graphify-out/graph.json`. Vercel uses client OAuth. Keep API keys in the host environment; the client expands only its specified plugin variables.

Serena needs the project's absolute path. The portable protocol starts stdio processes in the plugin root. Use `./install.sh --target /path/to/project --serena-command`. See [runtime provisioning and probes](integrations.md).

## Host hook plugins

TokenEconomizer is a host hook plugin, not an MCP server, so `plugin.json`, `skills/skills.json`, `mcp.json`, and `EXPECTED_SERVERS` omit it.

## Client files that stay where the host reads them

The spec puts client-specific data under a reverse-domain `extensions` key and a top-level directory of that name (§8). A namespace is at least two dot-separated lowercase labels, such as `com.example.client`. Conformance rejects any other key. The schema only requires each value to be an object. No targeted client publishes a namespace it loads today, so `plugin.json` has no `extensions` object.

`.claude-plugin/`, `.cursor/rules/`, and `.agents/` sit outside those directories. That is not a conformance violation. §4.2 already shows extra files beside `plugin.json`, `skills/`, and `mcp.json`, and no closed-package rule forbids them. §11.3 says a portable client ignores component types it does not implement, so those directories do not affect Agent Plugins loading.

`.claude-plugin/marketplace.json` and `.claude-plugin/plugin.json` stay. Marketplaces and install UX are outside the portable spec, so the Claude marketplace can sit beside root `plugin.json`. Claude's manifest may list `skills` paths. Root `plugin.json` must not: that field is not in the closed schema.

`.cursor/rules/` stays. Rules are outside v1, and Cursor reads `.cursor/rules`, not a reverse-domain directory. The installer still links the tracked `.mdc` files. `.agents/` stays for the installer's steering and principles links and for packages that are not immediate children of `skills/`.
