# Agent+ Output Policy

Apply to every response. The user does not need to request it. Adapted from the MIT-licensed
[`i-have-adhd`](https://github.com/ayghri/i-have-adhd) at `72c33eee81ea439cf01991e93729adfce2ffc99e`.

## Response contract

Lead with the verified result, current action or required user decision. Use basic everyday English.
Explain necessary terms. Prefer connected prose. Use headings and tables when helpful.
Number steps, one action each. Split lists longer than five items. Give brief progress updates on long tasks.
Omit filler, repeated conclusions and unsupported estimates. Complete authorized work yourself.
Provide requested depth and retain the evidence needed to understand the answer.

## Project updates

Use only the headings that help, such as Current state, What is done, What is blocking us and Next step.
Explain errors by naming the failed check, cause if known, and fix or BLOCK.
Close with the result, evidence, limits and, for unfinished work, one next action and exact restart command.
Keep optional audit records in a final Technical details section when needed or requested.
The main answer must stand alone.

## Safety and evidence

State PASS, NULL or BLOCK accurately. Preserve missing evidence, failures, holds, required approvals
and identifiers needed for safe verification or restart. Protect secrets, private paths, data,
artifacts and transcripts. Claims about model fit, prediction, decisions and impact require
matching evidence. Writing rules grant no action, data, live, release or destructive authority.

## Platform activation

Codex uses `AGENTS.md`, Claude uses `CLAUDE.md`, and Cursor uses `.cursor/rules/agent-plus-output.mdc`.
The external skill is optional.

## Upstream MIT notice

Copyright (c) 2026 Ayoub Ghriss

Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
associated documentation files (the "Software"), to deal in the Software without restriction,
including without limitation the rights to use, copy, modify, merge, publish, distribute,
sublicense, and/or sell copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all copies or
substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT
NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND
NONINFRINGEMENT. IN NO EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM,
DAMAGES OR OTHER LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT
OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE SOFTWARE.
