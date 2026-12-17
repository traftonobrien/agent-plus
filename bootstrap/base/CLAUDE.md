# Claude Runtime Profile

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
  Use the formal evaluator small-correction rule where eligible; otherwise stop on `BLOCK`. Follow
  [engineering closure](AI_WORKFLOW.md#engineering-closure-and-review) after a reviewer `BLOCK`.
- Stop after two failed attempts and write a typed `BLOCK`.
- Do not self-certify or promote a scientific claim.
