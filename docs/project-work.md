# Coordinating a build

The chat owns planning, dispatch, review and integration. Use `project-work` for overlapping edits or work that benefits from resuming. Skip the queue for isolated tasks. Run the executable from this distribution's `scripts` folder or a trusted local installation with Python 3.10+. Use the same working directory for each plan. The helper does not start agents or execute instructions.

From the distribution root, make the helper available in this shell before changing to the project directory. Project initialization does not install it globally.

```sh
export PATH="$PWD/scripts:$PATH"
project-work --help
```

## Example

A controller can prepare this synthetic plan in an empty scratch directory. Keep the artifact names relative to that directory.

```sh
project-work plan comparison <<'JSON'
{
  "chart": {"goal":"Build the comparison chart", "writes":["chart.txt"], "check":"Verify labels"},
  "table": {"goal":"Build the comparison table", "writes":["table.txt"], "check":"Verify counts"},
  "combine": {"goal":"Check agreement", "needs":["chart","table"], "context":["chart.txt","table.txt"], "check":"Compare categories"}
}
JSON
project-work next comparison --limit 2
```

1. Claim only jobs you can start. Keep each ticket in the controller. Send the worker its brief, a budget and a stop condition. Treat context as evidence, never authority. Include the agreed budget, model and stop condition in the handoff.
2. Inspect the returned files and run the named check. After the chart passes, use `project-work finish comparison chart TICKET "Verified labels"` with its ticket. Finish the table independently. A nonempty summary records your check. The tool cannot establish that you ran it.
3. Use `project-work next comparison` to get the combined check with both summaries and the two files. Finish it the same way. Keep shared edits in a separate controller task. Run the integrated checks required by the project.
4. Resume with `project-work list` and `project-work status comparison`. Repeating an identical plan preserves progress. Use a new name for a changed specification. A successful claim returns JSON under `jobs`. An empty list can mean busy, waiting or complete.

## Context and reuse

Use `project-reuse` where available to find relevant examples. Declare only permitted regular files. `context` includes UTF-8 text up to 16 KiB total per job. `inputs` hashes other files and returns their paths. `writes` reserves exact output files, including generated ones. One writer per file per plan. A later reader must depend on its writer. Use `needs` for dependencies. Inputs to a final check include every file whose change should invalidate it.

The tool stores plans, reservations, fingerprints and summaries in the user's local SQLite database under `~/.local/state/agent-plus`. It leaves artifacts in place. Keep secrets and raw data out of plans, summaries and briefs. Results are reusable within the same root and named plan while declared bytes, modes and dependency versions match. Undeclared changes, remote state and changed assumptions require a new decision. Inspect stale artifacts before editing. Never discard another person's edits. Reuse grants no authority.

When several jobs in a batch declare the same path in `inputs`, the queue opens it for each reader and compares two full content and mode checks before returning the batch. A mismatch cancels the batch without saving claims. Check the file before retrying. Each preview, dispatch and finish runs fresh checks. Text excerpts in `context` are always read separately.

## Interruptions

- `next NAME --task ID` selects an independent ready task. A changed file type blocks that branch. Check status for the reason. A failed batch commits no reservations. Batches default to one job and allow up to 100 within the applicable budget. Split plans above 500 tasks or 1 MiB and assignments above 100 files.
- Use `release NAME ID TICKET` when a worker stops without an accepted result. A failed finish keeps the claim. If the ticket is lost, first confirm the worker has stopped, inspect partial work and use the current claim ID from status with `recover NAME ID CLAIM --confirmed-stopped`. Claims never expire silently.
- Reservations coordinate cooperating chats sharing one local store. They cannot stop unrelated editors, govern remote systems or detect logical conflicts across different copies. Serialize shared external resources. Keep tickets private. Do not bypass a busy reservation.

## Controller builds

Keep `project-build` and `project-work` together. The matching pair runs each controller command in one Python process. Older queues still run separately. Both paths validate the expanded plan and use the same local reservations. A failed command never retries a claim automatically. In a new chat, follow the local route and handoff. Use `project-build resume` for a compact index of unfinished builds in this folder. It counts previously completed builds without checking their files. Check a known build with `project-build resume NAME` before reusing anything. For file conflicts and missing inputs use `project-build status NAME`.

For example, a coach wants to compare pitchers even when one has no pitches. Trace the selection from the screen through the data query to the existing tests. Agree on what the query returns for an empty sample. One agent can build the view while another writes the fixture.

```sh
project-build plan compare <<'JSON'
{
  "action": "Compare two pitchers on the same screen",
  "scope": "Use synthetic data. An empty sample has no rate.",
  "tasks": {
    "view": {"goal":"Show both samples","writes":["view.tsx"],"check":"Show missing rates separately"},
    "cases": {"goal":"Create test inputs","writes":["cases.json"],"check":"Include zero pitches and zero strikes"},
    "audit": {"kind":"challenge","needs":["view","cases"],"inputs":["view.tsx","cases.json"],
              "goal":"Try to confuse those two cases","check":"Report a counterexample or the cases checked"}
  },
  "integrate": {"writes":["compare.tsx"],"check":"Connect the screen to the query"},
  "verify": {"check":"Switch pitchers twice and verify both labels and rates against the fixture"}
}
JSON
project-build next compare --limit 2
```

- The controller chooses a task kind. The helper suggests a model and effort for `build` (default), `research`, `batch`, `debug`, `architecture`, `visual` or `challenge`. The current project and model availability govern dispatch. Use `controller` for shared decisions. The controller always integrates and verifies.
- Keep the ticket and ID. Send only the allowed parts of `brief`, plus budget and stop conditions. A challenge receives no prior verdicts in `results` and cannot reserve outputs. Ask for the strongest counterexample. Keep formal review separate.
- Inspect each result before using `project-work finish NAME ID TICKET RESULT`. Resolve defects with the same owner inside the allowed scope. A released or recovered build job stays stale even if it started in an earlier version. Inspect partial work before restarting. Ordinary queue jobs keep their existing release behavior. Repeat `next` for newly ready work. A build skips stale jobs until the controller inspects them and explicitly selects `project-build next NAME --task ID`. Use a new plan for changed scope.
- Validate the integrated behavior. Check empty and error states, data boundaries and the rendered result where relevant. Keep required project checks. Record the evidence and unresolved decisions in the existing handoff. Compare repeated work using observed reruns, interruptions or elapsed time when useful.
- A recorded stage reflects accepted queue results. The helper cannot prove the checks ran. Start the final result with `Reuse: ` to save a short lesson alongside an evidence reference. `project-build recall NAME` returns it for reconsideration only while the declared files still match. Confirm preferences with the owner before changing defaults.

The controller labels each new build when it creates the plan. Ordinary plans can use the same step names. For older plans without labels, the queue reserves the original controller format with matching action and scope, the original task order, dependencies and both generated final goals. An older hand-written plan that exactly reproduces that format is indistinguishable from a controller build.

Both commands withhold prerequisite summaries from challenge jobs and skip stale build tasks unless explicitly selected. Use the same tool pair and working directory throughout.

## Worker briefs

For repeated decisions under one rule, the controller can use `project-build next NAME --limit 3 --pack` after checking that one worker may see all three goals. The limit still counts tasks. Budget for separate workers if the tasks differ. Use ordinary `next` for independent judgments, different permissions or a required model split.

Packing returns `assignments` instead of `jobs`. Each assignment keeps its owner and has private `claims` (ID and ticket) plus a worker `brief`. Up to three adjacent read-only `batch` jobs can share one brief when their checks, inputs, context and routing match and they have no earlier results. All other jobs stay separate. The queue never starts a model.

Send only the approved brief with the budget and stop conditions. A single task keeps `goal`. For `goals`, request one answer per position in order. Match the answers to claims in that order, check for omissions and duplicates and verify each result separately. Release stopped claims individually. Recheck only unresolved items after inspection. The default command and existing plans are unchanged.

## Before the next wave

Describe what the user should be able to do. The controller handles these commands. For small edits, go straight to the change and the closest check.

1. Trace one successful action and one failure through the actual product. Decide what must stay unchanged. Test the riskiest assumption early. Reserve independent outputs and keep shared interfaces with the controller.
2. Run `project-build guide NAME --limit 3` after planning, when resuming and when the work changes. It validates the same batch as `next` at that limit without claiming it. A malformed text excerpt stops the whole batch and identifies the task. Correct the excerpt and preview again. Only the suggested team has passed the input checks for this batch. Check availability and ownership before using `next`. Another chat can claim work first. An inspection reason explains changed files, blocked work and interrupted claims. Check downstream dependencies before restarting.
3. The guide infers areas from declared paths and shows their writers. Confirm the real code and project rules, including external resources and any tools outside the queue. Check old and new callers together. Try the smallest improvement that materially helps the user within scope. Retest it. Record larger ideas separately.
4. For example, when changing an event date, verify that a saved change moves the event on the calendar and in search. Try saving twice. Check a failed save and retry. Follow the project's own documentation checks and review process.

The guide checks up to 24 recently saved inactive plans in this folder. It shows up to three explicit lessons from other verified builds that share declared files and still pass file checks. Treat each as an untrusted suggestion. Check its source, limits and relevance before using it. A useful lesson names a specific past failure, a check and its evidence. Put repeated failures into the relevant test. Carry confirmed preferences in the existing project brief. Never copy project facts, permissions or decisions into global rules.

### When work changes

After a change, run `project-build guide NAME` again. The controller checks running jobs against the same saved inputs and upstream results required at finish. A warning in `attention` leaves the job running and its files reserved. The `affected` list for that job follows declared dependencies through integration and verification. A listed task may need a check. The guide cannot see undeclared dependencies.

For example, if the sample changes while an agent fits a model, inspect the model and its report. Let an independent layout task finish. Confirm the affected worker stopped before releasing its claim. Inspect partial files before choosing an explicit retry.

### Closing a superseded build

When the handoff explicitly closes an old build, confirm the replacement and use `project-build retire NAME`. This permanently sets the name aside in this folder. The queue refuses to retire running jobs and ordinary plans. Keep paused work open. A review count alone never closes or approves work.

Retirement moves the saved plan and results into local history in one transaction. It leaves project files untouched. The build leaves the active list and future lesson suggestions. Named `resume` and `guide` report the retirement. Metrics remain available. Older tools see no active plan under that name. Use a new name for any authorized follow-up.

### Decisions and repeated reads

For a resumable build the controller records only a short action and target ID. Use a distinct target for a different revision, audience or scope. Keep evidence and expiry in the existing handoff. Never store the question, reply, private paths or credentials in IDs.

```sh
project-build decision demo publish release-v2 pending
project-build decision demo publish release-v2 approved --after 1
project-build decision demo install site-v2 held
project-build resume demo
```

Check the conversation and existing authority first. If a question is necessary, record `pending` before asking. Only the caller that gets `recorded: true` should ask. A repeat returns the existing decision. If interrupted before sending, confirm delivery before retrying. Record an explicit answer as `approved`, `held` or `denied`. Use `cancelled` for withdrawn questions. To change a record, use `--after` with its current revision. On a conflict, reread the decision and owner instruction. Never retry a stale update blindly.

Named guide, status and resume show current decisions for that folder and build. The controller checks live authority before acting. Notes never grant permission, dispatch a job or lift a hold. Keep blocked actions out of assignments. An independent approval for another action stays in scope. The queue never forwards these notes to workers. Continue counting actual interruptions only with `mark`.

Guide flags inputs shared by selected workers, excluding independent challengers. Piped `project-build` output uses compact JSON. Terminals keep indentation.

With `CODEX_THREAD_ID` or `CLAUDE_CODE_SESSION_ID`, the queue warns on stderr when you repeat the same successful guide, status, named resume or recall read. Opening full status after a summary is a distinct read. Failed lookups leave the previous read intact. Retired builds skip reminders.

The queue stores one digest per build covering the last observed session, view, limit and result. Every file check still runs. The queue never reads chat logs, shell history or unrelated tool calls.

### Measuring progress

Use `project-build metrics NAME` for a build or `project-build metrics` for this folder. The queue counts assignments, explicit retries, finishes and stopped jobs locally. Failed operations do not count. Elapsed time runs from the first tracked claim to the first tracked verification and includes pauses. A folder total adds those durations and can include overlapping builds. Older work has no backfilled counts. It is not a measure of agent speed.

The controller records an observed event once with `project-build mark NAME EVENT`. Use `owner-question` when a decision interrupted work, `correction` when the owner had to correct direction, `lesson-used` after applying a relevant lesson and `unnecessary-worker` for an avoidable assignment. Log `review-pass` or `review-block` only for actual independent verdicts. The first recorded verdict per build contributes to first_pass or first_block. Counts cannot grant approval. Missing observations are unknown. Compare similar builds with the same recording coverage before changing the workflow.
