#!/usr/bin/env python3
"""Run lightweight repository checks without changing files."""

from pathlib import Path
import sys


ROOT = Path(__file__).resolve().parents[1]

REQUIRED_FILES = (
    ".env.example",
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "TASKS.md",
    "docs/HANDOFF.md",
    "docs/handoffs/TEMPLATE.md",
    "docs/decisions/000-template.md",
    ".github/PULL_REQUEST_TEMPLATE.md",
    ".github/workflows/repository-check.yml",
    "app/__init__.py",
    "app/__main__.py",
)

HANDOFF_SECTIONS = (
    "## 任务目标",
    "## 已完成",
    "## 主要文件",
    "## 运行方法",
    "## 验证结果",
    "## 未完成与已知问题",
    "## 风险与待确认项",
    "## 下一步",
)

MACHINE_PATH_MARKER = "/" + "Users" + "/"
TOKEN_MARKER = "gh" + "o_"


def main() -> int:
    errors: list[str] = []

    for relative_path in REQUIRED_FILES:
        path = ROOT / relative_path
        if not path.is_file():
            errors.append(f"missing required file: {relative_path}")
        elif path.stat().st_size == 0:
            errors.append(f"required file is empty: {relative_path}")

    template_path = ROOT / "docs/handoffs/TEMPLATE.md"
    if template_path.is_file():
        template = template_path.read_text(encoding="utf-8")
        for heading in HANDOFF_SECTIONS:
            if heading not in template:
                errors.append(f"handoff template missing section: {heading}")

    tracked_candidates = (
        list(ROOT.glob("*.md"))
        + list((ROOT / "docs").rglob("*.md"))
        + list((ROOT / "scripts").rglob("*.py"))
        + list((ROOT / "work").rglob("*.py"))
    )
    for path in tracked_candidates:
        text = path.read_text(encoding="utf-8")
        if MACHINE_PATH_MARKER in text or TOKEN_MARKER in text:
            errors.append(f"possible machine-specific path or token in: {path.relative_to(ROOT)}")

    if errors:
        print("Repository checks failed:")
        for error in errors:
            print(f"- {error}")
        return 1

    print(f"Repository checks passed ({len(REQUIRED_FILES)} required files).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
