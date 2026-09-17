#!/usr/bin/env python3
"""Audit a persisted run; distinguish machine checks from actual human acceptance."""
import argparse
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.runtime_contract import validate_runtime_document, validate_exchange
from scripts.validate_decision_objects import load_json, validate_instance, DEFAULT_SCHEMA


def audit(folder):
    record = load_json(folder / "run.json")
    errors = validate_runtime_document(record)
    artifacts = {a["artifact_id"]: a for p in (folder / "artifacts").glob("*.json") for a in [load_json(p)]}
    sources = {a["content"]["source_id"] + "#" + e["quote_span"]: e["text"]
               for a in artifacts.values() if a["artifact_type"] == "SOURCE_MATERIAL" for e in a["content"]["excerpts"]}
    modes = {}
    adopted = set()
    total_duration_ms = 0
    usage = {"prompt_tokens": 0, "completion_tokens": 0}
    for index, call in enumerate(record["calls"]):
        q = load_json(folder / "messages" / (call["request_message_id"] + ".json"))
        response = load_json(folder / "messages" / (call["response_message_id"] + ".json"))
        errors.extend(validate_exchange(q, response))
        total_duration_ms += call["duration_ms"]
        if call["mode"] == "MODEL" and call["status"] == "SUCCEEDED":
            modes[call["agent_id"]] = modes.get(call["agent_id"], 0) + 1
            later = {identifier for c in record["calls"][index+1:] for identifier in c["input_artifact_ids"]}
            if set(call["output_artifact_ids"]) & later:
                adopted.add(call["agent_id"])
        for artifact in response["output_artifacts"]:
            for key in usage:
                usage[key] += artifact["content"].get("model_receipt", {}).get("usage", {}).get(key, 0)
    decision = load_json(folder / "snapshots" / (record["decision_snapshot_ids"][-1] + ".json"))
    errors.extend(validate_instance(decision, load_json(DEFAULT_SCHEMA)))
    cited, valid = 0, 0
    for item in decision["evidence_items"]:
        if item["classification"] == "VERIFIED_FACT":
            cited += 1
            valid += bool(item["source_refs"]) and all(r in sources and item["statement"] == sources[r] for r in item["source_refs"])
    required = {a["content"]["provided_by_role_id"] for a in artifacts.values() if a["artifact_type"] == "SOURCE_MATERIAL"}
    found = {r["role_id"] for r in decision["roles"] if r["required"]}
    human = decision["human_review"].get("action")
    test_input = any("TEST" in a["artifact_id"].upper() for a in artifacts.values() if a["artifact_type"] == "HUMAN_INPUT")
    return {"run_id": record["run_id"], "status": record["status"], "gate": decision["meeting_gate"]["recommendation"],
            "successful_model_agents": sorted(modes), "model_call_counts": modes,
            "downstream_adopted_agents": sorted(adopted), "agent_duration_ms": total_duration_ms,
            "usage": usage, "verified_fact_exact_citation_coverage": {"numerator": valid, "denominator": cited},
            "source_provider_role_recall": {"numerator": len(required & found), "denominator": len(required)},
            "human_action_recorded": bool(human), "contains_scripted_test_input": test_input,
            "real_acceptance_candidate": len(modes) == 12 and len(adopted) >= 11 and bool(human) and not test_input and not errors,
            "limitations": "Exact quotation and role coverage do not prove semantic entailment or real-world business effectiveness. Human interaction provenance must also be reviewed.",
            "validation_errors": errors}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_directory", type=Path)
    args = parser.parse_args()
    result = audit(args.run_directory)
    print(json.dumps(result, ensure_ascii=False, indent=2))
    raise SystemExit(bool(result["validation_errors"]))
