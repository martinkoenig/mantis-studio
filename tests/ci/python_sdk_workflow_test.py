"""Artifact workflow wiring, not hosted-interpreter qualification.

Uses the same YAML BaseLoader convention as compiler_cache_test.py. The shell
fixture executes the actual qualifier command but substitutes only the python
launcher: it proves argv/work-directory and failure propagation, not SDK behavior.
The full combined artifacts_test.py must still execute on every hosted interpreter.
"""
import copy
import os
from pathlib import Path
import shlex
import subprocess
import sys
import tempfile
import unittest

import yaml
from docs_workflow_test import full_view

ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = ROOT / '.github/workflows/python-sdk.yml'
RUNTIMES = ['3.10', '3.11', '3.12', '3.13', '3.14']
TOOLS = {'pip==25.1.1', 'build==1.2.2.post1', 'setuptools==75.8.2',
         'wheel==0.45.1', 'protoc-wheel-0==21.11', 'protobuf==3.20.0',
         'PyYAML==6.0.3'}
EVIDENCE = ['*.log', '*.json', '*.jsonl', 'command-regressions/',
            'dist-a/*', 'dist-b/*', 'rebuilt/*', 'pip-sdist-wheel/*',
            'control-before353/*', 'control-restored/*', 'frozen-inputs.zip']


def require(predicate, diagnostic):
    if not predicate:
        raise AssertionError(diagnostic)


def validate(workflow):
    """Fail closed on selection, overrides, shortened gates and lost evidence."""
    workflow = full_view('python-sdk.yml', workflow)
    require(workflow['permissions'] == {'contents': 'read'}, 'read-only permissions')
    require(set(workflow['on']) == {'pull_request', 'push', 'workflow_dispatch'}, 'events')
    require(workflow['on']['pull_request'] == '', 'unfiltered PR event')
    require(workflow['on']['push'] == {'branches': ['develop', 'main', 'integration/**']},
            'push branches')
    require(set(workflow['jobs']) == {'artifacts'}, 'single artifact job')
    job = workflow['jobs']['artifacts']
    require(job['strategy'] == {'fail-fast': 'false', 'matrix': {
        'python': RUNTIMES, 'runner': ['ubuntu-24.04'], 'machine': ['x86_64'],
        'include': [{'python': '3.12', 'runner': 'ubuntu-24.04-arm', 'machine': 'aarch64',
                     'suffix': ' (native ARM64)'}]}},
            'complete runtime matrix without exclusions')
    require(job['runs-on'] == '${{ matrix.runner }}', 'isolated hosted native Linux runner')
    require(job['name'] == 'python-artifacts (${{ matrix.python }})${{ matrix.suffix }}', 'runtime job identity')
    # No alternate interpreter, source path, shell defaults or failure suppression.
    for scope in (workflow, job):
        require(not ({'if', 'env', 'defaults', 'container', 'continue-on-error'} & set(scope)),
                'unconditional unmodified job context')
    steps = job['steps']
    require(len(steps) == 6, 'checkout/setup/tools/contract/qualifier/evidence sequence')
    checkout, setup, tools, contract, qualify, upload = steps
    require(checkout == {'uses': 'actions/checkout@v4',
                         'with': {'persist-credentials': 'false'}}, 'credential-free checkout')
    require(setup == {'uses': 'actions/setup-python@v5',
                      'with': {'python-version': '${{ matrix.python }}'}},
            'matrix-selected interpreter')
    for step in (tools, contract, qualify):
        require(set(step) <= {'name', 'env', 'run'}, 'unconditional fail-closed execution')
    require(tools.get('env') == {'PIP_ONLY_BINARY': ':all:'}, 'binary-only tools')
    argv = shlex.split(tools['run'])
    require(argv[:4] == ['python', '-m', 'pip', 'install'] and
            len(argv[4:]) == len(TOOLS) and set(argv[4:]) == TOOLS, 'exact pinned tools')
    require(contract.get('env', {}) == {} and contract['run'] ==
            'python -B tests/ci/python_sdk_workflow_test.py', 'unconditional workflow contract')
    require(qualify.get('env', {}) == {} and qualify['run'] ==
            'python -B tests/sdk/artifacts_test.py --work-dir "$RUNNER_TEMP/python-sdk-evidence" '
            '--expected-machine ${{ matrix.machine }} --expected-python ${{ matrix.python }}',
            'full qualifier without test selection or failure suppression')
    require(set(upload) == {'name', 'if', 'uses', 'with'} and
            upload['if'] == 'always()' and upload['uses'] == 'actions/upload-artifact@v4',
            'evidence on success and failure')
    require(upload['with'] == {
        'name': 'python-sdk-${{ matrix.python }}-${{ matrix.machine }}',
        'path': ''.join('${{ runner.temp }}/python-sdk-evidence/' + path + '\n'
                        for path in EVIDENCE),
        'if-no-files-found': 'error'}, 'complete runtime-separated evidence with missing-file error')
    return job


class WorkflowContract(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.original = WORKFLOW.read_bytes()
        cls.workflow = yaml.load(cls.original, Loader=yaml.BaseLoader)

    def test_current_workflow(self):
        validate(self.workflow)

    def test_real_shell_dispatch_preserves_full_argv_and_failure(self):
        job = validate(self.workflow)
        combinations = [(runtime, 'x86_64') for runtime in RUNTIMES] + [('3.12', 'aarch64')]
        for runtime, machine in combinations:
            # Setup's matrix expression is checked above; this launcher is a
            # dispatch fixture, deliberately NOT an installed-runtime substitute.
            with self.subTest(runtime=runtime, machine=machine), tempfile.TemporaryDirectory() as directory:
                root = Path(directory)
                launcher = root / 'python'
                receipt = root / 'argv'
                launcher.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$ARGV_RECEIPT"\n'
                                    'exit "$FIXTURE_EXIT"\n')
                launcher.chmod(0o755)
                runner_temp = root / ('runner space ' + runtime)
                for code in (0, 29):
                    env = dict(os.environ, PATH=str(root) + os.pathsep + os.environ['PATH'],
                               RUNNER_TEMP=str(runner_temp), ARGV_RECEIPT=str(receipt),
                               FIXTURE_EXIT=str(code))
                    # Actions resolves these matrix expressions before the shell.
                    script = job['steps'][4]['run'].replace('${{ matrix.machine }}', machine).replace(
                        '${{ matrix.python }}', runtime)
                    result = subprocess.run(['bash', '--noprofile', '--norc', '-e', '-o',
                                             'pipefail', '-c', script],
                                            env=env, cwd=ROOT, capture_output=True, timeout=10)
                    self.assertEqual(result.returncode, code, result.stderr)
                    self.assertEqual(receipt.read_text().splitlines(),
                                     ['-B', 'tests/sdk/artifacts_test.py', '--work-dir',
                                      str(runner_temp / 'python-sdk-evidence'),
                                      '--expected-machine', machine, '--expected-python', runtime])

    def test_qualifier_cli_exposes_every_matrix_runtime(self):
        # Exercise the actual parser, not a parallel copy of its choices. --help
        # needs no compiler wheel, so this also runs in native source qualifiers.
        result = subprocess.run([sys.executable, '-I', '-B', ROOT / 'tests/sdk/artifacts_test.py', '--help'],
                                cwd=ROOT, capture_output=True, text=True, timeout=10)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('--expected-python {' + ','.join(RUNTIMES) + '}', result.stdout)

    def test_wrong_wiring_is_rejected_and_original_is_unchanged(self):
        # Independently selected realistic regressions, not expected token counts.
        mutations = [
            ('omit 3.11', 'job/profile bypass',
             lambda w: w['jobs']['artifacts']['strategy']['matrix']['python'].remove('3.11')),
            ('omit 3.13', 'job/profile bypass',
             lambda w: w['jobs']['artifacts']['strategy']['matrix']['python'].remove('3.13')),
            ('omit native ARM', 'job/profile bypass',
             lambda w: w['jobs']['artifacts']['strategy']['matrix']['include'].clear()),
            ('fixed interpreter', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'python')['with'].update({'python-version': '3.12'})),
            ('conditional qualifier', 'unverified documentation exemption|FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'qualify').update({'if': "matrix.python != '3.13'"})),
            ('shortened qualifier', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'qualify').update({'run':
                 'python -B tests/sdk/artifacts_test.py --work-dir "$RUNNER_TEMP/python-sdk-evidence" -k archives'})),
            ('swallowed failure', 'unverified documentation exemption|FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'qualify').update({'continue-on-error': 'true'})),
            ('source import override', 'job/profile bypass',
             lambda w: w['jobs']['artifacts'].update({'env': {'PYTHONPATH': 'sdk/python'}})),
            ('source builds', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'tools')['env'].update({'PIP_ONLY_BINARY': ''})),
            ('unpinned tools', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'tools').update({'run':
                 next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'tools')['run'].replace('protobuf==3.20.0', 'protobuf')})),
            ('credential persistence', 'checkout identity/history',
             lambda w: w['jobs']['artifacts']['steps'][0]['with'].update({'persist-credentials': 'true'})),
            ('write authority', 'event/permissions/concurrency drift',
             lambda w: w['permissions'].update({'contents': 'write'})),
            ('success-only upload', 'unverified documentation exemption',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'evidence').update({'if': 'success()'})),
            ('missing cleanup receipts', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'evidence')['with'].update({'path':
                 next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'evidence')['with']['path'].replace(
                     '${{ runner.temp }}/python-sdk-evidence/command-regressions/\n', '')})),
            ('missing evidence ignored', 'FULL command/settings/evidence changed',
             lambda w: next(s for s in w['jobs']['artifacts']['steps'] if s.get('id') == 'evidence')['with'].update({'if-no-files-found': 'warn'})),
        ]
        validate(self.workflow)
        for name, diagnostic, mutate in mutations:
            with self.subTest(mutation=name):
                wrong = copy.deepcopy(self.workflow)
                mutate(wrong)
                with self.assertRaisesRegex(AssertionError, diagnostic) as rejected:
                    validate(wrong)
                print(f'REJECTED {name}: {rejected.exception}', flush=True)
                validate(self.workflow)
        self.assertEqual(WORKFLOW.read_bytes(), self.original)
        print('Original workflow bytes unchanged; restored contract GREEN', flush=True)


if __name__ == '__main__':
    unittest.main(verbosity=2)
