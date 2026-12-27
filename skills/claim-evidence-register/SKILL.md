---
name: agent-plus-claim-evidence-register
description: Check a proposed Agent+ research claim against evidence before publication. Not routine code verification.
---

# Claim-Evidence Register

## Trigger

Use before publishing, presenting, or promoting a research statement.

## Purpose

Match every proposed claim to its required evidence level and evidence record.

## Required inputs

- Proposed claim text.
- Research contract version.
- Available evidence record identifiers and any known evidence gaps.
- Intended public wording.

## Allowed actions

- Classify the claim as fit, prediction, decision value, or impact.
- Compare evidence against the required level.
- Update the existing register and link evidence by ID or path. Several claims may share a record only when its scope supports each claim. Do not create a file per claim or check.
- Mark the claim supported, unsupported, or BLOCK.

## Required outputs

- Updated claim-evidence register.
- Approved wording or a rejected wording explanation.
- Any required verifier action.

## Acceptance checks

- Each supported claim links to a relevant evidence record at or above the claim's level.
- Each missing-evidence BLOCK names the exact evidence gap.
- Unsupported wording is removed or marked BLOCK.

## Handoff requirements

State claim IDs reviewed, their statuses, and the one next promotion or evidence action.

## Explicit limits

Do not create evidence. Do not infer real-world impact from offline metrics. Do not promote a claim without human approval.
