"""Selected negative controls for the V6 forwarding data source and encoding."""
from pathlib import Path
import json,subprocess,sys
ROOT=Path(__file__).resolve().parents[2];sys.path.insert(0,str(ROOT/'formal'))
from check_sram import models
from engine_vectors import Stimulus
from forward_vectors import forwarding

def main():
    out=ROOT/'runs/engine/v6-mutations';out.mkdir(parents=True,exist_ok=True)
    src=(ROOT/'experiments/forward/ppe_engine.v').read_text()
    anchor="else if (imm == 12'h101)\n                            tx <= rx;"
    if src.count(anchor)!=1:raise RuntimeError('Unexpected V6 source')
    changes={'copy_staged_byte':"else if (imm == 12'h101)\n                            tx <= staged_tx;",
             'reverse_byte_bits':"else if (imm == 12'h101)\n                            tx <= {rx[0],rx[1],rx[2],rx[3],rx[4],rx[5],rx[6],rx[7]};",
             'accept_A102':"else if (imm == 12'h101 || imm == 12'h102)\n                            tx <= rx;",
             'damage_RX_source':"else if (imm == 12'h101) begin\n                            tx <= rx; rx <= 0; end"}
    vec=out/'vectors.hex'
    with vec.open('w') as f:
        s=Stimulus(f,1203,8);s.tick(rst_n=0);s.tick(rst_n=0);forwarding(s)
    results={}
    for key,repl in {'clean':anchor,**changes}.items():
        d=out/key;d.mkdir(exist_ok=True);rtl=d/'ppe_engine.v'
        rtl.write_text(src.replace(anchor,repl));results[key]={}
        for tag in ('portable','vendor'):
            sim=d/f'{tag}.vvp'; opts=['-DPPE_PORTABLE_RAM'] if tag=='portable' else ['-DFUNCTIONAL',*models(ROOT/'test/sram_model')]
            subprocess.run(['iverilog','-g2012','-DPPE_V3',*opts,'-s','engine_trace_tb','-o',sim,ROOT/'formal/engine_trace_tb.sv',
                            rtl,ROOT/'src/ppe_sample_filter.v'],check=True)
            proc=subprocess.run(['vvp',sim,f'+vectors={vec}'],capture_output=True,text=True);(d/f'{tag}.log').write_text(proc.stdout+proc.stderr)
            if key=='clean':
                assert proc.returncode==0 and 'PASS' in proc.stdout,tag
                results[key][tag]='matched'
            else:
                assert proc.returncode!=0 and 'edge=' in proc.stdout,(key,tag)
                results[key][tag]=proc.stdout.split('edge=')[1].split()[0]
    (out/'results.json').write_text(json.dumps(results,indent=2)+'\n');print(results)


if __name__=='__main__':main()
