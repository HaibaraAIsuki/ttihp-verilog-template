#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check downloaded GitHub run records, source and outputs against the pinned layout."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
from xml.etree import ElementTree
from zipfile import ZipFile

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EVIDENCE = ROOT/'evidence/v10/physical'
OLD = '31c4024ff537c6acdb2c0fb8d26d564d4a80f3fa'
TOP = 'tt_um_haibara_ppe1_cplus'
COMMON = ['crc_and_mac_10', 'remapped_mac_100', 'group_launch', 'eeprom_target',
          'live_peripherals', 'parallel_handshake', 'four_mailboxes']
QUAD = ['b601_quad', 'precise_trap', 'four_tables', 'fast_commands']


def sha(path):
    with path.open('rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()


def load(path):
    return json.loads(path.read_bytes())


def metadata(location, name, sha1, branch):
    run = load(location/'run.json')
    assert run['name'] == name and run['path'] == f'.github/workflows/{name}.yaml'
    assert run['head_sha'] == sha1 and run['head_branch'] == branch and run['event'] == 'push'
    assert run['status'] == 'completed' and run['conclusion'] == 'success'
    assert run['head_repository']['id'] == run['repository']['id']
    assert run['html_url'] == run['repository']['html_url']+'/actions/runs/'+str(run['id'])
    jobs = load(location/'jobs.json')
    names = {'gds', 'gl_test', 'precheck', 'viewer'} if name == 'gds' else {name}
    assert jobs['total_count'] == len(jobs['jobs']) == len(names)
    assert {j['name'] for j in jobs['jobs']} == names
    results = {}
    for job in jobs['jobs']:
        assert job['run_id'] == run['id'] and job['run_attempt'] == run['run_attempt']
        assert job['head_sha'] == sha1 and job['head_branch'] == branch and job['status'] == 'completed'
        skipped = job['name'] == 'viewer' and branch == 'codex/ppe1-v10'
        assert job['conclusion'] == ('skipped' if skipped else 'success')
        results[job['name']] = job['conclusion']
    return dict(url=run['html_url'], repo=run['repository']['html_url'],
                id=run['id'], attempt=run['run_attempt'], branch=branch, commit=sha1,
                jobs=results, artifacts={})


def checked(folder, record, name):
    rows = load(folder/'artifacts.json')
    assert rows['total_count'] == len(rows['artifacts'])
    info, = [a for a in rows['artifacts'] if a['name'] == name]
    source = info['workflow_run']
    assert source['id'] == record['id'] and source['head_sha'] == record['commit']
    assert source['head_branch'] == record['branch']
    path = folder/(name+'.zip')
    assert path.stat().st_size == info['size_in_bytes'] and 'sha256:'+sha(path) == info['digest']
    record['artifacts'][name] = {k: info[k] for k in ('id', 'size_in_bytes', 'digest')}
    archive = ZipFile(path)
    assert len(archive.namelist()) == len(set(archive.namelist()))
    return archive


def checks(folder, record, name, expected):
    with checked(folder, record, name) as archive:
        root = ElementTree.fromstring(archive.read('results.xml'))
    assert root.tag == 'testsuites'
    assert not any(elem.tag in ('skipped', 'error', 'failure') for elem in root.iter())
    for suite in root.iter('testsuite'):
        cases = list(suite.findall('testcase'))
        assert int(suite.get('tests', len(cases))) == len(cases)
        assert all(int(suite.get(k, 0)) == 0 for k in ('skipped', 'errors', 'failures'))
    names = [x.attrib['name'] for x in root.iter('testcase')]
    assert sorted(names) == sorted(expected), names
    record['artifacts'][name]['tests'] = names
    print('PASS', name, len(names), 'cases')


def layout(folder, record, out, project, release):
    site = EVIDENCE/('release' if release else 'selected')
    raw = load(site/'original.json')
    assert len(raw) == 10
    root = 'runs/wokwi/final/'
    dest = out/'final'
    inputs = sorted(p.relative_to(project).as_posix() for p in (project/'src').iterdir() if p.is_file())
    assert len(inputs) == 14
    with checked(folder, record, 'GDS_logs') as log, checked(folder, record, 'tt_submission') as package:
        for name in inputs:
            assert (project/name).read_bytes() == log.read(name) == package.read(name), name
        for name in ['LICENSE', 'info.yaml']:
            assert (project/name).read_bytes() == package.read(name), name
        for name in ['src/config_merged.json', 'src/user_config.json']:
            assert package.read(name) == log.read(name)
        assert log.read(root+'commit_id.json') == package.read('tt_submission/commit_id.json')
        info = json.loads(log.read(root+'commit_id.json'))
        for k, source in [('repo', 'repo'), ('commit', 'commit'), ('workflow_url', 'url')]:
            assert info[k] == record[source], k
        record['build'] = info
        pdk = json.loads(package.read('tt_submission/pdk.json'))
        assert pdk['PDK'] == 'ihp-sg13cmos5l'
        assert pdk['PDK_VERSION'] == load(HERE/'duty/reference.json')['PDK']
        record['technology'] = pdk
        for name in [*raw, 'metrics.json', 'commit_id.json']:
            path = dest/name
            assert path.resolve().is_relative_to(dest.resolve())
            path.parent.mkdir(parents=True, exist_ok=True)
            with log.open(root+name) as src, path.open('xb') as f:
                shutil.copyfileobj(src, f)
        for suffix, key in [('gds', 'gds'), ('lef', 'lef'), ('nom.spef', 'spef'), ('v', 'nl')]:
            name, = [n for n in raw if n.split('/')[0] == key]
            with package.open('tt_submission/'+TOP+'.'+suffix) as z:
                assert hashlib.file_digest(z, 'sha256').hexdigest() == sha(dest/name), name
    record['files'] = {n: sha(dest/n) for n in raw}
    record['raw_identity'] = [n for n in raw if raw[n] == record['files'][n]]
    assert all(n in record['raw_identity'] or n.endswith(('.sdf', '.spef', '.gds')) for n in raw)
    subprocess.run([sys.executable, '-IB', HERE/'layout.py', dest, *(['--release'] if release else [])],
                   check=True)
    print('PASS package, run identity, PDK, sources and', len(record['raw_identity']), 'raw matches')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('gds', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--test', type=Path, required=True)
    p.add_argument('--docs', type=Path)
    p.add_argument('--release', type=Path, help='separate 31c4024 checkout for the release tag run')
    args = p.parse_args()
    old = args.release is not None
    commit = OLD if old else subprocess.check_output(['git', 'rev-parse', 'HEAD'], cwd=ROOT, text=True).strip()
    assert re.fullmatch('[a-f0-9]{40}', commit)
    branch = 'jane-street-v1' if old else 'codex/ppe1-v10'
    if not old:
        assert args.docs and not subprocess.check_output(['git', 'status', '--porcelain'], cwd=ROOT)
    gds = metadata(args.gds, 'gds', commit, branch)
    test = metadata(args.test, 'test', commit, branch)
    data = dict(gds=gds, test=test)
    if args.docs:
        data['docs'] = metadata(args.docs, 'docs', commit, branch)
    assert all(x['repo'] == gds['repo'] for x in data.values())
    expected = COMMON+(['b601_pair'] if old else QUAD)
    pre = load(EVIDENCE/('release' if old else 'selected')/'precheck.json')['checks']
    assert len(pre) == len(set(pre)) == 10
    checks(args.gds, gds, 'precheck_reports', pre)
    checks(args.gds, gds, 'gatelevel_test_results', expected)
    checks(args.test, test, 'test-results', expected)
    args.output.mkdir(parents=True)
    layout(args.gds, gds, args.output, args.release or ROOT, old)
    (args.output/'hosted.json').write_text(json.dumps(data, indent=2)+'\n')
    print('PASS', commit, branch, gds['url'])


if __name__ == '__main__':
    if not __debug__:
        sys.exit('Enable assertions.')
    main()
