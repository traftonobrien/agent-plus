# Bootstrap a Baseball Project

For a practice run, [try a synthetic build](first-run.md). Use the initializer in an existing directory you control. Start with an empty folder. For a project with existing Agent+ controls, check status and follow the applicable upgrade or adoption route.

## Create a project control plane

Use the distribution checkout you intend to install. For the public default branch, run `git clone https://github.com/traftonobrien/agent-plus.git` and `cd agent-plus`. A draft feature requires the checkout that contains it.

```sh
# Run from the distribution checkout. Replace the path with your existing folder.
scripts/agent-plus init \
  --target "/absolute/path/to/baseball-project" \
  --profile research \
  --brain-note "05 Projects/My Baseball Project" \
  --github-actions
```

[Choose a profile](first-run.md#choose-one-profile) before initialization. Omit `--github-actions` for local-only setup. This option includes the [web security workflow](github-security.md). Configure the [site tests](../bootstrap/base/.agent-plus/SECURITY.md#web-checks) on the trusted base before using it. Run status and doctor against the same target, then open that project and [start the first chat](first-run.md#hand-the-idea-to-your-chat). Optional skills below can be added later.

Install the discovery skill when the project may begin with an unclear idea:

```sh
npx skills@latest add traftonobrien/agent-plus --skill=agent-plus-discovery-grill
```

Matt Pocock's original `grill-me` and `grilling` skills remain separate pinned external tools. The
Agent+ discovery skill carries its own attribution and durable project-brief workflow; it does not
replace or relabel the originals.

Install the optional editorial skill for publication-oriented detect and edit work:

```sh
npx skills@latest add traftonobrien/agent-plus --skill=editorial-pass
```

The skill includes pinned source citations and preserved MIT notices for `no-ai-slop`, `Slopbeth`,
and `anti-slop`. It does not claim authorship detection or impose universal punctuation bans.

Once installed, `$agent-plus-sync` responds to an ordinary request such as “Bring the core
workspaces in line with the current reviewed release and shared guides. Apply compatible updates
and report exceptions.” For an audit, ask which named projects are current. An update request
covers compatible routine steps for the chosen targets. The procedure resolves the reviewed
release to its exact official tag and commit before changes.

Run the install block from a clean published checkout. Use the skills folder for your active profile.

- **First install.** Use the block below when the destination is absent.
- **Existing install.** Inspect the destination and its contents for links and local edits. Stop and reconcile either before continuing. Compare with `diff -r ./skills/agent-plus-sync "$HOME/.codex/skills/agent-plus-sync"`. If they match, the installation is current.
- **Upgrade.** With no installer running, move the reviewed previous folder to a new backup location outside the skills directory. Confirm the backup is intact and the destination is absent. Run the install block. If copying or comparison fails, set the incomplete copy aside and restore the saved folder.

```sh
(
  set -e
  shared_skills="$HOME/.codex/skills"
  mkdir -p "$shared_skills"
  destination="$shared_skills/agent-plus-sync"
  mkdir "$destination"
  cp -R ./skills/agent-plus-sync/. "$destination/"
  diff -r ./skills/agent-plus-sync "$destination"
)
```

Use a supplied project root directly. Registry roots must be absolute after home expansion.
Repeated keys and relative roots block the registry. The list shows each existing workspace directory once under its first sorted alias, including aliases
that differ only in case on a case-insensitive volume. Missing roots use their resolved path. Every registered alias remains available to the context command. Use `projects` in the private registry workspace only for names or groups that need lookup. Run lifecycle commands for
each ordinary managed target from the separate release checkout. Follow local guidance for
guide-only, adapted and held targets. The [sync procedure](../skills/agent-plus-sync/SKILL.md)
includes preservation, per-target results and active-session rereads.

Install the optional outcome-audit skill when the project needs prospective workflow measures or a
sanitized receipt for private evidence:

```sh
npx skills@latest add traftonobrien/agent-plus --skill=outcome-audit
```

Run its record and report commands on a closed prospective record set. Run the receipt command from
the project root. It reads only `.agent-plus/outcome-audit/evidence-manifest.json` and regular files
below `.agent-plus/outcome-audit/evidence/`. It emits no private path, source reference, or source
content. Missing, denied, mismatched, or unstructured evidence is `BLOCK`.

## Safety behavior

- The target directory must already exist.
- The initializer refuses to overwrite existing control files.
- On failure or a handled interruption, the initializer removes its unchanged files and empty
  directories it created. It preserves project files, including replacements and additions made
  during setup. A force kill or power loss may leave a partial installation for inspection.
- It creates only project-local instructions, planning records, and scripts.
- It does not add data, secrets, or a remote repository.
- Generic Agent+ controls remain version-managed. Put local rules in `.agent-plus/PROJECT.md`.
- Every generated project receives the plain-language output policy and adapters for Codex, Claude,
  and Cursor. An external `i-have-adhd` skill or plugin is optional.
- Every generated project receives the active-chain guard and one sanitized example capsule for
  owner-authorized multi-stage work.

## Adopt an existing project

For an existing project, prepare the exact managed controls from this checkout and use the closed
adoption command:

```sh
scripts/agent-plus adopt \
  --target "/absolute/path/to/legacy-baseball-project" \
  --profile research
```

The command writes `.agent-plus/legacy-adoption.json` only after every managed target file matches
the canonical source byte-for-byte. It preserves project-owned files and does not require the
initializer-only example records. The declaration requires one project-owned startup seam:
`.agent-plus/project-startup-check.sh`. It must be an executable regular file. The managed
`scripts/ai-context.sh` and doctor run this fixed hook before context output or `PASS` and stop on
hook failure. Existing `.claude-memory.md` and `.planning/STATE.md` files are included in adopted
context when they are regular files; if legacy projects do not have them, those optional sections
are omitted. Normal initialized projects still require both files. No caller-selected hook path is
supported.

## Verify the new project

```sh
cd "/absolute/path/to/baseball-project" &&
  "/absolute/path/to/agent-plus/scripts/agent-plus" doctor --target . &&
  scripts/ai-context.sh
```

## Resume and finish work

Keep one current restart record. Existing local memory can serve that role. If a separate task
handoff is needed, project memory points there. Replace the current opening when state changes.
Retain material decisions, unique evidence and required exact history below a historical boundary,
without archiving every replaced opening. Use the
[handoff template](../templates/session-handoff-template.md) and
[synthetic example](../examples/sample-handoff.md) when useful. New installations inherit the
core rule through AGENTS.md. Existing projects need an authorized upgrade to receive changed
managed instructions; a package update does not rewrite their project-owned handoffs.

## Choose the first route

- Start ordinary work directly within existing authority. Use the recordkeeping defaults in
  ESSENTIAL_WORK_PROTOCOL.md for ordinary, substantial and completed work.
- For new research or product definition, if the decision, user, scope, null or BLOCK path, evidence need, or claim ceiling is unclear, run
  `$agent-plus-discovery-grill`. It maintains one
  `.planning/discovery/PROJECT-DISCOVERY.md` decision brief.
- If the decision is already contract-ready, draft the research contract directly.
- For publication prose, route an explicit detect, humanize, or de-slop request to `$editorial-pass`.
- A `READY_FOR_CONTRACT` discovery state still requires the owner to confirm the final synthesis.
  It does not accept a contract or authorize data, modeling, live work, or promotion.

## Check and upgrade Agent+

Use `$agent-plus-sync` for the guided audit, authorization, update, and verification workflow. The
commands below are the underlying deterministic interface.

From the clean selected release, inspect the explicit target:

```sh
scripts/agent-plus status --target "/absolute/path/to/baseball-project"
```

Read the result. `AGENT_PLUS_CURRENT` needs no upgrade. For `UPDATE_AVAILABLE` (exit 3),
complete the sync audit and preservation checks. If the target is eligible and its update is
authorized, run one transaction:

```sh
scripts/agent-plus upgrade --target "/absolute/path/to/baseball-project"
```

Verify a successful upgrade against the same release. On failure, stop the attempt and report
the error and any durable journal. Recovery is a separate action. For an existing pending
journal, run the following command only under a separate recovery authorization:

```sh
scripts/agent-plus recover --target "/absolute/path/to/baseball-project"
```

When the installed version is newer than the checkout, `status` and `upgrade` report
`INSTALLED_NEWER` (exit 1) before writing to the target. Use the installed release or a newer one.
A same-version upgrade can still apply managed package changes.

The installation manifest records one exact managed-set identity. An upgrade stops when a managed
file or required executable mode changed locally. It also stops before overwriting an unmanaged
destination. Managed-set upgrades can add files but cannot remove them. Recovery restores prior
managed files after checking the entire restore set. Unpublished files at their prior bytes stay in place.
Restoring candidate bytes requires journal progress that could have reached that path and the exact
transaction-owned replacement object. An owner edit or missing ownership proof keeps recovery pending.
For a new file, recovery checks its transaction-owned hard link before removal. If an older journal
cannot prove ownership, preserve the destination and reconcile it before retrying. After a verified
commit or restore, recovery can finish interrupted cleanup and reports which installation it kept.
The Agent+ lock coordinates lifecycle commands. An external writer can still race the final
filesystem check and replacement.
Agent+ never replaces project-owned memory, planning state, research records, data, or the
engineering boundary ledger.

Use `.agent-plus/PROJECT.md` for local terminology, commands, source restrictions, and authority.
Agent+ upgrades preserve this file.

## Use the profiles

Read `.agent-plus/PROFILE.md` after initialization. It adds only the gates relevant to the project type. The project owner still defines its research contract, source authorization, and claim ceiling.

## Software security review

All profiles install the [review protocol](../bootstrap/base/.agent-plus/SECURITY.md), case defaults, local validator and two project roles. Only software work activates the route. Existing installations keep their project-owned rules. Review the optional security.json adapter and run the policy command before development. Use the current chat’s subagents. The [native client checks](security-discovery.md) are optional. No trust, hooks, default models or account settings change. A collision at a new managed path stops installation. Resolve ownership separately. Recovery may leave empty agent directories.
