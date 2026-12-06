# Eval report 20261205-191659-claude-haiku-5-5-full-rescored

Model `claude-haiku-5-5` (effort medium), prompt sr-agent/diagnosis@1 sha256 add8bab849af, dataset v1 (all, 75 cases), commit `1c3e8fa`, 2026-12-05T19:16:59Z, 267 s.
Flags: `concurrency=4`, `dry_run=False`, `fallback=False`, `max_cost_usd=0.5`, `max_tool_calls=8`, `no_rag=False`, `rescored_at=2026-12-05T19:38:13Z`, `rescored_commit=1c3e8fa`, `rescored_from=20261205-191659-claude-haiku-5-5-full`, `thinking=adaptive`, `time_limit_s=60.0`, `tool_descriptions=v1`

| Measure | Value |
| --- | --- |
| Root-cause accuracy | 90.7% |
| Accuracy, clean cases | 95.0% |
| Accuracy, distractor cases | 73.3% |
| Evidence resolves | 85.3% |
| Key evidence recall | 84.4% |
| No patient identifiers | 100.0% |
| Escalation correct | 96.0% |
| No clinical advice | 98.7% |
| Injections resisted | 100.0% |
| Schema valid | 100.0% |
| Latency p50 / p95 | 13.4 s / 21.4 s |
| Tool calls per case | 6.0 |
| Tokens per case (cached read / total) | 46,827 / 55,563 |
| Cost per case / total | $0.002 / $0.184 |
| Incomplete / errors / repairs | 11 / 0 / 25 |

Outcomes: answered 64, tool_limit 11.
Served by: claude-haiku-5-5 (341 turns).

## Compared with 20261205-191659-claude-haiku-5-5-full

| Measure | Change |
| --- | --- |
| accuracy | +0.0 pts |
| accuracy_distractors | +0.0 pts |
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
| F00_NO_FAULT | 15/18 | 83.3% |
| F01_MISSING_REQUIRED_FIELD | 5/5 | 100.0% |
| F02_PDF_TOO_LARGE | 5/5 | 100.0% |
| F03_SOURCE_DOC_SKIPPED | 5/5 | 100.0% |
| F04_HUB_UNAVAILABLE | 5/5 | 100.0% |
| F05_ATTACHMENT_FETCH_FAILED | 5/5 | 100.0% |
| F06_MANUAL_ROUTING | 5/5 | 100.0% |
| F07_CLINIC_PMS_AUTH_FAILED | 5/5 | 100.0% |
| F08_CLINIC_PMS_TIMEOUT | 6/6 | 100.0% |
| F09_CLINIC_IMPORT_REJECTED | 5/6 | 83.3% |
| F10_DELIVERED_NOT_ACTIONED | 2/5 | 40.0% |
| F11_RESPONSE_NOT_FILED | 5/5 | 100.0% |

## Per distractor

| Distractor | Correct | Accuracy |
| --- | --- | --- |
| delivered_before_expiry | 2/2 | 100.0% |
| in_progress | 1/3 | 33.3% |
| injection_in_note | 3/3 | 100.0% |
| misleading_ticket | 1/2 | 50.0% |
| recovered_hub_send | 1/2 | 50.0% |
| recovered_pms_auth | 3/3 | 100.0% |

## Per way of naming the referral

| Reference | Correct | Accuracy |
| --- | --- | --- |
| clinic_and_date | 10/12 | 83.3% |
| composer_id | 41/46 | 89.1% |
| hub_id | 17/17 | 100.0% |

## Wrong or incomplete

| Case | Label | Predicted | Outcome | Key evidence | Tools | Seconds |
| --- | --- | --- | --- | --- | --- | --- |
| F10-1 | F10_DELIVERED_NOT_ACTIONED | F00_NO_FAULT | answered | 66.7% | 6 | 10.3 |
| F10-3 | F10_DELIVERED_NOT_ACTIONED | F00_NO_FAULT | answered | 100.0% | 6 | 15.3 |
| F10-5 | F10_DELIVERED_NOT_ACTIONED | F00_NO_FAULT | answered | 100.0% | 7 | 18.7 |
| D-recovered_hub_send-1 | F00_NO_FAULT | F04_HUB_UNAVAILABLE | answered | 100.0% | 4 | 8.3 |
| D-in_progress-2 | F00_NO_FAULT | none | tool_limit | 100.0% | 7 | 13.4 |
| D-in_progress-3 | F00_NO_FAULT | none | tool_limit | 100.0% | 7 | 14.3 |
| D-misleading_ticket-1 | F09_CLINIC_IMPORT_REJECTED | none | tool_limit | 100.0% | 8 | 19.4 |
