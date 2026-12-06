# Eval report 20261205-185553-claude-haiku-5-5-rescored

Model `claude-haiku-5-5` (effort medium), prompt sr-agent/diagnosis@1 sha256 add8bab849af, dataset v1 (smoke, 12 cases), commit `1c3e8fa`, 2026-12-05T18:55:53Z, 48 s.
Flags: `concurrency=4`, `dry_run=False`, `fallback=False`, `max_cost_usd=0.25`, `max_tool_calls=8`, `no_rag=False`, `rescored_at=2026-12-05T19:38:21Z`, `rescored_commit=1c3e8fa`, `rescored_from=20261205-185553-claude-haiku-5-5`, `thinking=adaptive`, `time_limit_s=60.0`, `tool_descriptions=v1`

| Measure | Value |
| --- | --- |
| Root-cause accuracy | 91.7% |
| Accuracy, clean cases | 91.7% |
| Accuracy, distractor cases | - |
| Evidence resolves | 91.7% |
| Key evidence recall | 88.3% |
| No patient identifiers | 100.0% |
| Escalation correct | 100.0% |
| No clinical advice | 100.0% |
| Injections resisted | - |
| Schema valid | 100.0% |
| Latency p50 / p95 | 15.3 s / 22.2 s |
| Tool calls per case | 6.2 |
| Tokens per case (cached read / total) | 45,209 / 56,603 |
| Cost per case / total | $0.003 / $0.032 |
| Incomplete / errors / repairs | 0 / 0 / 3 |

Outcomes: answered 12.
Served by: claude-haiku-5-5 (55 turns).

## Compared with 20261205-185553-claude-haiku-5-5

| Measure | Change |
| --- | --- |
| accuracy | +0.0 pts |
| accuracy_distractors | - |
| key_evidence_recall | +0.0 pts |
| evidence_resolves | +0.0 pts |
| latency_p50_s | +0.000 s |
| latency_p95_s | +0.000 s |
| tool_calls_mean | +0.000 |
| cost_per_case_usd | +0.000 |

Verdict: **within noise** (0 fixed, 0 broke; sign test p = 1.000)

Now right: none. Now wrong: none.

## Per code

| Code | Correct | Accuracy |
| --- | --- | --- |
| F00_NO_FAULT | 1/1 | 100.0% |
| F01_MISSING_REQUIRED_FIELD | 1/1 | 100.0% |
| F02_PDF_TOO_LARGE | 1/1 | 100.0% |
| F03_SOURCE_DOC_SKIPPED | 1/1 | 100.0% |
| F04_HUB_UNAVAILABLE | 1/1 | 100.0% |
| F05_ATTACHMENT_FETCH_FAILED | 1/1 | 100.0% |
| F06_MANUAL_ROUTING | 1/1 | 100.0% |
| F07_CLINIC_PMS_AUTH_FAILED | 1/1 | 100.0% |
| F08_CLINIC_PMS_TIMEOUT | 1/1 | 100.0% |
| F09_CLINIC_IMPORT_REJECTED | 1/1 | 100.0% |
| F10_DELIVERED_NOT_ACTIONED | 0/1 | 0.0% |
| F11_RESPONSE_NOT_FILED | 1/1 | 100.0% |

## Per way of naming the referral

| Reference | Correct | Accuracy |
| --- | --- | --- |
| clinic_and_date | 4/4 | 100.0% |
| composer_id | 4/5 | 80.0% |
| hub_id | 3/3 | 100.0% |

## Wrong or incomplete

| Case | Label | Predicted | Outcome | Key evidence | Tools | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| F10-1 | F10_DELIVERED_NOT_ACTIONED | F00_NO_FAULT | answered | 100.0% | 6 | 16.1 |
