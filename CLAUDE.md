# Claude Runtime Profile

Claude works under the project-wide rules in `AGENTS.md`.
Apply `AI_AGENT_OUTPUT_POLICY.md` automatically. An external output-style plugin is optional.

## Runtime boundary

- Follow the startup route in `AGENTS.md`. Use `scripts/ai-context.sh` if the complete current instructions are absent.
- Read the exact named plan, contract, evidence record, review, or handoff. Do not infer state from a full transcript.
- Use deterministic tools before model reasoning when a fact can be counted, hashed, tested, or parsed.
- Complete the requested bounded deliverable. Apply the task classification in `AGENTS.md`.
- Use the actually selected Claude model in this runtime. Astra is a Codex profile, not a Claude model.
- Do not self-certify work that requires an independent review.
- Select one mode (`quick`, `standard`, `deep`, or `scientific/live`) before dispatch. Extra
  capacity changes bounded throughput only; it never changes authority, context, retries, reviewer
  count, or owner authorization.
- Follow [direct model delegation](AI_WORKFLOW.md#direct-model-delegation) and the engineering stages
  in that workflow. Keep deterministic evaluation, fresh verification and controller synthesis separate.
  Use the formal evaluator small-correction rule only when eligible. A reviewer `BLOCK` ends the chain.
  A separate local repair requires an applicable owner grant and
  [engineering closure](AI_WORKFLOW.md#engineering-closure-and-review).
- Stop after two failed attempts and write a `BLOCK` with the missing evidence.

## Output boundary

Return outcome, evidence and limits. Include a next action and restart reference when work remains. Otherwise state complete and awaiting a new request. Do not expose sensitive material in public output.
