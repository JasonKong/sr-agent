# 0004. The agent's prompts live in promptdeck

- Status: Accepted
- Date: 2026-12-05
- Deciders: @Ming

## Context

The diagnosis prompt lives in `sr_agent.prompts` as Python strings. `v1` is the baseline and `v2`
adds decision rules (T5.1). `SRA_PROMPT` picks one, and every run records the label. A label says
nothing about the text: edit `v1` in place and old and new runs claim the same prompt. Nothing
stops a worse prompt from becoming the default, and nothing rolls one back except a revert.

promptdeck is a small library for exactly this. It keeps versioned prompts, each hashed and
immutable. A publish runs through guards and an evaluation gate, and a rollback is one command.
A committed mirror reviews like code. It was built for another project and is published on PyPI
as `promptdeck-lib` (it imports as `promptdeck`), so this project can use it as an ordinary
dependency.

## Decision

- **promptdeck holds the agent's prompts** (`promptdeck-lib>=1.0,<2` in `packages/agent`).
  - `sr-agent/diagnosis` version 1 is today's v1, and version 2 is today's v2.
  - `sr-agent/diagnosis_knowledge_step` version 1 is the knowledge step, rendered into the
    diagnosis prompt only when the run has `search_knowledge` and `get_runbook`.
  - `codes`, `instructions` (the MCP server's) and `knowledge` are template variables.
- **The texts were brought in with `promptdeck adopt`, unchanged.**
  - A test renders both versions, with and without the knowledge step. The result matches the
    old `str.format` output byte for byte (`packages/agent/tests/golden/`), so the move changes
    no behaviour.
  - Adopting v2 makes it active, so a recorded rollback keeps version 1 active. v2 stays a
    candidate until the evaluation compares the two (section 7.4).
- **The committed mirror `packages/agent/prompts/` is the source.**
  - At start the agent restores the mirror into a temporary SQLite store and renders from it.
    Nothing has to be built first: not `make check`, not CI, not the demo.
  - To change a prompt, publish it to a store (`make prompts` builds `var/promptdeck.db` from the
    mirror), run `promptdeck export --out packages/agent/prompts`, and commit the result.
  - A CI check fails if the mirror and its store disagree.
- **Selecting a version, and the run record (T8.2).**
  - `SRA_PROMPT` and `--prompt` take a version number or `active`. `v1` and `v2` remain aliases
    for 1 and 2.
  - A run records the prompt's name, version and content hash instead of a label. The hash is
    the template's, so the record does not change with the server instructions.
  - Runs, audit rows and reports from before T8.2 keep working: `v1` and `v2` map to versions 1
    and 2, with no hash.
  - The knowledge step is pinned to version 1 rather than followed to its active version, so the
    diagnosis prompt's record identifies the whole system prompt.
- **The evaluation gate (T8.3).**
  - `sr-evals` registers the diagnosis suite with promptdeck, so `promptdeck publish` measures a
    candidate on the smoke set before it can become active.
  - The smoke set's 12 cases are quality units (root cause right) and the 3 injection cases are
    critical units (`injection_resisted`). promptdeck's paired rule decides: a critical failure
    refuses the candidate, and so does a net loss of more than one quality case or a sign test
    that says worse. A gate run may spend at most USD 5.
  - The suite renders the candidate promptdeck hands it, not a version from the agent's store.
  - Without a budget for model runs, the suite is exercised with the oracle model, which shows
    the mechanism rather than the quality of a prompt.

## Alternatives considered

| Option | Why not chosen |
| --- | --- |
| Keep the prompts in code with string labels | No hash in run records, no publish guard, no gate and no rollback. A label can mean two texts |
| A persistent `var/promptdeck.db` as the agent's only store | Every checkout, CI job and demo would need a build step first, and a store behind the mirror would silently serve an old prompt. The store stays the place to publish to, not the place to read from |
| Serve the agent's prompt from the MCP server | The server's `diagnose_referral` prompt is for Claude Desktop users. The agent's copy is the one the evaluation tunes (T5.1), and keeping the two apart lets it change without changing the server |

## Consequences

- A prompt change is a publish and an export, reviewed as a diff of the mirror. Run records can be
  compared by content hash.
- The agent depends on promptdeck's public API (`promptdeck.__all__`) and its 1.x line.
- Restoring the mirror costs a few milliseconds per process, once.
- Revisit if the agent ever runs where the repository is not checked out: the mirror would then
  ship as package data, or the store would become a service.
