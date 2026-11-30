"""Structural and executable expression controls for every live workflow.

Uses available PyYAML only in local/FULL controls. The docs runtime needs stdlib.
No product command, package manager, tool installation or network is executed.
"""
import copy
import ast
import hashlib
import importlib.util
import shutil
import tempfile
import zipfile
import fnmatch
import itertools
import json
from pathlib import Path
import sys
import unittest

import yaml
import docs_ci_test as docs_tests
from workflow_expression import expression
ROOT = docs_tests.ROOT
sys.path.insert(0, str(ROOT / 'tools'))
import ci_qualification as q

BASELINE = json.loads((ROOT / 'tests/fixtures/ci/full-workflow-steps.json').read_text())
FULL = "${{ steps.docs-policy.outputs.decision != 'DOCS_ONLY' }}"


def guarded(old):
    if not old:
        return FULL
    return '${{ (' + old.strip().removeprefix('${{').removesuffix('}}').strip() + ") && steps.docs-policy.outputs.decision != 'DOCS_ONLY' }}"


def validate_workflow(filename, workflow):
    baseline = BASELINE[filename]
    assert {k: v for k, v in workflow.items() if k != 'jobs'} == {
        k: v for k, v in baseline.items() if k != 'jobs'}, 'event/permissions/concurrency drift'
    assert set(workflow['jobs']) == set(baseline['jobs']), 'job inventory drift'
    for name, job in workflow['jobs'].items():
        original = baseline['jobs'][name]
        assert {k: v for k, v in job.items() if k != 'steps'} == {
            k: v for k, v in original.items() if k != 'steps'}, 'job/profile bypass'
        steps = job['steps']
        ids = [s.get('id') for s in steps if s.get('id')]
        assert len(set(ids)) == len(ids), 'duplicate step ID'
        checkout = steps[0]
        assert checkout == {'uses': 'actions/checkout@v4', 'id': 'checkout',
                            'with': {'persist-credentials': 'false', 'fetch-depth': '0'}}, 'checkout identity/history'
        observe = steps[1]
        assert set(observe) == {'name', 'id', 'env', 'run'}, 'policy suppression'
        assert observe['id'] == 'docs-policy' and observe['run'] == 'python3 -B tools/ci_qualification.py start', 'policy path'
        env = observe['env']
        expected = {'CI_WORKFLOW_PATH': '.github/workflows/' + filename,
                    'DOCS_BASE': '${{ github.event.pull_request.base.sha || github.event.before }}',
                    'DOCS_HEAD': '${{ github.event.pull_request.head.sha || github.event.after }}',
                    'DOCS_TARGET_BRANCH': '${{ github.event.pull_request.base.ref || github.ref_name }}',
                    'DOCS_EVENT_REPOSITORY': '${{ github.event.repository.full_name }}',
                    'DOCS_BASE_REPOSITORY': '${{ github.event.pull_request.base.repo.full_name || github.repository }}'}
        matrix = {'CI_RUNNER': '${{ matrix.runner }}'}
        if name == 'linux': matrix['CI_STUDIO'] = '${{ matrix.studio }}'
        if name == 'sanitizers': matrix = {'CI_RUNNER': 'ubuntu-24.04', 'CI_STUDIO': 'OFF'}
        if name == 'artifacts': matrix.update(CI_PYTHON='${{ matrix.python }}', CI_MACHINE='${{ matrix.machine }}')
        assert env == {**expected, **matrix}, 'event/profile wiring'
        registry = q.PRODUCT_STEPS[filename, name]
        product = [s for s in steps if s.get('id') in dict(registry)]
        assert [s['id'] for s in product] == [s[0] for s in registry], 'missing/reordered FULL obligation'
        assert len(product) == len(original['steps']) - 1
        for current, old in zip(product, original['steps'][1:]):
            assert current['if'] == guarded(old.get('if')), 'unverified documentation exemption or FULL bypass'
            actual = {k: v for k, v in current.items() if k not in ('id', 'if')}
            expected_step = {k: v for k, v in old.items() if k not in ('id', 'if')}
            if current['id'] == 'cache-policy':
                expected_step['run'] = ('python3 -B tests/ci/compiler_cache_test.py\n'
                                        'python3 -B tests/ci/docs_workflow_test.py\n')
            assert actual == expected_step, 'FULL command/settings/evidence changed: ' + current['id']
        controls = [s for s in steps if s.get('id') == 'docs-policy-tests']
        if name == 'linux':
            assert len(controls) == 1 and controls[0]['if'] == "${{ matrix.runner == 'ubuntu-24.04' && matrix.studio == 'OFF' }}"
            assert controls[0]['run'] == ('python3 -B tests/ci/docs_ci_test.py\npython3 -B tests/ci/qualification_test.py\n')
        else: assert not controls
        finish, upload = steps[-2:]
        assert finish['id'] == 'qualification-result' and finish['if'] == '${{ always() }}', 'final checker skipped'
        assert finish['run'] == 'python3 -B tools/ci_qualification.py finish', 'final checker path'
        assert finish['env'] == {**env, 'CI_STEP_OUTCOMES': '${{ toJSON(steps) }}'}, 'observed outcome wiring'
        assert upload['if'] == '${{ always() }}' and upload['uses'] == 'actions/upload-artifact@v4', 'receipt suppressed'
        assert upload['with']['path'] == 'build/ci-qualification/qualification.json' and upload['with']['if-no-files-found'] == 'error'
        assert upload['with']['retention-days'] == '14'
        assert len(steps) == len(product) + 4 + len(controls), 'unreviewed command/action'
        assert all('continue-on-error' not in s for s in steps), 'suppressed failure'


def full_view(filename, workflow):
    """Retained FULL oracles receive actual payloads only after active validation.

    This is never an admission path: any weakened/missing live condition fails
    before normalization. Command bodies/settings come from current YAML.
    """
    validate_workflow(filename, workflow)
    result = copy.deepcopy(workflow)
    for job, value in result['jobs'].items():
        old = BASELINE[filename]['jobs'][job]['steps']
        current = value['steps']
        original = [copy.deepcopy(current[0])] + [copy.deepcopy(s) for s in current
                      if s.get('id') in dict(q.PRODUCT_STEPS[filename, job])]
        for step, before in zip(original, old):
            if 'id' not in before: step.pop('id', None)
            if 'if' not in before: step.pop('if', None)
            else: step['if'] = before['if']
            if step.get('uses') == 'actions/checkout@v4':
                step.pop('with', None)
                if 'with' in before: step['with'] = before['with']
            if step.get('id') == 'cache-policy' or step.get('name') == 'Check cache and workflow policy':
                step['run'] = step['run'].removesuffix('\npython3 -B tests/ci/docs_workflow_test.py\n')
        value['steps'] = original
    return result


def instances(filename, workflow):
    for job, value in workflow['jobs'].items():
        matrix = value.get('strategy', {}).get('matrix', {})
        fields = {k: v for k, v in matrix.items() if k != 'include'}
        for values in itertools.product(*fields.values()):
            yield job, dict(zip(fields, values))
        for row in matrix.get('include', []):
            yield job, row


def step_context(decision, matrix, event='pull_request', ref='refs/pull/7/merge'):
    return {'steps.docs-policy.outputs.decision': decision, 'matrix.runner': matrix.get('runner', 'ubuntu-24.04'),
            'matrix.studio': matrix.get('studio', 'OFF'),
            'runner.arch': 'ARM64' if matrix.get('runner') == 'ubuntu-24.04-arm' else 'X64',
            'github.event_name': event, 'github.ref': ref, 'steps.cache-restore.outputs.cache-hit': 'false',
            'steps.cache-config.outcome': 'success', 'steps.ci-shadow-observation.outcome': 'success'}


def selected(step, context, success=True):
    condition = step.get('if', '')
    # GitHub applies implicit success() unless an explicit status function occurs.
    if not any(s in condition for s in ('always()', 'success()', 'failure()', 'cancelled()')) and not success:
        return False
    return expression(condition, context, success) if condition else success


class AllWorkflows(unittest.TestCase):
    def setUp(self):
        self.workflows = {p.name: yaml.load(p.read_text(), Loader=yaml.BaseLoader)
                          for p in (ROOT / '.github/workflows').iterdir() if p.is_file()}

    def test_complete_inventory_and_full_commands_are_preserved(self):
        self.assertEqual(set(self.workflows), set(BASELINE) | {'agent-efficiency.yml'})
        for filename in BASELINE:
            validate_workflow(filename, self.workflows[filename])
        linux = self.workflows['build.yml']['jobs']['linux']
        self.assertNotIn('name', linux)  # Preserve Actions' existing matrix names.
        self.assertNotIn('name', self.workflows['build.yml']['jobs']['sanitizers'])
        self.assertEqual(sum(1 for f in BASELINE if 'pull_request' in self.workflows[f]['on']
                             for _ in instances(f, self.workflows[f])), 17)
        self.assertEqual(sum(1 for f in BASELINE if 'push' in self.workflows[f]['on']
                             for _ in instances(f, self.workflows[f])), 15)

    def test_zero_product_reachability_for_actual_eligible_git_event(self):
        fixture = docs_tests.DocumentationPolicy(); fixture.setUp(); self.addCleanup(fixture.doCleanups)
        head = fixture.changed()
        policy = q.evaluate(fixture.repo, fixture.environment(head))
        self.assertEqual(policy['decision'], 'DOCS_ONLY')
        for filename in BASELINE:
            workflow = self.workflows[filename]
            validate_workflow(filename, workflow)
            for job, matrix in instances(filename, workflow):
                registry = q.PRODUCT_STEPS[filename, job]
                for step in workflow['jobs'][job]['steps']:
                    if step.get('id') in dict(registry):
                        self.assertFalse(selected(step, step_context(policy['decision'], matrix)), (filename, job, step))
        # This excludes every product action/setup/dependency/artifact as well as
        # shell commands, not just compilers. Classifier/tests/checker/upload remain.

    def test_full_missing_classifier_failure_and_event_obligations(self):
        for filename in BASELINE:
            for job, matrix in instances(filename, self.workflows[filename]):
                for event, ref in [('pull_request', 'refs/pull/7/merge'), ('push', 'refs/heads/develop'),
                                   ('push', 'refs/heads/main'), ('workflow_dispatch', 'refs/heads/develop')]:
                    if event not in self.workflows[filename]['on']:
                        continue
                    for decision in ('FULL', '', 'BLOCKED'):
                        context = step_context(decision, matrix, event, ref)
                        steps = self.workflows[filename]['jobs'][job]['steps']
                        profile_env = {'CI_WORKFLOW_PATH': '.github/workflows/'+filename, 'GITHUB_JOB': job,
                                       'CI_RUNNER': matrix.get('runner', 'ubuntu-24.04'),
                                       'CI_STUDIO': matrix.get('studio', 'OFF') if job in ('linux','sanitizers') else '',
                                       'CI_PYTHON': matrix.get('python',''), 'CI_MACHINE': matrix.get('machine',''),
                                       'GITHUB_RUN_ATTEMPT': '1'}
                        ctx = q.profile(profile_env)
                        states = {s['id']: {'outcome': 'success' if selected(s, context) else 'skipped',
                                           'conclusion': 'success' if selected(s, context) else 'skipped'}
                                  for s in steps if s.get('id') and s.get('id') != 'qualification-result'}
                        status, _, errors = q.check_outcomes(ctx, {'decision':'FULL','blocked':False}, states)
                        self.assertEqual(status, 'EXECUTED_SUCCESS', (filename, job, errors))
                        # A prior classification failure must still reach final checker.
                        final = steps[-2]
                        self.assertTrue(selected(final, context, success=False))
                        actual_artifact = steps[-1]['with']['name'].replace('${{ github.run_attempt }}','1')
                        for k,v in matrix.items():actual_artifact=actual_artifact.replace('${{ matrix.'+k+' }}',v)
                        self.assertEqual(actual_artifact, ctx['artifact_name'])

    def test_source_defined_agent_efficiency_is_additional_path_scoped_tooling(self):
        workflow = self.workflows['agent-efficiency.yml']
        self.assertEqual(set(workflow['jobs']), {'analyzer'})
        self.assertEqual(workflow['permissions'], {'contents':'read'})
        expected = ['tools/agent_efficiency.py','tests/unit/agent_efficiency_test.py',
                    'tests/fixtures/agent-efficiency/**','.github/workflows/agent-efficiency.yml']
        for event in ('push','pull_request'):
            self.assertEqual(workflow['on'][event], {'paths': expected})
            for path in q.ci_docs.ALLOWLIST:
                self.assertFalse(any(fnmatch.fnmatchcase(path,p) for p in expected))
        self.assertEqual(workflow['jobs']['analyzer']['steps'][-1]['run'],
                         'python3 -B -m unittest discover -s tests/unit -p agent_efficiency_test.py -v')

    def test_workflow_helper_inputs_remain_in_qualification_snapshots(self):
        expected = {'tests/ci/docs_workflow_test.py', 'tests/ci/docs_ci_test.py',
                    'tests/ci/workflow_expression.py', 'tests/fixtures/ci/full-workflow-steps.json',
                    'tools/ci_qualification.py', 'tools/ci_docs.py', 'tools/ci_shadow.py',
                    'tools/ci_shadow_policy.py'}
        for name in ('tests/sdk/artifacts_test.py', 'tests/qualification/python-control/run.py'):
            module = ast.parse((ROOT / name).read_text())
            definition, = [n for n in module.body if isinstance(n, ast.Assign) and
                            any(isinstance(t, ast.Name) and t.id == 'WORKFLOW_CONTROL_INPUTS' for t in n.targets)]
            self.assertEqual(set(ast.literal_eval(definition.value)), expected)
            # Execute the actual expression used to construct each input list,
            # with calls outside this newly reviewed prefix left to existing tests.
            assignment, = [n for n in ast.walk(module) if isinstance(n, ast.Assign) and
                           any(isinstance(t, ast.Name) and t.id == 'inputs' for t in n.targets) and
                           isinstance(n.value, ast.List) and n.value.elts and
                           isinstance(n.value.elts[0], ast.Starred)]
            generator, = [e.value for e in assignment.value.elts if isinstance(e, ast.Starred)
                            and any(isinstance(n, ast.Name) and n.id == 'WORKFLOW_CONTROL_INPUTS'
                                    for n in ast.walk(e.value))]
            tree = ast.Expression(body=generator)
            values = eval(compile(tree, '<actual-input-list>', 'eval'),
                          {'REPO':ROOT, 'ROOT':ROOT, 'WORKFLOW_CONTROL_INPUTS':tuple(expected)})
            self.assertEqual(set(values), {ROOT / p for p in expected})
        spec = importlib.util.spec_from_file_location('artifact_export_control', ROOT / 'tests/sdk/artifacts_test.py')
        exporter = importlib.util.module_from_spec(spec); spec.loader.exec_module(exporter)
        with tempfile.TemporaryDirectory(prefix='qualification-export-') as tmp:
            work = Path(tmp); hashes = {}
            for relative in expected:
                target = work / 'frozen-inputs' / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                shutil.copyfile(ROOT / relative, target)
                hashes[relative] = hashlib.sha256(target.read_bytes()).hexdigest()
            exporter.write_frozen_input_export(work, hashes)
            with zipfile.ZipFile(work / 'frozen-inputs.zip') as archive:
                self.assertEqual(set(archive.namelist()), {'frozen-inputs/'+p for p in expected})
                for p, digest in hashes.items():
                    self.assertEqual(hashlib.sha256(archive.read('frozen-inputs/'+p)).hexdigest(), digest)

    def test_bypass_mutations_fail_and_exact_restoration_passes(self):
        filename='build.yml'; original=self.workflows[filename]
        for mutation in ('remove-test','broaden-condition','skip-test','suppress-final','new-action'):
            wrong=copy.deepcopy(original); steps=wrong['jobs']['linux']['steps']
            test=next(s for s in steps if s.get('id')=='test')
            if mutation=='remove-test':steps.remove(test)
            if mutation=='broaden-condition':test['if']="${{ matrix.studio == 'ON' }}"
            if mutation=='skip-test':test['if']='false'
            if mutation=='suppress-final':steps[-2]['if']='success()'
            if mutation=='new-action':steps.insert(2,{'uses':'actions/setup-python@v5'})
            with self.assertRaises(AssertionError, msg=mutation):validate_workflow(filename,wrong)
            validate_workflow(filename,original)


if __name__ == '__main__':
    unittest.main()
