# T-005 End-to-End Demo

Status: implementation proposed in PR #16. T-005 remains open until the reviewed implementation is merged and the real-model acceptance runs are recorded.

## What runs

The demo reads the four raw T-003 source files. It never reads `evaluation/expected-signals.json`. A01–A12 run through the shared protocol and an orchestrator validates every response before applying candidate changes to a Decision Object copy.

Run state is written below `.nexus-runs/` by default. The directory is ignored by Git. Files are owner-only, writes are atomic, and logs contain IDs and status rather than source bodies or credentials.

## Offline run

Start from a clean run with all four required roles explicitly confirmed:

```bash
python -m app.demo start --confirm-roles
```

The command returns a `run_id` and stops at the open asset-approval request. Silence remains unresolved. Continue with the returned ID:

```bash
python -m app.demo answer RUN_ID request.orbit.asset-approval \
  "Final assets were approved by 17 September."
```

If the assets were not approved, A09/A10 keep the resource conflict open and A08 requests a portfolio allocation. Allocation text alone cannot clear the conflict. Save the confirmed, machine-checkable allocation as `allocation.json`:

```json
{
  "kind": "ALLOCATION",
  "status": "CONFIRMED",
  "action": "MOVE",
  "project_id": "ORBIT",
  "hours": 8,
  "source_window": {"start": "2026-09-21", "end": "2026-09-25"},
  "target_window": {"start": "2026-09-28", "end": "2026-09-28"},
  "target_capacity_hours": 8
}
```

Then submit the explanation and structured facts together:

```bash
python -m app.demo answer RUN_ID request.conflict.allocation \
  "Move eight Orbit hours to the confirmed 28 September capacity." \
  --response-data allocation.json
```

A08 stores the normalized response data in a `CLARIFICATION` runtime artifact linked by request ID; it does not add fields to the frozen Decision Object V1. A09 verifies that the source window matches the constrained window, the target does not overlap it, target capacity covers the moved hours, Orbit's early-work approval prerequisite is satisfied, and Lantern never moves past its regulatory deadline. Missing or unstructured facts remain blocked.

Every Gate result waits for a human. Confirm or override it with a role that has confirmed decision or risk authority:

```bash
python -m app.demo review RUN_ID \
  --actor-role-id role.portfolio-director \
  --action CONFIRM \
  --reason "I checked the evidence and confirm the recommendation."
```

Use `show RUN_ID` to print a summary. It does not print stored source content.

## Human correction and recomputation

A participant correction starts a clean successor run with the same Decision ID and a new Run ID. The new run records `supersedes_run_id`; it does not mutate or hide the prior audit record.

```bash
python -m app.demo recompute RUN_ID --confirm-roles
```

This resets derived evidence, conflicts, readiness, and Gate output, then recomputes them from source inputs and the corrected role confirmations.

## Optional real-model call

Offline mode is deterministic and is marked `DETERMINISTIC` in the run record. To replace a semantic module with a Responses API call, set credentials only in the local process environment and identify the provider and model explicitly.

OpenAI:

```bash
export OPENAI_API_KEY="..."
export NEXUS_MODEL_PROVIDER="openai"
export NEXUS_MODEL="YOUR_AVAILABLE_MODEL_ID"
python -m app.demo --model-agent A03 start --confirm-roles
```

DeepSeek uses its official Responses API endpoint:

```bash
export DEEPSEEK_API_KEY="..."
export NEXUS_MODEL_PROVIDER="deepseek"
export NEXUS_MODEL="deepseek-flash"
python -m app.demo --model-agent A03 start --confirm-roles
```

Do not paste or commit the key. The adapter sends `store: false`, requests the runtime response JSON Schema, records the provider/model/prompt version, and requires the model to return the same response envelope. Model output still passes protocol, section-permission, Decision Object Schema, and semantic validation. Invalid output or timeout follows bounded retry and then returns to human review.

The model and account availability are environment-specific. A real-model run is not claimed until its run record shows `mode: MODEL`, identifies the selected provider and model, and the complete workflow succeeds.

## Limits and failure behavior

- Agent timeout: 20 seconds by default.
- Attempts per call: 2 by default.
- Clarification rounds: 4 by default, enough for the asset and conflict loops.
- Override these bounds with `--max-attempts`, `--timeout-seconds`, and `--max-clarification-rounds` before the subcommand.
- Exhaustion, invalid output, missing handler, timeout, or internal failure enters `FAILED`, records an error, sets `PROCESSING_FAILURE`, and keeps pending human review.
- Thread timeouts return control to the orchestrator; integrations must also configure a transport-level timeout because Python cannot forcibly stop arbitrary in-process code.
- This is local MVP storage. Production use still requires authenticated APIs, encryption/retention policy, and a managed database.

## Seven integration groups

The automated suite covers the Issue #5 groups:

1. asset approval resolves the eight-hour condition and permits a `NO_MEETING` recommendation before human confirmation;
2. an unapproved asset condition keeps the resource conflict open and triggers a second targeted clarification;
3. missing replies remain open and set `MISSING_EVIDENCE`;
4. uncertain required roles set `REQUIRED_ROLE_UNCERTAIN` and force human review;
5. high risk forces human review, while the accepted Decision Object validator keeps the 0.70 threshold boundary;
6. timeout, malformed model/Agent output, retry exhaustion, and clarification exhaustion fail closed;
7. human confirmation, override, and participant correction are recorded, with correction producing a recomputed successor run.

These tests establish deterministic MVP behavior on the synthetic fixture. They do not establish real-company effectiveness or the T-006 KPI results.
