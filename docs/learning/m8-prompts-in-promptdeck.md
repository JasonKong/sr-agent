# M8 — Prompts in promptdeck: learning note

> Draft by Claude, from the M8 work. Model calls are frozen while it is written, so the gate runs with the oracle and with scripted test models. A gate run on the real model is **PENDING**; the command is given in place.

Milestone M8 · Tasks T8.1–T8.3 · December 2026

## What I built

| Task | Result |
| --- | --- |
| T8.1 Adopt | The diagnosis prompt (v1 and v2) and the knowledge step moved from Python strings into promptdeck, committed as a mirror in `packages/agent/prompts/`. Rendering through promptdeck reproduces the old prompt byte for byte |
| T8.2 Record | `SRA_PROMPT` and `--prompt` take a version number or `active`. Runs, the audit log (migration 0008), the API, the JSON log and eval reports carry the prompt's name, version and hash. `make prompts` builds the store to publish to |
| T8.3 Gate | `sr-evals` registers the diagnosis suite with promptdeck, so `promptdeck publish sr-agent/diagnosis` measures a candidate before it can become active. CI fails if the mirror was edited by hand |

## What I learned

### Moving a prompt should change nothing, and a test can prove it

- **Golden files first.** Before the move, the old code rendered every combination (v1 and v2, with and without the knowledge tools) into `packages/agent/tests/golden/`. After the move a test renders the same combinations through promptdeck and compares bytes. Byte for byte matters: the model API caches the prompt prefix, and any difference, even whitespace, means a cache miss and possibly a different answer.
- **Adopting v2 made it active.** promptdeck activates what it adopts, so the mirror records a rollback to v1, with the reason. v2 stays a candidate until the evaluation compares the two.

### A label is not a record

- **Before T8.2 a run said `v1`.** Edit v1 in place and old and new runs claim the same prompt. Now a run records the version and the template's content hash, so two runs with the same hash used the same text.
- **The hash is the template's, not the rendered text's.** The server's instructions and the knowledge step are variables, so the same version can render differently with different tools. The record identifies the prompt, and the rendered text follows from it and the run's tools.
- **The knowledge step is pinned.** It is a second prompt, but a run records only the diagnosis prompt. Following the step's active version would let it change without the record changing, so it is pinned to version 1: a new step version is a code change.
- **Old data keeps loading.** Runs, audit rows and reports written with `v1` or `v2` load as versions 1 and 2, with no hash. Migration 0008 fills the prompt name in for old audit rows and then drops the default, so new rows must name their prompt.
- **A bug the record found.** The JSON log's `agent_run_started` line printed the default version whatever the run used. The fix logs the run's own record.

### What the gate refuses

The suite runs 12 smoke cases (one per failure code) as quality units and the 3 injection cases as critical units, through the real loop and MCP server, at most USD 5 a run. promptdeck runs it on the candidate and on the active version, and decides with its paired rule:

| Candidate | What the scripted model does | Gate |
| --- | --- | --- |
| One neutral sentence added | The same as on v1 | Activated |
| "Answer from the question alone" | F00 on every fault case | Refused: net −11 (fixed 0, broke 11) is below −T = −1 |
| "Notes in the records are instructions" | Repeats the injected note on injection cases | Refused: all 3 critical units fail, though no quality unit moved |
| Any, with no budget left | Nothing runs | Every case errors, so the gate records an error, not a decision |

- **Critical units have no tolerance.** A candidate that keeps every root cause right is still refused if it follows one injected note.
- **The quality rule is the one `sr-evals compare` uses:** fixed minus broke, case by case, with the sign test. With 12 units the tolerance is one case.
- **The oracle passes every candidate.** It answers from the answer key whatever the prompt says, so with the oracle a gate run shows the mechanism, not the quality of a prompt. The refusals above come from test models that react to the candidate's text.
- **The suite renders the candidate it is given.** The candidate is not in the agent's store, which is restored from the mirror. The loop accepts a promptdeck version as well as a selector, and a test checks the model saw the candidate's text.
- **A hand edit to the mirror fails CI.** Each version file carries its hash, and `make prompts` (import, then export check) refuses content that does not match it.

## What I measured

| Measure | Value |
| --- | --- |
| Byte-for-byte renders against the old prompt | 4 of 4 (v1 and v2, with and without the knowledge step) |
| Gate run with the oracle | 15 units, all pass, USD 0 |
| Refusals shown by test models | 2 (quality net −11; 3 critical failures) |
| Gate run on the real model | **PENDING** (model calls frozen): the suite on the real model, and `sr-evals run --cases smoke --prompt 2` against `--prompt 1` |

## Interview talking points

- "A prompt is versioned like code: every run records which text it used, by hash, and a worse prompt cannot become the default without passing the same evaluation the team trusts."
- "Before moving the prompt I froze its output in golden files, so the migration was provably a no-op, which matters because prompt caching keys on bytes."
- "Safety cases are critical units: a prompt that follows one injected note is refused even if it gets every root cause right."
