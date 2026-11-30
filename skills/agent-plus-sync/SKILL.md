---
name: agent-plus-sync
description: Check or update Agent+ and shared guides for one project or a named set of workspaces against a reviewed official release. Preserve local rules, adaptations and holds.
---

# Agent+ Sync

## Trigger

Use this procedure when someone asks whether projects are current, requests a calibration check, or asks to bring named workspaces in line with a reviewed release and shared guides. A natural-language request selects the procedure.

## Purpose

Bring the selected workspaces through their own update routes, preserving local decisions and reporting each result.

## Required inputs

1. Use an explicit project root directly. If the request clearly refers to the current project, use its unambiguous root. Neither route needs a registry. For an alias or established group that needs the private address book, run `scripts/agent-plus projects` in its owning workspace. For a requested core group, use its registered core roots and their declared nested installations. For an explicit subset, include only the selected roots. Deduplicate roots and read each target's instructions, adapter and current handoff opening for its route and active holds.
2. Use audit mode for a check, sync mode for a request to apply updates, and verify mode to check an existing result. Authorization for compatible updates covers the selected targets and requested release selection. Resolve any ambiguous target or material choice before changing it.
3. For managed work, bind one exact tag and commit from the official repository at `https://github.com/traftonobrien/agent-plus`. An explicit tag or “current reviewed stable release” is sufficient. For the latter, check the published stable release and its matching review/publication evidence. If the evidence cannot identify the reviewed release requested, report that gap. Confirm the checkout's source, peeled tag commit, HEAD, clean tree and VERSION before mutation. Use the clean release's lifecycle commands for all ordinary managed targets. Keep the private registry in its owning workspace.
4. Before changes, summarize each target's route, installed declaration, selected release, relevant differences, intended changed files and preserved controls. The update request supplies authority for compatible routine steps. Ask only for an unresolved choice or missing authority.

## Allowed actions

### Audit each target

| Route | What to check |
| --- | --- |
| Held | Record the held action and its local basis. Defer that action. Inspect permitted instructions and guide links separately. |
| Shared guides only | Follow the local instruction chain to the relevant shared guides. Fix an authorized missing pointer at its local owner. Keep this route free of managed installation, adoption and version status. |
| Ordinary managed | Read the install manifest, profile and project adapter. Verify the manifest names the official source. With a `.agent-plus/legacy-adoption.json` declaration, require a valid manifest and the fixed executable `.agent-plus/project-startup-check.sh`. A partial declaration or unexplained missing manifest blocks the claimed managed route. |
| Locally adapted | Identify the official base tag and commit, the local distribution and its declaration. Compare old base, local changes and selected upstream. Map each affected control to keep, merge or replace. Rehearse the resulting adaptation on a disposable copy and run its local checks before any authorized activation. Report the adapted identity and assessed upstream compatibility separately. |

During audit and verification, read the installed profile and the project-owned adapter for the requested use. Compare the local rules, evaluation checks and readiness evidence with the requirements for the intended work. Report each missing or placeholder rule, evidence gap and the specific action that would resolve it. When a requirement applies only to future work, identify that boundary. A target can be `CURRENT` and pass structural doctor while its adapter still contains template instructions. Record the calibration gap separately. Run only checks authorized for this task.

Use each project's startup owner. `scripts/agent-plus context NAME` specifically invokes `scripts/ai-context.sh` under the registered root. Projects with another route use their declared command.

For an ordinary managed target, inspect the command and target hook semantics. Start with status from the pinned release:

```sh
scripts/agent-plus status --target "/absolute/path/to/project"
```

For `CURRENT` or `UPDATE_AVAILABLE`, run the authorized structural check separately. For drift, a pending transaction or a status error, stop the affected target before executing its validation code.

```sh
scripts/agent-plus doctor --target "/absolute/path/to/project"
```

Status may take a lock. Structural doctor executes target validation scripts, and adopted doctor runs its fixed startup hook even without `--readiness`. Use readiness or startup within the target's authority. If the audit requires zero writes or prohibits execution, inspect files or use an authorized disposable copy and qualify the result. A check on a copy proves only that copy's behavior.

The status command exits 0 for `AGENT_PLUS_CURRENT` and 3 for `UPDATE_AVAILABLE`. Interpret the status text with its exit code before choosing the next action. Report `CURRENT`, `UPDATE_AVAILABLE`, `LOCAL_DRIFT`, `PENDING_RECOVERY` or the specific `BLOCK`. An `INSTALLED_NEWER` result blocks a downgrade. A shared-guide check or a local adaptation never earns official `CURRENT` from its version label. Verify managed file identities against the intended source.

### Apply an authorized update

1. Stop the affected target on drift, a collision, a pending transaction, an invalid manifest, a newer installed release, an untrusted source or a failed required check. Keep owner changes intact. An unmanaged project's admission uses the separate exact-byte `adopt` procedure only when adoption itself is requested.
2. For an eligible ordinary target with an available update, capture the hashes of existing project-owned controls, including `.agent-plus/PROJECT.md`, `.claude-memory.md`, `.planning/STATE.md` and `.agent-plus/engineering-boundaries.json`. Run one authorized transaction from the pinned release:

   ```sh
   scripts/agent-plus upgrade --target "/absolute/path/to/project"
   ```

3. If upgrade fails, stop that transaction and report its error. If a durable journal exists, include its path and the precise `scripts/agent-plus recover --target` command. A failed attempt grants no retry, fallback or same-chain recovery. Each target has a separate transaction. Continue independent targets only within the governing request and stop rules.

## Acceptance checks

After a successful ordinary upgrade, require `AGENT_PLUS_CURRENT` from the same release, passing doctor and no pending transaction. Verify the captured owner files before any separately authorized adapter or handoff edit. Review the adapter's meaning against changed controls and run the affected workflow check. Report any remaining profile or adapter calibration gaps with their affected use and next action. For an adapted distribution, verify against its own source and report its local identity. For guide-only work, verify the actual link and section.

## Required outputs

Report one row per selected workspace, grouping explicitly selected nested installations under their parent. Include guide linkage, installed and selected identities, checks run, preserved owner files, conflicts, deferred work and unverified behavior. For an audit or verification, include the actionable calibration findings and the evidence actually inspected.

## Handoff requirements

Record material state changes, limits and any remaining action in the existing project handoff. Include the restart command when work remains. Active chats must reread changed sections before using them. An observed file change alone cannot establish that another session loaded it.

## Explicit limits

The procedure orchestrates existing commands. Neither a combined transaction nor a batch upgrade command exists. Release publication, scientific work, model execution and deployment retain their separate authorization.
