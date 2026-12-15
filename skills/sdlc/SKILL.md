---
name: sdlc
description: Run the BDD/contract lifecycle, or scoped planning, architecture, verification, review, delivery, or handoff. Invoke only when the user explicitly asks for /sdlc or one of those modes. Full mode uses leased task DAGs, evidence review, stacked PRs.
license: MIT
compatibility: "Python 3.11+ with SQLite and Git for deterministic task coordination. Typed commands use the shared installed Codify command runtime. Full lifecycle requires actual delegation/PR capabilities and a reflink-capable filesystem for strict COW. Typed contract tools require Python 3.11+ and the managed command-schema runtime."
metadata:
  author: Tyler Kendrick
  version: "0.6.2"
  disable-model-invocation: "true"
---

# SDLC

<!-- tkstack:execution:start -->
Tool: `.tkstack/tkstack skills sdlc -- <command>`. Omit the command for deterministic man-page help.

| Executable operation | Contract |
| --- | --- |
| Default/help and man(1) export | [Reserved help](commands/help.md) |
| Declared package version | [Reserved version](commands/version.md) |
| `model` | [Typed parameters](commands/model.md) |
| `verify` | [Typed parameters](commands/verify.md) |
| Evidence, effects, native execution, and semantic boundaries | [Execution contract](references/execution.md) |

`model` reads the explicit contract; `verify` checks retained facts/evidence. Native commands execute existing code. Residual semantic decisions use the focused procedures below; a recorded review is not an independently authenticated judgment.
<!-- tkstack:execution:end -->


Own the requirements-to-delivery outer loop and each worker's inner red/green loop. Choose only the requested mode. Installing this skill does not run it.

Invoke `.tkstack/tkstack skills sdlc -- help` for read-only command discovery. Use `help --format man` for generated man(1) source, or `version` for the package version. Task coordination executes frozen code in `scripts/workflow.lock.json` without inference. The full engineering lifecycle still needs the actual agents, judgment, evidence, and authorized delivery in the references below.

| Request | Read before acting |
| --- | --- |
| Run durable task commands, recover workers, or revise requirements/ADRs | [Coordination and parameters](references/durable-task-graph.md) |
| Full implementation lifecycle | [Complete operating guide](references/operating-guide.md) |
| New feature or improvement with an observable quality difference | [Measured feature work](references/measured-feature-work.md) |
| Plan or decompose only | [Requirements and planning](references/requirements-and-planning.md) |
| Architecture or refactor | [Interfaces and refactoring](references/architecture-and-refactoring.md) |
| Select a strategy or framework, design an eval, model a protocol, or prove an invariant | [Testing strategy and tradeoffs](references/testing-strategy.md) |
| Exercise a test seam, replace tests, or verify behavior | [Behavioral verification](references/behavioral-verification.md) |
| Review only | [Review findings](references/review-findings.md) |
| Deliver, modernize, babysit, or hand off | [Delivery and handoff](references/delivery-and-handoff.md) |
| Choose which installed skill fits the work | [Skill routing](references/skill-routing.md) |

| Deterministic subcommand | Tool/flag definition |
| --- | --- |
| Default/help | [help](commands/help.md) |
| Declared package version | [version](commands/version.md) |
| Register initial workload and graph | [tasks init](commands/init.md) |
| Inspect graph, owners, issues, expiry | [tasks status](commands/status.md) |
| Lease ready work | [tasks claim](commands/claim.md) |
| Renew ownership | [tasks heartbeat](commands/heartbeat.md) |
| Submit proof or release stopped work | [tasks finish](commands/finish.md) |
| Acknowledge stopped writes | [tasks quiesce](commands/quiesce.md) |
| Coordinator recovery | [tasks recover](commands/recover.md) |
| Development finding → outer loop | [tasks issue](commands/issue.md) |
| Apply authorized workload/ADR revision | [tasks revise](commands/revise.md) |
| Original workload, amendments, events | [tasks history](commands/history.md) |
| Current task proof readiness | [tasks gate](commands/gate.md) |

Follow the matching reference before implementation. Full mode freezes the original and branch workloads, leases an atomic DAG, uses isolated sparse COW worktrees, and reconciles exact-head evidence before stacked delivery. Unsupported strict COW or missing delegation is a blocker unless the task permits a fallback. Persist graph coordination in scoped `.tkstack/sdlc/`, outside temporary sessions. An unexpected requirement, architecture, or cross-owner contract finding pauses the affected branches and returns to the outer loop. Preserve the original workload. Apply an authorized amendment or ADR before resuming.

Capture acceptance and regression [PR evidence](references/delivery-and-handoff.md#pr-evidence)
during implementation. Publish to the Artifacts tab for authorized drafts and
open PRs, refresh each affected layer and verify before approval or merge.

Plan, review, and handoff modes do not dispatch the full swarm or publish PRs. The requested effect boundary and existing authorization govern delivery. Babysit authorized PRs, address every concern, keep CI green, and squash stacks root first only inside that boundary. Do not weaken checks or fabricate review independence. Sources and preserved policies are in [the distillation notes](references/distilled-sources.md).

For session/repository/workspace records, read [local state storage](references/storage.md).
