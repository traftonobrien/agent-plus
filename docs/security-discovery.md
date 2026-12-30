# Native security reviewer discovery

Agent+ provides the `agent-plus-security` role for Codex and Claude Code. Start a fresh
session in the checkout that owns the change. Give the reviewer the redacted packet and
the shared brief in `.agent-plus/SECURITY.md`.

## Review in the current chat

Use the chat’s own subagents for [required planning](../bootstrap/base/.agent-plus/SECURITY.md#before-the-first-edit) and a fresh final review. Follow the [shared brief](../bootstrap/base/.agent-plus/SECURITY.md) if the named role is unavailable. The CLI checks below are optional diagnostics. Neither local AI client is required for in-chat review.

## Check an installation

From the Agent+ source checkout, pass the intended session's launch directory to the
file diagnostic.

```bash
python3 -I -B scripts/rehearse_security.py --diagnose /path/to/checkout
```

The diagnostic resolves the Git root and checks both role files there. A nested repository
or linked worktree can have a different Git root. Check from that launch directory if you
intend to start the session there. The file diagnostic checks the current Git root.
The tested Claude Code client also discovered the role from the common checkout
of a linked worktree. The tested Codex client did not.

In a fresh session, check the agent roster for `agent-plus-security` before dispatch.
In Codex, check the role list for its native agent-spawn tool. In Claude Code, check
the project roster in `/agents` and the available types for its Agent tool.
A client can load project instructions while its native project agents remain unavailable.

Codex project agents were discovered from `.codex/agents/` in a trusted test checkout.
Agent+ leaves the user's trust settings and project configuration to the owner.
If the role is absent, check trust for the exact project in the client. If the owner
chooses to register the role explicitly, merge this entry into the project's existing
`.codex/config.toml`.

```toml
[agents.agent-plus-security]
description = "Independent Agent+ security planning and final review."
config_file = "agents/agent-plus-security.toml"
```

The path is relative to `.codex/config.toml`. Explicit registration still depends on
the client loading that project configuration. Claude Code uses
`.claude/agents/agent-plus-security.md` in the project. Print mode skips the interactive
trust prompt, so use it only in a directory you trust.

## Check reviewer isolation

Check the effective child tool inventory on the host before sending review material.
Use the approved redacted packet even when the host offers read-only tools.
Inherited connectors and project settings can change what a child receives.

If the role is unavailable or the tool inventory is too broad, start a fresh generic
read-only reviewer with the same shared brief and redacted packet. Establish the same
tool limits and verify that the reviewer did not plan, implement, or repair the change.
Record the host's dispatch evidence and route used. Return HOLD if you cannot establish
an independent review with the required scope and evidence.

## Rehearse with installed clients

Run this from the Agent+ source checkout on macOS with Git that supports
`git worktree add --orphan` and the clients under test on PATH.

```bash
python3 -I -B scripts/rehearse_security.py
```

Use `--client codex` or `--client claude` to test one client. The harness uses
temporary Git checkouts and homes, bundled role files, and synthetic replies served on
one loopback port. It leaves your real settings and trust unchanged. It checks native
roster visibility, child receipt of a fictional brief, and the child tool inventory.
It also checks missing project files, a nested Git root, a separate linked worktree,
and a fresh generic fallback. Codex adds an untrusted-project case. The linked worktree
is created without commits. Run the harness where `sandbox-exec` permits only the
fixture model endpoint.

The observed Codex 0.153.4 child exposed `request_user_input` and `view_image`.
The role instructs the reviewer to leave both unused. The observed Claude Code 2.1.238
child exposed `Read`, `Grep`, and `Glob`. These observations apply to the tested
CLI configurations. A scripted reply verifies dispatch and tool exposure.
Authenticated model behavior, desktop discovery, and remote merge enforcement each
require their own verification.
