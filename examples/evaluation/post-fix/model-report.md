# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.6.
Commit: `39ca5a6d4fa74ce9d712578e3850818d6146dfe9`; repetitions requested: 3.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| approved | 2/3 | {'HUMAN_REVIEW': 1, 'NO_MEETING': 2} | 0 | 39.0 / 40.3 |
| denied | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 37.1 / 37.2 |
| high | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 41.4 / 42.8 |

Provider calls: 104; ledger upper estimate: 2.0335 CNY (not billed cost).

## Failures
- run.t006.approved.1: gate; errors=[]

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
