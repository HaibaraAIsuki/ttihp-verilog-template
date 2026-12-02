"""Compile a routed IHP netlist and record independent, strict four-state trace results."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time


def sha(p):
    h=hashlib.sha256()
    with p.open('rb') as f:
        while x:=f.read(1024*1024):h.update(x)
    return h.hexdigest()


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for field in ('netlist','pdk','traces','out'):p.add_argument('--'+field,type=Path,required=True)
    p.add_argument('--memory',type=Path,default=Path('test/sram_model'))
    p.add_argument('--icarus-prefix',type=Path,help='extracted TT Icarus13 package usr/ directory')
    p.add_argument('--label',default='working tree')
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    c='sg13cmos5l';root=Path(__file__).resolve().parents[1]
    ci=['iverilog'];run=['vvp']
    if a.icarus_prefix:
        pref=a.icarus_prefix.resolve()
        ci=[str(pref/'bin/iverilog'),'-B',str(pref/'lib/ivl')]
        run=[str(pref/'bin/vvp'),'-M',str(pref/'lib/ivl')]
    proc=subprocess.run(ci+['-V'],stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True)
    version=proc.stdout.splitlines()[0]
    files=[a.memory/'RM_IHPSG13_1P_256x16_c2_bm_bist.v',a.memory/'RM_IHPSG13_1P_core_behavioral_bm_bist.v',
           a.pdk/f'libs.ref/{c}_io/verilog/{c}_io.v',a.pdk/f'libs.ref/{c}_stdcell/verilog/{c}_udp.v',
           a.pdk/f'libs.ref/{c}_stdcell/verilog/{c}_stdcell.v',a.netlist,root/'verification/gl_replay_tb.sv']
    target=out/'run.vvp'
    with (out/'compile.log').open('w') as f:
        subprocess.run(ci+['-g2012','-DFUNCTIONAL','-DSIM','-s','ppe_pin_replay','-o',str(target),*map(str,files)],
                       stdout=f,stderr=subprocess.STDOUT,check=True)
    records={'label':a.label,'version':version,'netlist':sha(a.netlist),'bench':sha(files[-1]),'traces':[]}
    expected={'combined':411242,'onewire':336708,'idcode':32244,'release':3598,'autonomous':77937}
    for name in ('autonomous','combined','idcode','onewire','release'):
        trace=a.traces/(name+'.trace')
        if not trace.exists():continue
        entry={'case':name,'input_sha256':sha(trace)}
        before=time.monotonic()
        with (out/(name+'.log')).open('w') as f:
            r=subprocess.run(run+[str(target),'+TRACE='+str(trace.resolve()),'+STRICT_RAW'],
                             stdout=f,stderr=subprocess.STDOUT)
        msg=(out/(name+'.log')).read_text()
        entry.update(returncode=r.returncode,elapsed_seconds=round(time.monotonic()-before,3),
                     diagnosis=next((l for l in msg.splitlines() if 'FATAL:' in l or l.startswith('PASS')),'no valid result'))
        entry['passed']=r.returncode==0 and f'for {expected[name]} engine cycles' in msg and 'mismatch cycles=0' in msg
        records['traces'].append(entry)
        (out/'report.json').write_text(json.dumps(records,indent=2)+'\n')
        print(name,entry['passed'],entry['diagnosis'],flush=True)
    if not records['traces'] or not all(t['passed'] for t in records['traces']):raise SystemExit(1)


if __name__=='__main__':main()
