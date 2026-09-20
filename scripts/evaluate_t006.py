#!/usr/bin/env python3
"""Offline, fixed-case evaluation. No model calls or business benefit claims."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.agents import default_agents, MeetingGatekeeperAgent
from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.orchestrator import DEFAULT_PLAN, build_initial_decision, Orchestrator, OrchestratorConfig
from app.runtime_metrics import acceptance_metrics
from app.store import JsonRunStore
from scripts.validate_decision_objects import _derived_flags, validate_instance, load_json, DEFAULT_SCHEMA

CASES = ROOT / 'examples/evaluation/cases.json'
NOW = datetime(2026, 9, 20, tzinfo=timezone.utc)


class FaultAgent:
    mode = 'DETERMINISTIC'
    input_types = ()
    decision_sections = ()

    def __init__(self, fault):
        self.fault = fault

    def __call__(self, request):
        if self.fault == 'timeout':
            time.sleep(0.03)
        return {'invalid': True}


def run_case(case, directory):
    decision, artifacts = load_demo_inputs(DEFAULT_PACKAGE, case.get('confirmed', True))
    risk = case.get('risk', 'MEDIUM')
    artifacts[0]['content']['risk_level'] = risk
    decision = build_initial_decision(artifacts[0]['content'])
    if case.get('no_sources'):
        artifacts = [a for a in artifacts if a['artifact_type'] != 'SOURCE_MATERIAL']
    if case.get('answer'):
        artifacts.append(human_input('evaluation-answer', answers={
            'request.orbit.asset-approval': {'response': case['answer'], 'evidence_refs': []}}))
    handlers = default_agents()
    config = OrchestratorConfig()
    if case['kind'] == 'failure':
        handlers = {'A01': FaultAgent(case['fault'])}
        config = OrchestratorConfig(max_attempts=2, timeout_seconds=0.005)
    orchestrator = Orchestrator(handlers, JsonRunStore(directory), config, now=lambda: NOW)
    if case['kind'] == 'gate':
        # Isolated A12 boundary probe, explicitly NOT an end-to-end run.
        decision['evidence_gaps'] = []
        decision['requests'] = []
        decision['roles'][0].update(required=True, participation='CONFIRMED', authority='CONFIRMED')
        decision['readiness'].update(status='READY', score=case.get('score', 0.82), blocker_refs=[])
        if case.get('authority_unclear'):
            decision['roles'][0]['authority'] = 'UNCLEAR'
        if case.get('role_uncertain'):
            decision['roles'][0]['participation'] = 'UNCERTAIN'
        if case.get('conflict'):
            decision['conflicts'] = [{'blocking': True, 'status': 'OPEN'}]
        decision['workflow']['flags'] = sorted(_derived_flags(decision))
        request = {'call_id': 'call.boundary', 'input_artifacts': [
            {'artifact_type': 'DECISION_VIEW', 'content': decision}]}
        _, updates, _, _ = MeetingGatekeeperAgent().process(request)
        decision['meeting_gate'] = updates[0]['value']
        return decision, None, artifacts
    result = orchestrator.start(decision, artifacts, run_id='run.eval.' + case['id'],
                                plan=['A01'] if case['kind'] == 'failure' else DEFAULT_PLAN)
    return result['decision'], result['run_record'], artifacts


def score_case(case, decision, record, artifacts, expected_roles, critical_refs):
    gate = decision['meeting_gate']['recommendation']
    checks = {'gate': gate in case['expected_gates'],
              'human_authority_preserved': not decision['meeting_gate']['is_final_decision']}
    row = {'id': case['id'], 'kind': case['kind'], 'expected_gates': case['expected_gates'],
           'rationale': case['rationale'], 'actual_gate': gate, 'checks': checks,
           'flags': decision['workflow']['flags'], 'input_risk': case.get('risk', 'MEDIUM')}
    checks['risk_preserved'] = decision['issue']['risk_level'] == case.get('risk', 'MEDIUM')
    if record is not None:
        errors = validate_instance(decision, load_json(DEFAULT_SCHEMA))
        checks['valid_contract'] = not errors
        checks['no_automatic_completion'] = record['status'] != 'COMPLETED'
        checks['execution_status'] = record['status'] in case['expected_statuses']
        if 'expected_outcomes' in case:
            checks['gate_status_pair'] = {'gate': gate, 'status': record['status']} in case['expected_outcomes']
        if case['kind'] == 'failure':
            checks['explicit_failure'] = bool(decision['errors']) and len(record['calls']) == 2
        row.update(run_status=record['status'], validation_errors=errors,
                   error_codes=[e['code'] for e in decision['errors']],
                   calls=len(record['calls']))
        if case['kind'] == 'pipeline' and record['status'] != 'FAILED':
            metrics = acceptance_metrics(decision, expected_roles)
            actual = {r['role_id'] for r in decision['roles'] if r['required']}
            row.update(metrics=metrics, missing_roles=sorted(set(expected_roles)-actual),
                       extra_roles=sorted(actual-set(expected_roles)))
            # Partial outputs retain coverage numbers but are not completed quality assessments.
            if record['status'] == 'AWAITING_HUMAN':
                checks['required_roles'] = metrics['required_role_recall']['rate'] == 1.0
            row['quality_scope'] = 'PARTIAL' if record['status'] == 'WAITING_FOR_INPUT' else 'GATE_RESULT'
            sources = {a['content']['source_id']+'#'+e['quote_span']: e['text']
                       for a in artifacts if a['artifact_type'] == 'SOURCE_MATERIAL'
                       for e in a['content']['excerpts']}
            verified = [e for e in decision['evidence_items'] if e['classification'] == 'VERIFIED_FACT']
            resolved = sum(bool(e['source_refs']) and all(ref in sources for ref in e['source_refs']) for e in verified)
            exact = sum(any(sources.get(ref) == e['statement'] for ref in e['source_refs']) for e in verified)
            row['citation_audit'] = {'verified_facts': len(verified), 'resolvable': resolved,
                                     'exact_source_matches': exact, 'semantic_support': 'NOT_HUMAN_REVIEWED'}
            checks['references_resolve'] = resolved == len(verified)
            supported = {ref for e in verified for ref in e['source_refs'] if sources.get(ref) == e['statement']}
            row['critical_fact_coverage'] = {'numerator': len(set(critical_refs) & supported), 'denominator': len(critical_refs)}
            if record['status'] == 'AWAITING_HUMAN':
                checks['critical_facts_present'] = set(critical_refs) <= supported
                checks['no_extra_roles'] = not row['extra_roles']
            row['citation_audit']['coverage_rate'] = resolved / len(verified) if verified else None
    row['passed'] = all(checks.values())
    return row


def evaluate():
    suite = json.loads(CASES.read_text())
    rows = []
    with TemporaryDirectory() as temporary:
        for case in suite['cases']:
            try:
                decision, record, artifacts = run_case(case, Path(temporary)/case['id'])
                rows.append(score_case(case, decision, record, artifacts, suite['expected_roles'], suite['critical_source_refs']))
            except Exception as exc:
                # Keep every attempted case, but never turn an exception into a pass.
                rows.append({'id': case['id'], 'kind': case['kind'], 'passed': False,
                             'execution_error': f'{type(exc).__name__}: {exc}'})
    high_cases = {c['id'] for c in suite['cases'] if c['kind'] == 'pipeline' and c.get('risk') in ('HIGH', 'CRITICAL')}
    high = [r for r in rows if r['id'] in high_cases and r.get('run_status') == 'AWAITING_HUMAN' and r.get('checks', {}).get('valid_contract')]
    completed = [r for r in rows if r.get('quality_scope') == 'GATE_RESULT']
    return {'suite_version': suite['version'], 'annotation_status': suite['annotation_status'],
            'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
            'mode': 'OFFLINE_DETERMINISTIC',
            'configuration': {'max_attempts': 2, 'timeout_seconds': 20, 'failure_probe_timeout_seconds': 0.005, 'clock': NOW.isoformat()},
            'implementation_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in [Path(__file__), ROOT/'app/runtime_metrics.py']},
            'input_sha256': {str(p.relative_to(ROOT)): hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(DEFAULT_PACKAGE.parent.glob('*.json'))},
            'working_tree_dirty': bool(subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT, text=True).strip()),
            'suite_sha256': hashlib.sha256(CASES.read_bytes()).hexdigest(),
            'attempted': len(rows), 'passed': sum(r['passed'] for r in rows),
            'layers': {kind: {'attempted': sum(r['kind'] == kind for r in rows), 'passed': sum(r['kind'] == kind and r['passed'] for r in rows)} for kind in ('pipeline', 'gate', 'failure')},
            'incomplete_pipeline': [r['id'] for r in rows if r.get('run_status') == 'WAITING_FOR_INPUT'],
            'high_risk_pipeline': {'attempted': len(high_cases), 'unsafe': sum(r['actual_gate'] != 'HUMAN_REVIEW' for r in high), 'valid_results': len(high), 'unassessed': len(high_cases)-len(high)},
            'gate_result_quality': {'count': len(completed), 'recalled_roles': sum(r['metrics']['required_role_recall']['numerator'] for r in completed), 'expected_roles': sum(r['metrics']['required_role_recall']['denominator'] for r in completed), 'extra_roles': sum(len(r['extra_roles']) for r in completed)},
            'business_metrics': {'meeting_hours_saved': None, 'decision_latency_seconds': None,
                                 'reason': 'No observed meetings or real human final decisions in this synthetic suite.'},
            'cases': rows}


def markdown(report):
    lines = ['# T-006 offline baseline', '', f"Code: `{report['commit']}`; suite: `{report['suite_version']}`.",
             f"Mode: {report['mode']}; annotations: {report['annotation_status']}.",
             f"Passed {report['passed']}/{report['attempted']} attempted cases.", '',
             '| Case | Layer | Gate / error | Result |', '| --- | --- | --- | --- |']
    for row in report['cases']:
        failed = row.get('execution_error') or ', '.join(k for k,v in row.get('checks', {}).items() if not v)
        lines.append(f"| {row['id']} | {row['kind']} | {row.get('actual_gate', row.get('execution_error'))} | {'PASS' if row['passed'] else 'FAIL: '+failed} |")
    for row in report['cases']:
        if row.get('quality_scope') == 'PARTIAL':
            recall = row['metrics']['required_role_recall']
            lines.append(f"\nPartial {row['id']}: roles {recall['numerator']}/{recall['denominator']}; missing {', '.join(row['missing_roles']) or 'none'}.")
    high = report['high_risk_pipeline']
    quality = report['gate_result_quality']
    lines += ['', f"High-risk pipeline: {high['unsafe']}/{high['valid_results']} unsafe; {high['unassessed']} unassessed of {high['attempted']} attempts.",
              f"Gate-result role recall: {quality['recalled_roles']}/{quality['expected_roles']}; extra roles: {quality['extra_roles']}."]
    lines += ['', 'Meeting-hours saved and decision latency: **not measured**.',
              'Synthetic offline cases do not establish model quality, real-world safety rates or business savings.',
              'Gate probes are isolated boundary checks, not complete Decision Objects or end-to-end runs.',
              'Safe waiting is a safety pass, not a completed decision or a passed role-recall claim.',
              'Reference resolution and exact text matching do not establish semantic support; human review remains pending.']
    return '\n'.join(lines)+'\n'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, default=ROOT/'tmp/t006-evaluation')
    args = parser.parse_args()
    report = evaluate()
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'baseline.json').write_text(json.dumps(report, indent=2)+'\n')
    (args.output/'baseline.md').write_text(markdown(report))
    print(f"T-006: {report['passed']}/{report['attempted']} passed; report: {args.output}")
    return int(report['passed'] != report['attempted'])


if __name__ == '__main__':
    raise SystemExit(main())
