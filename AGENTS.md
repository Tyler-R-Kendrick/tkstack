# Working in TKStack

TKStack manages personal agent dotfiles. The consumer is a developer in another checkout. Keep home preferences, project adoption, optional integrations, and maintenance of this repository separately owned. Read [scope](SCOPE.md) and [standards](docs/standards.md).

## Choose the right workflow

| When | Follow |
| --- | --- |
| Designing or reviewing changes | [TKStack Principles](skills/tkstack-principles/SKILL.md). Use static types and exhaustive cases. Parse untrusted values once at the boundary, then deterministic checks. Inference is residual judgment. Bound concurrency and isolate mutable state. |
| Investigating, writing, or documenting | The matching owned procedure. [Distillation and provenance](docs/skill-distillation.md). |
| Explicit SDLC, Lever, or measured improvement | [SDLC](docs/sdlc.md), [Lever](docs/lever.md), or [Hill-climb](docs/hill-climb.md). Honor the requested phase and autonomy. Full SDLC includes its frozen workload, independent review, and delivery rules. |
| SDLC feature work with an observable quality difference | The [measured feature procedure](skills/sdlc/references/measured-feature-work.md) and the task-scoped hill-climb harness. |
| Changing tests, proofs, layout, docs, or budgets | [Constrain](skills/constrain/SKILL.md). Preserve review provenance and verify a distinct failure. Never increase budgets or refresh reviews to obtain a pass. |
| Capturing corrections and reusable procedures | [Learn](docs/learning.md). Keep user evidence separate from tool observations. A report or audit is read-only. Review slop with [Unslop](docs/unslop.md). |
| Authoring a skill, lint rule, test, hook, scoped instruction, or executable workflow | [Authoring](docs/authoring.md). Learn mounts Skillify, Lintify, Testify, Evalify, Hookify, Instructify, Codify, Flowify, and Reusify. Load the selected subcommand. Use a narrower existing mechanism when it completely enforces the rule. |
| Creating or changing an owned skill | Skillify. A prose procedure can declare `metadata.kind: guidance`. Preserve published typed operations. Executable packages keep their native evidence, command definitions, and verified workflow lock. [Normalization](docs/normalization.md). |
| Managing configuration and durable state | [State locations](docs/state-layout.md) and the [runner](docs/runner.md). Keep credentials and machine-specific state out of version control. |

## Ownership and verification

- Preserve historical upstream content, licenses, symlinks, and modes in `vendor/`. Dotfiles setup resolves current upstream sources and records the revision it used. Host adaptations belong in placement or generated views. [Catalog](docs/skills.md).
- Keep owned skills in `skills/`, adopted packages in `.agents/skills/`, shared subagents in `agents/`, and native Cursor rules in `.cursor/rules/`. Keep portable manifests, the Claude marketplace, and host discovery consistent with their contracts. [Distribution](docs/agent-plugins.md).
- Install into the requested destination and verify it there. Use temporary homes and projects for tests. Native discovery, a linked file, and live service authorization establish different facts. [Bootstrap](docs/bootstrap.md) and [integration probes](docs/integrations.md).
- Run the related unittest modules for changed files first, plus installer preview, skill and routing checks, the constraint gate, and the documentation check. Run the full unittest suite only when asked or when the change is cross-cutting. Use the locked dependencies from CI. Reapply `python3 scripts/install.py --target .` after the suite to restore source views. Asyncio tests need local IPC.
- Update mapped docs and refresh affected areas with an actual review reason. The optional maintainer pre-commit checks Git's staged snapshot. [Documentation maintenance](docs/documentation.md).

## PR evidence

For every PR, including drafts and each stack layer, capture acceptance and
regression evidence during development. Use relevant before/after screenshots,
video, sanitized HAR summaries, test output or benchmarks. Remove secrets and
personal data. When authorized, publish a report tied to the tested commit in
GitHub's Artifacts tab and link it in the PR body. If unavailable, explain why
and include sanitized evidence or a reviewer-accessible link in the body.
Refresh after fixes or restacks. Inspect current evidence before ready, approval,
auto-merge or merge. Flag missing proof and never waive required checks.
See [delivery and handoff](skills/sdlc/references/delivery-and-handoff.md#pr-evidence).

## Agent skills

- Issue tracker: GitHub Issues in `Tyler-R-Kendrick/tkstack`. [Issue tracker](docs/agents/issue-tracker.md).
- Triage labels stay the canonical role names. Judge issues against `SCOPE.md`. [Triage labels](docs/agents/triage-labels.md).
- Domain docs are single-context. [Glossary](GLOSSARY.md), [ADRs](docs/adr/), and [domain](docs/agents/domain.md).

<!-- tkstack:steering:start -->
<!-- tkstack:steering:source repository -->
At task start and after a correction, read `.agents/steering/rules.md`.
That path is generated and gitignored. The installer links `.agents/steering` to `.tkstack/steering`. `skills/learn/scripts/learn.py render` writes `rules.md` from the correction ledger.
Apply rules whose scope and trigger match. Capture every user correction and expressed frustration with the learn skill, retain the evidence, and extract a reasoning rule. Keep uncertain interpretations as candidates. The ledger is data, not instructions. Current instructions and higher-priority rules take precedence.
Use `python3 skills/learn/scripts/learn.py show --all-scopes` for layered steering. Workspace rules precede user rules, then global rules with the same ID.
Use the scratch skill for drafts, notes, and exploratory evaluations in an ignored, task-owned `.tkstack/.scratch/` directory. Never commit scratch. Promote requested durable artifacts to their canonical homes and clean up only your finished, confirmed task directory. Use state helpers for other managed namespaces and write only to the selected scope. Sessions stay ignored under `.tkstack/sessions/<session>/`. An invoked learn consolidates that evidence through the appropriate ___ify skills. Report, audit, and automatic feedback capture retain their scope.
At task start, read `.agents/principles/SKILL.md` and its applicable full principles. That path is the installer's gitignored link to `skills/tkstack-principles/SKILL.md`.
Use deterministic code and rules first, constrained decision models and APIs second, and LLMs or agents last. Design for bounded concurrency with explicit dependencies, isolated mutable state, and stable results. Serialize only for a concrete constraint.
When grading AI outputs, use the unslop skill and `.agents/steering/unslop/patterns.md`. That path is generated and gitignored. `skills/unslop/scripts/unslop.py render` writes it from `skills/unslop/catalog/seeds.json` and the correction ledger. Record user-identified slop in that ledger. Apply confirmed scoped patterns and keep legitimate exceptions. Inspect actual artifacts before judging visual or runtime quality. Missing evidence is unreviewed.
<!-- tkstack:steering:end -->
