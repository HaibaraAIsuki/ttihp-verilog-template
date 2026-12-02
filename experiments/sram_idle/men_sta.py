"""Compare actual all-corner post-route SRAM memory-enable setup and hold paths."""
from pathlib import Path
import argparse, hashlib, json, os, re, subprocess

ROOT=Path(__file__).resolve().parents[2]
IMAGE="ghcr.io/librelane/librelane:3.1.0.dev4"


def inspect(physical, out):
    r=physical/'runs/wokwi';obs=[]
    net,=(r/'final/nl').glob('*.v');sdc,=(r/'final/sdc').glob('*.sdc');spef,=(r/'final/spef').rglob('*.spef')
    for c in sorted(r.glob('*-openroad-stapostpnr/nom_*')):
        loc=out/c.name;loc.mkdir(parents=True,exist_ok=True)
        libs=re.findall(r"Reading cell library .*? at '([^']+)'", (c/'sta.log').read_text())
        if len(libs)!=3:raise RuntimeError('Incomplete corner library list')
        t='\n'.join(f'read_liberty {{{l}}}' for l in libs)+f'\nread_verilog {{{net}}}\nlink_design tt_um_haibara_ppe1\nread_sdc {{{sdc}}}\nread_spef {{{spef}}}\nset_propagated_clock [get_clocks clk]\n'
        for label,within in [('all',''),('from_macro_data','-through [get_pins {engine.sram/A_DOUT*}]')]:
            for delay in ('min','max'):
                t+=f'report_checks -path_delay {delay} {within} -to [get_pins {{engine.sram/A_MEN}}] -format full_clock_expanded -digits 6 > {{{loc}/{label}-{delay}.rpt}}\n'
        t+='set n [get_nets -of_objects [get_pins {engine.sram/A_MEN}]]\n'
        t+=f'report_check_types -max_slew -verbose -digits 6 -net [get_full_name $n] > {{{loc}/slew.rpt}}\nexit\n'
        (loc/'check.tcl').write_text(t)
        with (loc/'sta.log').open('w') as f:
            subprocess.run(['docker','run','--rm','--network','none','-u',str(os.getuid()),'-v',f'{ROOT}:{ROOT}:rw','-w',str(ROOT),IMAGE,
                            'sta','-no_splash','-exit',loc/'check.tcl'],stdout=f,stderr=subprocess.STDOUT,check=True)
        log=(loc/'sta.log').read_text()
        if re.search(r'^(?:Error|Warning):',log,re.M): raise RuntimeError(log)
        row={'corner':c.name}
        for label in ('all','from_macro_data'):
            for delay in ('min','max'):
                s=(loc/f'{label}-{delay}.rpt').read_text()
                if 'No paths found.' in s:
                    row[f'{label}_{delay}']=None
                    continue
                m=re.search(r'^\s*([-\d.]+)\s+slack \((?:MET|VIOLATED)\)',s,re.M)
                start=re.search(r'^Startpoint: (.+)$',s,re.M)
                if not m or not start:raise ValueError(s[:500])
                row[f'{label}_{delay}']={'slack_ns':float(m[1]),'start':start[1]}
        if not row['all_max'] or not row['all_min']:raise RuntimeError(f'Missing timing check in {c}')
        q=(loc/'slew.rpt').read_text()
        x=re.search(r'Pin engine.sram/A_MEN [\^v]\s+max slew\s+([\d.]+)\s+slew\s+([\d.]+)',q)
        # The STA command may show another sink only when it is the most
        # constrained on this net. Do not synthesize an unreported margin.
        if x:row['men_transition']={'limit_ns':float(x[1]),'actual_ns':float(x[2])}
        obs.append(row)
    if len(obs)!=3: raise RuntimeError('Expected all three PVT corners')
    return {'case':physical.name,'engine_sha256':hashlib.sha256((physical/'src/ppe_engine.v').read_bytes()).hexdigest(),
            'spef_sha256':hashlib.sha256(spef.read_bytes()).hexdigest(),'corners':obs}


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('physical',type=Path);p.add_argument('out',type=Path)
    a=p.parse_args();result=inspect(a.physical.resolve(),a.out.resolve());(a.out/'men.json').write_text(json.dumps(result,indent=2)+'\n')
    for c in result['corners']:print(c['corner'],c['all_max'],c['all_min'],c.get('men_transition'))
