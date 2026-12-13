# SPDX-License-Identifier: Apache-2.0
"""Independent trials on the tracked images. Run after building cplus.so."""
import sys,random,time,traceback,contextlib,io
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
sys.path.insert(0,str(Path(__file__).resolve().parent))
from live import Peers,exercise,driver_profile
from spi import Controller
def seq(n):
 return [int(s,16) for s in Path('test/'+n+'.hex').read_text().splitlines()]
def one(seed):
 h=[25,50,20,30][seed%4]; period=[125,500,127,260][seed%4]
 rng=random.Random(seed)
 out=io.StringIO()
 try:
  with contextlib.redirect_stdout(out):
   exercise(seq('target'),period,seed,34)
   driver_profile(seq('target'),period,seed)
   c=Controller(seq('eeprom'),h)
   x=c.transfer
   wel=0
   for i in range(80):
    addr=rng.randrange(4)
    cmd=rng.choice([6,4,3,3,3,5,5,3,3,255])
    c.level(1,rng.randrange(1,30))
    if cmd in (4,6):
     x([cmd]); wel=cmd-4
    if cmd==3:x([cmd,0,addr],(85,170,0,255)[addr])
    if cmd==5:x([5],wel)
    if cmd==255:x([255,255,255])
    x([5],wel)
   print('PASS EEPROM seed',seed,'half',h,'ticks',c.t)
 except Exception:
  return (seed,False,out.getvalue(),traceback.format_exc())
 return seed,True,out.getvalue(),''
if __name__=='__main__':
 import json
 rounds=int(sys.argv[1]) if len(sys.argv)>1 else 4
 assert 0<rounds<=3000
 print('started',time.ctime(),flush=True)
 with ProcessPoolExecutor(max_workers=3) as pool:
  fail=0
  for i,res in enumerate(pool.map(one,range(9000,9000+rounds))):
   if not res[1]:fail+=1
   print(json.dumps(res),flush=True)
   if fail>=4:
    print('failed',fail,flush=True);sys.exit(1)
  print('completed',time.ctime(),'attempts',i+1,'failed',fail,flush=True)
  if fail:sys.exit(1)
