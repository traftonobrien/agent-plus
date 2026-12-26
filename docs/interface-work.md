# Interface work

[The shared workflow](../AI_WORKFLOW.md#interface-work) describes how to build and review a screen. Both installed chat guides route visible changes there. Your project decides how the screen should look. This is instruction-based routing. It does not start a browser, install a framework or run a background service.

## Set up once

Keep your current design system. For a small project, the local instructions and a good existing screen may be enough. For larger projects create an optional `.agent-plus/UI.md` in the folder that owns the interface. This is a private index. Agent+ never installs or updates it. Before saving it in a checkout, exclude `/.agent-plus/UI.md` and `/.agent-plus/ui-evidence/` in that checkout's local Git excludes and verify they are untracked and ignored. Ignore rules cannot hide files already tracked. Keep private evidence outside published assets, shared bundles and sync lists.

For a minimal working example in a newly installed project, start with the two existing files below. Add the local brand guide, decision log, working component and check paths in the same format. Link paths are relative to the index.

~~~md
# Local interface
- [Project instructions](<../AGENTS.md>) Follow local routing and scope.
- [Workflow](<../AI_WORKFLOW.md>) Check the relevant user journey.
~~~

Use a heading, short plain notes and one reference per line as shown. Use ordinary files inside the owning root. Keep URLs, links to folders, fragments and symlinks out of the index. A nested app uses its own index. Follow its local skill once. If it has no profile, use that app's own instructions and components. Keep personal preferences within the scope you explicitly chose. Record a decision in its existing local log and link it here once. Reviewer suggestions stay in the review.

## Verify on demand

Run from the Agent+ distribution. No app startup, network or project writes are required.

~~~sh
scripts/agent-plus ui --target "/path/to/app"
scripts/agent-plus ui --compare before.png after.png
~~~

The first command verifies local reference paths only, without opening their targets. A missing profile reports UI_NO_PROFILE. A malformed reference or missing file returns a nonzero status. Fix the reference before relying on it. This check cannot decide if a guide is current or a design approved.

For a visible change, prefer the project's existing browser checks. Use fictional records. Capture the same state after fonts and animations settle. The optional second command uses Pillow in the active Python environment to compare two distinct static PNGs up to 20 megapixels each. Exit 0 means equal RGBA pixels, 1 means changed dimensions or pixels and 2 means untested or invalid. Bounds use left, top, right and bottom, with the last two excluded. Inspect the difference before updating any approved baseline.

For example, after a filter change, delay a response and change the filter again. Verify the newest results win. Open a result and return. Confirm selection and keyboard focus, then repeat at phone width. Give the independent reviewer the fictional captures first, then the intended task and local reference. Report the actual checks, gaps and human decisions separately.
