# Nexus Align Codex Instructions

Scope: entire repository. This is the single persistent Codex runbook. Keep it compact.

## 1. Context budget

- Do not read every project document at startup.
- For each task, read only: the matching `TASKS.md` row, linked GitHub Issue/PR, relevant accepted decision, and latest task-specific handoff.
- Use `rg` and narrow line ranges. Do not load all handoffs, all decisions, PDFs, or generated artifacts unless required.
- Read `README.md` or `docs/HANDOFF.md` only for repository-wide status, architecture, integration/release work, or when targeted sources are insufficient.
- Mutable GitHub facts must be checked live. Treat unmerged PRs and `Proposed` decisions as candidates, not accepted truth.
- If sources conflict, report the conflict; do not silently choose one.

## 2. GitHub bootstrap — once per environment

Expected accounts: Yang `@imnotCheGuevara` (Admin), Wang `@yehouwang-dev` (Write), He `@evelyn00556` (Write). Recheck only when access is relevant or fails.

For a new machine/environment, authentication failure, or requested remote action, verify:

```bash
gh auth status -h github.com
git remote get-url origin
git ls-remote origin HEAD
git fetch --prune origin
```

Expected repository: `imnotCheGuevara/nexus-align`. Never expose tokens, passwords, private keys, or full authentication logs.

Local Git credentials and Codex Cloud GitHub authorization are separate. In Cloud, the user must personally connect GitHub, authorize this repository, create/select its environment, and complete Passkey/2FA prompts. Do not claim connection success until Codex can read `README.md` and `AGENTS.md` from the selected repository. Do not repeat these checks on every task after the environment is verified unless access changes or fails.

Optional GitHub review uses `@codex review`; it supplements but never replaces CI, branch protection, or human approval.

## 3. Per-task startup

1. Run `git status --short --branch`; preserve all unrelated or user-owned changes.
2. Bind work to one GitHub Issue or `TASKS.md` item and extract its acceptance criteria.
3. Load only the task-specific sources defined in section 1.
4. Confirm dependencies, allowed files, excluded scope, and verification commands before editing.
5. Never develop or push directly on `main`. Use `feat/<name>-<topic>`, `fix/<name>-<topic>`, `docs/<name>-<topic>`, or `chore/<name>-<topic>` from current `main`.
6. One person keeps at most one primary `IN PROGRESS` task.

## 4. Product invariants

- Nexus Align prepares decisions before meetings; it is not a generic recorder, transcript, or meeting-summary tool.
- Agent output is advisory. Humans retain authority, responsibility, confirmation, override, and final decisions.
- Separate verified facts, assumptions, and open items. Critical facts require traceable evidence.
- Never treat silence as consent or missing evidence as consensus.
- High risk, low confidence, unclear authority, or uncertain required roles must keep a human-review path.
- Route information only to relevant roles; minimize disclosure.
- Do not silently change the product boundary, 12-Agent split, Decision Object contract, or human authority. Record a `Proposed` decision first.
- Do not invent a competing schema while T-002 or its successor contract is unresolved.
- Never commit secrets, credentials, real personal/customer data, or restricted material.

## 5. Implementation

- Make the smallest task-complete change; no opportunistic refactors.
- Modify only files required by the task and preserve teammates' work.
- Frontend must not hard-code Agent conclusions or KPI claims. Backend must not create private synonym fields outside the accepted contract.
- Agent failures must be explicit; never convert failure or uncertainty into a confident recommendation.
- External GitHub mutations—assignment, comments, review, push, PR creation, merge, issue closure, permissions—require explicit user authorization for that action.

## 6. Verification

Run checks proportional to the change. Minimum repository checks:

```bash
python3 scripts/check_repo.py
python3 -m compileall -q scripts work
git diff --check
git status --short
```

- Python change: run relevant tests and `compileall`.
- Schema/example change: run schema, semantic, and example validation.
- App change: run relevant lint, tests, build, and minimal launch/health check.
- PDF generator change: regenerate, render every page, and inspect cropping, overlap, glyphs, and page numbers.
- Report only checks actually run in the current task.

## 7. Decisions, handoff, and PR

- Major product/technical changes go in `docs/decisions/`; chat is not the source of record.
- On completion or pause, add `docs/handoffs/YYYY-MM-DD-name-task.md` with goal, completed work, files, run steps, verification, unfinished items, risks, and next action.
- Only the project lead updates global `docs/HANDOFF.md` unless explicitly assigned.
- Before commit: inspect diff, run `git diff --check`, and confirm no unrelated or sensitive content.
- PR must include Issue/task, scope and exclusions, actual verification, risks, and handoff path.
- At least one other human reviews before merge. Never self-merge without explicit project-lead instruction.
- Resolve conflicts by understanding both sides; never discard teammates' work with overwrite commands.

## 8. Code review rules

- Prioritize contract violations, unsafe human-gate bypasses, untraceable facts, silent failures, data exposure, and missing tests.
- Distinguish actionable defects from candidate design disagreements.
- Review guidance does not waive deterministic checks or human approval.

## 9. Final response

Concise sections: result; verification commands/results; important files; unresolved risks; GitHub actions still requiring a human.
