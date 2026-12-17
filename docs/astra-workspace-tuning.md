# Astra workspace tuning

This guide describes instruction and context changes for an Astra-selected Codex session.
It does not establish faster execution, better research, or a release decision.

## Sources and scope

The official [Astra guidance](https://developers.openai.com/api/docs/guides/latest-model) recommends
checking conflicting instructions, autonomy, writing, delegation, and verification. The implementation
uses project-specific wording while retaining Agent+ authority and evidence rules.
The official [skill guide](https://learn.chatgpt.com/docs/build-skills) describes metadata and discovery.
The official [instruction guide](https://learn.chatgpt.com/docs/agent-configuration/agents-md) describes
instruction precedence and loading. Guidance was checked on 2026-09-04.

## Effective behavior

[Project instructions](../AGENTS.md#task-applicability) own task classification and initiative.
Follow the [essential protocol](../ESSENTIAL_WORK_PROTOCOL.md) for verification and the
[output policy](../AI_AGENT_OUTPUT_POLICY.md) for communication.

## Startup and discovery

Follow [startup](../AGENTS.md#start-here). The full command prints instructions, output policy,
current memory, state and procedure references. With `--instructions-loaded` the caller confirms
the host already supplied the current AGENTS.md. All required files still undergo validation.
Keep active limits and restart details above the history boundary. Never truncate by line count
or rewrite consumer state on an upstream update.

The canonical and bootstrap startup scripts share identical bytes. Optional memory/state remain
optional on the legacy route. A missing or unsafe required file prevents context output.
Native skill discovery uses regular-file mirrors of canonical skill directories in this repository.
The public validator requires complete byte and mode parity, including skill references and assets.
This keeps native discovery compatible with the existing regular-file release verifier.
Optional skill installation in consumers remains a separate release-pinned operation.

## Model and runtime settings

Use [direct model delegation](../AI_WORKFLOW.md#direct-model-delegation) for the controller,
worker selection and ownership. Follow the workflow's session limits and required review.
Historical model choices describe the original tuning exercise.

Record deliberately retrieved task context separately from runtime-injected instructions, cached
input, and accumulated tokens. Do not estimate exact usage from bytes. Native compaction and durable
handoffs support continued work. A cumulative threshold alone does not force restart.

If a future project implements an Astra API caller, check Responses tool calling, unsupported
sampling parameters, and current effort support in the official migration guide. Async tools,
mid-turn steering, and cache-preserving configuration changes need compatible runtime code.
This public package adds no API caller or custom harness to obtain those capabilities.

Host setup is documented in [Astra host setup](astra-host-setup.md). The package does not update
a user's CLI, model selection, global instructions, or role profiles automatically.

## Bounded comparison

Use the same task and acceptance contract for these arms:

1. Astra/high with prior instructions.
2. Astra/high with revised instructions.
3. Revised instructions with one changed reasoning setting, only after the first comparison.

Use prospective evidence. Record acceptance, unnecessary interruptions, elapsed time, tool calls,
retries, and reviewer corrections where observable. Missing usage remains unavailable. Retain failures.
A policy scenario review is not an actual coding run. Context-size reduction is not task-speed proof.
Use existing outcome-audit records only for runs fitting their closed schema; do not add schema fields
or fabricate maker/evaluator/reviewer events for a simple diagnostic.

The bounded scenario set covers routine maintenance, explanation-only scope, formal control edits,
model selection, unauthorized delegation, requested delegation, absent data authority, first-error
unattended execution, evaluator corrections, reviewer findings, skill selection, and resumed state.
Compare observed behavior before claiming a general gain. Independent review checks instruction
coherence and the implementation boundary; it does not certify Astra as the best model.

## Verification and rollout

Run focused startup tests, workflow checks, and existing lifecycle/legacy smoke coverage. The public
validator checks the integrated package, skill discovery, bootstrap bindings, privacy, and links.
Preserve independent review and exact release scope before publication. Consumer upgrades use the
transactional lifecycle from an accepted release. Tuning does not synchronize consumers automatically.

## Prospective behavior baseline

Use `templates/astra-behavior-baseline.json` for an ordinary-task comparison that does not fit the
outcome-audit event schema. Keep it as one bounded experiment artifact, not a second failure ledger.
The cases cover an edit, a read-only review, a formal repair, a restart, and an intentional BLOCK.
Record only observed results. Unavailable fields remain null. Capture failed cases as well as successes.
Compare the same cases under the same acceptance rules before changing one setting. Do not infer
performance from model names, prose compliance, or test counts. General gains remain unestablished
until actual model runs supply comparable evidence.
