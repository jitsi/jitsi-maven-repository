#!/usr/bin/env python3
"""Rebuild maven-metadata.xml and its checksums for artifact directories.

An artifact directory is a directory that holds version directories, where a
version directory holds a file <artifactId>-<version>.pom.

For each artifact directory, the script:
  - reads the old maven-metadata.xml, if there is one, to keep the order of the versions,
  - lists only the versions that exist on disk,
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
import xml.etree.ElementTree as ET

CACHE_FILES = re.compile(r'^(maven-metadata-.*|resolver-status\.properties|_remote\.repositories|.*\.lastUpdated)$')


def is_version_dir(artifact_dir, name):
    a = os.path.basename(artifact_dir)
    d = os.path.join(artifact_dir, name)
    return os.path.isdir(d) and os.path.isfile(os.path.join(d, f'{a}-{name}.pom'))


def old_order(meta_path):
    if not os.path.isfile(meta_path):
        return []
    try:
        root = ET.parse(meta_path).getroot()
    except ET.ParseError:
        return []
    return [v.text.strip() for v in root.findall('./versioning/versions/version') if v.text]


def group_id(repo_root, artifact_dir):
    rel = os.path.relpath(os.path.dirname(artifact_dir), repo_root).split(os.sep)
    return '.'.join(rel[1:])  # drop releases/ or snapshots/


def write_metadata(repo_root, artifact_dir, now):
    a = os.path.basename(artifact_dir)
    versions = [n for n in os.listdir(artifact_dir) if is_version_dir(artifact_dir, n)]
    if not versions:
        return False
    meta = os.path.join(artifact_dir, 'maven-metadata.xml')
    order = [v for v in old_order(meta) if v in versions]
    rest = sorted(set(versions) - set(order), key=lambda v: os.path.getmtime(os.path.join(artifact_dir, v)))
    ordered = order + rest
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
