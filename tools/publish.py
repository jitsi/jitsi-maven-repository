#!/usr/bin/env python3
"""Add a staged Maven release to this repository, and make a Maven Central bundle.

A staging folder is a Maven repository layout that `mvn deploy
-DaltDeploymentRepository=staging::default::file://<folder>` writes. A version folder is a
folder that holds <artifactId>-<version>.pom.

Commands:

  publish.py add <staging> <repo-root> <list-file>
      For each version folder in <staging>:
        - If releases/<path> does not exist, copy the files of the version folder
          into it (not maven-metadata*), then rebuild maven-metadata.xml of the
          artifact.
        - If it exists and holds the same files with the same content, do nothing.
        - If it exists and its files are different, stop with an error. A version
          that is published does not change.
      Write the version folders (relative to releases/) to <list-file>, one on
      each line, the added ones and the ones that were already there.
      Print "added <path>" or "exists <path>" for each one.

  publish.py bundle <repo-root> <list-file> <zip-file>
      Write a zip of the version folders in <list-file>, taken from
      releases/, in the Maven repository layout that Maven Central accepts.
      Each .pom, .jar, .war and .module file must have a .asc signature.

Exit status 0 means success. Any other status means that nothing must be pushed.
"""
import hashlib
import os
import shutil
import subprocess
import sys
import zipfile

SIGNED = ('.pom', '.jar', '.war', '.module', '.aar')
SKIP = ('maven-metadata',)


def version_dirs(root):
    for d, _, files in os.walk(root):
        v = os.path.basename(d)
        a = os.path.basename(os.path.dirname(d))
        if f'{a}-{v}.pom' in files:
            yield os.path.relpath(d, root)


def release_files(d):
    return sorted(f for f in os.listdir(d)
                  if os.path.isfile(os.path.join(d, f)) and not f.startswith(SKIP))


def sha256(path):
    with open(path, 'rb') as f:
        return hashlib.sha256(f.read()).hexdigest()


def cmd_add(staging, repo_root, list_file):
    releases = os.path.join(repo_root, 'releases')
    found = sorted(version_dirs(staging))
    if not found:
        sys.exit(f'no version folder (with <artifactId>-<version>.pom) in {staging}')
    for rel in found:
        if rel.endswith('-SNAPSHOT'):
            sys.exit(f'{rel}: this repository takes releases only, not -SNAPSHOT versions')
    # Check every folder before the first copy, so that a refusal changes nothing.
    new = []
    for rel in found:
        src = os.path.join(staging, rel)
        dst = os.path.join(releases, rel)
        files = release_files(src)
        if not os.path.isdir(dst):
            new.append((rel, src, dst, files))
            continue
        have = release_files(dst)
        diff = [f for f in files if f not in have or sha256(os.path.join(src, f)) != sha256(os.path.join(dst, f))]
        if diff:
            sys.exit(f'{rel} exists with different content: {", ".join(diff)}. '
                     f'A published version does not change. A new build of the same commit '
                     f'makes new signatures, so it cannot publish again. To upload a version '
                     f'that is in this repository to Maven Central, run the workflow '
                     f'central-sync.yml of jitsi-maven-repository by hand.')
        print(f'exists {rel}')
    changed_artifacts = []
    for rel, src, dst, files in new:
        os.makedirs(dst)
        for f in files:
            shutil.copy2(os.path.join(src, f), os.path.join(dst, f))
        changed_artifacts.append(os.path.dirname(dst))
        print(f'added {rel}')
    if changed_artifacts:
        tool = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'rebuild-metadata.py')
        subprocess.run([sys.executable, '-I', tool, repo_root] + sorted(set(changed_artifacts)), check=True)
    with open(list_file, 'w') as f:
        f.write(''.join(rel + '\n' for rel in found))


def cmd_bundle(repo_root, list_file, zip_file):
    releases = os.path.join(repo_root, 'releases')
    rels = [l.strip() for l in open(list_file) if l.strip()]
    if not rels:
        sys.exit(f'{list_file} is empty')
    for rel in rels:
        if not os.path.isdir(os.path.join(releases, rel)):
            sys.exit(f'not in this repository: releases/{rel}')
    missing = []
    with zipfile.ZipFile(zip_file, 'w', zipfile.ZIP_DEFLATED) as z:
        for rel in rels:
            d = os.path.join(releases, rel)
            files = release_files(d)
            for f in files:
                if f.endswith(SIGNED) and f + '.asc' not in files:
                    missing.append(f'{rel}/{f}')
                z.write(os.path.join(d, f), f'{rel}/{f}')
    if missing:
        os.remove(zip_file)
        sys.exit('no .asc signature for: ' + ', '.join(missing))
    print(f'bundle {zip_file}: {len(rels)} version folders')


def main():
    if len(sys.argv) == 5 and sys.argv[1] == 'add':
        cmd_add(*sys.argv[2:])
    elif len(sys.argv) == 5 and sys.argv[1] == 'bundle':
        cmd_bundle(*sys.argv[2:])
    else:
        sys.exit(__doc__)


if __name__ == '__main__':
    main()
