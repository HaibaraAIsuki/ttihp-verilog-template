# SPDX-License-Identifier: Apache-2.0
"""Archive validated Tiny Tapeout workflow artifacts from a designated public revision.

Read-only GitHub operation. The compiler inputs and generator may differ between
hosted and local runs; identify the actual GDS file by its content digest.
"""
import argparse
import hashlib
import json
from pathlib import Path, PurePosixPath
import shutil
import subprocess
from xml.etree import ElementTree as ET
from zipfile import ZipFile

TOP='tt_um_haibara_ppe1'


def sha(path):
    h=hashlib.sha256()
    with path.open('rb') as f:
        for buf in iter(lambda: f.read(1<<20),b''):h.update(buf)
    return h.hexdigest()


def api(endpoint):
    return json.loads(subprocess.check_output(['gh','api',endpoint]))


def require(value, message):
    if not value: raise RuntimeError(message)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('repo');p.add_argument('run_id',type=int);p.add_argument('expected_commit')
    p.add_argument('--output',type=Path,default=Path('runs/releases'))
    p.add_argument('--with-logs',action='store_true')
    a=p.parse_args();base=f'repos/{a.repo}/actions'
    rd=api(f'{base}/runs/{a.run_id}')
    require(rd['name']=='gds' and rd['head_sha']==a.expected_commit, 'unexpected workflow or commit')
    jobs={j['name']:j for j in api(f'{base}/runs/{a.run_id}/jobs')['jobs']}
    for key in ['gds','precheck','gl_test']:
        require(key in jobs and jobs[key]['conclusion']=='success', f'{key} is not verified successful')
    ds={item['name']:item for item in api(f'{base}/runs/{a.run_id}/artifacts')['artifacts']}
    out=a.output/a.expected_commit[:12]; out.mkdir(parents=True,exist_ok=True)
    summary={'repository':a.repo,'commit':rd['head_sha'],'branch':rd['head_branch'],'run_id':a.run_id,
             'workflow':rd['html_url'],'jobs':{k:{'conclusion':j['conclusion'],'url':j['html_url']} for k,j in jobs.items()},
             'archives':{},'files':{}}
    names=['tt_submission','precheck_reports','gatelevel_test_results']
    if a.with_logs:names+=['GDS_logs','gds_render']
    for name in names:
        meta=ds[name]
        fn=out/(name+'.zip')
        expected=meta['digest'];require(expected.startswith('sha256:'),'missing GitHub artifact digest')
        if not fn.is_file() or sha(fn)!=expected[7:]:
            tmp=fn.with_suffix('.partial')
            with tmp.open('wb') as f:
                subprocess.run(['gh','api',f"{base}/artifacts/{meta['id']}/zip"],check=True,stdout=f)
            require(sha(tmp)==expected[7:],f'archive digest mismatch for {name}')
            tmp.replace(fn)
        summary['archives'][name]={'id':meta['id'],'sha256':sha(fn),'size':fn.stat().st_size}
        with ZipFile(fn) as z:
            require(z.testzip() is None,f'zipped member CRC failed in {name}')
            for inf in z.infolist():
                rel=PurePosixPath(inf.filename)
                require(not rel.is_absolute() and '..' not in rel.parts,'invalid archive member')
                if inf.is_dir(): continue
                # Keep logs/renders compressed. Avoid running any archived code.
                pick=name=='tt_submission' or (name=='precheck_reports' and rel.suffix in ('.xml','.md')) or (
                     name=='gatelevel_test_results' and rel.name=='results.xml')
                if pick:
                    rel=Path(*rel.parts)
                    if name=='tt_submission' and rel.parts[0]==name:rel=rel.relative_to(name)
                    dest=out/name/rel; dest.parent.mkdir(parents=True,exist_ok=True)
                    with z.open(inf) as source,dest.open('wb') as target:shutil.copyfileobj(source,target)
                    summary['files'][dest.relative_to(out).as_posix()]=sha(dest)
    submission=out/'tt_submission'
    require((submission/f'{TOP}.gds').stat().st_size>1024 and (submission/f'{TOP}.v').is_file(),'missing layout or netlist')
    build=json.loads((submission/'commit_id.json').read_text())
    require(build['commit']==a.expected_commit,'GDS package commit disagrees with GitHub')
    summary['tt_inputs']=build
    summary['pdk']=json.loads((submission/'pdk.json').read_text())
    xml=next((out/'gatelevel_test_results').rglob('results.xml'));cases=ET.parse(xml).findall('.//testcase')
    require(bool(cases) and all(not any(case.find(k) is not None for k in ['error','failure','skipped']) for case in cases),
            'gate-level XML was empty or not all passing')
    summary['gate_tests']=[c.get('name') for c in cases]
    reports=next((out/'precheck_reports').rglob('results.md')).read_text()
    passed=[line.split('|')[1].strip() for line in reports.splitlines() if '✅' in line]
    require(len(passed)>=10 and '❌' not in reports,'precheck report incomplete or failing')
    summary['passed_prechecks']=passed
    (out/'verified.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(f"Verified {len(cases)} gate tests and {len(passed)} prechecks. Layout {sha(submission/f'{TOP}.gds')}. Files in {out}")


if __name__=='__main__':main()
