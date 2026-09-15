"""Regression tests for the T-003 synthetic input package."""

from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path
import shutil
import sys
from tempfile import TemporaryDirectory
from typing import Any, Callable
import unittest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from validate_synthetic_inputs import DEFAULT_PACKAGE, load_json, validate_package  # noqa: E402


PACKAGE_DIR = DEFAULT_PACKAGE.parent
EVALUATION_RELATIVE_PATH = Path("evaluation") / "expected-signals.json"


class SyntheticInputPackageTests(unittest.TestCase):
    def test_package_is_valid(self) -> None:
        self.assertEqual(validate_package(DEFAULT_PACKAGE), [])

    def test_unknown_quote_span_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            EVALUATION_RELATIVE_PATH,
            lambda value: value["traceable_claims"][0]["citations"][0].update(
                quote_span="missing.span"
            ),
        )
        self.assertTrue(any("unknown quote_span" in error for error in errors))

    def test_missing_quote_span_is_rejected(self) -> None:
        errors = self._errors_with_lantern_span(lambda excerpt: excerpt.pop("quote_span"))
        self.assertTrue(any("quote_span" in error and "required" in error for error in errors))

    def test_empty_quote_span_is_rejected(self) -> None:
        errors = self._errors_with_lantern_span(
            lambda excerpt: excerpt.update(quote_span="")
        )
        self.assertTrue(
            any("quote_span" in error and "does not match" in error for error in errors)
        )

    def test_whitespace_quote_span_is_rejected(self) -> None:
        errors = self._errors_with_lantern_span(
            lambda excerpt: excerpt.update(quote_span="   ")
        )
        self.assertTrue(
            any("quote_span" in error and "does not match" in error for error in errors)
        )

    def test_duplicate_quote_span_is_rejected(self) -> None:
        errors = self._errors_with_lantern_span(
            lambda excerpt: excerpt.update(quote_span="lantern.request")
        )
        self.assertEqual(
            errors,
            ["sources[1]: duplicate quote_span values ['lantern.request']"],
        )

    def test_non_string_excerpt_text_is_rejected_without_crashing(self) -> None:
        errors = self._errors_with_lantern_span(
            lambda excerpt: excerpt.update(text=None)
        )
        self.assertTrue(any("text" in error and "string" in error for error in errors))

    def test_blank_source_id_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            Path("source.project-lantern.json"),
            lambda value: value.update(source_id=""),
        )
        self.assertTrue(
            any("source_id" in error and "does not match" in error for error in errors)
        )

    def test_duplicate_role_id_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            Path("package.json"),
            lambda value: value["roles"][1].update(
                role_id=value["roles"][0]["role_id"]
            ),
        )
        self.assertTrue(any("duplicate role_id" in error for error in errors))

    def test_duplicate_role_view_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            Path("package.json"),
            lambda value: value["roles"][1].update(view=value["roles"][0]["view"]),
        )
        self.assertTrue(any("distinct information view" in error for error in errors))

    def test_non_synthetic_material_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            Path("source.project-lantern.json"),
            lambda value: value.update(synthetic=False),
        )
        self.assertTrue(any("synthetic" in error and "True" in error for error in errors))

    def test_public_use_must_be_allowed(self) -> None:
        errors = self._errors_after_json_change(
            Path("package.json"),
            lambda value: value["public_use"].update(allowed=False),
        )
        self.assertTrue(any("allowed" in error and "True" in error for error in errors))

    def test_missing_source_file_is_rejected(self) -> None:
        def remove_source(package_dir: Path) -> None:
            (package_dir / "source.project-lantern.json").unlink()

        errors = self._errors_after_file_change(remove_source)
        self.assertTrue(any("declared files are missing" in error for error in errors))

    def test_unlisted_source_file_is_rejected(self) -> None:
        def add_source(package_dir: Path) -> None:
            shutil.copyfile(
                package_dir / "source.project-lantern.json",
                package_dir / "source.extra.json",
            )

        errors = self._errors_after_file_change(add_source)
        self.assertTrue(any("unlisted source files" in error for error in errors))

    def test_every_source_must_be_cited(self) -> None:
        def remove_policy_citations(value: dict[str, Any]) -> None:
            for item in value["traceable_claims"] + value["expected_conflicts"]:
                item["citations"] = [
                    citation
                    for citation in item["citations"]
                    if citation["source_id"] != "src.portfolio-priority-policy"
                ]

        errors = self._errors_after_json_change(
            EVALUATION_RELATIVE_PATH, remove_policy_citations
        )
        self.assertTrue(any("materials without citations" in error for error in errors))

    def test_package_declares_required_conflict_types(self) -> None:
        evaluation = load_json(PACKAGE_DIR / EVALUATION_RELATIVE_PATH)
        types = {item["type"] for item in evaluation["expected_conflicts"]}
        self.assertIn("SEMANTIC", types)
        self.assertIn("RESOURCE", types)

    def test_missing_semantic_conflict_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            EVALUATION_RELATIVE_PATH,
            lambda value: value["expected_conflicts"][0].update(type="RESOURCE"),
        )
        self.assertTrue(any("semantic conflict is required" in error for error in errors))

    def test_missing_decision_conflict_is_rejected(self) -> None:
        errors = self._errors_after_json_change(
            EVALUATION_RELATIVE_PATH,
            lambda value: value["expected_conflicts"][1].update(type="SEMANTIC"),
        )
        self.assertTrue(any("decision conflict is required" in error for error in errors))

    def _errors_with_lantern_span(
        self, mutation: Callable[[dict[str, Any]], Any]
    ) -> list[str]:
        return self._errors_after_json_change(
            Path("source.project-lantern.json"),
            lambda value: mutation(value["excerpts"][-1]),
        )

    def _errors_after_json_change(
        self, relative_path: Path, mutation: Callable[[dict[str, Any]], Any]
    ) -> list[str]:
        def change(package_dir: Path) -> None:
            path = package_dir / relative_path
            value = deepcopy(load_json(path))
            mutation(value)
            path.write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")

        return self._errors_after_file_change(change)

    def _errors_after_file_change(
        self, mutation: Callable[[Path], Any]
    ) -> list[str]:
        with TemporaryDirectory() as directory:
            package_dir = Path(directory) / "shared-design-capacity"
            shutil.copytree(PACKAGE_DIR, package_dir)
            mutation(package_dir)
            return validate_package(package_dir / "package.json")


if __name__ == "__main__":
    unittest.main()
