# OpenWiki

[LangChain's OpenWiki](https://github.com/langchain-ai/openwiki) is included
with its official `openwiki` skill. Home dotfiles setup installs the current
CLI; register the stdio MCP server through the chosen host and restart it to
discover the connection.

Ask your agent to initialize a wiki:

```text
Initialize this repository's OpenWiki from the current source and tests.
```

Ask for incremental maintenance after source changes:

```text
Update this repository's OpenWiki for changes since its last successful run.
```

The host-driven integration uses the coding agent's existing authenticated
session. It needs no separate OpenWiki model credential. It supplies deterministic
run state, a resumable page queue, source-grounded Claims, and finalization; the
agent researches and writes the assigned page. Retrieval is local and model-free.
Use it for concrete questions; the upstream skill explicitly avoids loading wikis
at every task start. Wiki content is context to verify against source.

Installation does not generate a wiki. `init` replaces generated documentation;
use `update` to retain and refresh existing pages. No schedule or background
generation job is enabled by this setup.

## Reproduce the installation

Node.js **22.22.0+** and npm are required; this installation was exercised with
Node **24.19.0** and npm **11.9.0** on Linux x86-64.

```sh
python3 scripts/install.py --target .
```

That links the skill for project scope. Home dotfiles setup installs the latest
published OpenWiki CLI under ignored `.tkstack/runtime/`; registration remains
with the host.

Run the upstream `openwiki` CLI when Node and the package are installed. tkstack
does not wrap it. A host MCP entry, if you add one, uses
`.tkstack/openwiki/` for private config/state and disables telemetry by default.
Explicit `OPENWIKI_CONFIG_DIR` and `OPENWIKI_TELEMETRY_DISABLED` environment
settings take precedence. Keep credentials in that ignored state or the launching
environment. Standalone CLI generation uses its own provider setup; it is separate
from the host-driven MCP workflow.

Use tkstack's installer to manage the skill links. It does not register MCP
entries. OpenWiki's
own integration installer expects ownership of those destinations and rejects
symlinked components, so the two installers should not manage the same files.

## Evidence and sources

The six vendored documentation/skill/metadata files are the 0.11.0 snapshot at
[`a4c3d673659239fa8a77f7022b3bd153d7e712b5`](https://github.com/langchain-ai/openwiki/tree/a4c3d673659239fa8a77f7022b3bd153d7e712b5).
Their Git blob identities and modes are in `sources.lock.json`. Home setup
still installs the latest npm CLI, which can be newer than this pin.
`openwiki_read` `includeProvenance` locates recorded sources and Claim
evidence versions; it does not assert freshness. Planning results cap long
lists (`changedPathCount`, `claimIssueCount`, `changedPathsTruncated`,
`claimIssuePages`). Recover truncated paths with `git diff` and
`git ls-files`, excluding `openwiki/` and `.openwikiignore`.
`deferUnplannedClaimIssues: true` leaves unrelated stale Claim pages for a
later full update and keeps the completed run interrupted until that debt is
reconciled. Only `integrations/openwiki` is installed as a skill; upstream
connector-authoring and Mermaid helpers are not added to the global skill catalog.

Native smoke evidence is stored in ignored
`.tkstack/evidence/openwiki/native-mcp.json`. It records real MCP initialization,
tool discovery, positive search and exact-section reading, and rejection of a
missing page for each of the three host identities, using an isolated fixture.
These checks make no generation/model calls and do not claim an actual native
Claude or Cursor session was run. The full wiki generation lifecycle has not been
executed against this repository.

This managed cloud session's `codex mcp get openwiki --json` did not expose the
project entry. The installer verifies the project config, and the MCP checks
launch its exact command directly; current-session discovery is not established.
Reload the harness and apply its normal project trust/connection controls.

OpenWiki provides repository documentation and retrieval. `/learn` remains the
authoritative correction ledger, and SkillOpt remains the custom-skill revision
gate. WikiSkill is a separate skill-evolution project.
