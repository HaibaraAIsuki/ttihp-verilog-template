#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Check a routed 2+2 netlist against the verified pre-optimization 2+2 netlist.

Cut each DFRBPQ and SRAM at its state output. Drive both implementations from
the same independent state vector and the same primary inputs. Compare every
bit on D, CLK, RESET_B, all SRAM inputs including BIST and each primary output.
Geometry-only filler, decap and antenna cells have no logic outputs. All
combinational cells including delays are read from the given Liberty library.
This is a two-state logic check. Timing and electrical checks remain separate.
"""
from pathlib import Path
from collections import Counter
import argparse,hashlib,json,re,subprocess,shutil

TOP='tt_um_haibara_ppe1_cplus'
FF='sg13cmos5l_dfrbpq_1'
REF='5d8b25dd7c60a50736e821d93833c1e8ea616060a10dcc3495280390dc966454'
CELL=re.compile(r'^ (sg13cmos5l_dfrbpq_\d+|RM_IHPSG13_\S+|sg13cmos5l_(?:fill_\d+|decap_\d+|antennanp)) (\S+) +\(([^;]*)\);',re.M)
def digest(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()

def cut(path,label,control):
    raw=path.read_text()
    assert raw.startswith('module '+TOP+' (') and raw.count('endmodule')==1
    nodes={};phys=Counter()
    def record(match):
        kind,inst,chunk=match.groups()
        if kind.startswith(('sg13cmos5l_fill','sg13cmos5l_decap')):
            assert not chunk.strip()
            phys[kind]+=1
            return ''
        if kind=='sg13cmos5l_antennanp':
            assert re.fullmatch(r'\.A\([^)]+\)',chunk)
            phys[kind]+=1
            return ''
        assert inst not in nodes
        ports=re.findall(r'\.(\w+)\(([^()]*)\)',chunk)
        assert re.sub(r'[\s,]','',re.sub(r'\.\w+\([^()]*\)','',chunk))==''
        pin=dict(ports)
        assert len(ports)==len(pin)
        if kind==FF:
            widths={p:1 for p in ['CLK','Q','D','RESET_B']}
        else:
            depth,width=re.fullmatch(r'RM_IHPSG13_1P_(256|512|1024)x(16|32)_c2_bm_bist',kind).groups()
            width=int(width);addr=int(depth).bit_length()-1
            widths={p:1 for p in ['A_CLK','A_DLY','A_MEN','A_WEN','A_REN','A_BIST_CLK','A_BIST_EN','A_BIST_REN','A_BIST_WEN','A_BIST_MEN']}
            for k in ['A_','A_BIST_']:
                widths.update({k+'ADDR':addr,k+'DIN':width,k+'BM':width})
            widths['A_DOUT']=width
        assert widths.keys()==pin.keys(),(kind,inst,pin.keys(),widths.keys())
        for port,v in pin.items():
            assert len(v.split(','))==widths[port] and v.strip()
        nodes[inst]=(kind,widths,pin)
        return ''
    body=CELL.sub(record,raw)
    assert 'RM_IHP' not in body and 'sg13cmos5l_df' not in body and 'sg13cmos5l_sd' not in body
    assert len(nodes)==3062 and sum(m[0]==FF for m in nodes.values())==3056
    drive=observe=0;wires=[];mapping=[];flip=control
    for name,(kind,widths,pin) in sorted(nodes.items()):
        for p,w in sorted(widths.items()):
            if p in ('Q','A_DOUT'):
                wires.append(f'assign {pin[p]} = abstract_state[{drive+w-1}:{drive}];')
                mapping.append((name,kind,p,'drive',drive,w))
                drive+=w
            else:
                inv='~' if flip and p=='D' else ''
                if inv:flip=False
                wires.append(f'assign observed[{observe+w-1}:{observe}] = {inv}{pin[p]} ;')
                mapping.append((name,kind,p,'observe',observe,w))
                observe+=w
    assert drive==3184 and observe>9700 and not flip,(drive,observe)
    body=body.replace('module '+TOP+' (','module '+label+' (abstract_state, observed, ',1)
    i=body.index(');')+2
    body=body[:i]+f'\n input [{drive-1}:0] abstract_state;\n output [{observe-1}:0] observed;'+body[i:]
    body=body.replace('endmodule','\n'.join(wires)+'\nendmodule')
    return body,mapping,dict(state_bits=drive,observed_bits=observe,primary_output_bits=24,dff_count=3056,sram_count=6,passive=dict(phys))

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    for n in ('reference','candidate','liberty','out'):parser.add_argument(n,type=Path)
    parser.add_argument('--negative',action='store_true',help='Invert one register data comparison and require a counterexample.')
    args=parser.parse_args()
    assert digest(args.reference)==REF
    args.out.mkdir(exist_ok=False,parents=True)
    evidence=dict(reference=digest(args.reference),candidate=digest(args.candidate),liberty=digest(args.liberty),negative=args.negative)
    for label,path in [('gold',args.reference),('gate',args.candidate)]:
        rtl,mapping,info=cut(path,label,args.negative and label=='gate')
        (args.out/(label+'.v')).write_text(rtl)
        evidence[label]=info
        if label=='gold':order=mapping
        else:assert order==mapping
    items=''.join(' '.join(map(str,m))+'\n' for m in order)
    (args.out/'ports.txt').write_text(items)
    evidence['mapping']=digest(args.out/'ports.txt')
    assert '"' not in str(args.liberty)
    flow=f'''read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch "{args.liberty.resolve()}"
read_verilog -noautowire gold.v gate.v
hierarchy -check
proc
miter -equiv -flatten gold gate paired
hierarchy -check -top paired
opt -full
check -assert
stat
sat {"-falsify" if args.negative else "-verify"} -prove trigger 0 -set-def-inputs -show trigger paired
'''
    (args.out/'proof.ys').write_text(flow)
    evidence['tool']=subprocess.check_output(['yosys','-V'],text=True).strip()
    with (args.out/'proof.log').open('w') as log:
        run=subprocess.run(['yosys','-Q','proof.ys'],stdout=log,stderr=subprocess.STDOUT,cwd=args.out)
    text=(args.out/'proof.log').read_text()
    required='model found: FAIL!' if args.negative else 'no model found: SUCCESS!'
    assert run.returncode==0 and required in text,text[-1400:]
    evidence['result']='counterexample' if args.negative else 'pass'
    print(json.dumps(evidence,indent=2),flush=True)
    (args.out/'result.json').write_text(json.dumps(evidence,indent=2)+'\n')
if __name__=='__main__':
    if not __debug__:raise SystemExit('Enable assertions.')
    main()
