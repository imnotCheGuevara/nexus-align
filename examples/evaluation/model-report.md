# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.5.
Commit: `34ef2a3ccb3ea1b123e8e4e12d5938b1692c5e76`; repetitions requested: 3.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| approved | 2/3 | {'HUMAN_REVIEW': 1, 'NO_MEETING': 2} | 0 | 37.8 / 41.3 |
| denied | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 40.8 / 40.9 |
| high | 3/3 | {'HUMAN_REVIEW': 3} | 0 | 40.1 / 42.1 |

Provider calls: 104; ledger upper estimate: 2.0795 CNY (not billed cost).

## Failures
- run.t006.approved.3: gate; errors=[]

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
