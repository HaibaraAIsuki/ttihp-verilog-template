"""Map identical standalone Tiny Tapeout tops through the same CMOS5L library."""
from pathlib import Path
import argparse,hashlib,json,subprocess
ROOT=Path(__file__).resolve().parents[2];TOP='tt_um_haibara_ppe1'


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--lib',type=Path,required=True);p.add_argument('--out',type=Path,required=True)
    a=p.parse_args();out=a.out.resolve();out.mkdir(parents=True,exist_ok=True)
    rows=[]
    for tag,e in [('v5','sram_idle'),('v6','forward')]:
        src=ROOT/'experiments'/e/'ppe_engine.v'
        yos=out/f'{tag}.ys';stats=out/f'{tag}.json'
        yos.write_text(f'''read_verilog -DFUNCTIONAL -DSYNTHESIS -lib {ROOT}/test/sram_model/RM_IHPSG13_1P_256x16_c2_bm_bist.v
read_verilog {ROOT}/src/project.v {src} {ROOT}/src/ppe_sample_filter.v
synth -flatten -noabc -top {TOP}
dfflibmap -liberty {a.lib.resolve()}
abc -liberty {a.lib.resolve()}
clean
tee -o {stats} stat -json -liberty {a.lib.resolve()}
''')
        with (out/f'{tag}.log').open('w') as f:subprocess.run(['yosys','-Q','-s',yos],check=True,stdout=f,stderr=subprocess.STDOUT)
        stats=json.loads(stats.read_text())['modules']['\\'+TOP]
        cells=stats['num_cells_by_type'];macro='RM_IHPSG13_1P_256x16_c2_bm_bist';assert cells[macro]==1
        ff=sum(n for k,n in cells.items() if k.startswith('sg13cmos5l_') and ('dfr' in k or 'dff' in k))
        rows.append(dict(version=tag,rtl_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),registers=ff,
                         mapped_stdcell_area_um2=stats['area'],standard_cells=sum(n for k,n in cells.items() if k.startswith('sg13cmos5l_')),macro_count=1))
    (out/'area.json').write_text(json.dumps(rows,indent=2)+'\n');print(rows)


if __name__=='__main__':main()
