# Require Agent Plus Security on GitHub

`--github-actions` stages the existing doctor workflow, the Agent Plus Security workflow, and
`.github/security-ruleset.json`. Use the flag with `agent-plus init` for a new project. For a project
that already has Agent+, review and add the files from `bootstrap/github/` through the project's
normal change process. Initialization writes local files. A repository administrator controls
GitHub enforcement.

## Prepare the default branch

1. Review the workflow, `scripts/web_checks.py`, `.agent-plus/web.json`, and
   `.agent-plus/web_tests.py` before committing them to the default branch. The web policy and test
   driver must already be on the base branch when GitHub runs the check. A pull request that first
   adds these files cannot pass the new check until the trusted baseline is in place.
2. Set up `.github/CODEOWNERS` on the default branch. Assign maintainers with write access to all
   workflows, the ruleset template, and the security scripts and controls. Put the entries after
   broader patterns. Replace `@ORG/TEAM` with an authorized team or maintainer. [GitHub CODEOWNERS](https://docs.github.com/en/repositories/managing-your-repositorys-settings-and-features/customizing-your-repository/about-code-owners)

   ```text
   /.github/ @ORG/TEAM
   /.agent-plus/ @ORG/TEAM
   /scripts/web_checks.py @ORG/TEAM
   /scripts/security_review.py @ORG/TEAM
   /.claude/agents/agent-plus-security.md @ORG/TEAM
   /.codex/agents/agent-plus-security.toml @ORG/TEAM
   /AGENTS.md @ORG/TEAM
   /CLAUDE.md @ORG/TEAM
   ```

3. Open a test pull request into the default branch and confirm it reports one successful
   `Agent Plus Security` check. Confirm that a failing test pull request reports failure. Check the
   run details for the `agent-plus-security.yml` workflow. [GitHub CLI PR checks](https://cli.github.com/manual/gh_pr_checks)

   ```sh
   gh pr checks PR_NUMBER --repo OWNER/REPO
   gh run list --repo OWNER/REPO --workflow agent-plus-security.yml --event pull_request
   ```

## Activate the ruleset

1. In the repository's **Settings → Rulesets**, select **Import a ruleset** and open
   `.github/security-ruleset.json`. It starts disabled and targets the default branch. [GitHub ruleset import](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/managing-rulesets-for-a-repository#importing-a-ruleset)
2. Review the target, required PR review, code-owner approval, and the `Agent Plus Security` check.
   Select **GitHub Actions** as the expected source for that check. Keep the job name unique across
   all workflows. Retain any existing rules. [GitHub status-check rules](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-rulesets/available-rules-for-rulesets#require-status-checks-to-pass-before-merging)
3. Set enforcement to **Active**. Verify the rule and the required check. If the repository uses a
   merge queue, verify the same job on a `merge_group` run. [GitHub CLI branch rules](https://cli.github.com/manual/gh_ruleset_check)

   ```sh
   gh ruleset check --default --repo OWNER/REPO
   gh pr checks PR_NUMBER --required --repo OWNER/REPO
   gh run list --repo OWNER/REPO --workflow agent-plus-security.yml --event merge_group
   gh run view RUN_ID --repo OWNER/REPO
   ```

The workflow checks out the event's base SHA into `trusted` and the proposed merge SHA into
`candidate`. It runs the base branch's checker with a temporary home and the system `PATH`.
The job has read-only repository contents access. Checkout does not persist its credentials.
The job uses a GitHub-hosted runner and references no repository secrets.
The driver must treat incoming files as data. Run any untrusted app code in a separate sandbox
that cannot change the driver, checker or results. A fresh working directory alone cannot ensure this.

GitHub evaluates the workflow definition from the proposed merge for pull requests. Code-owner
review of workflow files and check names is part of this setup. Local checks and a staged ruleset
are advisory until the administrator activates the ruleset. [GitHub workflow events](https://docs.github.com/en/actions/reference/workflows-and-actions/events-that-trigger-workflows#pull_request)
