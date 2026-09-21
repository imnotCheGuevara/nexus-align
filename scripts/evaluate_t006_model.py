#!/usr/bin/env python3
"""Bounded real-model evaluation of synthetic scenarios, never human acceptance."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
import math
import os
from pathlib import Path
import statistics
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from app.demo import DEFAULT_PACKAGE, load_demo_inputs, human_input
from app.model_budget import DeepSeekClient
from app.orchestrator import Orchestrator, OrchestratorConfig, build_initial_decision
from app.semantic_agents import semantic_agents, SemanticAgent
from app.store import JsonRunStore
from scripts.audit_semantic_run import audit
from scripts.evaluate_t006 import score_case

CASES = ROOT / "examples/evaluation/model-cases.json"
ORACLE = ROOT / "examples/evaluation/model-expectations.json"


def annotation_hashes():
    return {'suite_sha256': hashlib.sha256(CASES.read_bytes()).hexdigest(),
            'semantic_oracle_sha256': hashlib.sha256(ORACLE.read_bytes()).hexdigest()}


def validate_annotations(settings):
    if any(settings.get(key) != value for key, value in annotation_hashes().items()):
        raise ValueError('Annotations changed or are unversioned; preserve the historical report and start a new experiment.')


def model_inputs(case):
    _, artifacts = load_demo_inputs(DEFAULT_PACKAGE, True)
    artifacts[0]['content']['risk_level'] = case.get('risk', 'MEDIUM')
    for artifact in artifacts:
        if artifact['artifact_type'] == 'SOURCE_MATERIAL' and artifact['content']['source_id'] == 'src.shared-design-capacity':
            artifact['content']['excerpts'].append({'quote_span': 'capacity.schedule', 'text': case['schedule_evidence']})
            artifact['evidence_refs'].append({'source_id': 'src.shared-design-capacity', 'quote_span': 'capacity.schedule'})
        if artifact['artifact_type'] == 'HUMAN_INPUT':
            artifact['artifact_id'] += '.TEST'
    artifacts.append(human_input('TEST-scripted-answer', answers={
        'request.orbit.asset-approval': {'response': case['answer'], 'evidence_refs': []}}))
    return build_initial_decision(artifacts[0]['content']), artifacts


def experiment_run_id(case_id, repetition, prefix='run.t006'):
    """A separate experiment keeps old records and the shared budget intact."""
    return JsonRunStore._id(f"{prefix}.{case_id}.{repetition}")


def load_settings(path):
    """Only allowlisted values; no shell evaluation or credential logging."""
    allowed = {'DEEPSEEK_API_KEY', 'NEXUS_HTTP_TRANSPORT', 'NEXUS_BUDGET_CNY', 'NEXUS_MAX_MODEL_CALLS'}
    if path:
        for line in path.read_text().splitlines():
            key, separator, value = line.partition('=')
            if separator and key.strip() in allowed:
                os.environ.setdefault(key.strip(), value.strip().strip('\"\''))


def semantic_checks(artifacts, case_id):
    """Check concrete extracted facts against a separate source-derived oracle."""
    expected = json.loads(ORACLE.read_text())
    latest = {a['artifact_type']: a['content'] for a in artifacts}
    facts = latest.get('ISSUE_GRAPH', {}).get('resource_facts', {})
    answers = latest.get('CLARIFICATION', {}).get('normalized_answers', [])
    approval = next((a['response_data'] for a in answers
                     if a['request_id'] == 'request.orbit.asset-approval'), {})
    mismatches = {key: {'expected': value, 'actual': facts.get(key)}
                  for key, value in expected['resource_facts'].items() if facts.get(key) != value}
    for key, value in expected['approval'][case_id].items():
        if approval.get(key) != value:
            mismatches['approval.'+key] = {'expected': value, 'actual': approval.get(key)}
    return mismatches


def summarize(rows):
    groups = {}
    for identifier in sorted({r['case_id'] for r in rows}):
        group = [r for r in rows if r['case_id'] == identifier]
        durations = [r['elapsed_seconds'] for r in group]
        groups[identifier] = {
            'attempted': len(group), 'passed': sum(r['passed'] for r in group),
            'gates': {gate: sum(r.get('actual_gate', 'ERROR') == gate for r in group)
                      for gate in sorted({r.get('actual_gate', 'ERROR') for r in group})},
            'failed_runs': sum(r.get('run_status') == 'FAILED' or 'execution_error' in r for r in group),
            'median_system_seconds': statistics.median(durations),
            'max_system_seconds': max(durations),
        }
    return groups


def write_report(output, rows, settings, stem="model-report"):
    validate_annotations(settings)
    if stem == 'model-report' and settings.get('storage') == 'postgresql' and os.getenv('DATABASE_URL'):
        from app.postgres_store import read_budget
        ledger = read_budget()
        (output/'budget.json').write_text(json.dumps(ledger, indent=2)+'\n')
    else:
        ledger = json.loads((output/'budget.json').read_text()) if (output/'budget.json').exists() else {'entries': []}
    entries = ledger['entries']
    report = {**settings, 'runs': rows, 'summary': summarize(rows),
              'planned_runs': settings['repetitions'] * len(settings['cases']),
              'completed_attempts': len(rows),
              'experiment_complete': len(rows) == settings['repetitions'] * len(settings['cases']),
              'budget': {'calls': sum(e['status'] != 'IMPORTED' for e in entries), 'reserved_upper_cny': sum(e['charged_upper_cny'] for e in entries),
                         'received': sum(e['status'] == 'RECEIVED' for e in entries),
                         'prompt_tokens': sum(e.get('usage', {}).get('prompt_tokens', 0) for e in entries),
                         'completion_tokens': sum(e.get('usage', {}).get('completion_tokens', 0) for e in entries)},
              'business_metrics': {'meeting_hours_saved': None, 'decision_latency_seconds': None},
              'limitations': ['Scripted TEST replies are not human acceptance.',
                             'Exact citation extraction is not semantic entailment.',
                             'System execution time is not human decision latency.',
                             'Budget ledger uses repository rate assumptions, not an invoice.',
                             'Single synthetic resource-conflict domain; annotations await human review.']}
    baseline = settings.get('budget_at_start', {'calls': 0, 'upper_cny': 0})
    report['experiment_budget'] = {'calls': report['budget']['calls'] - baseline['calls'],
        'upper_cny': round(report['budget']['reserved_upper_cny'] - baseline['upper_cny'], 6)}
    (output/(stem+'.json')).write_text(json.dumps(report, indent=2)+'\n')
    lines = ['# T-006 real-model evaluation', '', f"Model: {settings['model']['model']}; prompt: {settings['model']['prompt_version']}.",
             f"Commit: `{settings['commit']}`; repetitions requested: {settings['repetitions']}.", '',
             '| Scenario | Passed / attempted | Gate counts | Failed runs | Median / max seconds |',
             '| --- | --- | --- | --- | --- |']
    for identifier, group in report['summary'].items():
        lines.append(f"| {identifier} | {group['passed']}/{group['attempted']} | {group['gates']} | {group['failed_runs']} | {group['median_system_seconds']:.1f} / {group['max_system_seconds']:.1f} |")
    lines += ['', f"Provider calls: {report['budget']['calls']}; ledger upper estimate: {report['budget']['reserved_upper_cny']:.4f} CNY (not billed cost).", '', '## Failures']
    for row in rows:
        if not row['passed']:
            failures = [key for key, value in row.get('checks', {}).items() if not value]
            lines.append(f"- {row['run_id']}: {row.get('execution_error') or ', '.join(failures)}; errors={row.get('error_codes', [])}")
    lines += ['', '## Limits', *['- '+item for item in report['limitations']]]
    (output/(stem+'.md')).write_text('\n'.join(lines)+'\n')
    return report


def assess_saved(output):
    """Rebuild reports from persisted evidence without sending model requests."""
    previous = json.loads((output/'model-report.json').read_text())
    validate_annotations(previous)
    suite = json.loads(CASES.read_text())
    cases = {case['id']: case for case in previous['cases']}
    store = JsonRunStore(output/'runs')
    rows = []
    for old in previous['runs']:
        run_id = old['run_id']
        try:
            record = store.load_run(run_id)
            decision = store.load_snapshot(run_id, record['decision_snapshot_ids'][-1])
            artifacts = store.load_artifacts(run_id)
            row = score_case(cases[old['case_id']], decision, record, artifacts,
                             suite['expected_roles'], suite['critical_source_refs'])
            row['semantic_mismatches'] = semantic_checks(artifacts, old['case_id'])
            row['checks']['source_derived_facts'] = not row['semantic_mismatches']
            row['audit'] = audit(store.root/'runs'/run_id)
            row['checks']['runtime_audit'] = not row['audit']['validation_errors']
            row['checks']['model_execution'] = bool(record['calls']) and all(c['mode'] == 'MODEL' for c in record['calls'])
            if row['actual_gate'] == 'NO_MEETING':
                row['checks']['all_twelve_model_agents'] = len(row['audit']['successful_model_agents']) == 12
            row['passed'] = all(row['checks'].values())
        except Exception as exc:
            row = {'passed': False, 'execution_error': type(exc).__name__}
        row.update({key: old[key] for key in ('case_id', 'repetition', 'run_id', 'elapsed_seconds')})
        rows.append(row)
    settings = {key: value for key, value in previous.items()
                if key not in ('runs', 'summary', 'budget', 'business_metrics', 'limitations', 'planned_runs', 'completed_attempts', 'experiment_complete')}
    settings['reporter_sha256'] = hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
    return write_report(output, rows, settings, stem="model-report.reassessed")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config', type=Path)
    parser.add_argument('--report-only', action='store_true', help='Re-score saved evidence without model calls')
    parser.add_argument('--output', type=Path, default=ROOT/'tmp/t006-model')
    parser.add_argument('--repetitions', type=int, default=3)
    parser.add_argument('--run-prefix', default='run.t006')
    parser.add_argument('--budget-cny', type=float, default=4.5)
    args = parser.parse_args()
    if args.report_only:
        report = assess_saved(args.output)
        print(json.dumps(report['summary'], indent=2))
        return int(not report['experiment_complete'] or not all(row['passed'] for row in report['runs']))
    if not math.isfinite(args.budget_cny) or args.budget_cny <= 0:
        parser.error('budget-cny must be finite and positive')
    if args.repetitions < 1 or args.repetitions > 3:
        parser.error('repetitions must be between 1 and 3')
    if (args.output/'model-report.json').exists() or (args.output/'budget.json').exists():
        parser.error('Use a new output directory; existing evidence and budget must not be overwritten.')
    load_settings(args.config)
    if os.getenv('DATABASE_URL'):
        from app.postgres_store import PostgresRunStore, export_run
        store = PostgresRunStore(args.output/'runs')
    else:
        store = JsonRunStore(args.output/'runs')
    client = DeepSeekClient(args.output/'budget.json', limit=args.budget_cny, timeout=45)
    suite = json.loads(CASES.read_text())
    cases = suite['cases']
    for case in cases:
        experiment_run_id(case['id'], args.repetitions, args.run_prefix)
    if os.getenv('DATABASE_URL'):
        from app.postgres_store import read_budget
        initial_entries = read_budget()['entries']
    else:
        initial_entries = []
    settings = {'run_prefix': args.run_prefix,
                'budget_at_start': {'calls': sum(e.get('status') != 'IMPORTED' for e in initial_entries),
                                    'upper_cny': sum(e['charged_upper_cny'] for e in initial_entries)},
                'storage': 'postgresql' if os.getenv('DATABASE_URL') else 'json', 'mode': 'LIVE_MODEL_SCRIPTED_TEST', 'model': SemanticAgent.model_info,
                'created_at': datetime.now(timezone.utc).isoformat(),
                'commit': subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip(),
                'runner_sha256': hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
                **annotation_hashes(),
                'repetitions': args.repetitions, 'budget_limit_cny': client.limit,
                'cases': cases, 'annotation_status': suite['annotation_status'],
                'configuration': {'timeout_seconds': 45, 'max_attempts': 2, 'retry_delay_seconds': 0.5, 'temperature': 0}}
    rows = []
    write_report(args.output, rows, settings)
    for repetition in range(1, args.repetitions+1):
        for case in cases:
            run_id = experiment_run_id(case['id'], repetition, args.run_prefix)
            started = time.monotonic()
            print(f'START {run_id}', flush=True)
            try:
                validate_annotations(settings)
                decision, artifacts = model_inputs(case)
                orchestrator = Orchestrator(semantic_agents(client), store, OrchestratorConfig(
                    max_attempts=2, timeout_seconds=50, retry_delay_seconds=0.5, max_clarification_rounds=8))
                if os.getenv('DATABASE_URL'):
                    from app.store import StoreError
                    try:
                        store.load_run(run_id)
                    except StoreError:
                        pass
                    else:
                        raise ValueError('Run already exists in database; preserve its evidence')
                result = orchestrator.start(decision, artifacts, run_id=run_id)
                row = score_case(case, result['decision'], result['run_record'], artifacts,
                                 suite['expected_roles'], suite['critical_source_refs'])
                row['semantic_mismatches'] = semantic_checks(store.load_artifacts(run_id), case['id'])
                row['checks']['source_derived_facts'] = not row['semantic_mismatches']
                if os.getenv('DATABASE_URL'):
                    export_run(store, run_id, store.root)
                row['audit'] = audit(store.root/'runs'/run_id)
                row['checks']['runtime_audit'] = not row['audit']['validation_errors']
                row['checks']['model_execution'] = bool(result['run_record']['calls']) and all(c['mode'] == 'MODEL' for c in result['run_record']['calls'])
                if row['actual_gate'] == 'NO_MEETING':
                    row['checks']['all_twelve_model_agents'] = len(row['audit']['successful_model_agents']) == 12
                row['passed'] = all(row['checks'].values())
            except Exception as exc:
                # Exception messages may contain provider content; retain type only.
                row = {'passed': False, 'execution_error': type(exc).__name__}
            row.update(case_id=case['id'], repetition=repetition, run_id=run_id,
                       elapsed_seconds=round(time.monotonic()-started, 3))
            rows.append(row)
            report = write_report(args.output, rows, settings)
            print(f"END {run_id} passed={row['passed']} gate={row.get('actual_gate')} calls={report['budget']['calls']}", flush=True)
            if 'agent.model-budget' in row.get('error_codes', []):
                print('Budget exhausted; stopping. Unattempted cases are not passes.', flush=True)
                return 1
    return int(not all(r['passed'] for r in rows))


if __name__ == '__main__':
    raise SystemExit(main())
