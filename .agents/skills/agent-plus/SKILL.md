---
name: agent-plus
description: Route baseball research and analytical-product work through an installed Agent+ project control plane.
---

# Agent+ Router

## Trigger

Use when the user asks to use Agent+, start controlled baseball work, or route a new baseball project.

For web interface requests follow the owning project’s AI_WORKFLOW.md section “Interface work” and its local design instructions. Keep setup checks separate from app changes.

## Purpose

Confirm the project control plane, load bounded context, and route the task to the smallest matching Agent+ procedure.

## Required inputs

- The project root.
- The initial idea or the already-settled research or product decision.
- The permitted data and action scope.

## Allowed actions

For software work in an installation with `.agent-plus/SECURITY.md`, apply that protocol before edits and after testing. Require a current local check before every PR action. Preserve earlier installations' local rules.

1. Use the project startup route once per session. Reuse unchanged context; rerun affected checks when controls change.
2. Resolve the existing task and its current handoff before creating work. Classify the request through
   project `AGENTS.md`. A routine lookup, correction or restart does not become new research or discovery.
3. For a new research or product definition, if the decision, user, scope, null or BLOCK path, evidence need, or claim ceiling is unclear,
   route to `$agent-plus-discovery-grill`. Do not draft a contract yet.
4. Route to the research-contract template only when the one discovery file has
   `status: READY_FOR_CONTRACT` and durable `owner_confirmation: CONFIRMED`, or when the owner
   supplied a contract-ready decision.
   A missing confirmation field is `AWAITING` and fails closed after resume.
5. Route publication-oriented detect, humanize, or de-slop requests to `$editorial-pass`. Keep the
   project's output policy active for ordinary status and technical responses.
6. Route installed-version checks, installation calibration, consumer upgrades and synchronization to `$agent-plus-sync`.
   Canonical release preparation follows the repository’s `docs/release-candidate-verification.md` and applicable release authority, not consumer sync.
   A frozen candidate configuration describes its named candidate, not the next release. Do not run it during ordinary work or replace it without an authorized release decision.
   Route model or instruction tuning to `$agent-plus-model-review`; it does not require consumer synchronization.
7. Route prospective workflow outcome measurement and sanitized private-evidence checks to
   `$outcome-audit`. Keep its record, report, and receipt boundaries separate from the workflow
   ledger.
8. For research sources or proposed claims, use `$agent-plus-source-log-workflow` or `$agent-plus-claim-evidence-register` respectively. Save changed restart state through `$agent-plus-session-context-handoff` when needed. Curated Brain retrieval and an explicitly requested save use `$agent-plus-brain-vault-retrieval` and `$agent-plus-brain-sync`. These are separate requested actions, not automatic steps at every closeout.
9. Select one matching procedure for the requested action. Reuse the task's accepted evidence and
   output owner. Create a necessity card only when the project’s task classification requires it.

## Required outputs

- Current project gate.
- Selected procedure and authority tier.
- Discovery state or accepted contract identity when one exists.
- Exact next action or typed `BLOCK`.

## Acceptance checks

- Required project checks pass. Existing work resumes in its requested lane; settled discovery is not reopened without a changed question.
- Unclear ideas route to one discovery brief instead of premature contract drafting.
- `READY_FOR_CONTRACT` still requires user confirmation before contract drafting.
- `READY_FOR_CONTRACT` with `owner_confirmation: AWAITING` routes back to discovery after resume.
- `NEEDS_EVIDENCE` and `NEEDS_PROTOTYPE` require one persisted bounded handoff task, stop condition,
  and acceptance check.
- The selected work has a decision, stop condition, and acceptance check.
- Editorial work routes to `$editorial-pass` without claiming authorship detection.
- Agent+ update work routes to `$agent-plus-sync` and audits before mutation.
- Outcome measurement routes to `$outcome-audit` and uses prospective records, deterministic
  reports, and the fixed project-local receipt interface.
- The task does not exceed the active claim or data authority.

## Handoff requirements

Record the outcome, evidence, limits, next action, and restart command in project-local state.

## Explicit limits

GSD and SuperClaude are parked integrations, not default Agent+ routes or prerequisites. Use them only when the owner explicitly selects them. The repository’s `docs/integrated-tools.md` retains their provenance.

- This skill does not install Agent+ by itself.
- This skill does not treat discovery as evidence, contract acceptance, or work authorization.
- This skill does not grant data, live, scientific, or promotion authority.
- This skill does not make a chat transcript the system of record.
- This skill does not infer outcomes from ambiguous history or expose private evidence paths and
  content.
