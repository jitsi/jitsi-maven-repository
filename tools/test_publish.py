"""Tests of tools/publish.py. Run: python3 -m unittest discover -s tools -p 'test_*.py'"""
import os
import subprocess
import sys
import tempfile
import unittest
import zipfile

TOOL = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'publish.py')
TOOLS = os.path.dirname(TOOL)


def write(path, data):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, 'w') as f:
        f.write(data)


def stage(root, group, artifact, version, signed=True, jar=True):
    """Write a version folder like the one that mvn deploy writes."""
    d = os.path.join(root, *group.split('.'), artifact, version)
    names = [f'{artifact}-{version}.pom'] + ([f'{artifact}-{version}.jar'] if jar else [])
    for n in names:
        write(os.path.join(d, n), f'{n} content')
        write(os.path.join(d, n + '.md5'), 'md5')
        write(os.path.join(d, n + '.sha1'), 'sha1')
        if signed:
            write(os.path.join(d, n + '.asc'), f'{n} signature')
    write(os.path.join(root, *group.split('.'), artifact, 'maven-metadata.xml'), '<metadata/>')
    return d


def run(*args):
    return subprocess.run([sys.executable, '-I', TOOL] + list(args), capture_output=True, text=True)


def tree(root):
    out = {}
    for d, _, files in os.walk(root):
        for f in files:
            p = os.path.join(d, f)
            with open(p, 'rb') as fh:
                out[os.path.relpath(p, root)] = fh.read()
    return out


class PublishTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        t = self.tmp.name
        self.staging = os.path.join(t, 'staging')
        self.repo = os.path.join(t, 'repo')
        self.list = os.path.join(t, 'list.txt')
        os.makedirs(os.path.join(self.repo, 'releases'))
        os.symlink(TOOLS, os.path.join(self.repo, 'tools'))

    def tearDown(self):
        self.tmp.cleanup()

    def rel(self, *p):
        return os.path.join(self.repo, 'releases', *p)

    def test_add_new_version(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        r = run('add', self.staging, self.repo, self.list)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('added org/jitsi/lib/1.0-1-gaaaaaaa', r.stdout)
        d = self.rel('org', 'jitsi', 'lib', '1.0-1-gaaaaaaa')
        self.assertEqual(len(os.listdir(d)), 8)
        with open(self.rel('org', 'jitsi', 'lib', 'maven-metadata.xml')) as f:
            self.assertIn('<version>1.0-1-gaaaaaaa</version>', f.read())
        self.assertTrue(os.path.exists(self.rel('org', 'jitsi', 'lib', 'maven-metadata.xml.sha512')))
        with open(self.list) as f:
            self.assertEqual(f.read(), 'org/jitsi/lib/1.0-1-gaaaaaaa\n')

    def test_add_keeps_older_versions_in_metadata(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        run('add', self.staging, self.repo, self.list)
        staging2 = os.path.join(self.tmp.name, 'staging2')
        stage(staging2, 'org.jitsi', 'lib', '1.0-2-gbbbbbbb')
        r = run('add', staging2, self.repo, self.list)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.rel('org', 'jitsi', 'lib', 'maven-metadata.xml')) as f:
            meta = f.read()
        self.assertIn('<version>1.0-1-gaaaaaaa</version>', meta)
        self.assertIn('<latest>1.0-2-gbbbbbbb</latest>', meta)

    def test_rerun_same_content_changes_nothing(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        run('add', self.staging, self.repo, self.list)
        before = tree(self.rel())
        os.remove(self.list)
        r = run('add', self.staging, self.repo, self.list)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn('exists org/jitsi/lib/1.0-1-gaaaaaaa', r.stdout)
        self.assertEqual(tree(self.rel()), before)
        with open(self.list) as f:
            self.assertEqual(f.read(), 'org/jitsi/lib/1.0-1-gaaaaaaa\n')

    def test_changed_content_is_refused_and_nothing_changes(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        run('add', self.staging, self.repo, self.list)
        before = tree(self.rel())
        # A new artifact in the same run must not be copied either.
        stage(self.staging, 'org.jitsi', 'other', '2.0')
        write(os.path.join(self.staging, 'org/jitsi/lib/1.0-1-gaaaaaaa/lib-1.0-1-gaaaaaaa.jar.asc'), 'new signature')
        r = run('add', self.staging, self.repo, self.list)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('exists with different content: lib-1.0-1-gaaaaaaa.jar.asc', r.stderr)
        self.assertIn('central-sync.yml', r.stderr)
        self.assertEqual(tree(self.rel()), before)

    def test_extra_file_in_staging_is_refused(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        run('add', self.staging, self.repo, self.list)
        write(os.path.join(self.staging, 'org/jitsi/lib/1.0-1-gaaaaaaa/lib-1.0-1-gaaaaaaa-tests.jar'), 'x')
        r = run('add', self.staging, self.repo, self.list)
        self.assertNotEqual(r.returncode, 0)

    def test_multi_module_release(self):
        stage(self.staging, 'org.jitsi', 'parent', '1.1-5-gccccccc', jar=False)
        stage(self.staging, 'org.jitsi', 'mod-a', '1.1-5-gccccccc')
        stage(self.staging, 'org.jitsi', 'mod-b', '1.1-5-gccccccc')
        r = run('add', self.staging, self.repo, self.list)
        self.assertEqual(r.returncode, 0, r.stderr)
        with open(self.list) as f:
            self.assertEqual(f.read().split(), [f'org/jitsi/{a}/1.1-5-gccccccc' for a in ('mod-a', 'mod-b', 'parent')])
        for a in ('mod-a', 'mod-b', 'parent'):
            self.assertTrue(os.path.exists(self.rel('org', 'jitsi', a, 'maven-metadata.xml')), a)

    def test_add_errors(self):
        os.makedirs(self.staging)
        self.assertNotEqual(run('add', self.staging, self.repo, self.list).returncode, 0)
        stage(self.staging, 'org.jitsi', 'lib', '1.0-SNAPSHOT')
        r = run('add', self.staging, self.repo, self.list)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('-SNAPSHOT', r.stderr)
        self.assertFalse(os.path.exists(self.rel('org')))
        self.assertNotEqual(run('add', self.staging).returncode, 0)

    def test_bundle(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa')
        run('add', self.staging, self.repo, self.list)
        z = os.path.join(self.tmp.name, 'b.zip')
        r = run('bundle', self.repo, self.list, z)
        self.assertEqual(r.returncode, 0, r.stderr)
        with zipfile.ZipFile(z) as zf:
            names = sorted(zf.namelist())
            self.assertEqual(len(names), 8)
            for n in names:
                self.assertTrue(n.startswith('org/jitsi/lib/1.0-1-gaaaaaaa/'), n)
                self.assertNotIn('maven-metadata', n)
                with open(self.rel(n), 'rb') as f:
                    self.assertEqual(zf.read(n), f.read())

    def test_bundle_needs_signatures(self):
        stage(self.staging, 'org.jitsi', 'lib', '1.0-1-gaaaaaaa', signed=False)
        run('add', self.staging, self.repo, self.list)
        z = os.path.join(self.tmp.name, 'b.zip')
        r = run('bundle', self.repo, self.list, z)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('no .asc signature', r.stderr)
        self.assertFalse(os.path.exists(z))

    def test_bundle_errors(self):
        z = os.path.join(self.tmp.name, 'b.zip')
        write(self.list, '')
        self.assertNotEqual(run('bundle', self.repo, self.list, z).returncode, 0)
        write(self.list, 'org/jitsi/none/1.0\n')
        r = run('bundle', self.repo, self.list, z)
        self.assertNotEqual(r.returncode, 0)
        self.assertIn('not in this repository', r.stderr)
        self.assertNotIn('Traceback', r.stderr)


if __name__ == '__main__':
    unittest.main()
