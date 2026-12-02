# SPDX-License-Identifier: Apache-2.0
"""Replay defined digital workloads on a specific routed netlist and estimate core power.

Uses Icarus 13+ VCD, matching corner Liberty/SPEF and the OpenSTA version from
the pinned LibreLane image. Neither silicon measurements nor post-layout hazard
simulation are performed. Run from the repository root. Nothing is installed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess
from tools.assembler import assemble
from tools.programs import uart_tx_source
from tools.spi_burst import byte_source

TOP='tt_um_haibara_ppe1'
IMAGE='ghcr.io/librelane/librelane:3.1.0.dev4'
ROOT=Path(__file__).resolve().parents[2]
SOURCES={
    'idle':('END',False,False),
    'delay':('repeat: DELAY 4096\nJUMP repeat',True,False),
    'queue_wait':('TXGET FOREVER\nEND',True,False),
    'uart_tx':('frame: TXIMM 0xa5\n'+uart_tx_source().replace('END\n','JUMP frame\n'),True,True),
    'spi_5mhz':('frame: TXIMM 0xa5\n'+byte_source(0,5).replace('END\n','JUMP frame\n'),True,True),
    'addr_changing':('a: JUMP b\nb: JUMP a',True,False),
}
def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def rebase(path,target):
    base=None; last=None
    with path.open() as f, target.open('w') as g:
        for line in f:
            if line.startswith('#'):
                t=int(line[1:])
                if base is None: base=t
                g.write(f'#{t-base}\n');last=t
            else:g.write(line)
    assert base is not None and last>base
    return last-base


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('physical',type=Path);p.add_argument('output',type=Path)
    p.add_argument('--iverilog',type=Path,required=True,help='directory containing iverilog and vvp')
    p.add_argument('--samples',type=int,default=32768)
    p.add_argument('--profiles',nargs='+',choices=list(SOURCES),default=list(SOURCES))
    p.add_argument('--keep-vcd',action='store_true')
    a=p.parse_args()
    phys=a.physical.resolve();out=a.output.resolve();out.mkdir(exist_ok=True,parents=True)
    if not out.is_relative_to(ROOT) or not phys.is_relative_to(ROOT):
        p.error('This launcher mounts only the project; put layouts and results inside it.')
    r=phys/'runs/wokwi';corner=next(r.glob('*-openroad-stapostpnr/nom_typ*'))
    libs=[Path(v) for v in re.findall(r"Reading cell library .*? at '([^']+)'",(corner/'sta.log').read_text())]
    assert len(libs)==3 and all(p.is_file() for p in libs)
    pdk=next(pp for pp in libs[0].parents if pp.name=='ihp-sg13cmos5l')/'libs.ref'
    cell=pdk/'sg13cmos5l_stdcell/verilog'
    net=phys/'tt_submission'/f'{TOP}.v'; sdc=next((r/'final/sdc').glob('*.sdc'));spef=next((r/'final/spef').rglob('*.spef'))
    model=ROOT/'test/sram_model'
    iverilog=(a.iverilog/'iverilog').resolve();vvp=(a.iverilog/'vvp').resolve()
    inp=[cell/'sg13cmos5l_udp.v',cell/'sg13cmos5l_stdcell.v',pdk/'sg13cmos5l_io/verilog/sg13cmos5l_io.v',
         *sorted(model.glob('*.v')),net,Path(__file__).with_name('activity_tb.sv')]
    with (out/'compile.log').open('w') as log:
        subprocess.run([iverilog,'-g2012','-DFUNCTIONAL','-DSIM','-s','activity_tb','-o',out/'sim',*inp],
                       check=True,stdout=log,stderr=subprocess.STDOUT)
    manifest={'netlist_sha256':digest(net),'spef_sha256':digest(spef),'sdc_sha256':digest(sdc),
              'corner':corner.name,'liberty_sha256':{f.name:digest(f) for f in libs},'samples':a.samples,'profiles':{}}
    for name in a.profiles:
        source,active,pattern=SOURCES[name]; words=assemble(source);q=out/name;q.mkdir(exist_ok=True)
        hexfile=q/'image.hex';hexfile.write_text(''.join(f'{word:04x}\n' for word in words))
        wave=q/'capture.vcd';norm=q/'window.vcd'
        log=subprocess.run([vvp,out/'sim',f'+image={hexfile}',f'+wave={wave}',f'+n={len(words)}',
                            f'+samples={a.samples}',f'+active={int(active)}',f'+pattern={int(pattern)}'],
                           check=True,text=True,capture_output=True)
        (q/'sim.log').write_text(log.stdout+log.stderr)
        m=re.search(r'ACTIVITY window=(\d+) rising_lane0=(\d+) pin_changes=(\d+) state=(\w+)',log.stdout)
        assert m and int(m[1])==a.samples
        time_ps=rebase(wave,norm)
        assert time_ps==20000*a.samples,(time_ps,a.samples)
        tcl=q/'read.tcl'
        tcl.write_text('\n'.join([*(f'read_liberty {{{l}}}' for l in libs),f'read_verilog {{{net}}}',
            f'link_design {TOP}',f'read_sdc {{{sdc}}}',f'read_spef {{{spef}}}',
            f'read_vcd -scope activity_tb/chip {{{norm}}}',f'report_activity_annotation > {{{q}/annotation.txt}}',
            f'report_power -digits 9 > {{{q}/power.rpt}}',f'report_power -instances [get_cells {{engine.sram}}] -digits 9 > {{{q}/macro.rpt}}','exit'])+'\n')
        cmd=['docker','run','--rm','--network','none','-u',str(__import__('os').getuid()),'-v',f'{ROOT}:{ROOT}:ro',
             '-v',f'{q}:{q}:rw','-w',str(q),IMAGE,'sta','-exit',str(tcl)]
        proc=subprocess.run(cmd,check=True,text=True,capture_output=True)
        (q/'sta.log').write_text(proc.stdout+proc.stderr)
        assert not re.search(r'^Error:',proc.stdout+proc.stderr,re.M)
        ann=(q/'annotation.txt').read_text()
        rpt=(q/'power.rpt').read_text();total=re.search(r'^Total\s+(\S+)\s+(\S+)\s+(\S+)\s+(\S+)',rpt,re.M)
        count = re.search(r'^vcd\s+(\d+)$',ann,re.M)
        missing = re.search(r'^unannotated\s+(\d+)$',ann,re.M)
        assert total and count and int(count[1])>0 and missing and int(missing[1])==0, ann
        manifest['profiles'][name]={'words':len(words),'image_sha256':digest(hexfile),'simulation_ps':time_ps,
             'rising_edges_lane0':int(m[2]),'pin_changes':int(m[3]),'annotation':ann.strip().splitlines(),
             'internal_W':float(total[1]),'switching_W':float(total[2]),'leakage_W':float(total[3]),
             'total_W':float(total[4]),'macro_report':(q/'macro.rpt').read_text().strip().splitlines()[-1:]}
        print(name,manifest['profiles'][name],flush=True)
        if not a.keep_vcd: wave.unlink();norm.unlink()
        (out/'summary.json').write_text(json.dumps(manifest,indent=2)+'\n')
if __name__=='__main__':main()
