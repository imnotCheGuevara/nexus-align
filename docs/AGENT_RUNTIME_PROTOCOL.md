# T-005 Agent Runtime Protocol V1

Status: Proposed in the T-005 implementation PR. This document does not change the accepted Decision Object V1 contract or human authority.

## Purpose and boundary

All A01–A12 modules use one transport contract, even when deterministic code and model-backed modules use different implementations. The protocol defines request, response, failure, evidence, and run-record envelopes. It does not require twelve processes, select a model provider, or define the orchestrator and storage implementation.

The machine-readable contract is `schemas/agent-runtime.v1.schema.json`. Every document sets `protocol_version` to `1.0.0` and declares one of three `document_type` values:

- `AGENT_REQUEST`: immutable input for one Agent attempt.
- `AGENT_RESPONSE`: structured result for that exact request.
- `RUN_RECORD`: audit summary for one end-to-end run.

## Identity and correlation

An exchange is identified by `run_id`, `call_id`, `agent_id`, `attempt`, and `decision_ref`. A response must repeat those fields unchanged and set `parent_message_id` to the request's `message_id`. The orchestrator rejects a mismatch before using any output.

`decision_ref` points to an already stored and validated Decision Object snapshot using `decision_id`, Decision Object `schema_version`, and `snapshot_id`. The envelope does not duplicate the full Decision Object. The orchestrator loads the referenced snapshot and validates it against `schemas/decision-object.v1.schema.json`.

## Inputs and outputs

Requests contain only the `input_artifacts` needed by the target Agent. Each artifact has a stable ID, a declared type, structured content, and optional `source_id + quote_span` evidence references. A06 routing must minimize these artifacts per role; an Agent must not receive the entire source package by default.

Responses use one of three statuses:

- `SUCCEEDED`: the Agent produced a valid result.
- `NEEDS_INPUT`: required evidence, reply, role, or authority information is missing. Silence stays unresolved.
- `FAILED`: processing stopped with a structured error. Failed responses cannot contain Decision Object updates.

Agent-specific payloads preserve a typed boundary between extraction and decision rules. A03 writes normalized `resource_facts` into the issue graph with evidence references. A08 writes typed response data into its `CLARIFICATION` runtime artifact, keyed by request ID; the frozen Decision Object V1 request remains unchanged. A09 consumes those artifacts for arithmetic, date-window, capacity, prerequisite, and hard-deadline checks. It does not treat free-form allocation text as proof that a conflict is resolved. Unknown or incomplete facts remain blocking.

## Decision Object adaptation

Agents never write stored Decision Objects directly. A response may propose `candidate_updates` only for these sections:

| Agent | Allowed candidate sections or artifact-only result |
| --- | --- |
| A01 Context Intake | `issue`, `evidence_gaps` |
| A02 Evidence Retrieval | `evidence_items`, `evidence_gaps` |
| A03 Issue Decomposition | `issue`, `requests`; issue graph with resource facts |
| A04 Stakeholder Mapping | `roles` |
| A05 Cognitive Profile | cognitive-profile artifact only |
| A06 Relevance Routing | `requests`; routing-plan artifact |
| A07 Cognitive Translation | role-packet artifact only |
| A08 Clarification | `requests`, `evidence_gaps`; typed response data in clarification artifact |
| A09 Conflict Detection | `conflicts`; deterministic checks over structured facts |
| A10 Conflict Classification | `conflicts` |
| A11 Consensus Readiness | `readiness` |
| A12 Meeting Gatekeeper | `meeting_gate` |

The orchestrator checks this Agent-to-section table, applies candidates to a copy, derives workflow flags and transitions, and runs the existing Schema and semantic validator. Only a valid new snapshot may be stored and passed downstream. The orchestrator owns `meta`, `workflow`, and `errors`; only a human action may change `human_review`. `meeting_gate.is_final_decision` remains false.

## Errors and retries

Errors have a stable `code`, a category, a safe human-readable message, and `retryable`. Categories distinguish invalid input, model timeout, invalid output, dependency failure, retry exhaustion, and internal failure. Messages must not contain secrets, raw credentials, private prompts, or full source documents.

The response reports whether a single failure is retryable. `OrchestratorConfig` sets the attempt, timeout, and clarification limits. Exhaustion produces `RETRY_EXHAUSTED`, records a processing failure, and returns control to a human.

The semantic adapter retries transient transport/timeouts, malformed provider envelopes or JSON/Schema, and explicitly classified `ModelCandidateError` failures (source manifest, citation, identity coverage, extracted calendar date, or omitted reply interpretation). This does not make arbitrary ValueError/KeyError exceptions retryable. Budget denial, authentication failure, actual input errors and safety violations (authority, disclosure, fabricated human replies, numeric witness checks) remain terminal. Every candidate is validated afresh; failed candidates produce no updates or output artifacts. The web demo permits two attempts with a 0.5-second initial delay; every paid attempt must independently reserve budget, and uncertain reservations are retained.

## Run record

One `RUN_RECORD` belongs to one `decision_id` and records calls in execution order. Each call records its Agent, attempt, deterministic/model/mock/replay mode, model identity when applicable, status, message IDs, artifact IDs, timestamps, duration, and error. Mock and replay are explicit and cannot be presented as real-model acceptance runs.

Storage keeps an ordered artifact ID index separately from the frozen envelopes. Both JSON and PostgreSQL readers preserve that order through resume, recompute and recovery; repeated saves of an ID do not move it. Legacy stores reconstruct first appearance from persisted call history and reject ambiguous human-input ordering instead of guessing from filenames.

The run record intentionally stores references and operational metadata rather than credentials or complete prompts. Decision Object snapshots and artifacts are stored separately and linked by stable IDs. Future storage must enforce access control and retention on those records.

When a human corrects an input after a Gate result, the implementation starts a clean successor run and records `supersedes_run_id`. This keeps the old audit record intact while recalculating all downstream output.

## Versioning

Breaking field or semantic changes increment the protocol major version. Backward-compatible additions increment the minor version. Wording-only corrections increment the patch version. A runtime must reject unsupported versions instead of guessing.

## Validation entry point

`app.runtime_contract.validate_runtime_document()` validates any envelope. `validate_exchange()` additionally rejects request/response correlation mismatches. Examples under `examples/agent-runtime/` cover a successful evidence response, an explicit failure, and a run record.
