"""Per-job documentation exception and truthful FULL result receipts (stdlib only).

Receipts are evidence, not authorization by themselves. The controller must match
trusted provider run/job/attempt/source and finished job evidence before omission.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat

import ci_docs
from ci_shadow import AcquisitionError, LocalGit, require
from ci_shadow_policy import canonical, strict_json

SCHEMA = 'mantis-ci-qualification-v1'
POLICY = 'audited-documentation-v2'
LIMIT = 8_000_000
# Explicit existing job obligations. Conditions are checked against live YAML by
# offline controls; runtime requires each applicable step's actual outcome.
PRODUCT_STEPS = {
    ('build.yml', 'linux'): (
        ('dependencies', 'all'), ('cache-config', 'all'), ('cache-restore', 'optional'),
        ('cache-reset', 'all'), ('cache-policy', 'x64-off'), ('configure', 'all'),
        ('build', 'all'), ('test', 'all'), ('sdk-python', 'all'), ('sdk-tools', 'all'),
        ('sdk-controls', 'all'), ('sdk-qualification', 'all'), ('sdk-results', 'all'),
        ('ui-revision', 'studio-on'), ('ui-repeat', 'studio-on'), ('ui-diagnostic', 'optional'),
        ('capability-diagnostics', 'all'), ('ui-evidence', 'studio-on'),
        ('cache-trim', 'optional'), ('cache-save', 'optional'), ('ci-shadow-observation', 'all'),
        ('shadow-upload', 'shadow-success'), ('cache-summary', 'cache-config-success')),
    ('build.yml', 'sanitizers'): (
        ('dependencies', 'all'), ('cache-config', 'all'), ('cache-restore', 'optional'),
        ('cache-reset', 'all'), ('configure', 'all'), ('build', 'all'), ('test', 'all'),
        ('detector', 'all'), ('sdk-python', 'all'), ('sdk-tools', 'all'),
        ('sdk-controls', 'all'), ('sdk-qualification', 'all'), ('sdk-results', 'all'),
        ('capability-diagnostics', 'all'), ('cache-trim', 'optional'), ('cache-save', 'optional'),
        ('ci-shadow-observation', 'all'), ('shadow-upload', 'shadow-success'),
        ('cache-summary', 'cache-config-success')),
    ('python-control.yml', 'control'): (('dependencies', 'all'), ('qualify', 'all')),
    ('python-sdk.yml', 'artifacts'): (('python', 'all'), ('tools', 'all'), ('controls', 'all'),
                                    ('qualify', 'all'), ('evidence', 'all')),
    ('standalone-plugin-sdk.yml', 'installed-sdk'): (('controls', 'all'), ('qualify', 'all'),
                                                   ('evidence', 'all')),
    ('toolchain-provenance.yml', 'configured-toolchain'): (('capture', 'all'), ('dependencies', 'all'),
                                                         ('produce', 'all'), ('restore', 'all')),
}
SOURCE_FILES = ('tools/ci_docs.py', 'tools/ci_qualification.py', 'tools/ci_shadow.py',
                'tools/ci_shadow_policy.py')


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def read_json(path):
    # Owned receipts are still untrusted inputs; reject symlinks, special files,
    # excessive data and duplicate keys. No arbitrary paths come from contents.
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    try:
        before = os.fstat(fd)
        require(stat.S_ISREG(before.st_mode) and before.st_size <= LIMIT, 'invalid-receipt-file')
        with os.fdopen(fd, 'rb', closefd=False) as stream:
            raw = stream.read(LIMIT + 1)
        after = os.fstat(fd)
        require(len(raw) <= LIMIT and all(getattr(before, k) == getattr(after, k) for k in
                ('st_dev', 'st_ino', 'st_mode', 'st_size', 'st_mtime_ns', 'st_ctime_ns')),
                'receipt-mutated-or-oversized')
        return strict_json(raw)
    finally:
        os.close(fd)


def profile(env):
    workflow = env.get('CI_WORKFLOW_PATH', '')
    require(workflow.startswith('.github/workflows/'), 'invalid-workflow-path')
    filename = workflow.removeprefix('.github/workflows/')
    job = env.get('GITHUB_JOB', '')
    require((filename, job) in PRODUCT_STEPS, 'unsupported-qualification-job')
    runner, studio = env.get('CI_RUNNER', ''), env.get('CI_STUDIO', '')
    python, machine = env.get('CI_PYTHON', ''), env.get('CI_MACHINE', '')
    require(runner in ('ubuntu-24.04', 'ubuntu-24.04-arm'), 'unsupported-runner')
    if job == 'linux':
        require(studio in ('ON', 'OFF'), 'unsupported-studio-profile')
        name, suffix = f'linux ({runner}, {studio})', f'architecture-{runner}-{studio}'
    elif job == 'sanitizers':
        require(runner == 'ubuntu-24.04' and studio == 'OFF', 'unsupported-sanitizer-profile')
        name, suffix = 'sanitizers', 'architecture-sanitizers'
    elif job == 'artifacts':
        require(python in ('3.10', '3.11', '3.12', '3.13', '3.14') and
                ((runner == 'ubuntu-24.04' and machine == 'x86_64') or
                 (runner == 'ubuntu-24.04-arm' and machine == 'aarch64' and python == '3.12')),
                'unsupported-python-profile')
        name = f'python-artifacts ({python})' + (' (native ARM64)' if machine == 'aarch64' else '')
        suffix = f'python-artifacts-{python}-{machine}'
    else:
        names = {'control': ('Python control', 'python-control'),
                 'installed-sdk': ('installed-sdk', 'standalone-sdk'),
                 'configured-toolchain': ('configured-toolchain', 'configured-toolchain')}
        prefix, artifact = names[job]
        name, suffix = f'{prefix} ({runner})', f'{artifact}-{runner}'
    return {'workflow_path': workflow, 'job_id': job, 'check_name': name, 'runner': runner,
            'studio': studio, 'python': python, 'machine': machine,
            'artifact_name': 'ci-qualification-v1-' + suffix + '-attempt-' + env.get('GITHUB_RUN_ATTEMPT', '')}


def context(repository, env):
    identity = profile(env)
    repo = env.get('GITHUB_REPOSITORY', '')
    require(re.fullmatch(r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repo) is not None,
            'invalid-repository-identity')
    run, attempt = env.get('GITHUB_RUN_ID', ''), env.get('GITHUB_RUN_ATTEMPT', '')
    require(all(re.fullmatch(r'[1-9][0-9]{0,19}', v) for v in (run, attempt)), 'invalid-run-identity')
    git = LocalGit(repository)
    tested = git.identity(env.get('GITHUB_SHA'))
    require(git.run('rev-parse', '--verify', 'HEAD').decode().strip() == tested['commit'],
            'checkout-sha-mismatch')
    workflow_source = env.get('GITHUB_WORKFLOW_SHA', '')
    git.identity(workflow_source)
    path = identity['workflow_path']
    require(git.run('cat-file', 'blob', workflow_source + ':' + path, limit=262_144) ==
            git.run('cat-file', 'blob', tested['commit'] + ':' + path, limit=262_144),
            'workflow-source-mismatch')
    require(env.get('GITHUB_WORKFLOW_REF', '').startswith(repo + '/' + path + '@'),
            'workflow-ref-mismatch')
    pins = {}
    for path in SOURCE_FILES:
        raw = git.run('cat-file', 'blob', tested['commit'] + ':' + path, limit=262_144)
        require(raw == Path(__file__).with_name(Path(path).name).read_bytes(), 'uncommitted-policy-code')
        pins[path] = digest(raw)
    return {'repository': repo, **identity, 'workflow_source_revision': workflow_source,
            'workflow_ref': env['GITHUB_WORKFLOW_REF'], 'run_id': int(run), 'run_attempt': int(attempt),
            'event': env.get('GITHUB_EVENT_NAME', ''), 'ref': env.get('GITHUB_REF', ''),
            'target_branch': env.get('DOCS_TARGET_BRANCH', ''), 'tested': tested,
            'policy': {'version': POLICY, 'sha256': digest(canonical(pins)), 'source_sha256': pins}}


def evaluate(repository, env):
    result = ci_docs.classify(repository, *ci_docs.event_environment(env),
                              target_branch=env.get('DOCS_TARGET_BRANCH'),
                              repository_identity=env.get('GITHUB_REPOSITORY'))
    result['validation'] = ci_docs.validate(repository, result)
    result['decision'] = ('DOCS_ONLY' if result['proposed_qualification'] == 'DOCS_ONLY' and
                          result['validation']['status'] == 'passed' else 'FULL')
    # Unsupported manual/branch contexts are ordinary FULL, not an exemption.
    fatal = [e for e in result['errors'] if e not in ('unsupported-event', 'submodule-change-unqualified')]
    result['blocked'] = bool(fatal or result['validation']['status'] == 'failed')
    result['effective_qualification'] = result['decision']
    return result


def applies(kind, ctx, outcomes):
    if kind == 'optional':
        return None  # Cache optimization/failure diagnostics are never product coverage.
    if kind == 'studio-on':
        return ctx['studio'] == 'ON'
    if kind == 'x64-off':
        return ctx['runner'] == 'ubuntu-24.04' and ctx['studio'] == 'OFF'
    if kind == 'shadow-success':
        return outcomes.get('ci-shadow-observation', {}).get('outcome') == 'success'
    if kind == 'cache-config-success':
        return outcomes.get('cache-config', {}).get('outcome') == 'success'
    require(kind == 'all', 'unknown-obligation-kind')
    return True


def check_outcomes(ctx, policy, outcomes):
    require(isinstance(outcomes, dict) and len(outcomes) <= 64, 'invalid-step-evidence')
    rows, errors, failed = [], [], False
    docs = policy['decision'] == 'DOCS_ONLY' and not policy['blocked']
    mandatory = [('checkout', 'all'), ('docs-policy', 'all')]
    if ctx['job_id'] == 'linux' and ctx['runner'] == 'ubuntu-24.04' and ctx['studio'] == 'OFF':
        mandatory.append(('docs-policy-tests', 'all'))
    product = PRODUCT_STEPS[Path(ctx['workflow_path']).name, ctx['job_id']]
    for step, kind in (*mandatory, *product):
        is_product = step not in dict(mandatory)
        expected = False if docs and is_product else applies(kind, ctx, outcomes)
        observed = outcomes.get(step, {})
        outcome, conclusion = observed.get('outcome', 'missing'), observed.get('conclusion', 'missing')
        require(outcome in ('success', 'failure', 'cancelled', 'skipped', 'missing') and
                conclusion == outcome, 'invalid-or-suppressed-step-outcome')
        if outcome in ('failure', 'cancelled'):
            failed = True
        if outcome == 'missing' or (expected is True and outcome != 'success') or (
                expected is False and outcome != 'skipped'):
            errors.append('obligation-not-satisfied:' + step)
        rows.append({'id': step, 'scope': 'product' if is_product else 'policy',
                     'requirement': 'REQUIRED' if expected else 'OPTIONAL' if expected is None else 'NOT_REQUIRED',
                     'outcome': outcome, 'conclusion': conclusion})
    if policy['blocked']:
        errors.append('policy-acquisition-or-validation-blocked')
    status = ('FAILED' if failed else 'BLOCKED') if errors or failed else (
        'NOT_REQUIRED' if docs else 'EXECUTED_SUCCESS')
    return status, rows, sorted(errors)


def receipt(ctx, policy, outcomes):
    result, obligations, errors = check_outcomes(ctx, policy, outcomes)
    acquisition = policy['acquisition']
    return {'schema': SCHEMA, 'policy': ctx['policy'], 'context': {k: v for k, v in ctx.items() if k != 'policy'},
            'identities': acquisition['identities'], 'diff': acquisition['diff'],
            'decision': policy['decision'], 'reasons': policy['reasons'],
            'documentation_validation': policy['validation'], 'product_result': result,
            'obligations': obligations, 'errors': errors}


def verify_receipt(value, expected):
    """Exact local consumer control; provider authentication remains external."""
    require(isinstance(value, dict) and canonical(value) == canonical(expected), 'receipt-source-or-outcomes-mismatch')
    require(value['schema'] == SCHEMA and value['product_result'] in
            ('NOT_REQUIRED', 'EXECUTED_SUCCESS', 'FAILED', 'BLOCKED'), 'invalid-receipt-schema')
    if value['product_result'] == 'NOT_REQUIRED':
        require(value['decision'] == 'DOCS_ONLY' and value['diff']['complete'] is True and
                value['documentation_validation']['status'] == 'passed', 'invalid-docs-exemption')
    return value['product_result'] in ('NOT_REQUIRED', 'EXECUTED_SUCCESS')


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('phase', choices=('start', 'finish'))
    parser.add_argument('--repository', type=Path, default=Path('.'))
    parser.add_argument('--output', type=Path, default=Path('build/ci-qualification'))
    args = parser.parse_args(argv)
    args.output.mkdir(parents=True, exist_ok=True)
    ctx = policy = None
    try:
        ctx = context(args.repository, os.environ)
        policy = evaluate(args.repository, os.environ)
        require(LocalGit(args.repository).run('rev-parse', '--verify', 'HEAD').decode().strip() ==
                ctx['tested']['commit'], 'checkout-changed-during-qualification')
        state = {'schema': SCHEMA, 'context': ctx, 'evaluation': policy}
        path = args.output / 'policy.json'
        if args.phase == 'start':
            raw_state = canonical(state)
            require(len(raw_state) <= LIMIT, 'qualification-state-limit')
            path.write_bytes(raw_state)
            if 'GITHUB_OUTPUT' in os.environ:
                with open(os.environ['GITHUB_OUTPUT'], 'a') as out:
                    # No eligibility output on failure: never grant an exemption.
                    out.write('decision=' + ('BLOCKED' if policy['blocked'] else policy['decision']) + '\n')
            return int(policy['blocked'])
        saved = read_json(path)
        require(canonical(saved) == canonical(state), 'qualification-state-mismatch')
        outcomes = strict_json(os.environ.get('CI_STEP_OUTCOMES', '').encode())
        value = receipt(ctx, policy, outcomes)
        verify_receipt(value, receipt(ctx, policy, outcomes))
    except (AcquisitionError, ValueError, OSError, UnicodeError) as exc:
        # No invented identity or diff if setup/reporting could not bind it.
        error = str(exc) if isinstance(exc, AcquisitionError) else 'invalid-qualification-input'
        if ctx is not None and policy is not None:
            value = receipt(ctx, policy, {})
            value['product_result'] = 'BLOCKED'
            value['errors'] = [error, *value['errors']]
        else:
            value = {'schema': SCHEMA, 'policy': None, 'context': None, 'identities': {}, 'diff': None,
                     'decision': 'FULL', 'reasons': ['qualification-binding-unavailable'],
                     'documentation_validation': None, 'product_result': 'BLOCKED',
                     'obligations': [], 'errors': [error]}
        if args.phase == 'start':
            (args.output / 'policy.json').write_bytes(canonical(value))
            return 1
    raw = canonical(value)
    require(len(raw) <= LIMIT, 'qualification-output-limit')
    (args.output / 'qualification.json').write_bytes(raw)
    summary = {'schema': SCHEMA, 'product_result': value['product_result'],
               'decision': value.get('decision', 'UNKNOWN'), 'errors': value['errors']}
    line = 'MANTIS_CI_QUALIFICATION_V1 ' + json.dumps(summary, sort_keys=True)
    print(line)
    if 'GITHUB_STEP_SUMMARY' in os.environ:
        with open(os.environ['GITHUB_STEP_SUMMARY'], 'a') as out:
            out.write('```text\n' + line + '\n```\nProduct NOT_REQUIRED is not product PASS.\n')
    return int(value['product_result'] not in ('NOT_REQUIRED', 'EXECUTED_SUCCESS'))


if __name__ == '__main__':
    raise SystemExit(main())
