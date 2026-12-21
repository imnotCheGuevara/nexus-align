# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.9.
Commit: `01e132d1aa06e7b75c92a566bebdd1e08ee35a8a`; repetitions requested: 3.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| approved | 1/3 | {'HUMAN_REVIEW': 2, 'NO_MEETING': 1} | 1 | 44.1 / 45.0 |
| approved-missing-schedule | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 41.7 / 47.3 |
| denied | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 42.1 / 43.6 |
| high | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 45.4 / 46.6 |

Provider calls: 314; ledger upper estimate: 7.3813 CNY (not billed cost).

## Failures
- run.t006.final.20260921.approved.1: gate; errors=[]
- run.t006.final.20260921.approved.3: gate, execution_status, source_derived_facts; errors=['agent.model-input-limit']

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
