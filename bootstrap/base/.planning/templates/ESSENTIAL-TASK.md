---
task: "<bounded deliverable>"
owner_role: "maker | evaluator | verifier"
tier: "0 | 1 | 2 | 3"
time_budget: "<minutes>"
attempt_limit: "<from the controlling boundary; no implied retry>"
orchestration_mode: "quick | standard | deep | scientific/live"
exact_model: "<controller, explorers, maker, evaluator, reviewer>"
reasoning: "<routine | implementation | premium | scientific>"
authorization_scope: "<owner command and permitted boundary>"
ownership_map: "<controller, workers, writer, evaluator, verifier, owner>"
chain_stages: "<ordered stages and sequential boundary>"
concurrency: "<worker count, parallel stages, writer rule>"
tool_budget: "<per-role calls and wall time>"
context_budget: "<retrieved task context ceiling; distinguish host and cumulative tokens>"
reserve_use: "<25% of measurable premium allowance or not-applicable>"
checkpoint_interval: "<wait/checkpoint rule>"
overnight: "no | explicit owner mode with limits"
unattended_execution: "no | one authorized launch"
unattended_command: "<exact command or not-applicable>"
durable_evidence: "<progress path and terminal path or not-applicable>"
return_check: "<one check after return or not-applicable>"
polling_policy: "zero AI polls while running or not-applicable"
evaluator_commands: "<exact deterministic commands>"
fresh_verifier_contract: "<independent inputs, attack matrix, and stop rule>"
promotion_dossier: "<one stable boundary dossier path updated in place>"
anti_loop_packet: "<planned packet path and guard PASS receipt>"
review_closeout: "<completed packet path and closeout guard PASS receipt>"
active_chain_capsule: "<.agent-plus/active-chain.json or not-applicable>"
active_chain_guard: "<continue and closeout commands or not-applicable>"
authority_refs: "<live repository-relative policy, contract, and evidence paths>"
cost_isolation: "<current/outdated target graph and smallest reachable target or not-applicable>"
---

# Essential Task Card

For formal work only. For [ordinary builds](../../ESSENTIAL_WORK_PROTOCOL.md#ordinary-builds), skip this template.
The controller fills this card from the request, controls and existing evidence. Reference a settled
answer once where several fields need it. Retain required fields and mark inapplicable items explicitly.

## Necessity

- **Decision:** `<decision that can change>`
- **Uncertainty:** `<unknown fact>`
- **Existing evidence:** `<why insufficient>`
- **Prior evidence search:** `<accepted work searched by source identity, semantic component, and implementation surface>`
- **Prior evidence disposition:** `<REUSE_IDENTICAL | REUSE_WITH_TASK_DELTA | CONFLICT_REVIEW | NOT_APPLICABLE, with one row per relevant component>`
- **Authority separation:** `<permissions, population, denominators, results, receipts, status, publication, and release decisions retained by this task>`
- **Minimum action:** `<cheapest adequate action>`
- **Unlock:** `<concrete next work>`

## Boundary

- **Allowed artifacts:** `<exact paths or IDs>`
- **Allowed actions:** `<actions explicitly permitted>`
- **Forbidden actions:** `<actions explicitly forbidden>`
- **Review mode:** `<engineering sweep | scientific/live first-error gate>`
- **Attempt-start evidence:** `<exact first authorized irreversible/live/scientific action, source or secret access, external side effect, attempt-journal event, or task-declared event>`
- **Pre-attempt correction allowance:** `<one mechanical correction under AI_WORKFLOW.md | none>`
- **Failure-class coverage:** `<interface and adjacent invariants the run must exhaust>`
- **Simplification trigger:** `<state that forbids another local patch>`
- **User-visible outcome:** `<result enabled, not tests or process files>`
- **Stop condition:** `<PASS or BLOCK evidence>`
- **Stop behavior:** `<collect named engineering matrix | stop at first error>`
- **Attack matrix:** `<cases and complete/pending status for a review>`
- **Named coverage:** `<invariants and complete/pending status for a review>`
- **Promotion dossier:** `<promotion_dossier above>`
- **Dispatch guard:** `<registered boundary and anti_loop_packet above>`
- **Review closeout guard:** `<review_closeout above, required before another maker>`
- **Changed interfaces:** `<exact symbols, signatures, tuple shapes, schemas, callbacks, or return objects; none if not applicable>`
- **Consumer discovery:** `<receipt path plus deterministic search roots and tokens; not-required only when no interface changed>`
- **Consumer closure:** `<every discovered production, wrapper, diagnostic, launcher, serializer, test, and documentation consumer with disposition>`
- **Runtime wrappers:** `<dynamic patches, Any-typed adapters, subprocesses, reflection, or none>`
- **Real-shape smoke:** `<exact operational fixture command and receipt; required for dynamic or weakly typed consumers>`
- **Repeat trigger:** `<required state change>`
- **Acceptance:** `<command or rubric>`

## Request and meaning

Use only the fields relevant to the requested work. Ordinary explanations and documents do not require predictive-model fields.
Reference the accepted contract or adapter when it already supplies a field. Do not copy private definitions into public examples.

- **Owner request:** `<actual question and requested population, not a supporting cue>`
- **Output mode and excluded work:** `<explanation, analysis, edit, or other requested deliverable; explicit exclusions>`
- **Unresolved consequential scope:** `<material choice requiring a bounded question if accessible evidence cannot resolve it; none otherwise>`
- **Semantic contract:** `<reference or units, sign convention, row grain, metric type, endpoint transformation, and source availability>`
- **Known-answer cases:** `<relevant scalar, vector, grouped, missing-value, and endpoint cases before expensive execution>`
- **Current and reconstruction ownership:** `<normal entry point and current dependencies; separate historical reconstruction path or not-applicable>`

## Decision branches

- **If PASS:** `<next action>`
- **If BLOCK or FAIL:** `<different next action>`

If both branches are the same, reject the task.

## Closeout

```yaml
decision_changed: yes | no
blocker_closed: <ID or none>
work_unlocked: <next action or none>
user_visible_outcome: <result enabled, not tests or process files>
repeat_trigger: <reference the repeat trigger or record what changed>
```
