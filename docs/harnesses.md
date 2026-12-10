# Harness preferences

| Harness | Install path |
| --- | --- |
| Codex | `.agents/skills` |
| Claude Code | `.claude/skills` |
| Cursor | `.cursor/skills`, plus `.cursor/rules` |
| Copilot | `~/.copilot/skills` at home, `.github/skills` in a project |
| Grok | `.grok/skills` |
| Kimi | `.kimi/skills` |
| Muse | `~/.config/muse/skills` at home, `.agents/skills` in a project |
| OpenCode | `.config/opencode/skills` at home, `.opencode/skills` in a project |
| t3code | No skills directory. `./install.sh --harness t3code` installs the delegate harnesses' placements (`delegates.t3code`): `.claude/skills`, `.agents/skills`, `.cursor/skills` and `.cursor/rules`, `~/.copilot/skills` or `.github/skills`, and `.grok/skills`. |

The personal, development and design profiles select named skills. The catalog profile enables the full source placement, vendored agents and Cursor rules. TKStack's Cursor steering rule accompanies each Cursor installation. Learn uses a generated host-facing index with a pointer to its canonical package; its authoring subcommands run through the mounted Learn interface. Codex user instructions honor CODEX_HOME; project and isolated home targets use their own paths.

Pstack alias and host compatibility details are in [bootstrap](bootstrap.md#pstack-in-codex).

The installer checks link destinations and owned startup sections. Native Codex discovery is exercised in the release suite. Other hosts need their own reload/trust and activation checks. See [bootstrap](bootstrap.md) for personal versus team configuration, and [integrations](integrations.md) for MCP and hook readiness.

## TokenEconomizer

Home setup registers the current [TokenEconomizer](integrations.md#tokeneconomizer) clone when the harness CLI is on `PATH`. Cursor (`cursor-agent` or `cursor`, or `~/.cursor`) and opencode (`opencode`, or `~/.config/opencode`) can also register from the config directory. Claude Code, Codex, Copilot, and Grok still need the CLI. An absent harness prints one skip line. The check is `<clone>/plugin/scripts/te --host <host> status`.

| Harness | Registration | Limits |
| --- | --- | --- |
| Claude Code | `claude plugin marketplace add <clone>` then `claude plugin install tokeneconomizer@tokeneconomizer` | Needs `claude` on `PATH`. |
| Codex | `codex plugin marketplace add <clone>` then `codex plugin add tokeneconomizer@tokeneconomizer`. A new revision repeats the add. | Needs `codex` on `PATH`. |
| Cursor | `python <clone>/scripts/build_plugin.py --out ~/.cursor/plugins/local` | macOS and Linux only. An existing plugin directory stays. No tool pruning. |
| Copilot | `copilot plugin marketplace add <clone>` then `copilot plugin install tokeneconomizer@tokeneconomizer` | Needs `copilot` on `PATH`. |
| Grok | `grok plugin marketplace add <clone>` then `grok plugin install tokeneconomizer --trust` | Micro-skills and the loop guard only. No tool pruning. Facts arrive at the first tool call. |
| Kimi | None | No install route for Kimi Code. |
| Muse | None | No install route for Muse Code. |
| opencode | Symlink `<clone>/plugin/opencode/tokeneconomizer.ts` to `~/.config/opencode/plugins/tokeneconomizer.ts` | No tool pruning. An existing file at that path stays. |
| t3code | None | The launched harness (Claude Code, Codex, Grok, or opencode) carries its own plugin. |
