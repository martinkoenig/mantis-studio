"""Real offline Git/event composition for the active documentation policy."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'tools'))
import ci_docs as docs
from ci_shadow import AcquisitionError, parse_diff

REPORT = 'docs/engineering/apt-dependency-phase-evidence.md'
SECOND = 'docs/engineering/studio-app-bridge-pair.md'


class DocumentationPolicy(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='docs-ci-')
        self.addCleanup(self.tmp.cleanup)
        self.repo = Path(self.tmp.name)
        self.git('init', '-b', 'develop')
        self.git('config', 'user.name', 'Fixture')
        self.git('config', 'user.email', 'fixture@example.invalid')
        self.write(REPORT, '# Observation\n\n[Peer](studio-app-bridge-pair.md)\n')
        self.write(SECOND, '# Peer\n')
        self.write('product.cpp', 'int value = 1;\n')
        # Existing ordinary blobs: negatives must exercise policy membership,
        # not pass solely because additions already require FULL.
        for path in ('sdk/python/mantis/client.py', 'src/script.py', 'ui/Home.qml', 'ui/Scan.qml',
                     'CMakeLists.txt', '.github/workflows/build.yml', '.github/workflows/test.yml',
                     'tests/unit/test.py', 'tests/test.py', 'tests/fixtures/input.json',
                     'tests/fixtures/test.json', 'docs/ambiguous.md', 'docs/unknown.md',
                     'sdk/python/README.md', 'docs/client-sdk/README.md'):
            self.write(path, '# Initial controlled input\n')
        self.write('docs/protocol/README.md', '# Control protocol\n')
        self.write('docs/adr/015-canonical-geometry-uses-millimeters-and-right-handed-coordinates.md',
                   '# ADR-015: Canonical geometry\n')
        self.base = self.commit()

    def git(self, *args):
        return subprocess.run(['git', '-C', str(self.repo), *args], check=True,
                              capture_output=True, timeout=5).stdout.decode().strip()

    def write(self, path, text):
        target = self.repo / path
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(text)

    def commit(self):
        self.git('add', '-A')
        self.git('commit', '-m', 'controlled fixture')
        return self.git('rev-parse', 'HEAD')

    def changed(self):
        self.write(REPORT, '# Changed observation\n\n[Peer](studio-app-bridge-pair.md)\n')
        return self.commit()

    def result(self, head=None, **kw):
        values = dict(repository=self.repo, event='push', ref='refs/heads/develop',
                      base=self.base, head=head or self.git('rev-parse', 'HEAD'),
                      target_branch='develop', repository_identity='fixture/repository')
        values.update(kw)
        return docs.classify(**values)

    def assert_policy(self, result, proposed):
        self.assertEqual(result['proposed_qualification'], proposed, result)
        expected = proposed if result.get('validation', {}).get('status') == 'passed' else 'FULL'
        self.assertEqual(result['effective_qualification'], expected)
        self.assertFalse(result['execution_authorized'])
        self.assertFalse(result['closure_complete'])
        self.assertFalse(result['product_tests_executed'])

    def cli(self, env):
        run = subprocess.run([sys.executable, '-B', str(ROOT / 'tools/ci_docs.py'),
                              '--repository', str(self.repo), '--github-env', '--validate'],
                             env={**os.environ, **env}, capture_output=True, timeout=10)
        self.assertEqual(run.stderr, b'')
        return run, json.loads(run.stdout)

    def environment(self, head):
        return dict(GITHUB_EVENT_NAME='push', GITHUB_REF='refs/heads/develop',
                    DOCS_BASE=self.base, DOCS_HEAD=head, GITHUB_SHA=head,
                    GITHUB_REPOSITORY='fixture/repository', DOCS_EVENT_REPOSITORY='fixture/repository',
                    DOCS_BASE_REPOSITORY='fixture/repository', DOCS_TARGET_BRANCH='develop')

    def test_one_several_determinism_and_dirty_files(self):
        head = self.changed()
        result = self.result(head)
        self.assert_policy(result, 'DOCS_ONLY')
        self.assertEqual(result, self.result(head))
        self.write(REPORT, '<<<<<<< dirty content must not replace committed bytes\n')
        self.assertEqual(docs.validate(self.repo, result)['status'], 'passed')
        self.git('restore', REPORT)
        self.write(SECOND, '# Updated peer\n')
        head = self.commit()
        run, result = self.cli(self.environment(head))
        self.assertEqual(run.returncode, 0)
        self.assert_policy(result, 'DOCS_ONLY')
        self.assertEqual(result['validation']['documents'], 2)
        self.assertEqual(result['validation']['status'], 'passed')

    def pr(self):
        self.git('checkout', '-b', 'topic')
        head = self.changed()
        self.git('checkout', 'develop')
        # Base diverges from PR head: the tested merge, not branch head, is compared.
        self.write('product.cpp', 'int value = 2;\n')
        base = self.commit()
        self.git('merge', '--no-ff', 'topic', '-m', 'tested merge')
        merge = self.git('rev-parse', 'HEAD')
        self.git('update-ref', 'refs/pull/7/merge', merge)
        self.git('checkout', '--detach', merge)
        return base, head, merge

    def test_pr_merge_event_and_parent_checkout_binding(self):
        base, head, merge = self.pr()
        env = dict(GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/7/merge',
                   DOCS_BASE=base, DOCS_HEAD=head, GITHUB_SHA=merge, GITHUB_BASE_REF='develop',
                   DOCS_TARGET_BRANCH='develop', GITHUB_REPOSITORY='fixture/repository',
                   DOCS_EVENT_REPOSITORY='fixture/repository', DOCS_BASE_REPOSITORY='fixture/repository')
        run, result = self.cli(env)
        self.assertEqual(run.returncode, 0)
        self.assert_policy(result, 'DOCS_ONLY')
        self.assertEqual(result['acquisition']['identities']['merge']['parents'], [base, head])
        for key, value in [('DOCS_BASE', ''), ('DOCS_BASE', '0' * 40),
                           ('DOCS_HEAD', '$(touch NEVER_EXECUTE)'),
                           ('GITHUB_SHA', '`touch NEVER_EXECUTE`')]:
            bad_env = {**env, key: value}
            bad_run, bad_result = self.cli(bad_env)
            self.assertNotEqual(bad_run.returncode, 0)
            self.assert_policy(bad_result, 'FULL')
            self.assertFalse((self.repo / 'NEVER_EXECUTE').exists())
        for b, h, m, cause in [(head, base, merge, 'merge-parent-mismatch'),
                               (self.base, head, merge, 'merge-parent-mismatch'),
                               (base, head, head, 'merge-parent-mismatch')]:
            bad = self.result(h, event='pull_request', ref='refs/pull/7/merge', base=b, merge=m)
            self.assert_policy(bad, 'FULL')
            self.assertIn(cause, bad['reasons'])
        self.git('checkout', '--detach', head)
        bad = self.result(head, event='pull_request', ref='refs/pull/7/merge', base=base, merge=merge)
        self.assertIn('checkout-sha-mismatch', bad['reasons'])
        self.git('update-ref', 'refs/pull/7/merge', head)
        bad = self.result(head, event='pull_request', ref='refs/pull/7/merge', base=base, merge=merge)
        self.assertIn('event-ref-sha-mismatch', bad['reasons'])

    def test_multi_commit_push_includes_earlier_product(self):
        self.write('product.cpp', 'int value = 9;\n')
        self.commit()
        head = self.changed()
        run, result = self.cli(self.environment(head))
        self.assertEqual(run.returncode, 0)
        self.assert_policy(result, 'FULL')
        self.assertEqual({r['path'] for r in result['acquisition']['diff']['records']},
                         {REPORT, 'product.cpp'})

    def test_missing_zero_unavailable_shallow_and_unsupported_events(self):
        head = self.changed()
        for base in ('', '0' * 40, 'f' * 40):
            env = self.environment(head); env['DOCS_BASE'] = base
            run, result = self.cli(env)
            self.assertNotEqual(run.returncode, 0)
            self.assert_policy(result, 'FULL')
        (self.repo / '.git/shallow').write_text(head + '\n')
        result = self.result(head)
        self.assertIn('shallow-repository', result['reasons'])
        (self.repo / '.git/shallow').unlink()
        for event, ref in [('workflow_dispatch', 'refs/heads/develop'), ('push', 'refs/heads/main'),
                           ('push', 'refs/heads/release/1')]:
            self.assert_policy(self.result(head, event=event, ref=ref), 'FULL')
        self.assert_policy(self.result(self.base), 'FULL')  # wrong checkout / stale ref

    def test_nonforward_and_empty(self):
        self.assert_policy(self.result(), 'FULL')
        head = self.changed()
        self.git('checkout', '--orphan', 'other')
        self.git('commit', '-m', 'unrelated same tree')
        other = self.git('rev-parse', 'HEAD')
        self.git('update-ref', 'refs/heads/develop', other)
        self.assertIn('unsupported-nonforward-history', self.result(other, base=head)['reasons'])

    def test_statuses_both_rename_ends_and_modes(self):
        treatments = ('product-rename', 'report-rename', 'delete', 'add', 'symlink', 'gitlink', 'mode')
        for treatment in treatments:
            with self.subTest(treatment=treatment):
                self.git('reset', '--hard', self.base)
                if treatment == 'product-rename':
                    self.git('rm', REPORT)
                    self.git('mv', 'product.cpp', REPORT)
                elif treatment == 'report-rename':
                    self.git('mv', REPORT, 'unknown.md')
                elif treatment == 'delete':
                    self.git('rm', REPORT)
                elif treatment == 'add':
                    self.write('docs/engineering/project-capabilities-startup.md', '# New\n')
                elif treatment == 'symlink':
                    (self.repo / REPORT).unlink(); (self.repo / REPORT).symlink_to('/tmp')
                elif treatment == 'gitlink':
                    self.git('update-index', '--add', '--cacheinfo', '160000', self.base, 'submodule')
                else:
                    (self.repo / REPORT).chmod(0o755)
                if treatment == 'gitlink':
                    self.git('commit', '-m', 'index-only gitlink')
                    head = self.git('rev-parse', 'HEAD')
                else:
                    head = self.commit()
                result = self.result(head)
                self.assert_policy(result, 'FULL')
                self.assertTrue(result['acquisition']['diff']['complete'], result)
                records = result['acquisition']['diff']['records']
                self.assertTrue(records)
                if treatment == 'product-rename':
                    self.assertTrue(any(r['old_path'] == 'product.cpp' or r['path'] == 'product.cpp'
                                        for r in records), records)
                    self.assertTrue(any(r['path'] == REPORT for r in records), records)
                if treatment == 'report-rename':
                    self.assertTrue(any(r['old_path'] == REPORT for r in records), records)

    def test_unknown_protected_and_mixed_changes(self):
        for path in ('product.cpp', 'CMakeLists.txt', '.github/workflows/build.yml',
                     'tools/ci_docs.py', 'AGENTS.md', 'BUILDING.md', 'CONTRIBUTING.md', 'ROADMAP.md',
                     'docs/adr/033.md', 'docs/security.md', 'LICENSE.md', 'docs/unknown.md',
                     'docs/engineering/docs-only-ci.md', 'sdk/python/README.md', 'docs/client-sdk/README.md'):
            with self.subTest(path=path):
                self.git('reset', '--hard', self.base)
                self.changed()
                self.write(path, '# Changed input\n')
                self.assert_policy(self.result(self.commit()), 'FULL')

    def test_malformed_raw_records(self):
        oid = b'1' * 40
        valid = b':100644 100644 ' + oid + b' ' + oid + b' M\0' + REPORT.encode() + b'\0'
        self.assertEqual(parse_diff(valid)[0]['path'], REPORT)
        for raw in (valid[:-1], valid.split(b'\0')[0] + b'\0', valid.replace(b' M\0', b' X\0'),
                    valid.replace(REPORT.encode(), b'bad\xff'), valid + valid,
                    valid.replace(b' M\0', b' R100\0')):
            with self.assertRaises(AcquisitionError):
                parse_diff(raw)
        self.write('odd\nname.md', '# Odd\n')
        self.assert_policy(self.result(self.commit()), 'FULL')

    def test_validation_failures_and_no_execution(self):
        for content, cause in [('[Broken](missing.md)\n', 'link-target-missing-or-ambiguous'),
                               ('<<<<<<< HEAD\n', 'document-conflict-marker'),
                               ('trailing \n', 'document-trailing-whitespace'),
                               ('text', 'document-missing-final-newline'),
                               ('[Outside](../../../etc/passwd)\n', 'local-link-outside-tree'),
                               ('[Anchor](#section)\n', 'unsupported-local-link'),
                               ('[Ref][name]\n', 'unsupported-link-syntax'),
                               ('[Space](has space.md)\n', 'unsupported-link-syntax'),
                               ('```sh\nunterminated\n', 'document-unclosed-fence'),
                               ('``unsupported span``\n', 'unsupported-inline-code'),
                               ('`unclosed span\n', 'document-unclosed-inline-code'),
                               ('Text `multi\nline` [Broken](missing.md)\n', 'link-target-missing-or-ambiguous'),
                               ('a' * 8193 + '\n', 'document-line-limit')]:
            with self.subTest(cause=cause):
                self.write(REPORT, content)
                head = self.commit()
                run, result = self.cli(self.environment(head))
                self.assert_policy(result, 'DOCS_ONLY')
                self.assertNotEqual(run.returncode, 0)
                self.assertIn(cause, result['validation']['errors'])
        for raw, cause in [(b'\xff\n', 'document-invalid-utf8'), (b'\0\n', 'document-nontext-or-cr'),
                           (b'a\r\n', 'document-nontext-or-cr')]:
            (self.repo / REPORT).write_bytes(raw)
            result = self.result(self.commit())
            self.assertIn(cause, docs.validate(self.repo, result)['errors'])
        self.write(REPORT, '```sh\ntouch NEVER_EXECUTE\n```\n\n[External](https://invalid.example/)\n')
        result = self.result(self.commit())
        self.assertEqual(docs.validate(self.repo, result)['status'], 'passed')
        self.assertFalse((self.repo / 'NEVER_EXECUTE').exists())
        self.write(REPORT, 'Text `multiline\ncode span` and `[Ref][name]` plus `<img>` and [Peer](studio-app-bridge-pair.md)\n')
        self.assertEqual(docs.validate(self.repo, self.result(self.commit()))['status'], 'passed')

    def test_link_symlinks_and_gitlinks_not_followed(self):
        self.git('rm', SECOND)
        (self.repo / SECOND).symlink_to('/etc/passwd')
        baseline = self.commit()
        head = self.changed()
        result = self.result(head, base=baseline)
        self.assert_policy(result, 'DOCS_ONLY')
        self.assertIn('link-target-not-ordinary-blob', docs.validate(self.repo, result)['errors'])
        self.git('rm', SECOND)
        self.git('update-index', '--add', '--cacheinfo', '160000', self.base, SECOND)
        self.git('commit', '-m', 'controlled link target gitlink')
        baseline = self.git('rev-parse', 'HEAD')
        self.write(REPORT, '# Another observation\n\n[Peer](studio-app-bridge-pair.md)\n')
        # Stage only the report: add -A would remove the index-only gitlink.
        self.git('add', REPORT)
        self.git('commit', '-m', 'report links to controlled gitlink')
        result = self.result(self.git('rev-parse', 'HEAD'), base=baseline)
        self.assert_policy(result, 'DOCS_ONLY')
        self.assertIn('link-target-not-ordinary-blob', docs.validate(self.repo, result)['errors'])

    def test_environment_injection_and_mismatched_checkout(self):
        head = self.changed()
        for key in ('DOCS_BASE', 'DOCS_HEAD', 'GITHUB_REF', 'GITHUB_SHA'):
            env = self.environment(head)
            env[key] = '$(touch NEVER_EXECUTE);`touch NEVER_EXECUTE`'
            run, result = self.cli(env)
            self.assertNotEqual(run.returncode, 0)
            self.assert_policy(result, 'FULL')
            self.assertFalse((self.repo / 'NEVER_EXECUTE').exists())
        self.assert_policy(self.result(head, ref='r' * 201), 'FULL')
        env = self.environment(head); env['GITHUB_SHA'] = self.base
        _, result = self.cli(env)
        self.assertIn('event-checkout-mismatch', result['reasons'])

    def test_nine_documentation_and_product_categories(self):
        cases = [
            ('readme', 'docs/protocol/README.md', 'DOCS_ONLY'),
            ('engineering', REPORT, 'DOCS_ONLY'),
            ('adr', 'docs/adr/015-canonical-geometry-uses-millimeters-and-right-handed-coordinates.md', 'DOCS_ONLY'),
            ('c++', 'product.cpp', 'FULL'), ('python', 'sdk/python/mantis/client.py', 'FULL'),
            ('qml', 'ui/Home.qml', 'FULL'), ('cmake', 'CMakeLists.txt', 'FULL'),
            ('workflow', '.github/workflows/build.yml', 'FULL'), ('test', 'tests/unit/test.py', 'FULL'),
            ('fixture', 'tests/fixtures/input.json', 'FULL'), ('unknown', 'docs/ambiguous.md', 'FULL')]
        for category, path, expected in cases:
            with self.subTest(category=category):
                self.git('reset', '--hard', self.base)
                self.write(path, '# Controlled change\n')
                head = self.commit()
                run, result = self.cli(self.environment(head))
                self.assertEqual(run.returncode, 0, result)
                self.assert_policy(result, expected)
                self.assertEqual([r['status'] for r in result['acquisition']['diff']['records']], ['M'])
                if expected == 'DOCS_ONLY':
                    self.assertEqual(result['validation']['status'], 'passed')
                else:
                    self.assertEqual(result['validation']['status'], 'not-applicable')
        # An eligible document cannot mask any of the independently listed controls.
        for _, path, expected in cases:
            if expected == 'FULL':
                self.git('reset', '--hard', self.base)
                self.changed()
                self.write(path, '# Mixed input\n')
                self.assert_policy(self.result(self.commit()), 'FULL')

    def test_pr_target_and_repository_context(self):
        base, head, merge = self.pr()
        for target in ('main', 'release/1', '', 'develop;touch NEVER_EXECUTE'):
            env = self.environment(head)
            env.update(GITHUB_EVENT_NAME='pull_request', GITHUB_REF='refs/pull/7/merge',
                       DOCS_BASE=base, GITHUB_SHA=merge, GITHUB_BASE_REF=target, DOCS_TARGET_BRANCH=target)
            _, result = self.cli(env)
            self.assert_policy(result, 'FULL')
        env['DOCS_TARGET_BRANCH'] = 'develop'
        _, result = self.cli(env)
        self.assertIn('event-target-mismatch', result['reasons'])
        env = self.environment(merge)
        env['DOCS_EVENT_REPOSITORY'] = 'wrong/repository'
        _, result = self.cli(env)
        self.assertIn('event-repository-mismatch', result['reasons'])


if __name__ == '__main__':
    unittest.main()
