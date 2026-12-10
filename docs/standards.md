# Agent standards

These are the initial tkstack defaults, informed by Pstack, Tstack, and Matt
Pocock's skills. Task instructions and the active project's rules take precedence.

## Personal principles

Apply [tkstack principles](../skills/tkstack-principles/SKILL.md) and the
applicable full references when designing or reviewing any code, skill, hook,
rule, workflow, or harness configuration. Deterministic code and rules come
first, then constrained decision models or APIs, then LLMs or agents. Design
for bounded concurrency and isolate mutable state. These principles guide
installed workflows through the native instruction pointers. They complement
Pstack; the vendored principles remain unchanged. See
[installation, examples, and boundaries](principles.md).

## Routing

Choose a skill from the [skill routing guide](../skills/sdlc/references/skill-routing.md).
That guide is the only phase, alias, and placement inventory. A full `sdlc`
request still runs that lifecycle's tests and delivery across the other
engineering skills. A scoped plan, design, verify, review, delivery, or handoff
request selects only that branch. See [the SDLC guide](sdlc.md).

`python3 skills/sdlc/scripts/routing_inventory.py check` fails when a skill has
no routing entry or an entry names a missing skill. Authoring, enforcement, and
reuse procedures live in [authoring](authoring.md). Do not follow upstream
`ub-mode` Practice when it
says to push this checkout's main line. Commit only when asked, and ship
stacked PRs.

## Engineering

Define interfaces and data shapes before building across a boundary. Prefer
small public interfaces, explicit ownership, and removing unnecessary machinery.
Fix root causes. Prove behavior at meaningful public seams with a reproduction,
focused test, runtime observation, or another direct check appropriate to the
change. Keep work in small units that can be verified independently.

Use top-level TypeScript imports and exhaustive switches for discriminated
unions. The corresponding Cursor Team Kit rules are installed for Cursor.

## Harnesses and delegation

Use the active harness's capabilities and available models. Preserve the
provider requirements of a requested multi-model workflow. If it requires a
model or tool that is unavailable, state the limitation and the evidence you
can provide. Do not represent a single-model review as a completed council.

Installed skills are available tools; their presence does not invoke them or
authorize their downstream effects. Use delegation when the task and governing
instructions authorize it. Keep credentials and machine-specific state outside
the repository.

## Keeping the setup reproducible

Keep historical upstream snapshots unchanged. Normal dotfiles setup resolves
current upstream sources and records their observed revisions in `.tkstack/`;
`sources.lock.json` describes the bundled reference inventory and selection.
`python3 integrations/vendor_sync.py` replaces selected `vendor/<name>` trees
from the lock. It rewrites revision, git blob, mode, and the version from the
same manifest. `--check` compares revisions with upstream `HEAD` and writes
nothing. `--dry-run` leaves `vendor/` and the lock unchanged and skips
`update_lock`. A mutating sync holds `update_lock` and rolls back fail-closed.
The license gate compares full license-file hashes, so a copyright-only edit,
addition, or removal needs `--accept-license-change NAME`. Unrecognized text
records `unrecognized:<sha256>`.
Keep name adaptations in `skills/skills.json`; generated views belong in
`.tkstack/`. When a skill is
added or removed, add or remove its phase and strengths in
`skills/sdlc/references/routing.json`, then run
`python3 skills/sdlc/scripts/routing_inventory.py render` and `check`. Put new personal
skills, agent definitions, and harness settings alongside the upstream sources,
not inside them.

Before adding tests or expanding repository structure, apply
[constrain](../skills/constrain/SKILL.md): choose verification depth by risk,
prefer contracts with dependency-failure simulation, and compare overlap across
unit, functional, property and state-machine layers. Core/high-risk proof
requirements and deployment budgets are scoped to actual invariants and hosts.

Prefer parse-don't-validate at external input boundaries and use static types
or compile-time constraints when they make invalid states unrepresentable.
Use Testify for residual runtime behavior, Lintify for source rules, Hookify for
tool events, and Skillify/Codify for reusable procedures and executable workflows.
