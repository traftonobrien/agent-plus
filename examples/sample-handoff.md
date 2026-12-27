# Example: Session Handoff

> **Synthetic example.** This handoff is a public pattern, not a record from a private project.

The scenario assumes 11 of 12 required partitions are present. The research BLOCK below does not reopen the completed drafting lane.

## Verified state

- Completed drafting `EX-EVID-001` in `examples/sample-evidence-record.md`. Preserve its accepted wording.
- No model or performance result was created.

## BLOCK

- `BLOCK-COVERAGE-EXAMPLE`: Independent inventory receipt is missing.
- Do not replace the receipt with an estimate or an assumed complete month.

## Next action

Acquire the independent inventory receipt. Compare its partitions with `example-manifest-v1`. Update the evidence record only if the reconciliation is complete and reviewable.

The staff-document transfer remains deferred until the owner supplies the destination and requests it. Do not create another document now.

## Restart

`cd agent-plus && sed -n '1,200p' examples/sample-evidence-record.md`

## Historical records

### Earlier draft plan, superseded

The first draft proposed creating another review document. That proposal was withdrawn. The current
next action above is receipt reconciliation. This historical note does not authorize document work
or reopen accepted drafting.
