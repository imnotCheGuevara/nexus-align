# Nexus Align Codex Instructions

Scope: entire repository. This is the only persistent Codex runbook; keep it compact.

## 1. Sources and context

- GitHub Issues and Pull Requests are the only source for mutable task status, assignee, review, and CI state.
- `TASKS.md` is a stable roadmap: task ID, Issue, dependency, and acceptance artifact only.
- A decision is `Proposed` until its linked PR passes required checks, receives human approval, and is merged. Merge makes it `Accepted`; do not open a status-only follow-up PR.
- Handoffs are historical snapshots, not current status. Read one only when it matches the task and is needed to resume paused, transferred, integration, or release work.
- For each task, load only the matching Issue/PR, `TASKS.md` row, relevant accepted decision, and necessary code. Use `rg` and narrow ranges.
- Do not load all handoffs, decisions, PDFs, generated artifacts, README, or global handoff by default. If sources conflict, report the conflict.

## 2. GitHub bootstrap — once per environment

Expected repository: `imnotCheGuevara/nexus-align`. Expected accounts: Yang `@imnotCheGuevara`, Wang `@yehouwang-dev`, He `@evelyn00556`.

For a new environment, authentication failure, or requested remote action, verify:

```bash
gh auth status -h github.com
git remote get-url origin
git ls-remote origin HEAD
git fetch --prune origin
```

Never expose credentials or full authentication logs. Local Git credentials and Codex Cloud GitHub authorization are separate. In Cloud, the user must personally authorize the repository and complete Passkey/2FA. After access works, do not repeat bootstrap checks unless access changes or fails.

## 3. Per-task startup

1. Run `git status --short --branch`; preserve unrelated and user-owned changes.
2. Bind the work to one GitHub Issue and extract scope, exclusions, dependencies, and acceptance criteria.
3. Start a task branch from current `main`; never develop or push directly on `main`.
4. Load only task-specific sources defined in section 1.
5. One person keeps at most one primary in-progress task.

## 4. Product invariants

- Nexus Align prepares decisions before meetings; it is not a recorder, transcript, or generic meeting-summary tool.
- Agents advise and manage information flow. Humans retain authority, responsibility, override, and final decisions.
- Separate verified facts, assumptions, and open items; critical facts require traceable evidence.
- Silence is not consent, and missing evidence is not consensus.
- High risk, low confidence, unclear authority, uncertain required roles, or processing failure must keep a human-review path.
- Route information only to relevant roles and minimize disclosure.
- Do not silently change the accepted product boundary, Decision Object contract, 12-Agent split, or human authority. Propose a decision first.
- Never commit secrets, credentials, real personal/customer data, or restricted material.

## 5. Implementation and verification

- Make the smallest task-complete change; no opportunistic refactors. Preserve teammates' work.
- Frontend must not hard-code Agent conclusions or KPI claims. Backend must not invent fields outside the accepted contract.
- Agent failure and uncertainty must remain explicit.
- Run checks proportional to the change. Always run `python3 scripts/check_repo.py`, relevant tests, `git diff --check`, and `git status --short`.
- Python change: run relevant tests and `python3 -m compileall -q scripts tests work`.
- Schema/example change: run schema, semantic, example, and boundary validation.
- PDF generator change: regenerate, render every page, and inspect cropping, overlap, glyphs, and page numbers.
- Report only checks actually run.

## 6. PR, decision, and handoff lifecycle

- Use one Issue and one focused PR. Put `Closes #<issue>` in the PR so merge closes the Issue.
- The PR records scope, exclusions, actual verification, risks, and any exceptional handoff.
- At least one other human reviews the latest commit before merge. CI and optional `@codex review` do not replace human approval.
- Never self-merge without explicit project-lead instruction. Resolve conflicts by understanding both sides; never overwrite teammates' work.
- Do not create a PR only to change `REVIEW` to `DONE` or `Proposed` to `Accepted`; merged PR and closed Issue are the status evidence.
- Create `docs/handoffs/YYYY-MM-DD-name-task.md` only for paused work, ownership transfer, complex integration, or release. Completed routine work stays in the PR.
- External GitHub mutations—assignment, comments, review, push, PR creation, merge, issue closure, permissions—require explicit user authorization for that action.

## 7. Final response

Concise sections: result; checks/results; important files; unresolved risks; GitHub actions still requiring a human.
