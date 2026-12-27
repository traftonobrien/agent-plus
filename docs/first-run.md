# Your first build

Use a checkout that contains `examples/first_build.py`. Run the commands from its root in a macOS or Linux shell with Git and Python 3.10 or later. The walkthrough uses synthetic data. No account, model key, database or AI subscription is needed to run it.

## Try it before installing

```sh
python3 examples/first_build.py
```

The script simulates the controller and workers while using the real local queue in a temporary directory. It removes that directory when it finishes. It cannot evaluate a model's judgment.

**The request**

> Compare pitch mix for two outings. Show counts and shares. Keep an empty outing visible. If I correct one outing, keep the work that still checks out.

**What the controller decides**

The denominator is the number of recorded pitches in each outing. Two independent jobs own separate outputs. A third job compares them after both pass. A small one-off calculation would usually stay in one chat. Here we split it so you can see what happens after a correction.

| Outing | Fastballs | Sliders | What to check |
| --- | --- | --- | --- |
| A | 6 of 10 (60%) | 4 of 10 (40%) | Both shares use the same ten pitches. |
| B | No sample | No sample | No pitches were recorded. A zero share would imply a measured rate. |
| A after correction | 5 of 10 (50%) | 5 of 10 (50%) | Recheck A and the comparison. Keep B. |

An independent challenger could ask what happens if ten pitches were recorded and none were sliders. Here 0% is correct. That is a different test from an empty outing.

## Choose one profile

Pick the deliverable you need first. Each profile installs its own example prompt, evidence requirements and claim limits in `.agent-plus/PROFILE.md`.

| Profile | First deliverable | Decision you keep |
| --- | --- | --- |
| [product](../bootstrap/profiles/product/PROFILE.md) | A website view with a tested empty state | Whether the interaction is right for users |
| [research](../bootstrap/profiles/research/PROFILE.md) | A comparison plan with a defined denominator | Whether the comparison answers the question |
| [scouting](../bootstrap/profiles/scouting/PROFILE.md) | A dated observation with a clear limitation | What to watch for next |

## Start a scratch project

Use a fresh folder for this exercise. Set `profile` to one name from the table. The required Brain note is a label stored in local configuration. This command does not create a vault. The folder remains available for your chat.

```sh
profile=product
project="$(mktemp -d "${TMPDIR:-/tmp}/agent-plus.XXXXXXXX")" &&
scripts/agent-plus init --target "$project" --profile "$profile" --brain-note "Practice/First build" &&
scripts/agent-plus status --target "$project" &&
scripts/agent-plus doctor --target "$project" --readiness &&
printf 'Open this folder in your chat: %s\n' "$project"
```

Look for `AGENT_PLUS_CURRENT` and `AGENT_PLUS_STARTUP_PASS`. They confirm installation and startup. A check cannot approve your data or certify an analysis. For a lasting installation, use a project directory you control and the [bootstrap guide](bootstrap-a-baseball-project.md). For an existing installation, start with [migration checks](bootstrap-a-baseball-project.md#check-and-upgrade-agent).

## Hand the idea to your chat

Open the printed project folder in your AI coding tool. Send this message.

> Read AGENTS.md and follow startup. Use the synthetic first task in the installed profile. Keep this a practice exercise. Show me the result, one check and the decision that is still mine. Stop before using real data or publishing anything.

Check that the reply matches your profile. The chat can complete the exercise alone if workers are unavailable. You can also ask it to work solo. To try a follow-up, ask what would change if an outing had ten fastballs and no sliders.

Before substantive work, replace the unconfirmed entries in `.agent-plus/PROJECT.md` with reviewed local rules. Ask the chat to draft them from existing evidence and flag gaps. Keep the managed profile intact. The [controller workflow](../AI_WORKFLOW.md#direct-model-delegation) explains delegation. The [queue guide](project-work.md) covers shared files and resuming across chats.
