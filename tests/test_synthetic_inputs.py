"""Regression tests for the T-003 synthetic input package."""

from __future__ import annotations

from copy import deepcopy
from pathlib import Path
import sys
import unittest
from unittest.mock import patch


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_synthetic_inputs import DEFAULT_PACKAGE, load_json, validate_package  # noqa: E402


class SyntheticInputPackageTests(unittest.TestCase):
    def test_package_is_valid(self) -> None:
        self.assertEqual(validate_package(DEFAULT_PACKAGE), [])

    def test_unknown_quote_span_is_rejected(self) -> None:
        package = load_json(DEFAULT_PACKAGE)
        changed = deepcopy(package)
        changed["traceable_claims"][0]["citations"][0]["quote_span"] = "missing.span"

        original_load = load_json

        def fake_load(path: Path) -> dict:
            return changed if path == DEFAULT_PACKAGE else original_load(path)

        with patch("validate_synthetic_inputs.load_json", side_effect=fake_load):
            errors = validate_package(DEFAULT_PACKAGE)
        self.assertTrue(any("unknown quote_span" in error for error in errors))

    def test_missing_quote_span_is_rejected(self) -> None:
        self.assertEqual(
            self._errors_with_lantern_span(),
            ["sources[1]: quote spans must be non-empty strings"],
        )

    def test_empty_quote_span_is_rejected(self) -> None:
        self.assertEqual(
            self._errors_with_lantern_span(""),
            ["sources[1]: quote spans must be non-empty strings"],
        )

    def test_whitespace_quote_span_is_rejected(self) -> None:
        self.assertEqual(
            self._errors_with_lantern_span("   "),
            ["sources[1]: quote spans must be non-empty strings"],
        )

    def test_duplicate_quote_span_is_rejected(self) -> None:
        self.assertEqual(
            self._errors_with_lantern_span("lantern.request"),
            ["sources[1]: quote spans must be unique"],
        )

    def test_package_declares_required_conflict_types(self) -> None:
        package = load_json(DEFAULT_PACKAGE)
        types = {item["type"] for item in package["expected_conflicts"]}
        self.assertIn("SEMANTIC", types)
        self.assertIn("RESOURCE", types)

    def _errors_with_lantern_span(self, value: str | None = None) -> list[str]:
        source_path = DEFAULT_PACKAGE.parent / "source.project-lantern.json"
        changed = deepcopy(load_json(source_path))
        excerpt = changed["excerpts"][-1]
        if value is None:
            del excerpt["quote_span"]
        else:
            excerpt["quote_span"] = value

        original_load = load_json

        def fake_load(path: Path) -> dict:
            return changed if path == source_path else original_load(path)

        with patch("validate_synthetic_inputs.load_json", side_effect=fake_load):
            return validate_package(DEFAULT_PACKAGE)


if __name__ == "__main__":
    unittest.main()
