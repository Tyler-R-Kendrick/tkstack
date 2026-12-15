# Verify the outcome and load only relevant context

**Trigger:** choosing evidence, claiming completion, or expanding a task's
instruction/research context. State a falsifiable outcome and inspect its real
artifact at the current revision. Distinguish written, checked, merged, deployed,
and measured results.

Use a reproduction or check that can disagree with the implementation. Confirm
the intended path ran and captures contain meaningful work. Keep contradicted
or inconclusive results explicit. A successful parser, agent summary, empty
screenshot, or model consensus cannot replace the required observation. Always
run only tests related to the changed files, symbols, or packages (file-scoped,
package-scoped, or affected-only lanes) rather than full unrelated suites unless
the user explicitly asks for a full sweep or a cross-cutting change requires it.

Keep stable entrypoints concise. Each pointer names the condition that makes
its referenced Markdown relevant. Read that material when the condition holds;
do not load every skill, history source, or wiki at task start. Batch independent
scoped lookups and preserve source provenance when synthesizing.

For long work, retain decisions, reasons, actual evidence, and outcomes at
meaningful checkpoints. Do not turn every action into a log row. A wrong decision
gets a later correction with its evidence; preserve the history needed for
review. Avoid private transcript mining or fabricated progress.

**Example:** attach matched rendered states and real provider contract results
to a UI acceptance requirement, and run only the owning package or affected test
files for a scoped edit. **Boundary:** a documentation-only change needs
link/content review, not an unrelated browser suite or new measurement program.

## Pull requests

For every PR, including drafts and each stack layer, capture acceptance and
regression evidence during development. Use relevant before/after screenshots,
video, sanitized HAR summaries, test output or benchmarks. Remove secrets and
personal data. When authorized, publish a report tied to the tested commit in
GitHub's Artifacts tab and link it in the PR body. If unavailable, explain why
and include sanitized evidence or a reviewer-accessible link in the body.
Refresh after fixes or restacks. Inspect current evidence before ready, approval,
auto-merge or merge. Flag missing proof and never waive required checks.
Record the base and head, steps, expected and observed outcomes, and gaps.
Never share raw HAR files. Reviewers inspect the actual evidence and rerun risky cases.
