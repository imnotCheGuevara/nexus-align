# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.7.
Commit: `c96b1c3aa82aa62a91fb18c031243d2aa70c951a`; repetitions requested: 1.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| approved | 1/1 | {'NO_MEETING': 1} | 0 | 36.7 / 36.7 |
| approved-missing-schedule | 1/1 | {'HUMAN_REVIEW': 1} | 0 | 41.8 / 41.8 |
| denied | 1/1 | {'HUMAN_REVIEW': 1} | 0 | 42.7 / 42.7 |
| high | 0/1 | {'HUMAN_REVIEW': 1} | 1 | 33.2 / 33.2 |

Provider calls: 41; ledger upper estimate: 0.8947 CNY (not billed cost).

## Failures
- run.t006.high.1: execution_status, source_derived_facts; errors=['agent.model-budget']

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
