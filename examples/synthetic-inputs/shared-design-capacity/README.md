# Shared Design Capacity Synthetic Input Package

This package is the T-003 input fixture for Nexus Align's first validation scenario. It contains exactly four separately scoped fictional source materials, each limited to one role's information view.

## Public-use and provenance statement

All names, dates, costs, roles, projects and events in this directory were created as synthetic examples on 2026-09-14. They do not describe a real person, customer, company or incident, and no production or customer data was used. The package is marked `CC0-1.0` in `package.json` so it can be reused in public tests and demonstrations.

Within the scenario, `SIMULATED_FACT` means a statement asserted by a synthetic source. It does not mean the statement was independently verified in the real world. Any derived Decision Object must still distinguish verified facts, assumptions and items to confirm under the V1 contract.

## Materials and information boundaries

| Source | Role view | Included information | Deliberately omitted |
| --- | --- | --- | --- |
| `source.project-orbit.json` | Orbit lead | Launch demand, deadline cost, local use of P0, scheduling flexibility | Lantern's risk details and portfolio authority |
| `source.project-lantern.json` | Lantern risk owner | Regulatory demand, deadline and minimum work block | Orbit's campaign economics and resource capacity |
| `source.capacity-plan.json` | Design resource owner | Confirmed capacity, shortfall, early slot and authority limit | Project priority rationale |
| `source.priority-policy.json` | Portfolio director | Formal P0 meaning, trade-off authority and disclosure rule | Project-specific delivery details |

This separation supports targeted routing: consumers should not broadcast every source to every role.

## Traceability convention

Every source has a stable `source_id`. Each excerpt within a source has a stable `quote_span`. The separate evaluation fixture cites both values for every declared claim and conflict, for example:

```json
{
  "source_id": "src.shared-design-capacity",
  "quote_span": "capacity.shortfall"
}
```

The package intentionally includes:

- a semantic conflict over the term `P0`;
- a real decision conflict because demand exceeds confirmed capacity;
- an asynchronous resolution candidate: move Orbit's flexible eight hours to the earlier open slot;
- a clear human authority boundary: the resource owner confirms capacity, while the portfolio director owns the priority trade-off.

`evaluation/expected-signals.json` is test metadata, not product input or a final decision. Demo code must ingest only `package.json` and the four declared `source.*.json` files. Nexus Align must retain the evidence references and return any final allocation to an authorized human.

## Validation

From the repository root:

```bash
python scripts/validate_synthetic_inputs.py
```

The validator applies `schemas/synthetic-input-package.v1.schema.json`, checks that exactly four declared source files exist, verifies one distinct source per role, rejects unlisted or uncited materials, and resolves every evaluation citation to an existing `source_id` and `quote_span`.
