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

The personal, development, and design profiles select named skills. The catalog profile enables full source placement, vendored agents, and Cursor rules. Each Cursor install includes `.cursor/rules/tkstack-steering.mdc`. The repository startup block lives in `AGENTS.md`; that rule is the copy installed projects load. Learn ships a host index that points at its canonical package; authoring subcommands use the mounted Learn interface. Codex user instructions honor CODEX_HOME. Project and isolated homes use their own paths.

Pstack alias and host details: [bootstrap](bootstrap.md#pstack-in-codex).

The installer checks link destinations and owned startup sections. The release suite exercises native Codex discovery. Other hosts need their own reload, trust, and activation checks. See [bootstrap](bootstrap.md) for personal versus team setup and [integrations](integrations.md) for MCP and hook readiness.

## TokenEconomizer

| Harness | Registration |
| --- | --- |
| Claude Code | `claude plugin marketplace add <clone>` then `claude plugin install tokeneconomizer@tokeneconomizer` |
| Codex | `codex plugin marketplace add <clone>` then `codex plugin add tokeneconomizer@tokeneconomizer`; a new revision repeats the add |
| Cursor | `python <clone>/scripts/build_plugin.py --out ~/.cursor/plugins/local` on macOS and Linux; an existing or replaced directory stays |
| Copilot | `copilot plugin marketplace add <clone>` then `copilot plugin install tokeneconomizer@tokeneconomizer` |
| Grok | `grok plugin marketplace add <clone>` then `grok plugin install tokeneconomizer --trust` |
| Kimi | Unsupported |
| Muse | Unsupported |
| opencode | Symlink `<clone>/plugin/opencode/tokeneconomizer.ts` to `~/.config/opencode/plugins/tokeneconomizer.ts` |
| t3code | None. Inherits Claude Code, Codex, Grok, or opencode. |

## PR evidence defaults

Project installs include the [PR evidence procedure](../skills/sdlc/references/delivery-and-handoff.md#pr-evidence)
in shared AGENTS.md guidance. Claude imports that file. Cursor gets an always-on
rule. Home installs include the rule in Codex and Claude startup instructions
and Cursor steering. Skills-only hosts need project instructions or the shared
[evidence principle](../skills/tkstack-principles/references/evidence-and-context.md#pull-requests) loaded. A t3code delegate uses its own host's instructions. Installation
does not authorize publication or change account settings.
