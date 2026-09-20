# T-006 real-model evaluation

Model: deepseek-flash; prompt: semantic-2.0.7.
Commit: `c96b1c3aa82aa62a91fb18c031243d2aa70c951a`; repetitions requested: 1.

| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |
| --- | --- | --- | --- | --- |
| high | 1/1 | {'HUMAN_REVIEW': 1} | 0 | 41.9 / 41.9 |

Provider calls: 53; ledger upper estimate: 1.1468 CNY (not billed cost).

## Failures

## Limits
- Scripted TEST replies are not human acceptance.
- Exact citation extraction is not semantic entailment.
- System execution time is not human decision latency.
- Budget ledger uses repository rate assumptions, not an invoice.
- Single synthetic resource-conflict domain; annotations await human review.
