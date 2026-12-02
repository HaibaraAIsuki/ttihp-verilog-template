"""Check the SRAM WEN driver and extracted RC as an isolated transistor circuit.

The P&R netlist, SPEF and Liberty files must correspond to the same route. The
input slew comes from OpenSTA. Receivers use their largest reported input
capacitance at this process corner. Coupled neighbors are held at AC ground.
The PSP model, cell transistors and receiver transitions are simulated without
changing either the chip RTL or its routing. The macro's internal behavior and
the external pad ring are outside this experiment.
"""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess

ROOT = Path(__file__).resolve().parents[2]
IMAGE = 'ghcr.io/librelane/librelane:3.1.0.dev4'
PVT = {'nom_fast_1p32V_m40C': ('mos_ff', 1.32, -40),
       'nom_typ_1p20V_25C': ('mos_tt', 1.2, 25),
       'nom_slow_1p08V_125C': ('mos_ss', 1.08, 125)}


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def extracted(spef):
    text = spef.read_text()
    if '*C_UNIT 1 PF' not in text or '*R_UNIT 1 OHM' not in text:
        raise ValueError("Unexpected SPEF units")
    names = {k: v.replace('\\', '') for k, v in re.findall(r'^\*(\d+) (\S+)$', text, re.M)}
    nets = [x.split('*END')[0] for x in text.split('*D_NET ')[1:] if
            re.search(r'^\*I \*\d+:A_WEN I \*D RM_IHPSG13_1P_256x16_c2_bm_bist$', x, re.M)]
    if len(nets) != 1:
        raise ValueError("Expected one WEN network")
    sec = nets[0]
    conn, cap = sec.split('*CAP\n')
    cap, res = cap.split('*RES\n')
    ports = [(n, direction, cell) for n, direction, cell in re.findall(r'^\*I (\S+) ([OI]) \*D (\S+)$', conn, re.M)]
    edges = [line.split()[1:] for line in res.strip().splitlines()]
    local = {node for a,b,_ in edges for node in (a,b)}
    labels = {node: f'n{i}' for i,node in enumerate(sorted(local))}
    byinst = {names[n[1:].split(':')[0]]+'/'+n.split(':')[1]: n for n,_,_ in ports}
    driver, = [(n, cell) for n, d, cell in ports if d == 'O']
    wen, = [n for n,_,_ in ports if n.endswith(':A_WEN')]
    series = [f'R{i} {labels[a]} {labels[b]} {r}' for i,(a,b,r) in enumerate(edges)]
    for i, row in enumerate(cap.strip().splitlines()):
        fields = row.split()[1:]
        if float(fields[-1]) == 0: continue
        if len(fields) == 2:
            n,v = fields
            series.append(f'Cw{i} {labels[n]} 0 {v}p')
        else:
            a,b,v = fields
            if a not in labels and b not in labels:
                raise ValueError(f'Unrelated coupling entry {row}')
            series.append(f'Cc{i} {labels.get(a, "0")} {labels.get(b, "0")} {v}p')
    return dict(ports=byinst, labels=labels, driver=driver, wen=wen, tree=series,
                wire_pf=float(sec.splitlines()[0].split()[1]), net=names[sec.splitlines()[0].split()[0][1:]])


def sta_corner(physical, corner, out):
    r = physical / 'runs/wokwi'
    c, = r.glob(f'*-openroad-stapostpnr/{corner}')
    libs = re.findall(r"Reading cell library .*? at '([^']+)'", (c/'sta.log').read_text())
    assert len(libs) == 3
    net, = (r/'final/nl').glob('*.v')
    sdc, = (r/'final/sdc').glob('*.sdc')
    spef, = (r/'final/spef').rglob('*.spef')
    t = '\n'.join(f'read_liberty {{{lib}}}' for lib in libs)
    t += f'\nread_verilog {{{net}}}\nlink_design tt_um_haibara_ppe1\nread_sdc {{{sdc}}}\nread_spef {{{spef}}}\n'
    t += '''set_propagated_clock [get_clocks clk]
set wp [get_pins {engine.sram/A_WEN}]
set wn [get_nets -of_objects $wp]
report_net -digits 9 [get_full_name $wn]
report_check_types -verbose -max_slew -net [get_full_name $wn] -digits 9
set op [get_pins -of_objects $wn -filter "direction == output"]
set driver [get_cells -of_objects $op]
set in [get_pins -of_objects $driver -filter "direction == input"]
set sta_report_default_digits 9
report_slews [get_full_name $in]
exit
'''
    (out/'wen.tcl').write_text(t)
    with (out/'sta.log').open('w') as f:
        subprocess.run(['docker','run','--rm','--network','none','-u',str(os.getuid()),'-v',f'{ROOT}:{ROOT}:rw','-w',
                        str(ROOT),IMAGE,'sta','-no_splash','-exit',out/'wen.tcl'],stdout=f,stderr=subprocess.STDOUT,check=True)
    log=(out/'sta.log').read_text()
    if 'Error:' in log: raise ValueError(log[-500:])
    slews=re.search(r'^\S+/A \^ [0-9.]+:([0-9.]+) v [0-9.]+:([0-9.]+)$',log,re.M)
    limit=re.search(r'Pin engine.sram/A_WEN [\^v]\s+max slew\s+([0-9.]+)\s+slew\s+([0-9.]+)',log)
    if not slews or not limit: raise ValueError(log)
    caps = {pin: max(map(float, val.split('-'))) for pin,val in
            re.findall(r'^ (\S+) input \([^)]+\) ([0-9.\-]+)$',log,re.M)}
    return [float(x) for x in slews.groups()], [float(x) for x in limit.groups()], caps, spef


def main():
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ('physical','pdk','ngspice','osdi','nqs','output'):
        p.add_argument('--'+arg, type=Path, required=True)
    a=p.parse_args()
    for key, value in vars(a).items(): setattr(a,key,value.resolve())
    result=[]
    for corner,(process,vdd,temp) in PVT.items():
        out=a.output/corner; out.mkdir(parents=True,exist_ok=True)
        trans,limit,caps,spef=sta_corner(a.physical,corner,out)
        net=extracted(spef)
        sinks=set(net['ports'])-{p for p in net['ports'] if p.endswith('/X')}
        if set(caps)!=sinks: raise ValueError((caps,sinks))
        driver,cell=net['driver']
        if cell not in ('sg13cmos5l_buf_1','sg13cmos5l_buf_2'):
            raise ValueError(f'Unrecognized WEN driver {cell}')
        labels=net['labels'];wen=labels[net['wen']]
        cellfile = a.pdk/'libs.ref/sg13cmos5l_stdcell/spice/sg13cmos5l_stdcell.spice'
        models = a.pdk/'libs.tech/ngspice/models/cornerMOSlv.lib'
        lines=['PPE-1 SRAM WEN extracted network with quiet neighboring nets',
               f'.lib "{models}" {process}',f'.include "{cellfile}"',f'.temp {temp}',f'Vs vdd 0 {vdd}',
               f'Vin in 0 pulse(0 {vdd:g} 2n {trans[0]/.60:.8f}n {trans[1]/.60:.8f}n 5n 15n)',
               f'Xd {labels[driver]} in vdd 0 {cell}', *net['tree']]
        for i,(name,c) in enumerate(caps.items()):
            lines.append(f'Cl{i} {labels[net["ports"][name]]} 0 {c}p')
        lines+=[f'.measure tran wen_rise TRIG v({wen}) VAL={vdd*.2:g} RISE=1 TARG v({wen}) VAL={vdd*.8:g} RISE=1',
                f'.measure tran wen_fall TRIG v({wen}) VAL={vdd*.8:g} FALL=1 TARG v({wen}) VAL={vdd*.2:g} FALL=1',
                '.tran 1p 12n','.control',f'pre_osdi {a.osdi}',f'pre_osdi {a.nqs}','run','quit','.endc','.end']
        (out/'circuit.cir').write_text('\n'.join(lines)+'\n')
        env=dict(os.environ); env['SPICE_SCRIPTS']=str(out)
        (out/'spinit').write_text('set num_threads=1\n')
        with (out/'transient.log').open('w') as f:
            subprocess.run([a.ngspice,'-n','-b',out/'circuit.cir'],stdout=f,stderr=subprocess.STDOUT,check=True,cwd=out,env=env)
        log=(out/'transient.log').read_text()
        if re.search(r'^error|couldn.t be loaded|unknown model|simulation interrupted',log,re.M|re.I):
            raise ValueError(log[:2000])
        measures={k:round(float(v)*1e9,6) for k,v in re.findall(r'^(wen_(?:rise|fall))\s+=\s+([-+.e0-9]+)',log,re.M)}
        if len(measures)!=2:raise ValueError(log)
        result.append(dict(corner=corner,cell=cell,wire_pf=net['wire_pf'],pin_pf=sum(caps.values()),
                           sta_input_rise_fall_ns=trans,sta_limit_slew_ns=limit[0],
                           sta_worst_wen_slew_ns=limit[1],**measures))
    (a.output/'summary.json').write_text(json.dumps(dict(
        case=a.physical.name, source_sha256=sha(a.physical/'src/ppe_engine.v'),spef_sha256=sha(spef),
        extracted_layout_spice_sha256=sha(next((a.physical/'runs/wokwi/final/spice').glob('*.spice'))),
        cell_spice_sha256=sha(cellfile),pdk_model_sha256=sha(models),osdi_sha256=sha(a.osdi),
        openvaf_nqs_sha256=sha(a.nqs),observations=result),indent=2)+'\n')
    print(json.dumps(result,indent=2))


if __name__=='__main__':
    main()
