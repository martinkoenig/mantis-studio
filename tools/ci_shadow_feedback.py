"""Bounded record-only full-outcome comparison; no imported command is executed."""
import argparse
from datetime import datetime
import math
import os
from pathlib import Path
import re
import sys

import ci_shadow as shadow
import ci_shadow_configured as configured
import ci_shadow_corpus as corpus
import ci_shadow_inventory as reader
import ci_shadow_policy as policy

check = corpus.check
BINDING = 'context profile phase'


def empty_result():
    result = corpus.empty_result()
    result['schema'] = 'ci110-feedback-comparison-v1'
    result['limits'] += ['recorded-service-is-not-selective-wall-time',
                         'ordering-is-counterfactual-not-measured-feedback',
                         'no-causal-or-representative-performance-claim']
    return result


def seconds(value):
    check(isinstance(value, str) and re.fullmatch(r'[0-9]+(?:\.[0-9]+)?', value) is not None,
          'feedback-invalid-timing')
    number = float(value)
    check(math.isfinite(number) and number >= 0, 'feedback-invalid-timing')
    return number


def console(raw):
    """One original serial CTest console invocation, not a result JSON adapter.

    Ordinal and test number are different: dependency scheduling can reorder tests.
    Repeated UI invocations must be separate phases, never deduplicated here.
    """
    text = raw.decode('utf-8', errors='strict')
    rows, ordinals, numbers, totals, summaries, elapsed = {}, set(), set(), set(), [], []
    for line in text.splitlines():
        # Original GitHub raw job logs prefix each console line with UTC time.
        line = re.sub(r'^\d{4}-\d\d-\d\dT[0-9:.]+Z ', '', line)
        match = re.fullmatch(r'\s*(\d+)/(\d+)\s+Test\s+#(\d+):\s+(.+?)\s+\.+\s+'
                             r'(Passed|\*\*\*Failed|\*\*\*Timeout|\*\*\*Exception: (?:SegFault|Other|Numerical|Illegal|Interrupt)|Subprocess aborted|\*\*\*Skipped|\*\*\*Not Run)\s+(.+?)\s+sec\s*', line)
        if match:
            ordinal, total, number = map(int, match.group(1, 2, 3))
            name, status, duration = match.group(4, 5, 6)
            check(configured.label(name) and name not in rows and ordinal not in ordinals and
                  number not in numbers and 0 < ordinal <= total <= configured.MAX_RECORDS and number > 0,
                  'feedback-duplicate-or-invalid-result')
            rows[name] = {'status': {'Passed': 'passed', '***Skipped': 'skipped',
                                    '***Not Run': 'not-run'}.get(status, 'failed'),
                          'seconds': seconds(duration), 'ordinal': ordinal}
            ordinals.add(ordinal)
            numbers.add(number)
            totals.add(total)
        elif re.search(r'\bTest\s+#\d+:', line):
            # CTest --repeat emits unnumbered executions before each final row.
            # Ignoring them would silently count only the final repetition.
            raise ValueError('feedback-unsupported-or-repeated-ui-results')
        match = re.fullmatch(r'\s*([0-9]+)% tests passed, (\d+) tests failed out of (\d+)\s*', line)
        if match:
            summaries.append(tuple(map(int, match.groups())))
        match = re.fullmatch(r'\s*Total Test time \(real\) =\s*(.*?)\s+sec\s*', line)
        if match:
            elapsed.append(seconds(match.group(1)))
    check(len(summaries) == len(elapsed) == 1 and len(totals) == 1,
          'feedback-missing-or-repeated-invocation')
    total = next(iter(totals))
    check(len(rows) == total and ordinals == set(range(1, total + 1)) and summaries[0][2] == total,
          'feedback-incomplete-results')
    failed = sum(r['status'] in ('failed', 'not-run') for r in rows.values())
    check(summaries[0][1] == failed and summaries[0][0] == math.floor(100 * (total - failed) / total + 0.5),
          'feedback-summary-mismatch')
    return rows, elapsed[0]


def binding(document, case):
    check(all(policy.canonical(document[k]) == policy.canonical(case[k]) for k in BINDING.split()),
          'feedback-context-profile-or-phase-mismatch')


PROFILES = {
    'x86_64-on': 'linux (ubuntu-24.04, ON)', 'x86_64-off': 'linux (ubuntu-24.04, OFF)',
    'aarch64-on': 'linux (ubuntu-24.04-arm, ON)', 'aarch64-off': 'linux (ubuntu-24.04-arm, OFF)',
    'x86_64-san': 'sanitizers',
}


def validate_context(context):
    policy.keys(context, corpus.CONTEXT, 'feedback-context-fields')
    ids = context['identities']
    event = context['event']
    check(event in ('push', 'pull_request') and isinstance(ids, dict) and
          set(ids) == ({'base', 'head', 'merge'} if event == 'pull_request' else {'base', 'head'}),
          'feedback-source-identities')
    for identity in ids.values():
        policy.keys(identity, 'commit tree parents', 'feedback-source-fields')
        policy.identity({k: identity[k] for k in ('commit', 'tree')})
        check(isinstance(identity['parents'], list) and len(identity['parents']) <= 32 and
              all(policy.sha(p) for p in identity['parents']) and
              len(set(identity['parents'])) == len(identity['parents']), 'feedback-source-parents')
    tested = ids['merge' if event == 'pull_request' else 'head']
    check(context['tested_commit'] == tested['commit'], 'feedback-tested-source')
    if event == 'pull_request':
        check(tested['parents'] == [ids['base']['commit'], ids['head']['commit']] and
              isinstance(context['ref'], str) and re.fullmatch(r'refs/pull/[1-9][0-9]*/merge', context['ref']),
              'feedback-tested-merge')
    else:
        check(isinstance(context['ref'], str) and re.fullmatch(r'refs/heads/[A-Za-z0-9._/-]+', context['ref']),
              'feedback-source-ref')
    check(configured.label(context['configuration']) and configured.label(context['generator']) and
          all(context[k] is None or configured.anchor(context[k]) for k in
              ('configured_manifest_sha256', 'test_inventory_sha256')), 'feedback-configured-context')


def hosted_receipt(snapshot, root, hosted, case, lines, original_lines, first_line):
    """Consistency with pinned original provider records; not authentication.

    Only push Architecture step records are currently supported. A PR's provider
    head SHA is not its tested merge: unsupported receipts must not substitute it.
    Timestamp bounds bind the chosen console span to this one job step/attempt.
    """
    policy.keys(hosted, 'repository workflow_revision run_id run_attempt job_id step_number run jobs',
                'feedback-hosted-fields')
    check(hosted['repository'] == 'martinkoenig/mantis-studio' and
          case['context']['event'] == 'push' and case['context']['configuration'] == 'Debug' and
          case['context']['generator'] == 'Ninja' and
          hosted['workflow_revision'] == case['context']['tested_commit'] and
          all(type(hosted[k]) is int and 0 < hosted[k] < 10**20 for k in
              ('run_id', 'run_attempt', 'job_id', 'step_number')), 'feedback-hosted-binding')
    run = snapshot.reference(root, hosted['run'])
    jobs = snapshot.reference(root, hosted['jobs'])
    check(run['repository']['full_name'] == hosted['repository'] and run['id'] == hosted['run_id'] and
          run['run_attempt'] == hosted['run_attempt'] and run['event'] == 'push' and
          case['context']['ref'] == 'refs/heads/' + run['head_branch'] and
          all(type(run[k]) is int for k in ('id', 'run_attempt')) and
          run['head_sha'] == hosted['workflow_revision'] and run['path'] == '.github/workflows/build.yml',
          'feedback-hosted-run-mismatch')
    check(isinstance(jobs['jobs'], list) and len(jobs['jobs']) <= 100, 'feedback-hosted-job-limit')
    matches = [j for j in jobs['jobs'] if j['id'] == hosted['job_id']]
    check(len(matches) == 1, 'feedback-hosted-job-mismatch')
    job = matches[0]
    check(job['run_id'] == hosted['run_id'] and job['run_attempt'] == hosted['run_attempt'] and
          all(type(job[k]) is int for k in ('id', 'run_id', 'run_attempt')) and
          job['head_sha'] == hosted['workflow_revision'] and job['name'] == PROFILES[case['profile']],
          'feedback-hosted-job-context-mismatch')
    # Inspect only the original pinned log. Never fetch or run its commands.
    before = [re.sub(rb'^\d{4}-\d\d-\d\dT[0-9:.]+Z ', b'', line).rstrip(b'\r\n')
              for line in original_lines[:first_line - 1]]
    names = [line for line in before if line.startswith(b'Complete job name: ')]
    check(names == [b'Complete job name: ' + job['name'].encode()], 'feedback-original-log-profile-mismatch')
    checkout = [before[n + 1] for n, line in enumerate(before[:-1])
                if line == b'[command]/usr/bin/git log -1 --format=%H']
    check(checkout == [hosted['workflow_revision'].encode()], 'feedback-original-log-source-mismatch')
    mode = b'ON' if case['profile'].endswith('-on') else b'OFF'
    configure_line = (b'##[group]Run cmake -S . -B build/ci -G Ninja -DCMAKE_BUILD_TYPE=Debug '
                      b'-DMANTIS_BUILD_STUDIO=' + mode + b' -DPython3_EXECUTABLE=/usr/bin/python3 '
                      b'-DCMAKE_C_COMPILER_LAUNCHER=ccache -DCMAKE_CXX_COMPILER_LAUNCHER=ccache')
    commands = [line for line in before if line.startswith(b'##[group]Run cmake ')]
    check(case['profile'] != 'x86_64-san' and commands == [configure_line],
          'feedback-original-configure-unsupported-or-mismatched')
    check(isinstance(job['steps'], list) and len(job['steps']) <= 100, 'feedback-hosted-step-limit')
    steps = [s for s in job['steps'] if s['number'] == hosted['step_number']]
    check(len(steps) == 1, 'feedback-hosted-step-mismatch')
    step = steps[0]
    check(type(step['number']) is int and step['status'] == 'completed' and isinstance(step['name'], str) and
          step['name'] == ('Test' if case['phase'] == 'full-ctest' else
                           'Repeat Home, Projects, Devices and Scan transition regressions'),
          'feedback-hosted-phase-mismatch')
    start, end = step['started_at'], step['completed_at']
    check(all(isinstance(v, str) and re.fullmatch(r'\d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ', v)
              for v in (start, end)) and start <= end, 'feedback-hosted-step-clock')
    start_clock = datetime.fromisoformat(start[:-1] + '+00:00')
    end_clock = datetime.fromisoformat(end[:-1] + '+00:00')
    for line in lines:
        match = re.match(rb'^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)(?:\.\d+)?Z ', line)
        if match is None:
            raise ValueError('feedback-hosted-result-clock')
        clock = datetime.fromisoformat(match[1].decode() + '+00:00')
        check(start_clock <= clock <= end_clock, 'feedback-result-outside-hosted-step')
    return {k: hosted[k] for k in ('repository', 'workflow_revision', 'run_id', 'run_attempt', 'job_id', 'step_number')}


def compare_case(snapshot, root, case):
    policy.keys(case, 'id context profile phase plan plan_case_id unavailable_plan outcomes receipt expectation',
                'feedback-case-fields')
    check(configured.label(case['id']) and case['profile'] in PROFILES and isinstance(case['phase'], str) and
          re.fullmatch(r'full-ctest|ui-repeat-[1-3]', case['phase']), 'feedback-case-binding')
    validate_context(case['context'])
    plan, registered, selected = None, None, None
    if case['plan'] is None:
        check(case['plan_case_id'] is None and case['unavailable_plan'] is not None and
              case['context']['configured_manifest_sha256'] is None and
              case['context']['test_inventory_sha256'] is None, 'feedback-unavailable-plan-binding')
        # Original missing/unsupported historical evidence is not a zero-test plan.
        # Retain the original observation/exclusion basis, without interpreting it
        # as a serialized configured diagnostic or inventing old producer metadata.
        snapshot.raw_reference(root, case['unavailable_plan'])
    else:
        plan_doc = snapshot.reference(root, case['plan'])
        policy.keys(plan_doc, 'schema cases', 'feedback-plan-fields')
        check(plan_doc['schema'] in ('ci110-impact-corpus-v1', 'ci110-impact-corpus-v2') and
              isinstance(plan_doc['cases'], list) and 0 < len(plan_doc['cases']) <= corpus.MAX_CASES,
              'feedback-plan-version-or-limit')
        matches = [c for c in plan_doc['cases'] if c['id'] == case['plan_case_id']]
        check(len(matches) == 1 and case['unavailable_plan'] is None, 'feedback-plan-case')
        plan = corpus.compare_case(snapshot, (root / case['plan']['path']).parent, matches[0], plan_doc['schema'])
        check(policy.canonical(plan['context']) == policy.canonical(case['context']), 'feedback-plan-context-mismatch')
        registered = set(plan['full_would_select_test_ids'])
        selected = set(plan['diagnostic_impacted_test_ids'])
        # Reuse the accepted native-lane verifier, not the caller's profile label.
        # Other configured lanes remain unsupported in this small first format.
        check(case['profile'] == 'x86_64-off', 'feedback-configured-profile-unsupported')
        inputs = snapshot.reference((root / case['plan']['path']).parent, matches[0]['configured_inputs'])
        owned = configured.Inputs(inputs, {k: case['context']['identities'][
            'merge' if case['context']['event'] == 'pull_request' else 'head'][k] for k in ('commit', 'tree')})
        index = owned.json(inputs['index'])
        reply = str(Path(inputs['index']).parent)
        objects = {r['kind']: owned.json(reply + '/' + r['jsonFile']) for r in index['objects']}
        cache_entries = configured.records(objects['cache']['entries'])
        sanitizer = [r['value'] for r in cache_entries if r['name'] == 'MANTIS_SANITIZE']
        check(sanitizer in ([], ['OFF']), 'feedback-sanitizer-profile-mismatch')
        configured.configured_interpreter(owned, index['cmake']['version']['string'], index['cmake']['generator'],
                                          objects['codemodel']['configurations'], objects['cache'], configured.CALIBRATION_TEST)
    receipt = snapshot.reference(root, case['receipt'])
    policy.keys(receipt, 'schema context profile phase outcomes_sha256 line_range hosted', 'feedback-receipt-fields')
    check(receipt['schema'] == 'ci110-full-outcome-receipt-v1', 'feedback-receipt-version')
    binding(receipt, case)
    check(receipt['outcomes_sha256'] == case['outcomes']['sha256'], 'feedback-outcome-receipt-mismatch')
    raw = snapshot.raw_reference(root, case['outcomes'])
    lines = raw.splitlines(keepends=True)
    span = receipt['line_range']
    check(isinstance(span, list) and len(span) == 2 and all(type(n) is int for n in span) and
          1 <= span[0] <= span[1] <= len(lines), 'feedback-result-line-range')
    phase_lines = lines[span[0]-1:span[1]]
    hosted = hosted_receipt(snapshot, root, receipt['hosted'], case, phase_lines, lines, span[0]) if receipt['hosted'] is not None else None
    rows, elapsed = console(b''.join(phase_lines))
    check(registered is None or set(rows) <= registered, 'feedback-result-not-registered')
    expectation = snapshot.reference(root, case['expectation'])
    policy.keys(expectation, 'schema context profile phase kind necessary_test_ids basis', 'feedback-expectation-fields')
    check(expectation['schema'] == 'ci110-feedback-expectation-v1' and expectation['kind'] in corpus.KINDS,
          'feedback-expectation-version-or-kind')
    binding(expectation, case)
    snapshot.raw_reference(root, expectation['basis'])
    necessary = expectation['necessary_test_ids']
    check(necessary is None or isinstance(necessary, list) and len(necessary) <= configured.MAX_RECORDS and
          all(configured.label(t) for t in necessary) and len(necessary) == len(set(necessary)) and
          (registered is None or set(necessary) <= registered), 'feedback-necessary-test-identity')
    necessary = set(necessary or [])
    labelled = bool(necessary) and expectation['kind'] != 'historical-unadjudicated' and selected is not None
    known_selected, known_registered = selected or set(), registered or set()
    hits, misses = sorted(necessary & known_selected), sorted(necessary - known_selected)
    executable = {t for t, r in rows.items() if r['status'] in ('passed', 'failed')}
    # Sum all recorded per-test durations, including work ending in a skip.
    # Execution status is separate; a skip is not proof its command ran.
    service = math.fsum(r['seconds'] for r in rows.values())
    check(math.isfinite(service), 'feedback-nonfinite-service-sum')
    plan_service, first_failure = 'UNKNOWN', 'UNKNOWN'
    if selected is not None and selected <= executable:
        plan_service = math.fsum(rows[t]['seconds'] for t in selected)
        first_failure = 'NONE-OBSERVED'
        prefix = []
        for test in sorted(selected, key=lambda t: rows[t]['ordinal']):
            prefix.append(rows[test]['seconds'])
            if rows[test]['status'] == 'failed':
                first_failure = math.fsum(prefix)
                break
    complete = registered is not None and case['phase'] == 'full-ctest' and set(rows) == registered and all(
        r['status'] in ('passed', 'failed') for r in rows.values())
    reasons = [] if plan is not None else ['original-configured-plan-unavailable', 'registered-inventory-UNKNOWN']
    if registered is not None and (set(rows) != registered or any(r['status'] not in ('passed', 'failed') for r in rows.values())):
        reasons.append('absent-skipped-or-not-run-tests')
    if case['phase'] != 'full-ctest':
        reasons.append('UI-phase-is-not-the-full-first-pass')
    if not labelled:
        reasons.append('necessary-test-denominator-UNKNOWN')
    return {'id': case['id'], 'context': case['context'], 'profile': case['profile'], 'phase': case['phase'],
            'hosted': hosted, 'reasons': reasons,
            'kind': expectation['kind'], 'trust': 'caller-pinned-not-authenticated',
            'full_execution_complete': complete, 'comparison_complete': complete,
            'diagnostic': {'state': 'UNKNOWN' if not labelled else 'MISS' if misses else 'HIT',
                           'hits': hits if labelled else [], 'misses': misses if labelled else [],
                           'extra_selections': sorted(known_selected - necessary) if labelled else [],
                           'denominator': len(necessary) if labelled else None,
                           'selected_denominator': len(selected) if selected is not None else None,
                           'unlabelled_registered_count': (len(known_registered - necessary) if labelled else len(known_registered))
                               if registered is not None else None,
                           'observed_label_count': len(necessary),
                           'recall': len(hits) / len(necessary) if labelled else 'UNKNOWN',
                           'precision': 'UNKNOWN'},
            'outcomes': {'registered': len(registered) if registered is not None else None,
                         'executed': sum(r['status'] in ('passed', 'failed') for r in rows.values()),
                         **{s: sorted(t for t, r in rows.items() if r['status'] == s)
                            for s in ('passed', 'failed', 'skipped', 'not-run')},
                         'absent': sorted(registered - set(rows)) if registered is not None else 'UNKNOWN'},
            'necessary_outcomes': {**{s: sorted(t for t in necessary if t in rows and rows[t]['status'] == s)
                                        for s in ('passed', 'failed', 'skipped', 'not-run')},
                                   'absent': sorted(necessary - set(rows))},
            'cost': {'recorded_elapsed_seconds': elapsed, 'recorded_service_sum_seconds': service,
                     'recorded_labelled_service_sum_seconds': math.fsum(rows[t]['seconds'] for t in necessary)
                         if necessary and necessary <= set(rows) else 'UNKNOWN',
                     'queue_wait_seconds': 'UNKNOWN',
                     'counterfactual_plan_service_seconds': plan_service,
                     'counterfactual_first_failure_seconds': first_failure,
                     'counterfactual_order': 'recorded-order-restricted-to-diagnostic-plan',
                     'failure_attribution': 'observed-not-change-causal',
                     'measured_selective_wall_seconds': 'UNKNOWN', 'speedup': 'UNKNOWN'},
            'unknowns': plan['unknowns'] if plan is not None else [], 'full_matrix_would_select': True,
            'evidence_sha256': {k: case[k]['sha256'] if case[k] is not None else None
                                for k in ('plan', 'unavailable_plan', 'outcomes', 'receipt', 'expectation')}}


def compare(path, digest):
    result = empty_result()
    try:
        snapshot = corpus.Snapshot()
        path = Path(path).absolute()
        document = policy.strict_json(snapshot.read(path, digest))
        policy.keys(document, 'schema cases', 'feedback-fields')
        check(document['schema'] == 'ci110-feedback-evidence-v1', 'feedback-version')
        check(isinstance(document['cases'], list) and 0 < len(document['cases']) <= corpus.MAX_CASES,
              'feedback-case-limit')
        cases = [compare_case(snapshot, path.parent, c) for c in document['cases']]
        check(len({c['id'] for c in cases}) == len(cases), 'feedback-duplicate-case')
        snapshot.verify()
        result.update(status='compared', evidence_sha256=digest, cases=sorted(cases, key=lambda c: c['id']))
        check(len(policy.canonical(result)) <= shadow.MAX_INVENTORY_BYTES, 'feedback-output-limit')
    except ValueError as exc:
        result = empty_result()
        result['errors'] = [str(exc) if re.fullmatch(r'[a-z][a-z0-9-]{0,100}', str(exc)) else 'feedback-invalid-input']
    except (reader.ReadError, OSError, KeyError, TypeError, AttributeError, IndexError,
            RecursionError, shadow.AcquisitionError, UnicodeError, OverflowError):
        result = empty_result()
        result['errors'] = ['feedback-invalid-missing-or-mutated-evidence']
    return result


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--evidence', type=Path, required=True)
    parser.add_argument('--evidence-sha256', required=True)
    args = parser.parse_args(argv)
    worker = ('import sys; sys.path.insert(0, sys.argv.pop(1)); import ci_shadow_feedback as f; '
              'sys.stdout.buffer.write(f.policy.canonical(f.compare(sys.argv[1], sys.argv[2])))')
    command = [sys.executable, '-I', '-B', '-c', worker, str(Path(__file__).resolve().parent),
               str(args.evidence), args.evidence_sha256]
    try:
        raw = shadow._run_owned(command, dict(os.environ), limit=shadow.MAX_INVENTORY_BYTES,
                                seconds=shadow.COMMAND_SECONDS, kind='feedback')
    except shadow.AcquisitionError as exc:
        result = empty_result()
        result['errors'] = [str(exc), *exc.cleanup_errors]
        raw = policy.canonical(result)
    sys.stdout.buffer.write(raw)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
