#!/usr/bin/env python3
"""Rebuild maven-metadata.xml and its checksums for artifact directories.

An artifact directory is a directory that holds version directories, where a
version directory holds a file <artifactId>-<version>.pom.

For each artifact directory, the script:
  - lists the versions that exist on disk, in version order (see VersionKey),
  - writes maven-metadata.xml with <latest>, <release>, <versions> and <lastUpdated>,
  - writes the .md5, .sha1, .sha256 and .sha512 files of maven-metadata.xml.

It removes local cache files that Maven writes into a local repository
(maven-metadata-*.xml other than maven-metadata.xml, resolver-status.properties,
*.lastUpdated, _remote.repositories).

Usage: rebuild-metadata.py <repo-root> [<artifact-dir> ...]
With no artifact directory, it rebuilds all of them under releases/.
"""
import hashlib
import os
import re
import sys
import time

CACHE_FILES = re.compile(r'^(maven-metadata-.*|resolver-status\.properties|_remote\.repositories|.*\.lastUpdated)$')


def is_version_dir(artifact_dir, name):
    a = os.path.basename(artifact_dir)
    d = os.path.join(artifact_dir, name)
    return os.path.isdir(d) and os.path.isfile(os.path.join(d, f'{a}-{name}.pom'))


class VersionKey:
    """Order versions like Maven does, close enough for the versions in this repo.

    The version splits into number and letter tokens. Numbers compare as numbers.
    A number is greater than a letter token. When one version runs out of tokens,
    a following number makes the longer version greater (1.0 < 1.0.1), and a
    following letter token makes it smaller (1.0-rc1 < 1.0).
    """

    def __init__(self, v):
        self.t = [int(x) if x.isdigit() else x.lower() for x in re.findall(r'\d+|[A-Za-z]+', v)]

    def __lt__(self, other):
        for a, b in zip(self.t, other.t):
            if a == b:
                continue
            if isinstance(a, int) != isinstance(b, int):
                return isinstance(b, int)
            return a < b
        if len(self.t) == len(other.t):
            return False
        if len(self.t) < len(other.t):
            return isinstance(other.t[len(self.t)], int)
        return not isinstance(self.t[len(other.t)], int)


def group_id(repo_root, artifact_dir):
    rel = os.path.relpath(os.path.dirname(artifact_dir), repo_root).split(os.sep)
    return '.'.join(rel[1:])  # drop releases/ or snapshots/


def write_metadata(repo_root, artifact_dir, now):
    a = os.path.basename(artifact_dir)
    versions = [n for n in os.listdir(artifact_dir) if is_version_dir(artifact_dir, n)]
    if not versions:
        return False
    meta = os.path.join(artifact_dir, 'maven-metadata.xml')
    ordered = sorted(versions, key=lambda v: (VersionKey(v), v))
    releases = [v for v in ordered if not v.endswith('-SNAPSHOT')]
    lines = ['<?xml version="1.0" encoding="UTF-8"?>', '<metadata>',
             f'  <groupId>{group_id(repo_root, artifact_dir)}</groupId>',
             f'  <artifactId>{a}</artifactId>', '  <versioning>',
             f'    <latest>{ordered[-1]}</latest>']
    if releases:
        lines.append(f'    <release>{releases[-1]}</release>')
    lines.append('    <versions>')
    lines += [f'      <version>{v}</version>' for v in ordered]
    lines += ['    </versions>', f'    <lastUpdated>{now}</lastUpdated>', '  </versioning>', '</metadata>', '']
    data = '\n'.join(lines).encode()
    with open(meta, 'wb') as f:
        f.write(data)
    for alg in ('md5', 'sha1', 'sha256', 'sha512'):
        with open(f'{meta}.{alg}', 'w') as f:
            f.write(hashlib.new(alg, data).hexdigest())
    return True


def artifact_dirs(repo_root):
    for top in ('releases', 'snapshots'):
        base = os.path.join(repo_root, top)
        for d, subdirs, files in os.walk(base):
            if any(is_version_dir(d, s) for s in subdirs):
                yield d


def main():
    repo_root = os.path.abspath(sys.argv[1])
    dirs = [os.path.abspath(d) for d in sys.argv[2:]] or list(artifact_dirs(repo_root))
    now = time.strftime('%Y%m%d%H%M%S', time.gmtime())
    removed = 0
    for d, _, files in os.walk(os.path.join(repo_root, 'releases')):
        for f in files:
            if CACHE_FILES.match(f):
                os.remove(os.path.join(d, f))
                removed += 1
    n = sum(write_metadata(repo_root, d, now) for d in dirs)
    print(f'rebuilt {n} maven-metadata.xml files, removed {removed} cache files')


if __name__ == '__main__':
    main()
