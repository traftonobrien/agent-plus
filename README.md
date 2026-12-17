# Agent+

Bring a baseball question or a feature idea to one chat. The chat plans the work, delegates independent pieces when useful, checks what fits together and returns the evidence you need to make a decision.

## Try it locally

If you are reading this on GitHub, download the source for this revision or clone the branch that contains it. From the checkout root, run the synthetic pitch mix example with Python 3.10 or later on macOS or Linux.

```sh
python3 examples/first_build.py
```

Watch a controller check two outings, handle an empty sample and rerun only the affected work after a correction. The example uses the real queue and simulated workers in a temporary folder.

**[Follow the first build and choose a profile](docs/first-run.md)** for a website feature, research question or scouting report. The example requires no model key or project setup.

| What you need | Start here |
| --- | --- |
| One small change | [Use the existing task and a focused check](ESSENTIAL_WORK_PROTOCOL.md#ordinary-builds) |
| A multi-part build | [Choose workers and split ownership](AI_WORKFLOW.md#direct-model-delegation) |
| Resume work across chats | [Try the local queue](docs/project-work.md#example) |
| A research claim | [Walk through a synthetic study](#five-minute-guided-tour) |
| Upgrade an existing installation | [Check compatibility and changed defaults](docs/releases/0.6.0.md) |

The examples are synthetic. You own the baseball interpretation and publication decision.

## Install Agent+

Start in the distribution checkout. Use [the first-run instructions](docs/first-run.md#start-a-scratch-project) for a practice project or [the installation guide](docs/bootstrap-a-baseball-project.md#create-a-project-control-plane) for a lasting setup. Existing projects should check their installation before changing files.

The installer creates a versioned, exact managed-set manifest. `status` detects byte or required
executable-mode changes to managed controls. `upgrade` refuses local drift and unmanaged path
collisions. It permits additive managed-set changes only. An interrupted additive update records
which new files it created, so `recover --target ...` removes only those files and restores the
prior installation.
Project data, memory, plans, evidence, and ledgers are project-owned and are never replaced by an
Agent+ upgrade.

### Legacy adoption only

Use `adopt` only for an existing project that already has the exact managed controls from this checkout and a project-owned startup check. Preserve local edits and resolve any drift before adoption. For an empty directory, [start with `init`](docs/first-run.md#start-a-scratch-project).

```sh
scripts/agent-plus adopt \
  --target "/absolute/path/to/legacy-baseball-project" \
  --profile research
```

`adopt` records `.agent-plus/legacy-adoption.json` only after every managed file is byte-identical
to this checkout. It does not create initializer-only examples or replace project-owned files.
The declaration requires one project-owned startup check at
`.agent-plus/project-startup-check.sh`. For adoption, `scripts/agent-plus adopt` and
`scripts/ai-context.sh` validate that executable regular file; the context command runs it before
printing managed context, and doctor runs it before reporting `PASS`. A missing, malformed,
symlinked, or failed check stops the command.
Ordinary initialized projects may omit the hook.
Adopted context also includes existing `.claude-memory.md` and `.planning/STATE.md` files; absent
legacy files are omitted, while initialized projects retain their required routing.

## What Agent+ is

- A research operating system for baseball questions.
- A set of project instructions, curated knowledge, reusable skills, and bounded model roles.
- A method that separates a maker, deterministic evaluator, fresh verifier, and human decision maker.
- A system where `PASS`, a null result, and `BLOCK` are valid documented outcomes.

## What Agent+ is not

- It is not an autonomous research agent.
- It is not a chatbot, a single prompt, a metric, or a model wrapper.
- It is not proof that a model predicts future baseball events.
- It is not proof that an analysis improves a baseball decision or an operational outcome.

## System workflow

```mermaid
flowchart LR
    Q["Baseball research question"] --> C["Research contract and curated sources"]
    C --> K["Persistent knowledge and project memory"]
    K --> S["Specialized skills and bounded model work"]
    S --> E["Deterministic evidence"]
    E --> V["Fresh verification"]
    V --> O["PASS, null result, or BLOCK"]
    O --> H["Documented handoff"]
```

![Agent+ system map](assets/agent-plus-system-map.png)

## Five-minute guided tour

1. Start with [the sample question](examples/sample-baseball-research-question.md). It defines the decision, null path, population, time boundary, and permitted claim.
2. Compare it with [the research contract template](templates/research-contract-template.md). A contract freezes what will be tested before results are interpreted.
3. Read [knowledge and memory](docs/knowledge-and-memory.md). It separates durable curated knowledge, current verified state, task handoffs, and instructions.
4. Inspect [routing work by authority](docs/routing-work-by-authority.md). Tools and models receive only the authority needed for a bounded task.
5. Follow [the sample evidence record](examples/sample-evidence-record.md) to [the sample BLOCK](examples/sample-block-outcome.md). The package shows why an incomplete evidence path must stop.
6. Finish with [the sample handoff](examples/sample-handoff.md). See the [worked handoff edit](skills/editorial-pass/references/editorial-method.md#worked-handoff-example) for how to state when work can resume.

## Repository map

| Path | Use |
| --- | --- |
| `AGENTS.md` | Project-wide operating instructions. |
| `CLAUDE.md` | Claude-specific runtime profile. |
| `.claude-memory.md` | Changing, verified project state. |
| `AI_WORKFLOW.md` | Binding authority and model-routing rules. |
| `ESSENTIAL_WORK_PROTOCOL.md` | Necessity card, evidence reuse, and stop rules. |
| `.planning/` | Synthetic project, roadmap, state, plan, evaluation, review, and BLOCK records. |
| `.agent-plus/engineering-boundaries.json` | Small mutable ledger for engineering BLOCK counts and reset state. |
| `.agent-plus/active-chain-example.json` | Sanitized routing capsule for one bounded multi-stage chain. |
| `scripts/anti_loop_guard.py` | Fail-closed validator for engineering-sweep and first-error packets. |
| `scripts/active_chain_guard.py` | Fail-closed stage-routing and closeout validator. |
| `scripts/verify_release_candidate.py` | Zero-option verifier for the fixed public release candidate. |
| `docs/` | Architecture, safety boundaries, and operating rules. |
| `skills/` | Custom Agent+ procedures. |
| `templates/` | Reusable blank records. |
| `examples/` | Sanitized, representative baseball workflow artifacts. |
| `assets/` | Original explanatory diagrams. |
| `VERSION` | Canonical Agent+ release version. |
| `scripts/agent-plus` | Small install, verify, status, upgrade, recover, and local-project interface. |

The public skill set includes [`agent-plus-discovery-grill`](skills/agent-plus-discovery-grill/SKILL.md),
which turns a voice or text conversation into a resumable decision brief, and [`agent-plus-model-review`](skills/model-review/SKILL.md), which
audits workflow efficiency and policy drift without treating token use or artifact count as proof
of scientific progress. [`editorial-pass`](skills/editorial-pass/SKILL.md) provides an attributed,
voice-preserving detect and edit workflow with deterministic evidence-token checks. Its
[source record](skills/editorial-pass/references/attribution.md) pins every adapted upstream skill.
[`agent-plus-sync`](skills/agent-plus-sync/SKILL.md) audits an installed project against an exact
official release and uses the transactional lifecycle for an explicitly authorized update.
[`outcome-audit`](skills/outcome-audit/SKILL.md) records closed prospective workflow outcomes,
reports honest reliability measures, and verifies a sanitized private-evidence receipt through a
fixed project-local interface. It retains failed attempts after eventual success; terminal PASS
must not erase first-pass failures, retry cost, duration, or causal failure concentration.
The external engineering skills used alongside Agent+ are documented in
[integrated tools](docs/integrated-tools.md).

The [active-chain capsule](docs/active-chain-capsule.md) routes a multi-stage chain without turning
mutable progress state into authority.

The [release-candidate verifier](docs/release-candidate-verification.md) builds the exact fixed
candidate in a detached repository. It uses no source-linked objects and simulates the proposed
`VERSION`. It runs pinned static and public-package gates, then checks source and candidate integrity. Run it with
`python3 scripts/verify_release_candidate.py`; the command accepts no arguments and does not grant
release authority.

The [implementation subtraction rule](ESSENTIAL_WORK_PROTOCOL.md#implementation-subtraction-ladder)
adapts Dietrich Gebert's Ponytail decision ladder. Its [attribution record](docs/attribution/implementation-subtraction.md)
pins the inspected source and preserves the upstream license.

The optional [`agent-plus` router skill](skills/agent-plus/SKILL.md) helps an agent select the next
bounded procedure. It is a convenience layer. The repository controls and installation manifest
remain authoritative.

## Quick start

- **New project**. From the distribution checkout, [run `scripts/agent-plus init` with a fresh target directory](docs/first-run.md#start-a-scratch-project).
- **Existing installation**. From the project root, run `scripts/ai-context.sh` and read the current task and the artifact it names.

1. Ordinary work starts directly. Use [ESSENTIAL_WORK_PROTOCOL.md](ESSENTIAL_WORK_PROTOCOL.md) for ordinary, substantial and completed work. Unsettled research uses discovery, while a contract-ready assignment goes directly to its contract.
2. Use only the [matching optional procedure](docs/routing-work-by-authority.md#optional-skill-routes). The initializer does not install the whole skill catalog. No optional skill is a prerequisite for ordinary work.
3. Check the affected behavior and update the existing restart record when state changes. Formal chains, scientific work and claim promotion retain their required evidence and independent review.

The anti-loop guard uses a closed structured schema. Every decision field is a fixed enum or an
exact identifier from the guard-owned outcome catalog. A ledger may select a subset of catalog
entries, but it cannot create, rename, or recategorize an outcome. Process evidence such as tests,
lint, files, documents, receipts, and reviews has no catalog entry and cannot be declared as a
user or scientific result. No description, note, or free-text value can change an authorization
result. A packet names a stable boundary and failure class, one `change_kind`, one catalog- and
ledger-approved `outcome_kind` and `outcome_id`, one stop policy, and ledger-bound coverage.
Engineering reviews must finish their attack matrix and named coverage. Two BLOCKs at one boundary
require an architecture reset with the ledger-approved namespace and attempt identifier; scientific
and live packets remain first-error gates.

The active-chain guard keeps routing state separate from authority. Its capsule references live
repository files, orders the bounded stages, records one terminal `PASS`, `NULL`, or `BLOCK`, and
rejects early closeout. It does not store scientific values, schemas, thresholds, hashes, or
artifact identities.

A reviewed closed-interface recovery remains closed by default. For unattended work, Agent+ uses
one authorized launch, process-written durable evidence, zero AI polling, and one result check after
return. An error consumes that authorization and returns `BLOCK`; retry needs repair and new
explicit authorization.

## Authority and safety

Agent+ does not treat generated text as evidence. Deterministic code, schemas, source records, hashes, tests, and reviewable artifacts establish evidence. A model can draft, classify, inspect, or implement within its approved boundary. It cannot certify its own work or replace a human scientific decision.

Read [public safety and claim boundaries](docs/public-safety-and-claim-boundaries.md) before using the package for published analysis. Read [integrated tools](docs/integrated-tools.md) to distinguish Agent+ custom procedures from external workflows.

## Use Agent+ in another baseball project

Create a project-local control plane with the [baseball-project bootstrap guide](docs/bootstrap-a-baseball-project.md). Choose a `research`, `product`, or `scouting` profile. The initializer will not overwrite existing project controls.

Read [project integration and upstream improvements](docs/project-integration-and-upstream.md) before adapting Agent+ in a proving project. General improvements move to this repository first. Project-specific state never moves upstream.

## Public operating-system mirror

The synthetic [planning stack](.planning/STATE.md) mirrors the control flow of a serious baseball research program. It includes an accepted contract, a deterministic coverage evaluation, an independent review, and a valid `BLOCK`. It deliberately stops before modeling. Run `scripts/validate-public-package.sh` before publishing changes.

## License and contributions

This package is released under the MIT License. Contributions must preserve the safety and claim boundaries in [CONTRIBUTING.md](CONTRIBUTING.md).
