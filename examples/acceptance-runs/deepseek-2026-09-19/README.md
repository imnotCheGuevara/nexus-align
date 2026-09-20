# DeepSeek acceptance runs — 2026-09-19

These three independent runs use PR #16 commit `093c14bf3bebe21de6bdd8366e8eb9a758fdcc59` and the synthetic T-003 package. All A01–A12 semantic agents used the real `deepseek-flash` API. The human participant supplied the explicit asset-approval date and separately confirmed each final advisory Gate result.

| Run | Run ID | Status | Gate | Prompt tokens | Completion tokens | Conservative CNY upper bound |
| --- | --- | --- | --- | ---: | ---: | ---: |
| 1 | `run.839b863b9c63401681f741fd841058cd` | `COMPLETED` | `NO_MEETING` | 81,379 | 14,402 | 0.416961 |
| 2 | `run.35edd54e60734fc2a36fe2243e486b09` | `COMPLETED` | `NO_MEETING` | 82,866 | 14,736 | 0.425430 |
| 3 | `run.3bd0c5e4c54f41788df97aea2f6dcb8f` | `COMPLETED` | `NO_MEETING` | 82,727 | 15,106 | 0.429453 |

For each run, the compact evidence set includes the immutable run record, final Decision Object, local budget ledger, and output of `scripts/audit_semantic_run.py`. All three audits report no validation errors and `real_acceptance_candidate: true`.

The runs establish repeatability for this synthetic fixture and current code revision. They do not prove real-company effectiveness, verify the human participant's real-world authority, or replace Render/PostgreSQL deployment verification.
