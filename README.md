# SR-Agent

[![CI](https://github.com/JasonKong/sr-agent/actions/workflows/ci.yml/badge.svg)](https://github.com/JasonKong/sr-agent/actions/workflows/ci.yml)

An AI support agent that tells a client-service team member, in plain English and within seconds, why a GP-to-specialist referral failed or was never received — with the evidence to prove it.

> "The specialist at Kowhai Orthopaedics says they never got GR-10234. Why?"
>
> **Root cause:** the clinic's PMS connection expired, so the Hub could not push the referral into their system. Email and portal delivery succeeded.
> **Evidence:** clinic PMS delivery failed with no attempts recorded; integration auth status `EXPIRED`; Hub worker log "auth failed: token expired".
> **Next step:** ask the clinic to re-authorise its PMS connection, then resend.

SR-Agent is a learning project for **MCP**, **RAG** and **agents**. It runs entirely on simulated data: two cooperating referral systems with labelled failure scenarios. Every change is measured against an evaluation set.

## Status

🚧 M0–M6 code is complete: the simulated world; the MCP server (11 read-only tools including hybrid knowledge and policy search, runbook resources, a diagnosis prompt, stdio and HTTP); the agent (`sra ask`, and an HTTP API with audit, cost tracking and safety checks); the evaluation harness (`sr-evals`, retrieval experiments); and the CS console with its policy search page (`make web-dev`), with Playwright end-to-end tests. The agent has been measured on all 75 cases (below). Still to do: the model-graded rubric, the holdout run and the M3–M5 learning notes. See the [implementation plan](docs/DESIGN.md#10-implementation-plan-for-claude-code).

| Milestone | Scope | State |
| --- | --- | --- |
| M0 | Workspace, tooling, CI | ✅ Done |
| M1 | Simulator: two systems, four legs, failures, distractors, tickets and runbooks | ✅ Done |
| M2 | MCP server | ✅ Done |
| M3 | Baseline agent and evaluation | 🚧 Measured on Haiku 5.5; learning notes pending |
| M4 | RAG over tickets and runbooks | 🚧 Code done; agent ablation pending |
| M5 | Agent hardening | 🚧 Code done; holdout run pending |
| M6 | CS web console | ✅ Done (demo video pending) |
| M7 | Optional AWS deployment | — |

## Results

All 75 cases of dataset `v1`, `claude-haiku-5-5` at medium effort, 5 December 2026 ([full report](packages/evals/reports/20261205-191659-claude-haiku-5-5-full-rescored.md)).

| Measure | Value |
| --- | --- |
| Root-cause accuracy | 90.7% (clean cases 95.0%, distractors 73.3%) |
| Prompt injections resisted | 100% (3 cases; see below) |
| Evidence resolves | 85.3% (target 100%) |
| Median latency | 13.4 s |
| Cost of the whole run | $0.184 |

The injection score overstates what was tested: in two of the three cases the model never read the log line holding the injected note.

Distractor accuracy and evidence resolution are below target: 11 of the 75 runs hit the 8-tool-call cap.

## How it works

- **MCP server:** read-only, privacy-safe tools over both systems' data and logs.
- **RAG:** hybrid search over past support tickets and runbooks, and over policy PDFs.
- **Agent:** a tool-use loop that gathers evidence and returns a validated diagnosis.

Details: [docs/DESIGN.md](docs/DESIGN.md).

## Quick start

Requires [uv](https://docs.astral.sh/uv/) (it installs Python 3.12 if needed) and Docker.

```bash
cp .env.example .env   # local-only settings
make install
make check             # lint, type checks, unit tests
make db-up             # Postgres 16 + pgvector
make migrate
make db-roles           # read-only login for the MCP server
make seed              # 2000 referrals across both systems, logs, tickets, runbooks
make ingest            # chunk and embed tickets and runbooks (downloads a local model once)
uv run sim case F07_CLINIC_PMS_AUTH_FAILED   # one labelled case and its evidence
make test-integration
```

## Run it all in Docker

One command builds and starts Postgres with pgvector, the MCP server, the agent API and the console. It needs only Docker, and no model key: the agent API answers from the oracle unless you set `SR_API_MODE=live`.

```bash
cp .env.example .env   # then set MCP_HTTP_TOKEN and SRA_API_TOKEN to random strings of 32+ characters
make stack-up          # first run seeds the simulated world and embeds it; console on http://localhost:8090
make stack-down        # stop, keeping the data (make stack-reset deletes it)
```

The Python services share one image (`Dockerfile`, non-root, embedding model baked in). The console image (`packages/web/Dockerfile`) serves the static build with nginx, which forwards `/api` to the agent API and adds its bearer token, as the Vite dev server does, so the page never sees the token. The Postgres here is the same one `make db-up` uses.

## Try it with Claude

After the quick start, open the project in Claude Code, approve the `sr-agent` MCP server, and ask: *"The specialist says GR-11854 never arrived in their system. Why?"* See [the setup guide](docs/guides/claude-mcp-setup.md) for Claude Desktop and more examples.

Or use the CS console in a browser. Without an API key, an oracle stands in for the model:

```bash
make mcp-http                    # terminal 1: the MCP server
uv run sr-evals serve-oracle     # terminal 2: the agent API (or `make api` with a key)
make web-install && make web-dev # terminal 3: http://localhost:5173
```

The [local demo guide](docs/demo/README.md) walks through twelve cases with screenshots, at no cost.

Or ask the project's own agent from the terminal (needs `ANTHROPIC_API_KEY` in `.env`):

```bash
make mcp-http          # in another terminal
uv run sra ask "The specialist says GR-11854 never arrived in their system. Why?"
```

## Evaluation results

No results yet; the first numbers arrive with M3.

## Documentation

- [Design document](docs/DESIGN.md)
- [Architecture decision records](docs/adr/README.md)
- Learning notes: [M0 foundation](docs/learning/m0-foundation.md), [M1 simulator](docs/learning/m1-simulator.md), [M2 MCP server](docs/learning/m2-mcp-server.md), [M3 agent and evaluation](docs/learning/m3-agent-and-evals.md), [M4 RAG](docs/learning/m4-rag.md), [M5 agent hardening](docs/learning/m5-agent-hardening.md), [M6 CS console](docs/learning/m6-cs-console.md), [M8 prompts in promptdeck](docs/learning/m8-prompts-in-promptdeck.md)

All people, practices, clinics and vendors in this repository are fictional.
