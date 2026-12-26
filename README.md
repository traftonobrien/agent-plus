# Agent+

**AI-Assisted Research Without The AI Slop**

You direct the research. Agent+ coordinates the execution. You decide what the evidence supports.

Agent+ is a set of project files and local tools for baseball research, software development and scouting. Your main AI chat can delegate work to subagents, check their results and save a handoff for the next session.

For example, if you correct a pitch tag halfway through a study, which results can you still use? The demo below shows how Agent+ tracks what changed and rebuilds only the affected work.

![The controller coordinates sources, code and tests. An independent reviewer challenges the combined work. You decide what to accept and the handoff carries that decision forward.](assets/controller-workflow.svg)

[Try the demo](#try-it-locally) · [Start a project](#quick-start) · [Resume a project](#pick-up-where-you-left-off) · [Upgrade](docs/bootstrap-a-baseball-project.md#check-and-upgrade-agent) · [Latest release](https://github.com/traftonobrien/agent-plus/releases/latest)

For frontend work, [use your own design system](docs/interface-work.md). Agent+ coordinates the build and review while each project keeps its brand and decisions.

## Try it locally

Run this example on macOS or Linux with Git and Python 3.10 or later. It uses synthetic data and runs without an AI account or API key.

```sh
git clone https://github.com/traftonobrien/agent-plus.git
cd agent-plus
python3 examples/first_build.py
```

The demo uses the real [local queue](docs/project-work.md#example) with simulated workers in a temporary folder. It changes one fastball to a slider.

For larger projects, the controller can [split a build and resume it later](docs/project-work.md#controller-builds). The [build guide](docs/project-work.md#before-the-next-wave) shows which jobs can start, which results depend on a changed file and what helped on similar work. If an input changes while an agent is working, the controller can catch it before the agent finishes.

| Result | First run | After correction |
| --- | --- | --- |
| Outing A, slider usage | 4 of 10 | 5 of 10 |
| Outing B, no pitches recorded | No sample | No sample |
| Combined report | Both outings checked | Rebuild A and the report. Keep B. |

Look for **PASS**. The correction flows through to the report. The empty outing stays visible because 0% would imply the pitcher threw pitches and none were sliders.

## Quick start

Pick the work you want to do first. Each profile includes a practice task.

| Profile | What you can ask for | What you decide |
| --- | --- | --- |
| [Research](bootstrap/profiles/research/PROFILE.md) | Compare two pitch sequences using a common denominator. | Does the comparison answer the question? |
| [Product](bootstrap/profiles/product/PROFILE.md) | Build a report view that handles an empty outing. | What should the user see? |
| [Scouting](bootstrap/profiles/scouting/PROFILE.md) | Turn a dated observation into a follow-up plan. | What would change your read? |

From the checkout, use `scripts/agent-plus init` to [start a scratch project](docs/first-run.md#start-a-scratch-project). This example creates a fresh directory. Change `research` to `product` or `scouting` if appropriate.

```sh
project="$(mktemp -d)" &&
scripts/agent-plus init --target "$project" --profile research --brain-note "Practice/First build" &&
scripts/agent-plus status --target "$project" &&
scripts/agent-plus doctor --target "$project" --readiness &&
printf 'Open this folder in your AI coding tool: %s\n' "$project"
```

Look for `AGENT_PLUS_CURRENT` and `AGENT_PLUS_STARTUP_PASS`. The `--brain-note` value is a label. You can use Agent+ without a knowledge vault.

Open the printed folder in your coding tool and send this prompt.

> Read AGENTS.md and follow startup. Run the synthetic practice task in the installed profile. Show me the result, how you checked it and the decision I still need to make. Stop before using real data or publishing anything.

For lasting work, [install in a project directory you control](docs/bootstrap-a-baseball-project.md#create-a-project-control-plane) and review the local rules in `.agent-plus/PROJECT.md`. For an installed project, run `scripts/ai-context.sh` from its root.

## How one chat coordinates a team

The **controller** keeps the goal, shared decisions and final checks in the main chat. A small change can stay there. For a larger project, the controller can automatically assign independent work when your tool and project rules allow it. Ask for solo work at any time.

For example, on a pitch sequence study, one worker can check source coverage while another writes tests for plate appearance boundaries. Each owns separate files. The controller brings the results together and checks whether the analysis is ready to run.

An independent reviewer can ask whether the sample excludes hitters who changed their approach. Passing code tests alone cannot resolve that question. A documented null result or a decision to stop can be the right outcome.

[Delegation rules](AI_WORKFLOW.md#direct-model-delegation) · [Ordinary builds](ESSENTIAL_WORK_PROTOCOL.md#ordinary-builds) · [System map](assets/agent-plus-system-map.png)

Your AI tool supplies the models and runs the agents. The optional queue tracks dependencies and file ownership across cooperating local chats. It cannot launch workers or verify their conclusions.

## Review software changes

For software work, one reviewer identifies risks before coding. A fresh reviewer checks the finished change, including files that disappeared from the final diff. The controller checks a local receipt before each PR action. A new commit, changed base or revised policy requires another review.

[Configure project rules and review evidence](bootstrap/base/.agent-plus/SECURITY.md) · [Check Codex and Claude discovery](docs/security-discovery.md)

### Building a website

[Set up site checks](bootstrap/base/.agent-plus/SECURITY.md#web-checks) once. Agent+ reruns scans, access tests and recovery checks before each PR step. Try the [disposable SQLite example](examples/web-security/README.md). For hosted enforcement, [require the GitHub check](docs/github-security.md).

## Pick up where you left off

The project keeps its current state in `.claude-memory.md`. A linked handoff can hold the details of a longer investigation. Start a new chat in the same project and try this prompt.

> Follow startup. What did we verify, what is still unresolved and which inputs have changed? Resume from the first step that needs work. Keep any active holds in place.

See [how project memory works](docs/knowledge-and-memory.md) and [a sample handoff](examples/sample-handoff.md).

## Five-minute guided tour

A study requires 12 months of data. The inventory contains 11. Which month is missing? The count alone cannot tell you.

1. Read the [baseball question](examples/sample-baseball-research-question.md) and [contract template](templates/research-contract-template.md). Identify the comparison and what would count as evidence.
2. Follow the [evidence record](examples/sample-evidence-record.md) to the [BLOCK decision](examples/sample-block-outcome.md). Modeling stops until someone verifies coverage.
3. Read the [worked handoff](skills/editorial-pass/references/editorial-method.md#worked-handoff-example) to see what would let the next chat resume.

## Installation and maintenance

- **New project** · [First-run walkthrough](docs/first-run.md) and [installation guide](docs/bootstrap-a-baseball-project.md).
- **Existing installation** · [Check status and upgrade safely](docs/bootstrap-a-baseball-project.md#check-and-upgrade-agent). Resolve local edits before upgrading. Project data, memory and evidence stay under your control.
- **Legacy adoption only** · Use [`scripts/agent-plus adopt`](docs/bootstrap-a-baseball-project.md#adopt-an-existing-project) only when all managed files already match the distribution and the required local startup check is in place.

<details>
<summary>Reference for analysts and contributors</summary>

- [Public evidence and claim boundaries](docs/public-safety-and-claim-boundaries.md) · [Authority and routing](docs/routing-work-by-authority.md) · [Synthetic planning records](.planning/STATE.md)
- [Optional router](skills/agent-plus/SKILL.md) · [Discovery](skills/agent-plus-discovery-grill/SKILL.md) · [Model review](skills/model-review/SKILL.md) · [Editorial review](skills/editorial-pass/SKILL.md) · [Sync](skills/agent-plus-sync/SKILL.md) · [Outcome audit](skills/outcome-audit/SKILL.md)
- [Active chains](docs/active-chain-capsule.md) · [Project integration](docs/project-integration-and-upstream.md) · [Integrated tools](docs/integrated-tools.md)
- [Implementation guidance](ESSENTIAL_WORK_PROTOCOL.md#implementation-subtraction-ladder) · [Ponytail attribution](docs/attribution/implementation-subtraction.md) · [Editorial attribution](skills/editorial-pass/references/attribution.md)

Run `scripts/validate-public-package.sh` before proposing changes. The [fixed release-candidate verifier](docs/release-candidate-verification.md) uses `python3 scripts/verify_release_candidate.py` and grants no release authority.

</details>

[MIT License](LICENSE) · [Contributing](CONTRIBUTING.md)
