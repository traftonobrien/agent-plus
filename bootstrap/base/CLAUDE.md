# Claude Runtime Profile

## Software changes

For interface work, including screenshots, copy, reports and visible data states, automatically follow [Interface work](AI_WORKFLOW.md#interface-work) and the owning project's local UI skill. Keep its optional `.agent-plus/UI.md` local. Skip this route for backend-only work.

For software changes, use the `Before the first edit` section in `.agent-plus/SECURITY.md` before edits. Follow local rules and automatically dispatch agent-plus-security for required planning and a fresh independent final. Require a current successful scripts/security_review.py check before each delivery action. Preserve stricter stops and separate approval. Ordinary conversation needs no dispatch.

For a site or API, set up the web checks in `.agent-plus/SECURITY.md` before the first build. Run them at each committed checkpoint and before delivery. Never replace the site's own tests with a sample.

Apply the task classification in `AGENTS.md`. Use the actually selected Claude model.
Astra is a Codex profile, not a Claude model.

Follow the startup route in `AGENTS.md`. Use `scripts/ai-context.sh` if the complete current instructions are absent. Read only the exact plan, evidence record, review, or handoff named by `.claude-memory.md`.

Apply `AI_AGENT_OUTPUT_POLICY.md` automatically. An external output-style plugin is optional.

- For new research or product discovery, when no research contract exists, decide whether the idea is contract-ready. Route unclear ideas
  to `$agent-plus-discovery-grill`; do not turn discovery completion into contract acceptance or work
  authorization.
- Use deterministic tools before model reasoning.
- Complete the requested bounded deliverable with proportionate checks.
- Follow the tier and authority limits in `AI_WORKFLOW.md`.
- Select one mode (`quick`, `standard`, `deep`, or `scientific/live`) before dispatch. Extra
  capacity changes bounded throughput only; it never changes authority, context, retries, reviewer
  count, or owner authorization.
- Follow [direct model delegation](AI_WORKFLOW.md#direct-model-delegation) and the engineering stages
  in that workflow. Keep deterministic evaluation, fresh verification and controller synthesis separate.
  Use the formal evaluator small-correction rule only when eligible. A reviewer `BLOCK` ends the chain.
  A separate local repair requires an applicable owner grant and
  [engineering closure](AI_WORKFLOW.md#engineering-closure-and-review).
- Stop after two failed attempts and write a typed `BLOCK`.
- Do not self-certify or promote a scientific claim.
