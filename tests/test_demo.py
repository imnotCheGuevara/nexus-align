"""Tests for the T-005 CLI input boundary."""

from __future__ import annotations

import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.agents import default_agents
from app.demo import DEFAULT_PACKAGE, load_demo_inputs
from app.orchestrator import Orchestrator
from app.store import JsonRunStore


class DemoInputTests(unittest.TestCase):
    def test_merged_t003_package_reaches_targeted_clarification(self):
        with TemporaryDirectory() as directory:
            decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
            result = Orchestrator(
                default_agents(), JsonRunStore(Path(directory))
            ).start(
                decision,
                artifacts,
                plan=[f"A{index:02d}" for index in range(1, 9)],
                run_id="run.real-t003.input",
            )
        self.assertEqual(result["run_record"]["status"], "WAITING_FOR_INPUT")
        self.assertEqual(
            result["decision"]["requests"][0]["request_id"],
            "request.orbit.asset-approval",
        )
        self.assertEqual(len(result["decision"]["evidence_items"]), 16)

    def test_loader_reads_raw_sources_and_ignores_expected_answers(self):
        with TemporaryDirectory() as directory:
            root = Path(directory)
            package = {
                "title": "Synthetic decision",
                "scenario": "Two projects share one resource.",
                "decision_needed": "Choose an allocation.",
                "desired_by": "2026-09-17T09:00:00Z",
                "sources": [{"source_id": "src.one", "path": "source.one.json"}],
            }
            source = {
                "source_id": "src.one",
                "provided_by_role_id": "role.portfolio-director",
                "excerpts": [{"quote_span": "one.fact", "text": "A traceable fact."}],
            }
            (root / "package.json").write_text(json.dumps(package), encoding="utf-8")
            (root / "source.one.json").write_text(json.dumps(source), encoding="utf-8")
            evaluation = root / "evaluation"
            evaluation.mkdir()
            (evaluation / "expected-signals.json").write_text("not valid json", encoding="utf-8")

            decision, artifacts = load_demo_inputs(root / "package.json", True)

            self.assertEqual(decision["meta"]["decision_id"], "decision.shared-design-capacity")
            source_artifact = next(item for item in artifacts if item["artifact_type"] == "SOURCE_MATERIAL")
            self.assertEqual(
                source_artifact["evidence_refs"],
                [{"source_id": "src.one", "quote_span": "one.fact"}],
            )


if __name__ == "__main__":
    unittest.main()
