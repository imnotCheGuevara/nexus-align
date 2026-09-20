# T-006 v2 smoke verification

This is one attempt per new scenario plus one explicit follow-up, not a stability benchmark.

| Scenario | Initial attempt | Follow-up |
| --- | --- | --- |
| Approved, confirmed detailed schedule | PASS: NO_MEETING | — |
| Approved, explicitly unknown detailed schedule | PASS: HUMAN_REVIEW | — |
| Denied approval, conditional schedule | PASS: HUMAN_REVIEW | — |
| High risk, confirmed schedule | FAILED: input-bound protection at A08 | PASS: HUMAN_REVIEW |

All **five attempts** are retained: four met their scenario expectations, one stopped before completing model verification. Do not report this as an uninterrupted 4/4 pass or mix it with the old 8/9 dataset.

The original failure was not exhaustion of the monetary budget. Reconstructing the failed A08 request without contacting the provider gives an input estimate of 43,455 against the 42,000 per-call bound. The adapter currently groups this under `agent.model-budget`, so the generic runner message was misleading. Original ledger spend estimate was 0.894708 CNY. The follow-up kept the same ledger and used a 2.5 CNY cumulative cap; this cap increase did not remove the per-call limit. Different upstream model output fit under the bound on the follow-up. Input-size variability remains a known limitation; no limit was disabled.

Cumulative ledger estimate after follow-up: 1.146843 CNY across 53 received provider calls, not a provider invoice. Original report and follow-up report are stored separately. The follow-up's runner hash identifies the evaluation helpers; it was dispatched as a one-off invocation of those helpers, not a rerun of the full four-case suite.

`decisions.json` contains every final Decision Object and run-record hash. Full raw traces remain in the local `tmp/t006-model-v2-smoke/runs/runs/` experiment directory. All inputs are synthetic TEST data, with no human final approval or measured business benefits.
