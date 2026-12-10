---
name: learn
description: Learn from corrections, frustrations, outcomes, and sessions. Use for /learn, help, repeated instructions, rejected approach, session consolidation, report-only audits, or codify/evalify/flowify/hookify/instructify/lintify/reusify/skillify/testify.
license: MIT
compatibility: "Requires Python 3.11 or newer for the bundled helper. The steering format has no harness dependency. Typed contract tools require Python 3.11+ and the managed command-schema runtime."
metadata:
  author: Tyler Kendrick
  version: "0.8.0"
---

# Learn

<!-- tkstack:execution:start -->
Tool: `.tkstack/tkstack skills learn -- <command>`. Omit the command for deterministic man-page help.

| Executable operation | Contract |
| --- | --- |
| Default/help and man(1) export | [Reserved help](commands/help.md) |
| Declared package version | [Reserved version](commands/version.md) |
| `model` | [Typed parameters](commands/model.md) |
| `verify` | [Typed parameters](commands/verify.md) |
| `native capture` | [Typed parameters](commands/native_capture.md) |
| `native rule` | [Typed parameters](commands/native_rule.md) |
| `native experience` | [Typed parameters](commands/native_experience.md) |
| `native show` | [Typed parameters](commands/native_show.md) |
| `native sessions review` | [Typed parameters](commands/native_sessions_review.md) |
| `codify [command ...]` | [Mounted subskill](commands/codify.md) → [`skills/codify`](skills/codify/SKILL.md) |
| `evalify [command ...]` | [Mounted subskill](commands/evalify.md) → [`skills/evalify`](skills/evalify/SKILL.md) |
| `flowify [command ...]` | [Mounted subskill](commands/flowify.md) → [`skills/flowify`](skills/flowify/SKILL.md) |
| `hookify [command ...]` | [Mounted subskill](commands/hookify.md) → [`skills/hookify`](skills/hookify/SKILL.md) |
| `instructify [command ...]` | [Mounted subskill](commands/instructify.md) → [`skills/instructify`](skills/instructify/SKILL.md) |
| `lintify [command ...]` | [Mounted subskill](commands/lintify.md) → [`skills/lintify`](skills/lintify/SKILL.md) |
| `reusify [command ...]` | [Mounted subskill](commands/reusify.md) → [`skills/reusify`](skills/reusify/SKILL.md) |
| `skillify [command ...]` | [Mounted subskill](commands/skillify.md) → [`skills/skillify`](skills/skillify/SKILL.md) |
| `testify [command ...]` | [Mounted subskill](commands/testify.md) → [`skills/testify`](skills/testify/SKILL.md) |
| Evidence, effects, native execution, and semantic boundaries | [Execution contract](references/execution.md) |

`model` reads the explicit contract; `verify` checks retained facts/evidence. Native commands execute existing code. Each ___ify subcommand passes its remaining arguments to the packaged subskill, whose own commands and lock type and bind them. Residual semantic decisions use the focused procedures below; a recorded review is not an independently authenticated judgment.
<!-- tkstack:execution:end -->


Capture visible user corrections and frustrations as evidence, then improve the scoped reasoning rule behind the mistake. Tool observations and skill research are procedural evidence, not user authority. Continue the user's active task.

Keep semantic work in this conversation, model, and harness. Do not select another model or provider or start a different agent harness. Use deterministic local tools for measurement and execution.

When creating or changing Learn workflows or any mounted subskill, give supported tests, evals, linters, subprocesses, and MCP calls a finite default deadline. Retain elapsed time and timeout outcomes, and verify recovery where that is a distinct behavior. A deadline is a safety bound, not a performance SLO. Record unsupported cancellation and uncertain remote effects. The shared [operation timing](scripts/operation_timing.py) helper records compiled runner outcomes. Direct helpers and host MCP calls need their own instrumentation.

Invoke `/learn <command> [request]` or `$learn <command> [request]`. Use `help [command]` for read-only discovery. `<command> help` also requests guidance. The native helper is `python3 <learn-directory>/scripts/learn.py help [topic]`. Running it without a command shows help and does not initialize state.

| Signal | Read before acting |
| --- | --- |
| Help, command syntax, parameters, or direct ___ify invocation | [Subcommands and handoff contract](references/subcommands.md) |
| Package a reusable procedure | [`skillify`](references/subcommands.md#skillify), [package](skills/skillify/SKILL.md) |
| Enforce a tool-event policy | [`hookify`](references/subcommands.md#hookify), [package](skills/hookify/SKILL.md) |
| Maintain scoped agent instructions | [`instructify`](references/subcommands.md#instructify), [package](skills/instructify/SKILL.md) |
| Create a workflow in a native DSL | [`flowify`](references/subcommands.md#flowify), [package](skills/flowify/SKILL.md) |
| Create a CLI lint rule | [`lintify`](references/subcommands.md#lintify), [package](skills/lintify/SKILL.md) |
| Create a distinct behavioral test | [`testify`](references/subcommands.md#testify), [package](skills/testify/SKILL.md) |
| Evaluate nondeterministic behavior with a calibrated model judge | [`evalify`](references/subcommands.md#evalify), [package](skills/evalify/SKILL.md) |
| Reuse code assets or bootstrap extraction with `init` | [`reusify`](references/subcommands.md#reusify), [package](skills/reusify/SKILL.md) |
| Compile a prompt/Markdown procedure to a lock artifact | [`codify`](references/subcommands.md#codify), [package](skills/codify/SKILL.md) |
| Correction, frustration, or explicit preference | [Capture, reason, curate, verify](references/operating-guide.md) |
| Invoked /learn or consolidation of temporary sessions | [Session review, abstraction, mechanism selection, and execution](references/session-consolidation.md) |
| Workspace/user/global storage or layered steering | [Storage scopes and paths](references/storage.md), [commands](references/records.md#scoped-stores-and-session-commands) |
| Report/audit only | [Improvement and audit workflow](references/improvement.md) |
| Requested skill improvement | [Improvement workflow](references/improvement.md), then [structural learning](references/structural-learning.md) |
| Record schema, scopes, or helper commands | [Records](references/records.md) |
| Find Grok's original body | [Actual source findings](references/grok-build.md) |

Follow the matching reference. Handle help before feedback capture or session review. A direct ___ify command hands only its request to the subskill at `skills/<name>/`. Read that index and run its procedure. The native helper prints guidance. It does not execute a subskill. Resolve the existing shared store before writing. A standalone install uses the workspace store by default. User and global scopes are explicit. Never write into an installed plugin cache. Read layered curated rules with `show --all-scopes`. Only actual user messages justify a user correction record. Explicit report or audit is read-only, including the ledger. Apply current instructions over older rules.

Bare Learn or `consolidate` reviews selected `.tkstack/sessions/<session>/` evidence, extracts scoped principles, and chooses the smallest set of ___ify mechanisms. Raw session folders stay temporary. Save useful evidence outside them before cleanup. For a procedural change, update a fitting owned skill before creating another. Encode a factual invariant in code when possible. Case preparation does not launch another model. A same-context judgment is not independent confirmation. Do not mine private history or invent a model improvement. See [source adaptations](references/distilled-sources.md).

For session/repository/workspace records, read [local state storage](references/storage.md).
