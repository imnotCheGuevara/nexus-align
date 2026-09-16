# T-005 DeepSeek real-model acceptance

Date: 2026-09-16

These records are three independent, clean-state T-005 Demo runs. A05 used the DeepSeek Responses API; the other Agents used the deterministic implementation. Each run stopped for the explicit asset-approval reply, recomputed the downstream result, reached `NO_MEETING`, and completed only after the user explicitly confirmed all three recommendations.

No API key, credential, cookie, or complete prompt is stored in these files. The committed evidence consists of the runtime record, the validated A05 response, and the final Decision Object snapshot for each run.

| Run | Run ID | A05 | Output | Downstream use | Gate | Human review |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | `run.5f785557ed074ff08419a96e6c4e79cb` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | A07 input and role packets | `NO_MEETING` | `COMPLETED` |
| 2 | `run.7740b14541464e3794fe3a9c9c7332dd` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | A07 input and role packets | `NO_MEETING` | `COMPLETED` |
| 3 | `run.6b0fa1201a2e4ffeaa75838557648059` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | A07 input and role packets | `NO_MEETING` | `COMPLETED` |

The model response contract uses the runtime JSON Schema. The A05 schema permits exactly one `COGNITIVE_PROFILE`, requires four known/unknown profile fields without inferences, and forbids Decision Object candidate updates. Agent-specific runtime validation rejects artifact types outside the Agent's responsibility. A07 declares `COGNITIVE_PROFILE` as required input and copies the applicable profile into each role packet, so the run record shows actual model-result transfer rather than an isolated model call.

Pre-acceptance integration attempts were excluded from the table. They failed closed on invalid/truncated model output, an invalid candidate update, or a semantically incorrect artifact type and produced `FAILED / HUMAN_REVIEW`. Those attempts led to the JSON Schema, output-limit, A05 task, artifact-type, and A05-to-A07 enforcement used by the successful runs.
