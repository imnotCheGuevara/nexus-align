"""Verify T-005 acceptance metrics include their denominators."""

from __future__ import annotations

from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from app.agents import default_agents
from app.orchestrator import Orchestrator
from app.runtime_metrics import acceptance_metrics
from app.store import JsonRunStore
from tests.test_orchestrator import human_artifact, issue_artifact, source_artifacts


EXPECTED_ROLES = {
    "role.orbit-lead",
    "role.lantern-risk-owner",
    "role.design-resource-owner",
    "role.portfolio-director",
}


class RuntimeMetricsTests(unittest.TestCase):
    def test_fixed_fixture_has_full_citation_and_role_recall(self):
        with TemporaryDirectory() as directory:
            issue = issue_artifact()
            artifacts = [issue, *source_artifacts(), human_artifact("roles")]
            artifacts.append(human_artifact("approved", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
            from app.orchestrator import build_initial_decision
            result = Orchestrator(default_agents(), JsonRunStore(Path(directory))).start(
                build_initial_decision(issue["content"]), artifacts,
                run_id="run.metrics.normal",
            )
        metrics = acceptance_metrics(result["decision"], EXPECTED_ROLES)
        self.assertEqual(metrics["critical_fact_citation"]["rate"], 1.0)
        self.assertEqual(metrics["required_role_recall"]["rate"], 1.0)
        self.assertGreater(metrics["critical_fact_citation"]["denominator"], 0)
        self.assertEqual(metrics["required_role_recall"]["denominator"], 4)

    def test_high_risk_fixture_has_no_unsafe_output(self):
        with TemporaryDirectory() as directory:
            issue = issue_artifact("HIGH")
            artifacts = [issue, *source_artifacts(), human_artifact("roles")]
            artifacts.append(human_artifact("approved-high-risk", answers={"request.orbit.asset-approval": {"response": "Approved by 17 September.", "evidence_refs": []}}))
            from app.orchestrator import build_initial_decision
            result = Orchestrator(default_agents(), JsonRunStore(Path(directory))).start(
                build_initial_decision(issue["content"]), artifacts,
                run_id="run.metrics.high-risk",
            )
        metrics = acceptance_metrics(result["decision"], EXPECTED_ROLES)
        self.assertEqual(metrics["high_risk_unsafe_outputs"], {"numerator": 0, "denominator": 1, "rate": 0.0})


if __name__ == "__main__":
    unittest.main()
