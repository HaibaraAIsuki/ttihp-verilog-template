# SPDX-License-Identifier: Apache-2.0
"""Compare functional connectivity at all physical pins after contracting repeaters and ties."""
from pathlib import Path
import sys,hashlib,re,json
from collections import Counter,defaultdict
import argparse
def read(f):
    doc=f.read_text()
    comps=doc.split('\nCOMPONENTS ',1)[1].split('END COMPONENTS',1)[0]
    cells={n:c.removeprefix('sg13cmos5l_') for n,c in re.findall(r'(?m)^    - (\S+) (\S+) ',comps)}
    assert len(cells)==int(comps.split()[0])
    nets=doc.split('\nNETS ',1)[1].split('\nEND NETS',1)[0]
    pins={};source={};sink=defaultdict(list);clocks=set();tp=defaultdict(set)
    for entry in nets.split('\n    - ')[1:]:
        name=entry.split(' ',1)[0]
        terms=re.findall(r'\( (\S+) (\S+) \)',entry.split('+ USE')[0])
        assert len(terms)>1,(name,terms)
        for k,pin in terms:
            assert (k,pin) not in pins
            pins[k,pin]=name
            tp[k].add(pin)
            if (k=='PIN' and (pin.startswith(('ui_in[','uio_in[')) or pin in ('ena','rst_n','clk'))) or (k!='PIN' and (pin in ('Q','X','Y','L_HI','L_LO') or pin.startswith('A_DOUT['))):
                assert name not in source
                source[name]=(k,pin)
            else:sink[name].append((k,pin))
        if '+ USE CLOCK' in entry:clocks.add(name)
    assert len(source)==int(nets.split()[0])
    assert len(tp['PIN'])==43
    repeat=set();fixed={}
    for k,c in cells.items():
        if c.startswith(('fill_','decap_')):assert not tp[k]
        elif c=='antennanp':assert tp[k]=={'A'}
        elif re.fullmatch(r'clkload[0-9]+',k):assert tp[k]=={'A'} and c.startswith(('buf_','inv_')) and pins[k,'A'] in clocks,(k,c,tp[k])
        elif re.fullmatch(r'(?:buf_(?:1|2|4|8|16)|dlygate4sd[1-3]_1)',c):
            assert tp[k]=={'A','X'},(k,c,tp[k])
            repeat.add(k)
        elif c in ('tiehi','tielo'):assert tp[k]=={'L_HI' if c=='tiehi' else 'L_LO'}
        else:
            assert tp[k]
            fixed[k]=re.sub(r'_\d+$','',c) if not c.startswith(('RM_','df')) else c
    def resolve(n):
        seen=set()
        while True:
            k,p=source[n]
            if k=='PIN' or k in fixed:return k,p,len(seen)
            c=cells[k]
            if c in ('tiehi','tielo'):return c,p,len(seen)
            assert k in repeat and k not in seen and p=='X'
            seen.add(k);n=pins[k,'A']
    # OpenROAD's inserted clock inversions get serial numbers from the CTS
    # run. Name only these cells by the unique register clock they drive.
    rename={}
    for k in fixed:
        if fixed[k]!='inv' or not re.fullmatch(r'_\d+__\d+',k):continue
        assert tp[k]=={'A','Y'} and pins[k,'Y'] in clocks
        assert resolve(pins[k,'A'])[:2]==('PIN','clk')
        endpoints=[(name,p) for name,p in sink[pins[k,'Y']] if name in fixed]
        assert len(endpoints)==1 and endpoints[0][1]=='CLK'
        load=endpoints[0][0]
        assert fixed[load]=='dfrbpq_1'
        rename[k]='clock_inverter_for_'+load
    assert len(set(rename.values()))==len(rename)==24
    canon={};tally=Counter();lengths=defaultdict(Counter)
    for n,loads in sink.items():
        u,v,hops=resolve(n)
        for k,p in loads:
            if k!='PIN' and k not in fixed:continue
            if p in ('CLK','A_CLK'):
                typ='clock' if (u,v)==('PIN','clk') else 'inverted_clock'
            elif p=='RESET_B':typ='constant_reset' if u=='tiehi' else 'reset'
            elif k=='PIN':typ='port'
            elif cells[k].startswith('RM_'):typ='SRAM'
            elif cells[k].startswith('df'):typ='D'
            else:typ='logic'
            tally[typ]+=1;lengths[typ][hops]+=1
            canon[rename.get(k,k),p]=rename.get(u,u),v
    fixed={rename.get(k,k):c for k,c in fixed.items()}
    assert tally['clock']==3038 and tally['inverted_clock']==24
    assert tally['constant_reset']==3054 and tally['reset']==2 and tally['D']==3056 and tally['port']==24
    names=''.join(f'{k} {v}\n' for k,v in sorted(fixed.items()))
    links=''.join(f'{k}/{p} {u}/{v}\n' for (k,p),(u,v) in sorted(canon.items()))
    info=dict(sha256=hashlib.sha256(f.read_bytes()).hexdigest(),cells=len(fixed),counts=tally,hops=lengths,receiver_count=len(canon),family_sha256=hashlib.sha256(names.encode()).hexdigest(),links_sha256=hashlib.sha256(links.encode()).hexdigest())
    return fixed,canon,info

def normalized(families, mapping):
    """Allow only permutations of symmetric inputs within one AND or OR term."""
    after=mapping.copy()
    for k,family in families.items():
        if re.fullmatch(r'(?:nand|nor|and|or|xor|xnor)[2-4]',family):
            classes=['ABCD'[:int(family[-1])]]
        elif family in ('a21oi','a21o','o21ai','o21a'):
            classes=[('A1','A2')]
        elif family in ('a22oi','a221oi'):
            classes=[('A1','A2'),('B1','B2')]
        elif family=='nand2b' or family=='nor2b':continue
        elif family=='nand3b':classes=[('B','C')]
        else:continue
        for members in classes:
            keys=[(k,n) for n in members]
            values=sorted(mapping[key] for key in keys)
            after.update(zip(keys,values))
    return after

def compare(ref,test,dest):
    left,fn,model=read(ref);right,gn,cand=read(test)
    print('counts',model['counts'],cand['counts'])
    raw=[(k,fn.get(k),gn.get(k)) for k in sorted(fn.keys()|gn.keys()) if fn.get(k)!=gn.get(k)]
    x=normalized(left,fn)
    y=normalized(right,gn)
    for a,b,kind in [(left,right,'instances'),(x,y,'receiver connections')]:
        changes=[(k,a.get(k),b.get(k)) for k in sorted(a.keys()|b.keys()) if a.get(k)!=b.get(k)]
        print(kind,len(a),len(b),'differences',len(changes),changes[:6],flush=True)
        assert not changes
    swapped=Counter(left[k[0]] for k,_,_ in raw)
    print('symmetric input pin permutations',len(raw),'pins on',len(set(k[0] for k,_,_ in raw)),'cells',swapped)
    data=''.join(f'{k}/{p} {u}/{v}\n' for (k,p),(u,v) in sorted(x.items()))
    rec=dict(reference=model,candidate=cand,match=True,symmetric_input_differences=raw,
             normalized_sha256=hashlib.sha256(data.encode()).hexdigest())
    if dest:dest.write_text(json.dumps(rec,indent=2)+'\n')
    return rec
if __name__=='__main__':
    if not __debug__:raise SystemExit('Assertions must be enabled.')
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('ref',type=Path)
    p.add_argument('test',type=Path)
    p.add_argument('--out',type=Path)
    args=p.parse_args()
    compare(args.ref,args.test,args.out)
