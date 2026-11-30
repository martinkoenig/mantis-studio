"""Offline real-Git policy/state/result/receipt controls; no product commands."""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import unittest

import docs_ci_test as docs_tests
ROOT, REPORT = docs_tests.ROOT, docs_tests.REPORT
sys.path.insert(0, str(ROOT / 'tools'))
import ci_qualification as q


class Qualification(unittest.TestCase):
    def setUp(self):
        self.fixture = docs_tests.DocumentationPolicy()
        self.fixture.setUp()
        self.addCleanup(self.fixture.doCleanups)
        self.repo = self.fixture.repo
        for relative in (*q.SOURCE_FILES, '.github/workflows/python-control.yml', '.github/workflows/build.yml'):
            target = self.repo / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes((ROOT / relative).read_bytes())
        self.fixture.base = self.fixture.commit()
        self.head = self.fixture.changed()
        self.env = {**self.fixture.environment(self.head), 'CI_WORKFLOW_PATH': '.github/workflows/python-control.yml',
                    'GITHUB_JOB': 'control', 'CI_RUNNER': 'ubuntu-24.04',
                    'GITHUB_RUN_ID': '123', 'GITHUB_RUN_ATTEMPT': '2', 'GITHUB_WORKFLOW_SHA': self.head,
                    'GITHUB_WORKFLOW_REF': 'fixture/repository/.github/workflows/python-control.yml@refs/heads/develop'}

    def state(self):
        return q.context(self.repo, self.env), q.evaluate(self.repo, self.env)

    def outcomes(self, decision):
        result = {name: {'outcome': 'success', 'conclusion': 'success'} for name in ('checkout', 'docs-policy')}
        for name in ('dependencies', 'qualify'):
            status = 'skipped' if decision == 'DOCS_ONLY' else 'success'
            result[name] = {'outcome': status, 'conclusion': status}
        return result

    def full(self):
        self.fixture.write('product.cpp', 'int value = 22;\n')
        self.head = self.fixture.commit()
        self.env.update(DOCS_HEAD=self.head, GITHUB_SHA=self.head, GITHUB_WORKFLOW_SHA=self.head)
        return self.state()

    def cli(self, phase, outcomes=None, **overrides):
        output = self.repo / 'owned-results'
        env = {**os.environ, **self.env, 'GITHUB_OUTPUT': str(self.repo / 'step-output'),
               'GITHUB_STEP_SUMMARY': str(self.repo / 'summary'), **overrides}
        if outcomes is not None:
            env['CI_STEP_OUTCOMES'] = json.dumps(outcomes)
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/ci_qualification.py'), phase,
                              '--repository', str(self.repo), '--output', str(output)],
                             env=env, capture_output=True, timeout=15)
        self.assertEqual(run.stderr, b'', run.stderr)
        return run, output

    def test_real_cli_docs_full_and_receipt_source_binding(self):
        run, output = self.cli('start')
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual((self.repo / 'step-output').read_text(), 'decision=DOCS_ONLY\n')
        run, _ = self.cli('finish', self.outcomes('DOCS_ONLY'))
        self.assertEqual(run.returncode, 0, run.stdout)
        value = json.loads((output / 'qualification.json').read_bytes())
        ctx, policy = self.state()
        self.assertTrue(q.verify_receipt(value, q.receipt(ctx, policy, self.outcomes('DOCS_ONLY'))))
        self.assertEqual(value['product_result'], 'NOT_REQUIRED')
        self.assertEqual(value['context']['tested']['commit'], self.head)
        self.assertTrue(value['diff']['complete'])
        self.assertEqual(value['diff']['record_count'], 1)
        self.assertEqual(value['documentation_validation']['status'], 'passed')
        self.assertIn('MANTIS_CI_QUALIFICATION_V1', run.stdout.decode())
        self.full()
        self.assertEqual(self.cli('start')[0].returncode, 0)
        run, output = self.cli('finish', self.outcomes('FULL'))
        self.assertEqual(run.returncode, 0, run.stdout)
        self.assertEqual(json.loads((output / 'qualification.json').read_bytes())['product_result'], 'EXECUTED_SUCCESS')

    def test_forged_missing_stale_receipts_and_outcomes_reject(self):
        ctx, policy = self.state()
        expected = q.receipt(ctx, policy, self.outcomes('DOCS_ONLY'))
        with self.assertRaises(q.AcquisitionError):
            q.verify_receipt(None, expected)
        with self.assertRaisesRegex(q.AcquisitionError, 'checkout-sha-mismatch'):
            q.context(self.repo, {**self.env, 'GITHUB_SHA': self.fixture.base})
        mutations = [lambda v: v['context'].update(run_id=999),
                     lambda v: v['context'].update(run_attempt=1),
                     lambda v: v['context'].update(run_attempt=2.0),
                     lambda v: v['context']['tested'].update(commit='a' * 40),
                     lambda v: v['context'].update(check_name='sanitizers'),
                     lambda v: v['diff']['records'].clear(),
                     lambda v: v['documentation_validation'].update(status='failed'),
                     lambda v: v.update(policy={'version': 'forged'}),
                     lambda v: v.pop('diff')]
        for mutate in mutations:
            wrong = copy.deepcopy(expected); mutate(wrong)
            with self.assertRaisesRegex(q.AcquisitionError, 'receipt-source-or-outcomes-mismatch'):
                q.verify_receipt(wrong, expected)
        self.assertEqual(self.cli('start')[0].returncode, 0)
        run, _ = self.cli('finish', self.outcomes('DOCS_ONLY'), GITHUB_RUN_ATTEMPT='3')
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(b'BLOCKED', run.stdout)
        _, output = self.cli('start')
        (output / 'policy.json').unlink()
        self.assertNotEqual(self.cli('finish', self.outcomes('DOCS_ONLY'))[0].returncode, 0)
        self.cli('start')
        (output / 'policy.json').write_text('{"schema":1,"schema":2}')
        self.assertNotEqual(self.cli('finish', self.outcomes('DOCS_ONLY'))[0].returncode, 0)

    def test_full_skipped_missing_failed_and_suppressed_work(self):
        ctx, policy = self.full()
        self.assertEqual(policy['decision'], 'FULL')
        for outcome in ('skipped', 'missing', 'failure', 'cancelled'):
            steps = self.outcomes('FULL')
            if outcome == 'missing':
                steps.pop('qualify')
            else:
                steps['qualify'] = {'outcome': outcome, 'conclusion': outcome}
            value = q.receipt(ctx, policy, steps)
            self.assertIn(value['product_result'], ('FAILED', 'BLOCKED'), value)
            self.assertIn('obligation-not-satisfied:qualify', value['errors'])
        steps = self.outcomes('FULL')
        steps['qualify'] = {'outcome': 'failure', 'conclusion': 'success'}
        with self.assertRaises(q.AcquisitionError):
            q.receipt(ctx, policy, steps)
        self.cli('start')
        steps = self.outcomes('FULL'); steps['qualify'] = {'outcome': 'skipped', 'conclusion': 'skipped'}
        self.assertNotEqual(self.cli('finish', steps)[0].returncode, 0)
        # Forging the output that gates YAML cannot forge recomputation at finish.
        _, output = self.cli('start')
        forged = json.loads((output / 'policy.json').read_bytes())
        forged['evaluation']['decision'] = 'DOCS_ONLY'
        forged['evaluation']['validation']['status'] = 'passed'
        (output / 'policy.json').write_text(json.dumps(forged))
        run, output = self.cli('finish', self.outcomes('DOCS_ONLY'))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn('qualification-state-mismatch', json.loads((output / 'qualification.json').read_bytes())['errors'])

    def test_docs_invalid_validation_or_any_product_execution_blocks(self):
        ctx, policy = self.state()
        for name in ('dependencies', 'qualify'):
            steps = self.outcomes('DOCS_ONLY')
            steps[name] = {'outcome': 'success', 'conclusion': 'success'}
            self.assertEqual(q.receipt(ctx, policy, steps)['product_result'], 'BLOCKED')
        self.fixture.write(REPORT, '[Broken](missing.md)\n')
        head = self.fixture.commit()
        self.env.update(DOCS_HEAD=head, GITHUB_SHA=head, GITHUB_WORKFLOW_SHA=head)
        run, _ = self.cli('start')
        self.assertNotEqual(run.returncode, 0)
        self.assertNotIn('decision=DOCS_ONLY', (self.repo / 'step-output').read_text())
        run, output = self.cli('finish', self.outcomes('DOCS_ONLY'))
        self.assertNotEqual(run.returncode, 0)
        self.assertIn(json.loads((output / 'qualification.json').read_bytes())['product_result'], ('FAILED', 'BLOCKED'))

    def test_all_nine_categories_have_truthful_results(self):
        cases = [('docs/protocol/README.md', 'DOCS_ONLY'),
                 ('docs/adr/015-canonical-geometry-uses-millimeters-and-right-handed-coordinates.md', 'DOCS_ONLY'),
                 (REPORT, 'DOCS_ONLY'), ('product.cpp', 'FULL'), ('src/script.py', 'FULL'),
                 ('ui/Scan.qml', 'FULL'), ('CMakeLists.txt', 'FULL'), ('.github/workflows/test.yml', 'FULL'),
                 ('tests/test.py', 'FULL'), ('tests/fixtures/test.json', 'FULL'), ('docs/unknown.md', 'FULL')]
        for path, decision in cases:
            with self.subTest(path=path):
                self.fixture.git('reset', '--hard', self.fixture.base)
                self.fixture.write(path, '# Changed candidate\n')
                head = self.fixture.commit()
                self.env.update(DOCS_HEAD=head, GITHUB_SHA=head, GITHUB_WORKFLOW_SHA=head)
                ctx, policy = self.state()
                self.assertEqual(policy['decision'], decision)
                result = q.receipt(ctx, policy, self.outcomes(decision))
                self.assertEqual(result['product_result'], 'NOT_REQUIRED' if decision == 'DOCS_ONLY' else 'EXECUTED_SUCCESS')
                if decision == 'FULL':
                    self.assertNotEqual(q.receipt(ctx, policy, self.outcomes('DOCS_ONLY'))['product_result'], 'NOT_REQUIRED')

    def test_main_manual_missing_context_and_policy_changes(self):
        self.env.update(GITHUB_EVENT_NAME='workflow_dispatch', DOCS_BASE='', DOCS_HEAD='')
        ctx, policy = self.state()
        self.assertFalse(policy['blocked'], policy)
        self.assertEqual(q.receipt(ctx, policy, self.outcomes('FULL'))['product_result'], 'EXECUTED_SUCCESS')
        self.fixture.git('reset', '--hard', self.fixture.base)
        base, head, merge = self.fixture.pr()
        self.env.update(GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/7/merge',
                        DOCS_BASE=base, DOCS_HEAD=head, GITHUB_SHA=merge, GITHUB_WORKFLOW_SHA=merge,
                        GITHUB_BASE_REF='main', DOCS_TARGET_BRANCH='main')
        ctx, policy = self.state()
        self.assertEqual(policy['decision'], 'FULL')
        self.assertEqual(q.receipt(ctx, policy, self.outcomes('FULL'))['product_result'], 'EXECUTED_SUCCESS')
        self.env['GITHUB_RUN_ATTEMPT'] = '$(touch NEVER_EXECUTE)'
        self.assertNotEqual(self.cli('start')[0].returncode, 0)
        self.assertFalse((self.repo / 'NEVER_EXECUTE').exists())


if __name__ == '__main__':
    unittest.main()
