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

## Interruptions

- `next NAME --task ID` selects an independent ready task. A changed file type blocks that branch. Check status for the reason. A failed batch commits no reservations. Batches default to one job and allow up to 100 within the applicable budget. Split plans above 500 tasks or 1 MiB and assignments above 100 files.
- Use `release NAME ID TICKET` when a worker stops without an accepted result. A failed finish keeps the claim. If the ticket is lost, first confirm the worker has stopped, inspect partial work and use the current claim ID from status with `recover NAME ID CLAIM --confirmed-stopped`. Claims never expire silently.
- Reservations coordinate cooperating chats sharing one local store. They cannot stop unrelated editors, govern remote systems or detect logical conflicts across different copies. Serialize shared external resources. Keep tickets private. Do not bypass a busy reservation.
