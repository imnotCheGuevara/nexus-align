# T-005 DeepSeek real-model acceptance

Date: 2026-09-16

These records are three independent, clean-state T-005 Demo runs. A05 used the DeepSeek Responses API; the other Agents used the deterministic implementation. Each run stopped for the explicit asset-approval reply, recomputed the downstream result, reached `NO_MEETING`, and completed only after the user explicitly confirmed all three recommendations.

No API key, credential, cookie, or complete prompt is stored in these files. The committed evidence consists of the runtime record, the validated A05 response, and the final Decision Object snapshot for each run.

| Run | Run ID | A05 | Output | Gate | Human review |
| --- | --- | --- | --- | --- | --- |
| 1 | `run.6e99f618ebbb41e185103fead6b1c518` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | `NO_MEETING` | `COMPLETED` |
| 2 | `run.330b88b3434e483ab9dcc435f43ab969` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | `NO_MEETING` | `COMPLETED` |
| 3 | `run.86e872ef66e84ab684c85a139adf18cd` | `MODEL / deepseek / deepseek-flash / SUCCEEDED` | 1 `COGNITIVE_PROFILE`, 4 profiles | `NO_MEETING` | `COMPLETED` |

The model response contract uses the runtime JSON Schema. Agent-specific runtime validation rejects artifact types outside the Agent's responsibility. A05 is additionally instructed to preserve unknown profile attributes, make no personal-trait inference, and return no Decision Object candidate updates.

Pre-acceptance integration attempts were excluded from the table. They failed closed on invalid/truncated model output or an invalid candidate update and produced `FAILED / HUMAN_REVIEW`, which led to the JSON Schema, output-limit, A05 task, and artifact-type enforcement used by the successful runs.
