# Installed skill inventory

The catalog is the default dotfiles profile. The tables describe the bundled
reference snapshots; a current upstream may add or remove skills. See
[bootstrap](bootstrap.md).

Landmines is an Oxlint plugin rather than a skill. Its installed runtime
and project invocation are in [integration readiness](integrations.md#landmines).

Executable repository packages provide typed contracts and reviewed compiled
artifacts. `scratch` and `web-performance` are guidance-only skills.
[Normalization coverage](normalization.md) describes what runs mechanically
and what still requires actual semantic/provider work.


In the catalog profile, skills install by origin. Personal skills in `skills/` join every selected
harness; Learn's packaged subskills install inside Learn. `placement.default` in
`skills/skills.json` sends other upstream skills to Codex
(`.agents/skills/`), Grok (`.grok/skills`), Kimi (`.kimi/skills`), OpenCode
(`.config/opencode/skills` at home, `.opencode/skills` in a project), GitHub
Copilot (`~/.copilot/skills` at home, `.github/skills` in a project), and Muse
(`~/.config/muse/skills` at home, `.agents/skills` in a project) when those
harnesses are selected. Muse does not follow `XDG_CONFIG_HOME`. The default `./install.sh` profile selects Codex, Claude Code,
and Cursor, so that default set lands in the shared Codex directory unless you
pass `--harness`. Pstack and Cursor Team Kit install only to `.cursor/skills/`.
Graphify and Impeccable keep Codex, Claude Code, and Cursor, including the
generic view at `.tkstack/skill-views/graphify/default/`. t3code has no skills
directory. `./install.sh --harness t3code` installs the placements of the hosts
in `delegates.t3code` (Claude, Codex, Cursor, Copilot, and Grok). See
[t3code](t3code.md). Links point to source instructions.
Use `/name` in slash-command harnesses or `$name` in Codex. User-only entries
preserve upstream `disable-model-invocation: true` policy. Owned `hill-climb`
and `sdlc` store that flag under `metadata` so their `SKILL.md` files stay
within the Agent Skills frontmatter set. Their `.claude-plugin/marketplace.json`
entries use the same descriptions. Direct `/hill-climb` and `/sdlc` triggers
remain user initiated; SDLC may also use hill-climb as a measured subworkflow. See [Agent Plugins](agent-plugins.md).

The personal `learn` skill maintains the shared steering store and supports
explicit report/audit and procedural skill-improvement modes. See
[learning](learning.md), [integration readiness](integrations.md), and the
[initial compatibility review](evaluation.md). Matt's TDD skill is `matt-tdd`;
its internal calls are adapted while the pinned source stays unchanged. Emil
Kowalski's UI prototype is `emil-prototype`; Matt's engineering prototype keeps
`prototype`. The generated Emil view rewrites that skill's name and quoted
calls. Upstream bytes stay unchanged. Phase routing for every installed skill
is in [the SDLC routing guide](../skills/sdlc/references/skill-routing.md).

## Skills under development (10)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`document`](../skills/document/SKILL.md) | personal | User or model |
| [`hill-climb`](../skills/hill-climb/SKILL.md) | personal | User or SDLC subworkflow |
| [`investigate`](../skills/investigate/SKILL.md) | personal | User or model |
| [`learn`](../skills/learn/SKILL.md) | personal | User or model |
| [`scratch`](../skills/scratch/SKILL.md) | personal | User or model |
| [`sdlc`](../skills/sdlc/SKILL.md) | personal | User only |
| [`tkstack-principles`](../skills/tkstack-principles/SKILL.md) | personal | User or model; native startup pointer |
| [`unslop`](../skills/unslop/SKILL.md) | personal | User or model |
| [`web-performance`](../skills/web-performance/SKILL.md) | development | User or SDLC subworkflow |
| [`write`](../skills/write/SKILL.md) | personal | User or model |

## Learn subskills (7)

These complete packages live in `skills/learn/skills/` and install with Learn.
Invoke them as Learn subcommands: `/learn <name> [request]`, or
`.tkstack/tkstack skills learn -- <name> [command ...]` for compiled execution.

| Subskill | Bucket | Invocation |
| --- | --- | --- |
| [`codify`](../skills/learn/skills/codify/SKILL.md) | personal | `/learn codify` |
| [`flowify`](../skills/learn/skills/flowify/SKILL.md) | personal | `/learn flowify` |
| [`hookify`](../skills/learn/skills/hookify/SKILL.md) | personal | `/learn hookify` |
| [`instructify`](../skills/learn/skills/instructify/SKILL.md) | personal | `/learn instructify` |
| [`lintify`](../skills/learn/skills/lintify/SKILL.md) | personal | `/learn lintify` |
| [`reusify`](../skills/learn/skills/reusify/SKILL.md) | personal | `/learn reusify` |
| [`skillify`](../skills/learn/skills/skillify/SKILL.md) | personal | `/learn skillify` |

## Third-party-derived packages (4)

These wrap or distill outside tools and live in `.agents/skills/`, not in the
root `skills/` directory reserved for skills under active development. They keep
the shared typed contract and marketplace entries.

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`fal-ai`](../.agents/skills/fal-ai/SKILL.md) | third-party-derived | User or model |
| [`headroom`](../.agents/skills/headroom/SKILL.md) | third-party-derived | User or model |
| [`open-design`](../.agents/skills/open-design/SKILL.md) | third-party-derived | User or model |
| [`rtk`](../.agents/skills/rtk/SKILL.md) | third-party-derived | User or model |

The [curation review](skill-distillation.md) explains the portable owners, source
choices, conditional references, and retained native specialists.

## Graphify (1)

The official Graphify Labs skill uses matching native Codex/Claude variants and
its generic Agent Skills variant for Cursor. The pinned snapshot is graphifyy
0.9.129, with the same eight reference sidecars and unchanged `graphify-mcp`
entry. This repository does not commit a PyPI lock for the host `graphifyy`
package. MCP, hooks, state conventions, and native validation are described in
[Graphify setup](graphify.md).

## Official Caveman (22)

The official 5.1.0 snapshot includes all root skills below and the three
Cavecrew agents. Native hook behavior, startup controls, and host limits are
documented in [Caveman setup](caveman.md).

| Skill | Source |
| --- | --- |
| `cavecrew` | [Official skill](../vendor/caveman/skills/cavecrew/SKILL.md) |
| `caveman` | [Official skill](../vendor/caveman/skills/caveman/SKILL.md) |
| `caveman-commit` | [Official skill](../vendor/caveman/skills/caveman-commit/SKILL.md) |
| `caveman-compress` | [Official skill](../vendor/caveman/skills/caveman-compress/SKILL.md) |
| `caveman-discover` | [Official skill](../vendor/caveman/skills/caveman-discover/SKILL.md) |
| `caveman-evidence-review` | [Official skill](../vendor/caveman/skills/caveman-evidence-review/SKILL.md) |
| `caveman-explore` | [Official skill](../vendor/caveman/skills/caveman-explore/SKILL.md) |
| `caveman-help` | [Official skill](../vendor/caveman/skills/caveman-help/SKILL.md) |
| `caveman-learn` | [Official skill](../vendor/caveman/skills/caveman-learn/SKILL.md) |
| `caveman-manage` | [Official skill](../vendor/caveman/skills/caveman-manage/SKILL.md) |
| `caveman-optimize` | [Official skill](../vendor/caveman/skills/caveman-optimize/SKILL.md) |
| `caveman-review` | [Official skill](../vendor/caveman/skills/caveman-review/SKILL.md) |
| `caveman-setup` | [Official skill](../vendor/caveman/skills/caveman-setup/SKILL.md) |
| `caveman-stats` | [Official skill](../vendor/caveman/skills/caveman-stats/SKILL.md) |
| `investigate-first` | [Official skill](../vendor/caveman/skills/investigate-first/SKILL.md) |
| `lean-build` | [Official skill](../vendor/caveman/skills/lean-build/SKILL.md) |
| `megacave` | [Official skill](../vendor/caveman/skills/megacave/SKILL.md) |
| `migration` | [Official skill](../vendor/caveman/skills/migration/SKILL.md) |
| `safe-refactor` | [Official skill](../vendor/caveman/skills/safe-refactor/SKILL.md) |
| `surgical-patch` | [Official skill](../vendor/caveman/skills/surgical-patch/SKILL.md) |
| `ultracave` | [Official skill](../vendor/caveman/skills/ultracave/SKILL.md) |
| `verify-and-stop` | [Official skill](../vendor/caveman/skills/verify-and-stop/SKILL.md) |

## OpenWiki (1)

[`openwiki`](../vendor/openwiki/integrations/openwiki/SKILL.md) is LangChain's
official skill for repository wiki retrieval, generation, and updates through
its resumable MCP lifecycle. The vendored copy is the 0.9.0 snapshot. The
local runtime and all three MCP host identities are configured; see
[installation and evidence](openwiki.md).

## GitHub Lever (16)

Lever's native menu exposes `/lever <verb>` and `/lever <plain words>`. The
other skills are routed verbs with upstream `user-invocable: false` metadata
preserved. Menus and Copilot-specific capabilities depend on the actual host.
See [setup and dials](lever.md).

| Verb | Skill |
| --- | --- |
| Entry, setup, spend, help | [`lever`](../vendor/lever/skills/lever/SKILL.md) |
| automate | [`automate-it`](../vendor/lever/skills/automate-it/SKILL.md) |
| deliver | [`autonomous-delivery`](../vendor/lever/skills/autonomous-delivery/SKILL.md) |
| autonomy | [`autonomy-dial`](../vendor/lever/skills/autonomy-dial/SKILL.md) |
| brief | [`brief`](../vendor/lever/skills/brief/SKILL.md) |
| review | [`cross-model-review`](../vendor/lever/skills/cross-model-review/SKILL.md) |
| arms | [`experiment-arms`](../vendor/lever/skills/experiment-arms/SKILL.md) |
| loop | [`find-the-loop`](../vendor/lever/skills/find-the-loop/SKILL.md) |
| backlog | [`keep-the-pool-full`](../vendor/lever/skills/keep-the-pool-full/SKILL.md) |
| land | [`landing-plan`](../vendor/lever/skills/landing-plan/SKILL.md) |
| shepherd | [`pr-shepherd`](../vendor/lever/skills/pr-shepherd/SKILL.md) |
| status | [`progress-contract`](../vendor/lever/skills/progress-contract/SKILL.md) |
| mirror | [`prompt-mirror`](../vendor/lever/skills/prompt-mirror/SKILL.md) |
| refactor | [`refactor-pipeline`](../vendor/lever/skills/refactor-pipeline/SKILL.md) |
| health | [`run-health-review`](../vendor/lever/skills/run-health-review/SKILL.md) |
| steer | [`steer-once`](../vendor/lever/skills/steer-once/SKILL.md) |

## Pstack (60)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`architect`](../vendor/pstack/skills/architect/SKILL.md) | main | User only |
| [`arena`](../vendor/pstack/skills/arena/SKILL.md) | main | User only |
| [`automate-me`](../vendor/pstack/skills/automate-me/SKILL.md) | main | User only |
| [`benchmark-checklist`](../vendor/pstack/skills/benchmark-checklist/SKILL.md) | main | User only |
| [`blast-radius`](../vendor/pstack/skills/blast-radius/SKILL.md) | main | User only |
| [`bro`](../vendor/pstack/skills/bro/SKILL.md) | main | User only |
| [`correct`](../vendor/pstack/skills/correct/SKILL.md) | main | User only |
| [`create-formal-verification-skill`](../vendor/pstack/skills/create-formal-verification-skill/SKILL.md) | main | User only |
| [`create-verification-skill`](../vendor/pstack/skills/create-verification-skill/SKILL.md) | main | User only |
| [`figure-it-out`](../vendor/pstack/skills/figure-it-out/SKILL.md) | main | User only |
| [`how`](../vendor/pstack/skills/how/SKILL.md) | main | User only |
| [`in-your-own-words`](../vendor/pstack/skills/in-your-own-words/SKILL.md) | main | User only |
| [`interrogate`](../vendor/pstack/skills/interrogate/SKILL.md) | main | User only |
| [`ketchup`](../vendor/pstack/skills/ketchup/SKILL.md) | main | User only |
| [`ketchup-video`](../vendor/pstack/skills/ketchup-video/SKILL.md) | main | User only |
| [`maintain-formal-verification-skill`](../vendor/pstack/skills/maintain-formal-verification-skill/SKILL.md) | main | User only |
| [`maintain-verification-skill`](../vendor/pstack/skills/maintain-verification-skill/SKILL.md) | main | User only |
| [`make-bot-ui`](../vendor/pstack/skills/make-bot-ui/SKILL.md) | main | User only |
| [`no-comments`](../vendor/pstack/skills/no-comments/SKILL.md) | main | User only |
| [`no-prose`](../vendor/pstack/skills/no-prose/SKILL.md) | main | User only |
| [`poteto-help`](../vendor/pstack/skills/poteto-help/SKILL.md) | main | User only |
| [`poteto-mode`](../vendor/pstack/skills/poteto-mode/SKILL.md) | main | User only |
| [`principle-attack-the-premise`](../vendor/pstack/skills/principle-attack-the-premise/SKILL.md) | main | User only |
| [`principle-boundary-discipline`](../vendor/pstack/skills/principle-boundary-discipline/SKILL.md) | main | User only |
| [`principle-build-the-lever`](../vendor/pstack/skills/principle-build-the-lever/SKILL.md) | main | User only |
| [`principle-encode-lessons-in-structure`](../vendor/pstack/skills/principle-encode-lessons-in-structure/SKILL.md) | main | User only |
| [`principle-exhaust-the-design-space`](../vendor/pstack/skills/principle-exhaust-the-design-space/SKILL.md) | main | User only |
| [`principle-experience-first`](../vendor/pstack/skills/principle-experience-first/SKILL.md) | main | User only |
| [`principle-explain-the-number`](../vendor/pstack/skills/principle-explain-the-number/SKILL.md) | main | User only |
| [`principle-fix-root-causes`](../vendor/pstack/skills/principle-fix-root-causes/SKILL.md) | main | User only |
| [`principle-foundational-thinking`](../vendor/pstack/skills/principle-foundational-thinking/SKILL.md) | main | User only |
| [`principle-guard-the-context-window`](../vendor/pstack/skills/principle-guard-the-context-window/SKILL.md) | main | User only |
| [`principle-laziness-protocol`](../vendor/pstack/skills/principle-laziness-protocol/SKILL.md) | main | User only |
| [`principle-make-operations-idempotent`](../vendor/pstack/skills/principle-make-operations-idempotent/SKILL.md) | main | User only |
| [`principle-migrate-callers-then-delete-legacy-apis`](../vendor/pstack/skills/principle-migrate-callers-then-delete-legacy-apis/SKILL.md) | main | User only |
| [`principle-minimize-reader-load`](../vendor/pstack/skills/principle-minimize-reader-load/SKILL.md) | main | User only |
| [`principle-model-the-domain`](../vendor/pstack/skills/principle-model-the-domain/SKILL.md) | main | User only |
| [`principle-never-block-on-the-human`](../vendor/pstack/skills/principle-never-block-on-the-human/SKILL.md) | main | User only |
| [`principle-outcome-oriented-execution`](../vendor/pstack/skills/principle-outcome-oriented-execution/SKILL.md) | main | User only |
| [`principle-prove-it-works`](../vendor/pstack/skills/principle-prove-it-works/SKILL.md) | main | User only |
| [`principle-redesign-from-first-principles`](../vendor/pstack/skills/principle-redesign-from-first-principles/SKILL.md) | main | User only |
| [`principle-separate-before-serializing-shared-state`](../vendor/pstack/skills/principle-separate-before-serializing-shared-state/SKILL.md) | main | User only |
| [`principle-sequence-verifiable-units`](../vendor/pstack/skills/principle-sequence-verifiable-units/SKILL.md) | main | User only |
| [`principle-subtract-before-you-add`](../vendor/pstack/skills/principle-subtract-before-you-add/SKILL.md) | main | User only |
| [`principle-test-behavior-not-implementation`](../vendor/pstack/skills/principle-test-behavior-not-implementation/SKILL.md) | main | User only |
| [`principle-type-system-discipline`](../vendor/pstack/skills/principle-type-system-discipline/SKILL.md) | main | User only |
| [`recall`](../vendor/pstack/skills/recall/SKILL.md) | main | User only |
| [`reflect`](../vendor/pstack/skills/reflect/SKILL.md) | main | User only |
| [`reframe`](../vendor/pstack/skills/reframe/SKILL.md) | main | User only |
| [`setup-pstack`](../vendor/pstack/skills/setup-pstack/SKILL.md) | main | User or model |
| [`sharpen`](../vendor/pstack/skills/sharpen/SKILL.md) | main | User only |
| [`show-me-your-work`](../vendor/pstack/skills/show-me-your-work/SKILL.md) | main | User only |
| [`statechart`](../vendor/pstack/skills/statechart/SKILL.md) | main | User only |
| [`swarm`](../vendor/pstack/skills/swarm/SKILL.md) | main | User only |
| [`tdd`](../vendor/pstack/skills/tdd/SKILL.md) | main | User only |
| [`pstack-teach`](../vendor/pstack/skills/teach/SKILL.md) | main | User only |
| [`technical-writing`](../vendor/pstack/skills/technical-writing/SKILL.md) | main | User only |
| [`typescript-best-practices`](../vendor/pstack/skills/typescript-best-practices/SKILL.md) | main | User only |
| [`pstack-unslop`](../vendor/pstack/skills/unslop/SKILL.md) | main | User only |
| [`why`](../vendor/pstack/skills/why/SKILL.md) | main | User only |

## Cursor Team Kit (18)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`check-compiler-errors`](../vendor/cursor-team-kit/skills/check-compiler-errors/SKILL.md) | main | User or model |
| [`control-cli`](../vendor/cursor-team-kit/skills/control-cli/SKILL.md) | main | User or model |
| [`control-ui`](../vendor/cursor-team-kit/skills/control-ui/SKILL.md) | main | User or model |
| [`deslop`](../vendor/cursor-team-kit/skills/deslop/SKILL.md) | main | User or model |
| [`fix-ci`](../vendor/cursor-team-kit/skills/fix-ci/SKILL.md) | main | User or model |
| [`fix-merge-conflicts`](../vendor/cursor-team-kit/skills/fix-merge-conflicts/SKILL.md) | main | User or model |
| [`get-pr-comments`](../vendor/cursor-team-kit/skills/get-pr-comments/SKILL.md) | main | User or model |
| [`loop-on-ci`](../vendor/cursor-team-kit/skills/loop-on-ci/SKILL.md) | main | User or model |
| [`make-pr-easy-to-review`](../vendor/cursor-team-kit/skills/make-pr-easy-to-review/SKILL.md) | main | User or model |
| [`new-branch-and-pr`](../vendor/cursor-team-kit/skills/new-branch-and-pr/SKILL.md) | main | User or model |
| [`pr-review-canvas`](../vendor/cursor-team-kit/skills/pr-review-canvas/SKILL.md) | main | User only |
| [`review-and-ship`](../vendor/cursor-team-kit/skills/review-and-ship/SKILL.md) | main | User or model |
| [`run-smoke-tests`](../vendor/cursor-team-kit/skills/run-smoke-tests/SKILL.md) | main | User or model |
| [`thermo-nuclear-code-quality-review`](../vendor/cursor-team-kit/skills/thermo-nuclear-code-quality-review/SKILL.md) | main | User only |
| [`verify-this`](../vendor/cursor-team-kit/skills/verify-this/SKILL.md) | main | User or model |
| [`weekly-review`](../vendor/cursor-team-kit/skills/weekly-review/SKILL.md) | main | User or model |
| [`what-did-i-get-done`](../vendor/cursor-team-kit/skills/what-did-i-get-done/SKILL.md) | main | User or model |
| [`workflow-from-chats`](../vendor/cursor-team-kit/skills/workflow-from-chats/SKILL.md) | main | User or model |

## Theo's Tstack (10)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`babysit-pr`](../vendor/tstack/skills/babysit-pr/SKILL.md) | main | User or model |
| [`catch-up`](../vendor/tstack/skills/catch-up/SKILL.md) | main | User or model |
| [`council`](../vendor/tstack/skills/council/SKILL.md) | main | User or model |
| [`file-pr`](../vendor/tstack/skills/file-pr/SKILL.md) | main | User or model |
| [`full-send`](../vendor/tstack/skills/full-send/SKILL.md) | main | User or model |
| [`full-stop`](../vendor/tstack/skills/full-stop/SKILL.md) | main | User or model |
| [`leaving-pr-comments`](../vendor/tstack/skills/leaving-pr-comments/SKILL.md) | main | User or model |
| [`modernize`](../vendor/tstack/skills/modernize/SKILL.md) | main | User or model |
| [`sol-loop`](../vendor/tstack/skills/sol-loop/SKILL.md) | main | User or model |
| [`takeover`](../vendor/tstack/skills/takeover/SKILL.md) | main | User or model |

## Matt Pocock (40)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`ask-matt`](../vendor/matt-pocock/skills/engineering/ask-matt/SKILL.md) | engineering | User only |
| [`chief-of-staff`](../vendor/matt-pocock/skills/in-progress/chief-of-staff/SKILL.md) | beta | User only |
| [`claude-handoff`](../vendor/matt-pocock/skills/in-progress/claude-handoff/SKILL.md) | beta | User only |
| [`code-review`](../vendor/matt-pocock/skills/engineering/code-review/SKILL.md) | engineering | User or model |
| [`codebase-design`](../vendor/matt-pocock/skills/engineering/codebase-design/SKILL.md) | engineering | User or model |
| [`diagnosing-bugs`](../vendor/matt-pocock/skills/engineering/diagnosing-bugs/SKILL.md) | engineering | User or model |
| [`domain-modeling`](../vendor/matt-pocock/skills/engineering/domain-modeling/SKILL.md) | engineering | User or model |
| [`git-guardrails-claude-code`](../vendor/matt-pocock/skills/misc/git-guardrails-claude-code/SKILL.md) | misc | User or model |
| [`grill-me`](../vendor/matt-pocock/skills/productivity/grill-me/SKILL.md) | productivity | User only |
| [`grill-with-docs`](../vendor/matt-pocock/skills/engineering/grill-with-docs/SKILL.md) | engineering | User only |
| [`grilling`](../vendor/matt-pocock/skills/productivity/grilling/SKILL.md) | productivity | User or model |
| [`handoff`](../vendor/matt-pocock/skills/productivity/handoff/SKILL.md) | productivity | User only |
| [`implement`](../vendor/matt-pocock/skills/engineering/implement/SKILL.md) | engineering | User only |
| [`implement-spec`](../vendor/matt-pocock/skills/engineering/implement-spec/SKILL.md) | engineering | User only |
| [`improve-codebase-architecture`](../vendor/matt-pocock/skills/engineering/improve-codebase-architecture/SKILL.md) | engineering | User only |
| [`loop-me`](../vendor/matt-pocock/skills/in-progress/loop-me/SKILL.md) | beta | User only |
| [`matt-tdd`](../vendor/matt-pocock/skills/engineering/tdd/SKILL.md) | engineering | User or model |
| [`migrate-to-shoehorn`](../vendor/matt-pocock/skills/misc/migrate-to-shoehorn/SKILL.md) | misc | User or model |
| [`perfect-docs`](../vendor/matt-pocock/skills/in-progress/perfect-docs/SKILL.md) | beta | User or model |
| [`pr`](../vendor/matt-pocock/skills/engineering/pr/SKILL.md) | engineering | User or model |
| [`prototype`](../vendor/matt-pocock/skills/engineering/prototype/SKILL.md) | engineering | User or model |
| [`research`](../vendor/matt-pocock/skills/engineering/research/SKILL.md) | engineering | User or model |
| [`retro`](../vendor/matt-pocock/skills/engineering/retro/SKILL.md) | engineering | User only |
| [`scaffold-exercises`](../vendor/matt-pocock/skills/misc/scaffold-exercises/SKILL.md) | misc | User or model |
| [`setup-matt-pocock-skills`](../vendor/matt-pocock/skills/engineering/setup-matt-pocock-skills/SKILL.md) | engineering | User only |
| [`setup-pre-commit`](../vendor/matt-pocock/skills/misc/setup-pre-commit/SKILL.md) | misc | User or model |
| [`setup-ts-deep-modules`](../vendor/matt-pocock/skills/in-progress/setup-ts-deep-modules/SKILL.md) | beta | User only |
| [`software-factory`](../vendor/matt-pocock/skills/in-progress/software-factory/SKILL.md) | beta | User only |
| [`teach`](../vendor/matt-pocock/skills/productivity/teach/SKILL.md) | productivity | User only |
| [`to-questionnaire`](../vendor/matt-pocock/skills/productivity/to-questionnaire/SKILL.md) | productivity | User only |
| [`to-spec`](../vendor/matt-pocock/skills/engineering/to-spec/SKILL.md) | engineering | User only |
| [`to-tickets`](../vendor/matt-pocock/skills/engineering/to-tickets/SKILL.md) | engineering | User only |
| [`triage`](../vendor/matt-pocock/skills/engineering/triage/SKILL.md) | engineering | User only |
| [`wait-what`](../vendor/matt-pocock/skills/productivity/wait-what/SKILL.md) | productivity | User only |
| [`wayfinder`](../vendor/matt-pocock/skills/engineering/wayfinder/SKILL.md) | engineering | User only |
| [`wizard`](../vendor/matt-pocock/skills/engineering/wizard/SKILL.md) | engineering | User or model |
| [`writing-beats`](../vendor/matt-pocock/skills/in-progress/writing-beats/SKILL.md) | beta | User only |
| [`writing-for-agents`](../vendor/matt-pocock/skills/productivity/writing-for-agents/SKILL.md) | productivity | User or model |
| [`writing-fragments`](../vendor/matt-pocock/skills/in-progress/writing-fragments/SKILL.md) | beta | User only |
| [`writing-shape`](../vendor/matt-pocock/skills/in-progress/writing-shape/SKILL.md) | beta | User only |

## Impeccable (1)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`impeccable`](../vendor/impeccable/.agents/skills/impeccable/SKILL.md) | main | User or model |

## Ponytail (6)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`ponytail`](../vendor/ponytail/skills/ponytail/SKILL.md) | main | User or model |
| [`ponytail-audit`](../vendor/ponytail/skills/ponytail-audit/SKILL.md) | main | User or model |
| [`ponytail-debt`](../vendor/ponytail/skills/ponytail-debt/SKILL.md) | main | User or model |
| [`ponytail-gain`](../vendor/ponytail/skills/ponytail-gain/SKILL.md) | main | User or model |
| [`ponytail-help`](../vendor/ponytail/skills/ponytail-help/SKILL.md) | main | User or model |
| [`ponytail-review`](../vendor/ponytail/skills/ponytail-review/SKILL.md) | main | User or model |

## Higgsfield (9)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`higgsfield-brandkit`](../vendor/higgsfield/higgsfield-brandkit/SKILL.md) | main | User or model |
| [`higgsfield-faceless-video`](../vendor/higgsfield/higgsfield-faceless-video/SKILL.md) | main | User or model |
| [`higgsfield-generate`](../vendor/higgsfield/higgsfield-generate/SKILL.md) | main | User or model |
| [`higgsfield-marketplace-cards`](../vendor/higgsfield/higgsfield-marketplace-cards/SKILL.md) | main | User or model |
| [`higgsfield-product-photoshoot`](../vendor/higgsfield/higgsfield-product-photoshoot/SKILL.md) | main | User or model |
| [`higgsfield-soul-id`](../vendor/higgsfield/higgsfield-soul-id/SKILL.md) | main | User or model |
| [`higgsfield-video-explainer`](../vendor/higgsfield/higgsfield-video-explainer/SKILL.md) | main | User or model |
| [`higgsfield-websites`](../vendor/higgsfield/higgsfield-websites/SKILL.md) | main | User or model |
| [`higgsfield-youtube-thumbnail`](../vendor/higgsfield/higgsfield-youtube-thumbnail/SKILL.md) | main | User or model |

## WikiSkill (8)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`script-exec-blocked`](../vendor/wikiskill/skills/script-exec-blocked/SKILL.md) | main | User or model |
| [`search-miss-binary`](../vendor/wikiskill/skills/search-miss-binary/SKILL.md) | main | User or model |
| [`spec-literal-execution`](../vendor/wikiskill/skills/spec-literal-execution/SKILL.md) | main | User or model |
| [`trace-harness-launch-failure`](../vendor/wikiskill/skills/trace-harness-launch-failure/SKILL.md) | main | User or model |
| [`verify-output-readback`](../vendor/wikiskill/skills/verify-output-readback/SKILL.md) | main | User or model |
| [`wikiskill-evolve`](../vendor/wikiskill/skills/wikiskill-evolve/SKILL.md) | main | User or model |
| [`wikiskill-maintainer`](../vendor/wikiskill/skills/wikiskill-maintainer/SKILL.md) | main | User or model |
| [`wikiskill-proposer`](../vendor/wikiskill/skills/wikiskill-proposer/SKILL.md) | main | User or model |

## Google Stitch (5)

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`design-md`](../vendor/stitch-design-md/plugins/stitch-utilities/skills/design-md/SKILL.md) | main | User or model |
| [`enhance-prompt`](../vendor/stitch-design-md/plugins/stitch-utilities/skills/enhance-prompt/SKILL.md) | main | User or model |
| [`site-md`](../vendor/stitch-design-md/plugins/stitch-utilities/skills/site-md/SKILL.md) | main | User or model |
| [`stitch-loop`](../vendor/stitch-design-md/plugins/stitch-utilities/skills/stitch-loop/SKILL.md) | main | User or model |
| [`taste-design`](../vendor/stitch-design-md/plugins/stitch-utilities/skills/taste-design/SKILL.md) | main | User or model |

## Emil Kowalski (22)

Design engineering, UI polish, and animation from `emilkowalski/skills`. The
snapshot is the complete upstream tree at the pinned revision, including the
skill trees, both cheatsheets, LICENSE, and README (MIT). It installs only into
shared `.agents/skills`. `ask-emil` routes inside this set and is user-invoked.
`learn-taste` records this session's design corrections and is user-invoked.
`emil-design-eng` is the default. The UI variant picker
installs as `emil-prototype` so Matt's `prototype` keeps its name.

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`animate`](../vendor/emil-kowalski/skills/animate/SKILL.md) | main | User or model |
| [`animate-expo`](../vendor/emil-kowalski/skills/animate-expo/SKILL.md) | main | User or model |
| [`animation-performance`](../vendor/emil-kowalski/skills/animation-performance/SKILL.md) | main | User or model |
| [`animation-vocabulary`](../vendor/emil-kowalski/skills/animation-vocabulary/SKILL.md) | main | User or model |
| [`apple-design`](../vendor/emil-kowalski/skills/apple-design/SKILL.md) | main | User or model |
| [`ask-emil`](../vendor/emil-kowalski/skills/ask-emil/SKILL.md) | main | User only |
| [`ask-sonner`](../vendor/emil-kowalski/skills/ask-sonner/SKILL.md) | main | User or model |
| [`break-ui`](../vendor/emil-kowalski/skills/break-ui/SKILL.md) | main | User or model |
| [`choreograph`](../vendor/emil-kowalski/skills/choreograph/SKILL.md) | main | User or model |
| [`emil-design-eng`](../vendor/emil-kowalski/skills/emil-design-eng/SKILL.md) | main | User or model |
| [`emil-prototype`](../vendor/emil-kowalski/skills/prototype/SKILL.md) | main | User only |
| [`find-animation-opportunities`](../vendor/emil-kowalski/skills/find-animation-opportunities/SKILL.md) | main | User or model |
| [`fix-layout-shift`](../vendor/emil-kowalski/skills/fix-layout-shift/SKILL.md) | main | User or model |
| [`gestures`](../vendor/emil-kowalski/skills/gestures/SKILL.md) | main | User or model |
| [`improve-animations`](../vendor/emil-kowalski/skills/improve-animations/SKILL.md) | main | User or model |
| [`interrupt-ui`](../vendor/emil-kowalski/skills/interrupt-ui/SKILL.md) | main | User or model |
| [`learn-taste`](../vendor/emil-kowalski/skills/learn-taste/SKILL.md) | main | User only |
| [`mobile-native`](../vendor/emil-kowalski/skills/mobile-native/SKILL.md) | main | User or model |
| [`pick-ui-library`](../vendor/emil-kowalski/skills/pick-ui-library/SKILL.md) | main | User only |
| [`remove-animations`](../vendor/emil-kowalski/skills/remove-animations/SKILL.md) | main | User or model |
| [`review-animations`](../vendor/emil-kowalski/skills/review-animations/SKILL.md) | main | User only |
| [`write-swift`](../vendor/emil-kowalski/skills/write-swift/SKILL.md) | main | User or model |

## ub-mode (1)

Robert C. Martin's reduced skill from `unclebob/ub-mode`. The snapshot is the
root `SKILL.md`, LICENSE, and README (MIT). `paths.skills` is `.` because the
skill lives at the repository root. Companion repos crapper, dryer, and mutator
are not vendored. It installs only into shared `.agents/skills` and does not
replace Pstack's `tdd` name.

| Skill | Bucket | Invocation |
| --- | --- | --- |
| [`ub-mode`](../vendor/ub-mode/SKILL.md) | main | User or model |

`constrain` owns test-value selection, verification-category review, repository
sparsity and deployment artifact budgets. See [its index](../skills/constrain/SKILL.md)
for the CLI and category references. The [verification selection policy](../skills/constrain/references/selection.md)
covers evals, bounded state models, proofs, and the runtime boundaries each
method leaves open. Each adopted workspace owns its policy in
`.constrain/`. Its duplicate-body gate compares tests within the same fixture
context and decorators; matching assertions across different contexts still
need semantic review. See the [project adoption instructions](bootstrap.md#adopt-team-constraints).
For Python/unittest projects, Constrain can also run a selected, bounded
Cosmic Ray mutation matrix; [test-value review](../skills/constrain/references/tests.md)
explains installation, isolation, outcome classification and review limits.

`testify` ships inside Learn and creates distinct, fault-sensitive behavioral
tests. Use `/learn testify`; it is not separately installed. `evalify` ships
inside Learn for judgments made by the invoking agent and offline Promptfoo
assertion scoring; use `/learn evalify`.
