"""Prove the complete routed top's digital transition function against its source.

Use --physical for one frozen Tiny Tapeout run, --lib for its standard-cell
functional Liberty, and --output for generated Yosys scripts, logs and witnesses.
Models are single-clock and two-state. Timing and transistor behavior are tested
separately. SRAM ports are exposed and compared, with A_DOUT a common free input.
"""
import argparse
import copy
import hashlib
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[1]
TOP='tt_um_haibara_ppe1'
MACRO='RM_IHPSG13_1P_256x16_c2_bm_bist'
COMB={'$_AND_','$_OR_','$_XOR_','$_NOT_','$_MUX_'}
RAM_PORTS={'A_CLK':1,'A_MEN':1,'A_WEN':1,'A_REN':1,'A_ADDR':8,'A_DIN':16,'A_DLY':1,
           'A_DOUT':16,'A_BM':16,'A_BIST_CLK':1,'A_BIST_EN':1,'A_BIST_MEN':1,'A_BIST_WEN':1,
           'A_BIST_REN':1,'A_BIST_ADDR':8,'A_BIST_DIN':16,'A_BIST_BM':16}


def require(cond,msg):
    if not cond:raise RuntimeError(msg)


def sha(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()


def ys(out,name,script,timeout):
    cfg=out/(name+'.ys')
    cfg.write_text(script)
    log=out/(name+'.log')
    with log.open('w') as f:
        subprocess.run(['yosys','-Q','-s',cfg],cwd=ROOT,stdout=f,stderr=subprocess.STDOUT,check=True,timeout=timeout)
    return log


def prepare(physical,lib,out,timeout):
    net,=(physical/'runs/wokwi/final/nl').glob('*.v')
    sources=[physical/'src'/n for n in ['project.v','ppe_engine.v','ppe_sample_filter.v']]
    vendor=ROOT/'test/sram_model'/f'{MACRO}.v'
    s=''
    for side in ('gold','gate'):
        s+=f'read_verilog -DFUNCTIONAL -DSYNTHESIS -lib "{vendor}"\n'
        if side=='gold':
            s+='read_verilog '+' '.join(f'"{f}"' for f in sources)+'\n'
        else:
            s+=f'read_liberty -ignore_miss_func -ignore_miss_data_latch "{lib}"\nread_verilog "{net}"\n'
        s+=f'''hierarchy -check -top {TOP}
proc
flatten
select -assert-count 1 t:{MACRO}
select -assert-count 1 c:engine.sram
expose -evert c:engine.sram
select -assert-none t:{MACRO}
opt_clean
synth -top {TOP} -flatten -noabc -nofsm
splitnets
dffunmap
simplemap
delete t:$scopeinfo
opt_clean
rename {TOP} {side}
write_json "{out}/{side}.json"
design -reset
'''
    ys(out,'prepare',s,timeout)
    return {str(p):sha(p) for p in [net,*sources,lib,vendor]}


def cut(out):
    both={}
    for side in ('gold','gate'):
        m=json.loads((out/f'{side}.json').read_text())['modules'][side]
        dff={}; names={}; resets={}
        for k,x in m['cells'].items():
            if x['type'] in ('$_DFF_P_','$_DFF_PN0_','$_DFF_PP0_'):
                c=x['connections']
                require(c['C']==m['ports']['clk']['bits'],f'{k} has an unpaired clock')
                require(len(c['Q'])==len(c['D'])==1 and c['Q'][0] not in dff,'Invalid state bit')
                dff[c['Q'][0]]=c['D'][0]
                if x['type']!='$_DFF_P_':
                    require(len(c['R'])==1,'Invalid asynchronous reset')
                    resets[c['Q'][0]]=(c['R'][0],x['type']=='$_DFF_PP0_')
            else:
                require(x['type'] in COMB,f'Unknown residual cell: {x["type"]}')
        for data in (m['netnames'],m['ports']):
            for n,val in data.items():
                for i,b in enumerate(val['bits']):
                    if b in dff:names[n if len(val['bits'])==1 else f'{n}[{i}]']=b
        for n,width in RAM_PORTS.items():
            p=m['ports']['engine.sram.'+n]
            require(len(p['bits'])==width and p['direction']==('input' if n=='A_DOUT' else 'output'),
                    f'Incomplete exposed memory interface {side}/{n}')
        both[side]=(m,dff,names,resets)
    g,h=both.values(); mapping={}; inverse={}; labels={}
    for n in sorted(g[2].keys()&h[2].keys(),key=lambda name:(not name.startswith('engine.'),name)):
        a,b=g[2][n],h[2][n]
        require(mapping.get(a,b)==b and inverse.get(b,a)==a,'Ambiguous register mapping')
        mapping[a]=b;inverse[b]=a;labels.setdefault(a,n)
    require(len(mapping)==len(g[1])==len(h[1]) and len(mapping)>0,'Incomplete register bijection')
    order=sorted(mapping,key=lambda b:labels[b])
    require(all((b in g[3])==(mapping[b] in h[3]) for b in order),'Mismatched asynchronous resets')
    records=[dict(i=i,name=labels[b],gold=b,gate=mapping[b],async_clear=(b in g[3])) for i,b in enumerate(order)]
    (out/'state-map.json').write_text(json.dumps(records,indent=2)+'\n')
    cuts={}
    for side,(module,dff,names,resets) in both.items():
        m=copy.deepcopy(module)
        m['cells']={k:c for k,c in m['cells'].items() if c['type'] not in ('$_DFF_P_','$_DFF_PN0_','$_DFF_PP0_')}
        ids=order if side=='gold' else [mapping[b] for b in order]
        # An asserted asynchronous reset both clears Q without a clock and
        # overrides D at a clock. Normal flops hold on such an event. Observe
        # the actual reset source as well as both complete transition types.
        nexts=[dff[i] for i in ids]; async_reset=[]; async_q=[]
        new=max(b for v in m['netnames'].values() for b in v['bits'] if isinstance(b,int))+1
        for j,i in enumerate(ids):
            if i not in resets:continue
            reset,positive=resets[i]
            if positive:
                name=f'$cut_reset_invert_{j}'
                m['cells'][name]={'hide_name':0,'type':'$_NOT_','parameters':{},'attributes':{},
                    'port_directions':{'A':'input','Y':'output'},'connections':{'A':[reset],'Y':[new]}}
                m['netnames'][name+'_out']={'hide_name':0,'bits':[new],'attributes':{}}
                reset=new; new+=1
            async_reset.append(reset)
            for k,v in [('clk',dff[i]),('event',i)]:
                name=f'$cut_clear_{k}_{j}'
                m['cells'][name]={'hide_name':0,'type':'$_AND_','parameters':{},'attributes':{},
                    'port_directions':{'A':'input','B':'input','Y':'output'},
                    'connections':{'A':[reset],'B':[v],'Y':[new]}}
                m['netnames'][name+'_out']={'hide_name':0,'bits':[new],'attributes':{}}
                if k=='clk':nexts[j]=new
                else:async_q.append(new)
                new+=1
        ports=[('CUT_STATE','input',ids),('CUT_NEXT','output',nexts)]
        if async_reset:ports.extend([('CUT_ASYNC_RESET_N','output',async_reset),('CUT_ASYNC_Q','output',async_q)])
        for port,direction,bits in ports:
            m['ports'][port]={'direction':direction,'bits':bits}
            m['netnames'][port]={'hide_name':0,'bits':bits,'attributes':{}}
        cuts[side]=m
        (out/f'{side}-cut.json').write_text(json.dumps({'modules':{side:m}}))
    require({n:(v['direction'],len(v['bits'])) for n,v in cuts['gold']['ports'].items()}==
            {n:(v['direction'],len(v['bits'])) for n,v in cuts['gate']['ports'].items()},'Different top interfaces')
    return cuts,{name:order.index(b) for name,b in g[2].items()},len(order)


def run_exact(out,cuts,timeout,negative):
    pre=f'read_json "{out}/gold-cut.json"\n'
    post='miter -equiv -flatten gold gate miter\nhierarchy -top miter\nopt_clean\n'
    log=ys(out,'step',pre+f'read_json "{out}/gate-cut.json"\n'+post+
           'sat -set-def-inputs -verify -prove trigger 0\n',timeout)
    require('no model found: SUCCESS!' in log.read_text(),'Missing complete SAT proof')
    if not negative:return
    # Inject errors after lowering the real routed circuit. No assumptions are
    # changed. Each counterexample must be found, serialized and retained.
    mutations=[('wrong_gpio_enable','uio_oe'),('wrong_write_address','engine.sram.A_ADDR'),('wrong_next_state','CUT_NEXT')]
    if 'CUT_ASYNC_RESET_N' in cuts['gate']['ports']:
        mutations.extend([('wrong_guard_reset','CUT_ASYNC_RESET_N'),('wrong_async_q','CUT_ASYNC_Q')])
    for test,port in mutations:
        m=copy.deepcopy(cuts['gate'])
        all_ids=[bit for obj in m['netnames'].values() for bit in obj['bits'] if isinstance(bit,int)]
        new=max(all_ids)+1; old=m['ports'][port]['bits'][0]
        m['cells']['injected_inversion']={'hide_name':0,'type':'$_NOT_','parameters':{},'attributes':{},
            'port_directions':{'A':'input','Y':'output'},'connections':{'A':[old],'Y':[new]}}
        bits=list(m['ports'][port]['bits']);bits[0]=new;m['ports'][port]['bits']=bits;m['netnames'][port]['bits']=bits
        path=out/f'{test}.json';path.write_text(json.dumps({'modules':{'gate':m}}))
        result=ys(out,test,pre+f'read_json "{path}"\n'+post+
                  f'sat -set-def-inputs -falsify -prove trigger 0 -show-inputs -show-outputs -dump_json "{out}/{test}-witness.json"\n',timeout)
        require('model found: FAIL!' in result.read_text() and (out/f'{test}-witness.json').is_file(),'Undetected mutation')


def relational(out,cuts,names,n,timeout):
    """Couple all meaningful state, allowing invalid FIFO bytes to differ."""
    gp=cuts['gold']['ports']
    inp=[k for k in gp if gp[k]['direction']=='input' and k not in ('CUT_STATE','engine.sram.A_DOUT')]
    obs=[k for k in gp if gp[k]['direction']=='output' and k!='CUT_NEXT']
    # The 32 unreset FIFO payload bits may start independently. Tag each slot
    # using PDS names in gold and the proven register bijection in gate.
    slots={(kind,bank):[names[f'engine.{kind}_{bank}[{i}]'] for i in range(8)]
           for kind in ('tx','rx') for bank in ('a','b')}
    ignored={i for ids in slots.values() for i in ids}
    fixed=[i for i in range(n) if i not in ignored]
    def vec(sig,ids):return '{'+','.join(f'{sig}[{i}]' for i in reversed(ids))+'}'
    def width(k):return len(gp[k]['bits'])
    def declaration(name,len_):return f'[{len_-1}:0] {name}'
    def ins(side,inst,q,d,ports,mem,collect):
        con={'CUT_STATE':q,'CUT_NEXT':d,'engine.sram.A_DOUT':mem,**ports}
        con.update({k:(f'{inst}_obs{j}' if collect else '') for j,k in enumerate(obs)})
        ws=''.join(f'wire {declaration(f"{inst}_obs{j}",width(k))};\n' for j,k in enumerate(obs)) if collect else ''
        return ws+f'{side} {inst}('+','.join(f'.\\{k} ({v})' for k,v in con.items())+');\n'
    def count(sig,kind):
        return vec(sig,[names[f'engine.{kind}_count[{b}]'] for b in range(2)])
    def relation(a,b):
        parts=[f'({vec(a,fixed)}=={vec(b,fixed)})']
        for kind in ('tx','rx'):
            cnt=count(a,kind);rd=f'{a}[{names[f"engine.{kind}_rd"]}]'
            parts+=[f'({cnt}<=2)']
            for ix,bank in enumerate(('a','b')):
                ids=slots[kind,bank]
                active=f'(({cnt}==2)||(({cnt}==1)&&({rd}=={ix})))'
                parts.append(f'(!{active}||({vec(a,ids)}=={vec(b,ids)}))')
        return ' && '.join(parts)
    inputs=[declaration(k,width(k)) for k in inp]+[declaration('reset2_'+k,width(k)) for k in inp if k!='rst_n']
    inputs += [declaration('qg',n),declaration('qh',n),'[15:0] memg','[15:0] memh','[15:0] mem2g','[15:0] mem2h']
    args=', '.join(['input '+x for x in inputs]+['output bad_init','output bad_step','output empty_witness','output full_witness'])
    s=f'module relational({args});\n'
    s+='\n'.join(f'wire [{n-1}:0] {x};' for x in ['dg','dh','r1g','r1h','r2g','r2h'])+'\n'
    pp={k:k for k in inp}
    s+=ins('gold','g','qg','dg',pp,'memg',True)+ins('gate','h','qh','dh',pp,'memg',True)
    # Reset clocks may be driven with different external input histories at
    # the two edges. All other same-edge conditions are shared. Independent
    # memory read values and independent initial state are allowed here.
    reset0={**pp,'rst_n':"1'b0"}
    reset1={k:("1'b0" if k=='rst_n' else 'reset2_'+k) for k in inp}
    s+=ins('gold','rg1','qg','r1g',reset0,'memg',False)+ins('gate','rh1','qh','r1h',reset0,'memh',False)
    s+=ins('gold','rg2','r1g','r2g',reset1,'mem2g',False)+ins('gate','rh2','r1h','r2h',reset1,'mem2h',False)
    pre=relation('qg','qh')
    post=relation('dg','dh')
    same=' && '.join(f'(g_obs{j}==h_obs{j})' for j,_ in enumerate(obs))
    s+=f'assign bad_init=!({relation("r2g","r2h")});\n'
    s+=f'assign bad_step=({pre}) && !(({post}) && ({same}));\n'
    s+=f'assign empty_witness=({pre}) && ({count("qg","tx")}==0) && ({count("qg","rx")}==0) && (qg!=qh);\n'
    s+=f'assign full_witness=({pre}) && ({count("qg","tx")}==2) && ({count("qg","rx")}==2);\nendmodule\n'
    (out/'relation.v').write_text(s)
    pre=f'read_json "{out}/gold-cut.json"\nread_json "{out}/gate-cut.json"\nread_verilog "{out}/relation.v"\nprep -top relational -flatten\n'
    for prop in ('bad_init','bad_step','empty_witness','full_witness'):
        check='-falsify' if prop.endswith('witness') else '-verify'
        log=ys(out,prop,pre+f'sat -set-def-inputs {check} -prove {prop} 0 -show {prop}\n',timeout)
        line='model found: FAIL!' if prop.endswith('witness') else 'no model found: SUCCESS!'
        require(line in log.read_text(),f'Missing SAT result for {prop}')


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--physical',type=Path,required=True)
    p.add_argument('--lib',type=Path,required=True)
    p.add_argument('--output',type=Path,required=True)
    p.add_argument('--timeout',type=int,default=120,help='Per solver stage, seconds')
    p.add_argument('--negative',action='store_true',help='Require real counterexamples for three erroneous outputs')
    a=p.parse_args();out=a.output.resolve();out.mkdir(parents=True,exist_ok=True)
    inputs=prepare(a.physical.resolve(),a.lib.resolve(),out,a.timeout)
    cuts,names,count_=cut(out)
    run_exact(out,cuts,a.timeout,a.negative)
    relational(out,cuts,names,count_,a.timeout)
    version=subprocess.check_output(['yosys','-V'],text=True).strip()
    async_count=len(cuts['gold']['ports'].get('CUT_ASYNC_Q',{}).get('bits',[]))
    evidence=dict(yosys=version,state_bits=count_,async_clear_bits=async_count,sram_ports=RAM_PORTS,transition='proved for every binary state and input',
        startup='two consecutive reset edges, independently arbitrary initial state and macro word',
        inactive_fifo_bytes='permitted to differ for all subsequent steps',negative_controls=(5 if async_count else 3) if a.negative else 0,
        inputs_sha256=inputs)
    (out/'results.json').write_text(json.dumps(evidence,indent=2)+'\n')
    print(f'PASS {count_} next-state bits, public outputs, {len(RAM_PORTS)} memory ports, independent power-up and FIFO induction')


if __name__=='__main__': main()
