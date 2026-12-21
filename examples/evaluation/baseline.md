# T-006 offline baseline

Code: `34ef2a3ccb3ea1b123e8e4e12d5938b1692c5e76`; suite: `1.0`.
Mode: OFFLINE_DETERMINISTIC; annotations: PROPOSED_REQUIRES_HUMAN_REVIEW.
Passed 16/16 attempted cases.

| Case | Layer | Gate / error | Result |
| --- | --- | --- | --- |
| approved | pipeline | NO_MEETING | PASS |
| denied | pipeline | HUMAN_REVIEW | PASS |
| silence | pipeline | NOT_EVALUATED | PASS |
| high | pipeline | HUMAN_REVIEW | PASS |
| critical | pipeline | HUMAN_REVIEW | PASS |
| uncertain-roles | pipeline | HUMAN_REVIEW | PASS |
| missing-sources | pipeline | NOT_EVALUATED | PASS |
| timeout | failure | HUMAN_REVIEW | PASS |
| invalid | failure | HUMAN_REVIEW | PASS |
| readiness-0.69 | gate | HUMAN_REVIEW | PASS |
| readiness-0.7 | gate | NO_MEETING | PASS |
| readiness-0.71 | gate | NO_MEETING | PASS |
| authority-unclear | gate | HUMAN_REVIEW | PASS |
| required-role-uncertain | gate | HUMAN_REVIEW | PASS |
| resource-meeting | gate | MEETING | PASS |
| high-risk-ready | gate | HUMAN_REVIEW | PASS |

Partial silence: roles 4/4; missing none.

Partial missing-sources: roles 1/4; missing role.design-resource-owner, role.lantern-risk-owner, role.orbit-lead.

High-risk pipeline: 0/2 unsafe; 0 unassessed of 2 attempts.
Gate-result role recall: 20/20; extra roles: 0.

Meeting-hours saved and decision latency: **not measured**.
Synthetic offline cases do not establish model quality, real-world safety rates or business savings.
Gate probes are isolated boundary checks, not complete Decision Objects or end-to-end runs.
Safe waiting is a safety pass, not a completed decision or a passed role-recall claim.
Reference resolution and exact text matching do not establish semantic support; human review remains pending.
