# Essential Work Protocol

Agent+ seeks the minimum sufficient evidence for a real decision.

## Applicability

Classify work in [AGENTS.md](AGENTS.md#task-applicability). Read-only answers and routine reversible
work need no formal packet, independent worker or research contract. Shared controls, shared interfaces,
substantive engineering, scientific meaning, authority changes and promotion use the formal route.
Completion never clears permissions, holds or required evidence.

## Ordinary builds

Keep the brief in the existing conversation or task. Skip fields already clear from context.
The controller fills gaps from available evidence and owns integration. Do not ask the user to fill a form.

| Question | Record only what matters |
| --- | --- |
| Goal | What should someone be able to do? |
| Scope | What changes and what stays fixed? |
| Ownership | Who owns independent pieces, if any? |
| Check | How will we demonstrate the requested behavior? |
| Result | What changed, what passed and what remains uncertain? |

A small change can fit in one line. For example, “Fixed keyboard focus in the filter. The keyboard
test passed and the query stayed unchanged.” Keep file, command and result together. Update the
existing handoff only when restart state changes. If the work crosses a formal boundary, stop there
and use the applicable controls before proceeding. Reuse settled decisions and reference existing
evidence once. Preserve history and check callers before retiring any record.

## Necessity card

Before substantive, scientific, irreversible, promotion, or release work, complete [the essential
task template](.planning/templates/ESSENTIAL-TASK.md). Routine reversible work uses its changed file,
command, focused check, and result as the local record.

| Field | Required answer |
| --- | --- |
| Decision | What decision can the result change? |
| Uncertainty | What material fact is unknown? |
| Existing evidence | Why is it insufficient? |
| Minimum action | What is the cheapest adequate check? |
| Unlock | What becomes possible if it closes? |
| Stop condition | What exact evidence ends the work? |
| Repeat trigger | What must change before repeating it? |
| Budget | What time, context, and attempts are authorized? |

## Decision test

If `PASS` and `BLOCK` lead to the same next action, do not start the task. It has no decision value.

## Prior evidence disposition

Before creating a definition, method, or implementation, search the accessible accepted work that
could answer the same question. Bind the search to the relevant source identity, semantic component,
and implementation surface. Do not rely on project names or a new session boundary to decide that
earlier evidence is unrelated.

Record each relevant component with exactly one disposition:

- `REUSE_IDENTICAL`: the claim, inputs, meaning, implementation, environment, and acceptance contract
  match the current use.
- `REUSE_WITH_TASK_DELTA`: an accepted component transfers, while the current task separately owns a
  changed population, denominator, output, or other named decision.
- `CONFLICT_REVIEW`: source identity, meaning, implementation, or accepted evidence differs and must be
  reconciled before reuse or replacement.
- `NOT_APPLICABLE`: no relevant accepted component exists, or the inspected component does not answer
  the current question. Record the search basis instead of silently starting from scratch.

Reuse of a component never transfers another task's permissions, acceptance receipts, task status, publication
decision, or release authority. A rule against inheriting task authority does not
justify recreating an accepted source-bound definition or implementation. When the search finds a
match, state the reusable component and the task-owned delta before new work begins.

This prevents automatic transfer of authority or acceptance. It does not prohibit reusing a saved table or
accepted result as evidence or input. Confirm that source, population, definitions and recorded limits fit
the new use. Cite the existing accepted evidence and identify the actual task-specific gap before rebuilding.
Applicable standing authorization is not revoked by a new chat.

### Learning from completed work

Record accepted results, reusable artifact locations and relevant limits in the existing task handoff.
Link newly accepted reusable artifacts from their existing owning index at closeout. When an owner
correction or repeated failure demonstrates a reusable lesson, fix the owning implementation or
simplify its interface where appropriate and retain a focused regression where useful. Update the
existing procedure for remaining judgment or context. Apply current authority and the applicable
shared-control review. Do not turn every correction into a new prose rule or custom linter.
For a recurring correction, trace one concrete failing case to its owning code or template.
Before patching another caller, find the shared source of a repeated bug, copied workaround or
duplicated calculation. Repair that source or simplify its interface, then check affected consumers.
Prefer one correct implementation over repeated local exceptions. Keep genuinely different methods
and independent reference implementations separate. Do not expand a local fix into unrelated cleanup.
Check that the focused regression detects the old behavior and accepts the correction when practical.
When the contract implies a property, vary the relevant inputs against the real implementation.
Define the valid inputs and any numerical tolerance. Preserve a small counterexample in the normal
test route and confirm a representative broken version fails the check.
If the cause is already fixed, reuse that fix and its evidence instead of adding another repair.
Record the correction, owning artifact and check in the existing restart record only when material.
Task-specific observations stay there. This is not a mandatory retrospective after every edit.
At the next related task, retrieve those owners and compatible accepted work before planning new work.
Do not create another lessons register or require every old transcript as startup context.

## Implementation subtraction ladder

After tracing the affected flow and before adding code, stop at the first adequate option:

1. Does this need to exist?
2. Does an accepted implementation already exist in the repository?
3. Does the standard library provide the required behavior?
4. Does a native platform feature provide it?
5. Does an already-installed dependency provide it?
6. If none applies, what is the smallest correct implementation for the named consumer?

This ladder never removes required validation, security, accessibility, data-loss protection,
scientific controls, or a requested acceptance check. A small change in an untraced location is not
simplification. Prefer deletion, reuse, and boring code only after the real call path is understood.

This control adapts Dietrich Gebert's MIT-licensed
[`DietrichGebert/ponytail`](https://github.com/DietrichGebert/ponytail) decision ladder. The inspected
upstream commit is
[`2ed6c52c9d7e5e56942508591085fd45dea277d3`](https://github.com/DietrichGebert/ponytail/tree/2ed6c52c9d7e5e56942508591085fd45dea277d3).

### Lean R migration rule

Port complete accepted behavior, not only visible labels or final counts. Trace exclusions,
missing and unknown values, exceptional cases, and downstream consumers before claiming parity.
Test the dominant operation on representative volume before a long run; use vectorized operations
and joins for large tables. Cache expensive stable stages separately from cheap, frequently changed
targets so a downstream correction does not repeat upstream computation.

Before an expensive target run, inspect the exact dependency graph and record which named targets
are current or outdated. Run the smallest named target that can reach the decision endpoint. Reuse
current expensive ancestors and reject a broad rebuild when only a cheap downstream target changed.
Treat a downstream reset as a new failure class only when deterministic graph evidence proves it
cannot reach the exhausted upstream interface.

Before expensive execution, test shared helpers with tiny known-answer cases for scalar, vector, grouped, and missing-value behavior when applicable.
Test signed endpoints and repeated transformations when applicable. Retain the regression that exposed a defect through refactoring or simplification.
Use the existing focused test path. Do not create a second analytical pipeline for review.
When launch, preparation, calculation or serialization changes, use one small source-shaped fixture
to exercise the affected launch/read/prepare/calculate/write/readback path. Include uneven groups,
quoted text, missing groups, warning capture or large-number arithmetic only where relevant.
Test the changed boundary without rerunning expensive accepted ancestors.

Keep historical reconstruction separate from the normal entry point when it is not a current dependency.
Name the current run, accepted result, and reconstruction owner in the existing task card.
This guidance does not authorize changing accepted membership or scientific definitions.

Preserve failed attempts alongside the eventual result. Record their causal failure code, measured
duration when available, and the correction or simplification that changed the outcome. Use the
existing outcome audit when prospective rates are needed; do not create a second metrics ledger.

### Complexity is a diagnostic

Use high cyclomatic complexity or deeply nested branching as a prompt to simplify the real decision
flow. Prefer fewer states, combined equivalent predicates, table-driven rules, and direct data
transformations when they make behavior clearer. A lower score is useful only when focused tests
preserve behavior and the resulting code is easier to follow.

Do not impose one universal numeric threshold, add a dependency only to produce the score, or split
the same branching across meaningless helpers to satisfy a lint rule. Complexity is evidence for
subtraction, not proof of correctness or quality.

## Falsifier and question rule

Before dispatch, name the furthest authorized decision-relevant endpoint and one fact that would
invalidate the proposed path. Inspect accessible evidence instead of asking. Ask only when two
plausible answers require materially different actions and a cheap lookup cannot resolve the fact.
Otherwise choose the smallest reversible default and record it in the active task.

Bind the actual question, requested population, output mode, and excluded work in the existing task card.
Supporting cues and skill requirements do not create another assignment or expand authority.
Reference an accepted contract instead of restating its answers. Apply only relevant fields to descriptive work and ordinary documents.

Before analytical implementation, resolve units, sign convention, row grain, metric type, endpoint transformations, and source availability.
Keep observed ranges separate from selection rules and geometric regions separate from recorded events.
These definitions belong in the accepted contract or project adapter. Arithmetic checks alone cannot establish their meaning.

Use one fresh verifier at the promotion boundary. Do not add recursive builder-critic rounds,
sentence-level provenance tags, or phase-by-phase critique unless the task names a distinct risk
that the existing evaluator and verifier cannot test.

## Engineering closure rule

Use [AI Workflow](<AI_WORKFLOW.md#engineering-closure-and-review>) for formal diagnosis, bundled correction, reviewer BLOCK, simplification and registered-ledger admission.
That owner also controls complete read-only defect collection, fixed input namespaces, cumulative history and the single promotion dossier. An engineering result must unlock its named user-visible or scientific endpoint.

### Continuous repair default

Use the [AI Workflow repair rule](<AI_WORKFLOW.md#continuous-repair-default>) for routine maintenance and the eligible formal-evaluator correction. This route does not grant scientific/live execution, source access, review acceptance or another consumed attempt.

## Interface-consumer closure

When a task changes a shared function signature, type, tuple shape, schema, serialized field,
exported constant, callback, or return object, its changed surface includes every repository
consumer of that interface, even when the consumer file itself did not change. Runtime wrappers,
diagnostics, launchers, serializers, monkeypatches, and monitoring code are consumers, not optional
observability.

Before promotion, the maker must produce one closed interface-consumer receipt and validate it with
`scripts/interface_consumer_guard.py`. The guard searches supported files across the repository. Declared roots must exist and do not limit discovery. The receipt names search tokens and roots,
classifies every discovered consumer, and binds each consumer to an acceptance check. Omission is a
`BLOCK`; an unchanged file is not proof that it is unaffected.

Any dynamically patched or weakly typed consumer must also receive one real-shape smoke test through
the operational path. Broad unit suites and static checks do not replace that test when `Any`,
reflection, monkeypatching, a subprocess, or a serialization boundary prevents type checking from
seeing the interface. Run this smoke test before production-scale, overnight, live, or destructive
work.

## Higher-capacity routing boundary

Use [AI Workflow session modes](<AI_WORKFLOW.md#bounded-session-modes>) and [capacity limits](<AI_WORKFLOW.md#capacity-and-context-limits>) for model selection, budgets, bounded waits, exclusive writes and the active-chain capsule.
Extra capacity changes throughput only. It grants no extra authority, retries, reviewers, context or promotion rights. The same owner governs overnight scope and queue limits.

## Unattended execution rule

Use [AI Workflow](<AI_WORKFLOW.md#attempt-boundary-and-pre-attempt-correction>) for scientific/live attempt-start and correction limits, and its [unattended execution](<AI_WORKFLOW.md#unattended-execution>) section for one launch, process-written evidence, zero AI polls and one return check.
A failed or missing result does not grant another launch. The workflow's [capacity rules](<AI_WORKFLOW.md#capacity-and-context-limits>) own the premium reserve and model-review cadence. Scientific, source, human and release authority stay separate.

## Evidence reuse

Before repeating a check, identify the decision it supports. Reuse a recorded pass when its claim, implementation, dependencies, inputs, environment, policy and acceptance criteria still match. A new chat alone changes none of these. An unchanged filename or timestamp alone proves nothing.

- If a required suite already covers a focused check under the same conditions, use its named result. Keep focused checks that test a different behavior or give useful feedback before an expensive run.
- After a correction, rerun the failed case and affected callers. Keep unrelated passing evidence. When several checks need the same rehearsal, run it once per action only if it reports each result separately and preserves required isolation.
- Repeat mandatory fresh checks for each applicable action. Never carry approval across revisions or actions. Missing, failed or interrupted observations cannot count as passes. Follow existing retry and stop rules.

In the existing handoff, cite the evidence reused and the change that required a rerun. Do not create a separate tracking system.

Live policy, contracts, code, and deterministic evidence outrank memory, planning state, the Brain,
and transcripts. These context layers route work but do not grant authority. Reference live
authority files instead of copying their values into a task packet or chain capsule.

## Proportionate verification

| Changed state | Minimum check |
| --- | --- |
| Markdown or planning text | Structure, links, and stated contract. |
| One implementation module | Narrow tests and static checks. |
| New immutable artifact | Exact ID, schema, hash, lineage, and counters. |
| Publication release | Release validation and fresh independent review. |

For a claim about workflow behavior, exercise the affected user path and inspect its actual result.
A build, type check or test establishes only the properties it checked. In the existing evidence
record, link the tested code revision or file version, command and exit status, exercised scenario,
and material untested cases. Use the actual saved/exported artifact when that is the deliverable.
Scientific validity, human acceptance and external-action authority remain separate.

After adequate checks pass, broaden or repeat only for changed evidence or an unresolved concern.
Do not add tests that merely mirror a reversible low-impact edit. Required boundary checks still apply.

## BLOCK rule

A missing source, incomplete coverage, failed test, unauthorized action, or absent review is a typed `BLOCK`. Do not estimate around it or reinterpret it as a passing result.

## Upstream MIT notice for the subtraction ladder

Copyright (c) 2026 DietrichGebert

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
