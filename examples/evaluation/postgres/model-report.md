# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.8.
Commit: `02ee5dc9db832bba70a69c2f77b6e096e6ab0421`; repetitions requested: 3.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| approved | 3/3 | {'NO_MEETING': 3} | 0 | 40.2 / 43.0 |
| approved-missing-schedule | 2/3 | {'HUMAN_REVIEW': 3} | 1 | 41.9 / 42.7 |
| denied | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 43.8 / 46.0 |
| high | 2/3 | {'HUMAN_REVIEW': 3} | 1 | 47.6 / 49.9 |

Provider calls: 132; ledger upper estimate: 3.0879 CNY (not billed cost).

## Failures
- run.t006.high.1: execution_status, source_derived_facts; errors=['agent.retry-exhausted']
- run.t006.approved-missing-schedule.2: execution_status, gate_status_pair, source_derived_facts; errors=['agent.retry-exhausted']

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
