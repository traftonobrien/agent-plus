# Research Profile

## Synthetic first task

**Plan a pitch mix comparison**

> Draft a descriptive comparison plan in chat. Synthetic outing A has six fastballs and four sliders. B has no recorded pitches. Define the eligible pitches and what would make a comparison impossible. Stop before fitting a model or making a player claim.

**Check**. The unit is a recorded pitch within an outing. A has ten pitches. B has no denominator. Defer the difference and flag whether the missing outing reflects incomplete coverage. Ask which outings the analyst would include.

Use this exercise only when requested. It does not authorize real inputs, scientific claims or publication.

## Required gates

1. Source provenance and population coverage.
2. Frozen target, temporal order, comparator, and metric contract.
3. Deterministic evaluation.
4. Fresh independent verification.
5. Claim-evidence register review.

## Required records

- Research contract.
- Source log.
- Evidence record.
- Independent review.
- Session handoff.

## Claim rule

Do not claim future prediction without chronological evaluation. Do not claim decision value or real-world impact without dedicated evidence.

## Lean R default

For R projects, use readable R and the existing project setup. Reuse `renv` when present; do not introduce a framework solely for a small task. Work one small chunk at a time,
parse the changed files, and run only the named focused tests. Add no package or subsystem unless an
observed requirement proves it is necessary.

Keep one obvious current entrypoint per workflow. A small analysis can stay in one R file; R Markdown is optional. Split files for real reusable responsibilities. Descriptive work needs no fitted model; each additional model must answer a distinct unresolved question.

Use file fingerprints when a frozen source, accepted receipt, recovery path or release requires exact identity. Ordinary exploration does not acquire a hash gate by default. A fingerprint checks bytes, not scientific meaning. Preserve existing required identity checks and trace their consumers before removing one.

For migrations, trace complete source behavior before claiming parity. Test the dominant operation
at representative volume, use vectorized table operations, and keep expensive cached stages
separate from cheap downstream targets. Retain failed attempts as evidence; use `$outcome-audit`
for prospective reliability measures instead of adding another tracker.

Before an expensive target run, inspect the exact dependency graph. Record which named targets are
current or outdated, run the smallest target that reaches the decision endpoint, and reuse current
expensive ancestors. A downstream reset is distinct only when graph evidence proves it cannot reach
an exhausted upstream interface.
