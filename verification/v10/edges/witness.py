# SPDX-License-Identifier: Apache-2.0
"""Review the cover waveform independently of the solver's PASS summary."""
from pathlib import Path
import csv,sys
vcd=Path(sys.argv[1])/'group_reach/engine_0/trace0.vcd'
scope=[]; signals={}; names={}; samples={}; now=-1
with vcd.open() as f:
    for line in f:
        if line.startswith('$scope'):
            scope.append(line.split()[2])
        elif line.startswith('$upscope'):
            scope.pop()
        elif line.startswith('$var'):
            _,what,bits,idx,key,*_=line.split()
            if scope==['check'] and key in ['tick','launches','active','done','fault','hit','tx','pen','targets']:
                names[idx]=key
            if len(scope)==2 and scope[1].endswith('genblk1.p') and key in ['guard_hit','returning','pc','profile','memory_addr','memory_enable']:
                names[idx]=key+scope[1].split('<')[1][0]
        elif line.startswith('#'):
            if now>=0 and now%10==0:
                samples[int(signals['tick'],2)]=signals.copy()
            now=int(line[1:])
        elif line.startswith('b'):
            value,idx=line[1:].split()
            if idx in names:signals[names[idx]]=value
def mask(d,k):
    return ''.join(d[k+str(i)] for i in [3,2,1,0])
def get(d,k):
    return [int(d[k+str(i)],2) for i in range(4)]
for t in range(1,1041):assert int(samples[t]['targets'],2)==1<<((t-1)//260)
assert samples[1042]['launches']=='1111' and mask(samples[1042],'profile')=='1111'
assert mask(samples[1044],'memory_enable')=='1111' and get(samples[1044],'memory_addr')==[128]*4
assert mask(samples[1045],'returning')=='1111' and mask(samples[1045],'guard_hit')=='0101'
assert get(samples[1046],'pc')==[5,2,5,2]
assert int(samples[1047]['pen'],2)==0x1111 and samples[1047]['tx']=='1010'
out=csv.writer(sys.stdout,lineterminator='\n')
out.writerow(['tick','delta_fire','launch_3210','active_3210','modes_3210','pending_3210','guard_3210','pc0','pc1','pc2','pc3','lane_oe_hex','data_3210','fault_3210','done_3210'])
for t in range(1041,1049):
    s=samples[t]
    assert s['fault']=='0000'
    out.writerow([t,t-1042,s['launches'],s['active'],mask(s,'profile'),mask(s,'returning'),mask(s,'guard_hit'),*get(s,'pc'),f"{int(s['pen'],2):04x}",s['tx'],s['fault'],s['done']])
