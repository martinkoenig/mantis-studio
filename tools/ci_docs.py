"""Offline narrow documentation qualification; unknown and product deltas stay FULL."""
import argparse
import json
import os
from pathlib import Path
import posixpath
import re

from ci_shadow import AcquisitionError, LocalGit, collect, require

# Reviewed informational reports only. Changes here themselves require FULL.
ALLOWLIST = frozenset({
    'docs/engineering/apt-dependency-phase-evidence.md',
    'docs/engineering/studio-bridge-build-baseline.md',
    'docs/engineering/studio-app-bridge-pair.md',
    'docs/engineering/project-capabilities-startup.md',
    'docs/protocol/README.md',
    'docs/adr/015-canonical-geometry-uses-millimeters-and-right-handed-coordinates.md',
})
MAX_DOCUMENT = 262_144
MAX_VALIDATION_BYTES = 1_048_576
MAX_LINKS = 256
MAX_LINE = 8192


def classify(repository, event, ref, base, head, merge=None, preflight_errors=(), *,
             target_branch=None, repository_identity=None):
    """Acquire every delta entry; never invoke the dependency graph/classifier."""
    errors = list(preflight_errors)
    if any(v is not None and (not isinstance(v, str) or len(v) > 200)
           for v in (event, ref, base, head, merge, target_branch, repository_identity)):
        errors.append('invalid-event-input')
        event, ref, base, head, merge = 'unsupported', '', '', '', None
        target_branch, repository_identity = None, None
    if not isinstance(repository_identity, str) or not re.fullmatch(
            r'[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+', repository_identity):
        errors.append('invalid-repository-identity')
    acquisition, _ = collect(repository, event, ref, base, head, merge, errors)
    reasons = list(acquisition['errors'])
    if target_branch != 'develop':
        reasons.append('unsupported-target-branch')
    if event == 'push' and ref != 'refs/heads/develop':
        reasons.append('unsupported-push-ref')
    policy_errors = []
    if acquisition['diff']['complete'] and not reasons:
        git = LocalGit(repository)
        try:
            # Reject missing history and non-forward pushes, including a force push
            # whose final diff happens to contain only prose.
            git.run('rev-list', '--parents', base, acquisition['tested_commit'], limit=1_048_576)
            try:
                git.run('merge-base', '--is-ancestor', base, acquisition['tested_commit'])
            except AcquisitionError as exc:
                if exc.returncode == 1 and not exc.cleanup_errors:
                    raise AcquisitionError('unsupported-nonforward-history') from None
                raise
            records = acquisition['diff']['records']
            if not records:
                reasons.append('empty-delta')
            for row in records:
                if (row['status'] != 'M' or row['old_mode'] != '100644' or
                        row['new_mode'] != '100644' or row['old_path'] is not None or
                        row['path'] not in ALLOWLIST):
                    reasons.append('ineligible-delta-entry')
                else:
                    for oid in (row['old_object'], row['new_object']):
                        require(git.run('cat-file', '-t', oid).strip() == b'blob', 'document-not-blob')
            require(git.resolve_ref(ref) == acquisition['tested_commit'], 'event-ref-changed-during-policy')
            require(git.run('rev-parse', '--verify', 'HEAD').decode().strip() == acquisition['tested_commit'],
                    'checkout-changed-during-policy')
        except AcquisitionError as exc:
            policy_errors = [str(exc), *exc.cleanup_errors]
            reasons += policy_errors
    return {'schema': 'mantis-docs-policy-v2', 'policy': 'audited-documentation-v2',
            'repository': repository_identity, 'target_branch': target_branch,
            'proposed_qualification': 'FULL' if reasons else 'DOCS_ONLY',
            'effective_qualification': 'FULL', 'execution_authorized': False,
            'closure_complete': False, 'product_tests_executed': False,
            'reasons': sorted(set(reasons)),
            'errors': acquisition['errors'] + policy_errors, 'acquisition': acquisition}


class CommittedValidator:
    def __init__(self, git, commit):
        self.git, self.commit = git, commit
        self.bytes = 0
        self.links = 0

    def entry(self, path):
        # Literal pathspec and an exact name/mode/type check; no worktree opens.
        raw = self.git.run('ls-tree', '-z', self.commit, '--', ':(literal)' + path)
        require(raw.endswith(b'\0') and raw.count(b'\0') == 1, 'link-target-missing-or-ambiguous')
        meta, name = raw[:-1].split(b'\t', 1)
        require(name == path.encode('ascii'), 'link-target-mismatch')
        fields = meta.split(b' ')
        require(len(fields) == 3 and fields[:2] == [b'100644', b'blob'] and
                re.fullmatch(rb'[0-9a-f]{40}', fields[2]), 'link-target-not-ordinary-blob')
        return fields[2].decode('ascii')

    def document(self, path, oid):
        require(self.entry(path) == oid, 'document-object-mismatch')
        data = self.git.run('cat-file', 'blob', oid, limit=MAX_DOCUMENT)
        self.bytes += len(data)
        require(self.bytes <= MAX_VALIDATION_BYTES, 'validation-byte-limit')
        try:
            text = data.decode('utf-8')
        except UnicodeError:
            raise AcquisitionError('document-invalid-utf8') from None
        require(not any(ord(c) < 32 and c not in '\n\t' or ord(c) == 127 for c in text),
                'document-nontext-or-cr')
        require(not text or text.endswith('\n'), 'document-missing-final-newline')
        fence = None
        inline_code = False
        for line in text.splitlines():
            require(len(line) <= MAX_LINE, 'document-line-limit')
            require(line == line.rstrip(' \t'), 'document-trailing-whitespace')
            require(not re.match(r'^\s*(?:<{7}|={7}|>{7}|\|{7})(?:\s|$)', line),
                    'document-conflict-marker')
            marker = re.match(r'^ {0,3}(`{3,}|~{3,})(.*)$', line)
            if marker:
                require(not inline_code, 'unsupported-inline-code')
                token, rest = marker.groups()
                if fence is None:
                    fence = token
                elif token[0] == fence[0] and len(token) >= len(fence) and not rest.strip():
                    fence = None
                continue
            if fence:
                continue
            # Intentionally limited syntax. Unsupported references/HTML/destinations
            # fail explicitly rather than being silently certified as checked links.
            # Remove inline code spans; commands/content are never executed.
            require('``' not in line, 'unsupported-inline-code')
            visible = []
            for character in line:
                if character == '`':
                    inline_code = not inline_code
                elif not inline_code:
                    visible.append(character)
            line = ''.join(visible)
            require(not re.search(r'\]\[|^ {0,3}\[[^]]+\]:|<(?:a|img)\b', line, re.I),
                    'unsupported-link-syntax')
            starts = list(re.finditer(r'\]\(', line))
            links = list(re.finditer(r'!?\[[^\[\]\\]*\]\(([^()\s\\]+)\)', line))
            require(len(starts) == len(links), 'unsupported-link-syntax')
            for link in links:
                self.links += 1
                require(self.links <= MAX_LINKS, 'validation-link-limit')
                target = link.group(1)
                if target.startswith(('https://', 'http://', 'mailto:')):
                    continue  # External destinations are counted, never fetched.
                require(re.fullmatch(r'[A-Za-z0-9_./-]+', target) is not None and
                        not target.startswith('/') and not target.endswith('/'), 'unsupported-local-link')
                resolved = posixpath.normpath(posixpath.join(posixpath.dirname(path), target))
                require(resolved != '..' and not resolved.startswith('../'), 'local-link-outside-tree')
                self.entry(resolved)  # ls-tree never follows symlinks, including ancestors.
        require(fence is None, 'document-unclosed-fence')
        require(not inline_code, 'document-unclosed-inline-code')


def validate(repository, result):
    """Validate only a completely eligible acquired candidate, using committed blobs."""
    output = {'schema': 'mantis-docs-validation-v2', 'status': 'not-applicable',
              'scope': 'eligible-changed-documents-only', 'documents': 0, 'bytes': 0, 'links': 0,
              'errors': []}
    if result['proposed_qualification'] != 'DOCS_ONLY':
        return output
    acquisition = result['acquisition']
    git = LocalGit(repository)
    validator = CommittedValidator(git, acquisition['tested_commit'])
    try:
        for row in acquisition['diff']['records']:
            validator.document(row['path'], row['new_object'])
            output['documents'] += 1
        require(git.resolve_ref(acquisition['ref']) == acquisition['tested_commit'],
                'event-ref-changed-during-validation')
        require(git.run('rev-parse', '--verify', 'HEAD').decode().strip() == acquisition['tested_commit'],
                'checkout-changed-during-validation')
        output['status'] = 'passed'
    except (AcquisitionError, ValueError) as exc:
        output['status'] = 'failed'
        output['errors'] = ([str(exc), *exc.cleanup_errors] if isinstance(exc, AcquisitionError)
                            else ['invalid-tree-record'])
    output.update(bytes=validator.bytes, links=validator.links)
    return output


def event_environment(env):
    """Workflow expressions enter only as bounded data, never shell source."""
    names = ('GITHUB_EVENT_NAME', 'GITHUB_REF', 'DOCS_BASE', 'DOCS_HEAD', 'GITHUB_SHA')
    values = [env.get(name, '') for name in names]
    if any(not isinstance(v, str) or len(v) > 200 for v in values):
        return ('unsupported', '', '', '', None, ['invalid-event-input'])
    event, ref, base, head, checkout = values
    merge = checkout if event == 'pull_request' else None
    errors = ['event-checkout-mismatch'] if event == 'push' and head != checkout else []
    repository = env.get('GITHUB_REPOSITORY', '')
    if env.get('DOCS_EVENT_REPOSITORY') != repository or env.get('DOCS_BASE_REPOSITORY') != repository:
        errors.append('event-repository-mismatch')
    target = env.get('DOCS_TARGET_BRANCH', '')
    if event == 'pull_request' and target != env.get('GITHUB_BASE_REF'):
        errors.append('event-target-mismatch')
    if event == 'push' and ref != 'refs/heads/' + target:
        errors.append('event-target-mismatch')
    return event, ref, base, head, merge, errors


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repository', type=Path, default=Path('.'))
    parser.add_argument('--github-env', action='store_true')
    parser.add_argument('--target-branch')
    parser.add_argument('--repository-identity')
    for name in ('event', 'ref', 'base', 'head', 'merge'):
        parser.add_argument('--' + name)
    parser.add_argument('--validate', action='store_true')
    args = parser.parse_args(argv)
    if args.github_env:
        if any(getattr(args, n) is not None for n in ('event', 'ref', 'base', 'head', 'merge', 'target_branch', 'repository_identity')):
            parser.error('--github-env cannot be combined with event overrides')
        event = event_environment(os.environ)
    else:
        event = (args.event, args.ref, args.base, args.head, args.merge, [])
    result = classify(args.repository, *event,
                      target_branch=os.environ.get('DOCS_TARGET_BRANCH') if args.github_env else args.target_branch,
                      repository_identity=os.environ.get('GITHUB_REPOSITORY') if args.github_env else args.repository_identity)
    if args.validate:
        result['validation'] = validate(args.repository, result)
        result['effective_qualification'] = ('DOCS_ONLY' if result['proposed_qualification'] == 'DOCS_ONLY'
                                             and result['validation']['status'] == 'passed' else 'FULL')
    print(json.dumps(result, sort_keys=True, separators=(',', ':'), ensure_ascii=True))
    return int(bool(result['errors']) or
               result.get('validation', {}).get('status') == 'failed')


if __name__ == '__main__':
    raise SystemExit(main())
