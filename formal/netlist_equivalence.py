"""Prove functional equivalence of mapped logic and the restricted SRAM macro.

Run check_engine.py --tests gates first for each requested logic revision.
The macro-only proof takes the exact models verified by check_sram.py.
"""
import argparse
from pathlib import Path
import subprocess

from check_sram import models

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "runs/engine"
LIB = OUT / "libraries/sg13cmos5l_stdcell_typ_1p20V_25C.lib"


def verify(script, d):
    d.mkdir(parents=True, exist_ok=True)
    result = d/"equiv.ys"
    script += """equiv_make gold gate equiv
hierarchy -top equiv
opt_clean
equiv_simple -seq 1
equiv_induct -seq 4
equiv_status -assert
"""
    result.write_text(script)
    log=d/"equiv.log"
    with log.open("w") as f:
        subprocess.run(["yosys","-Q","-s",result],cwd=ROOT,check=True,stdout=f,stderr=subprocess.STDOUT)
    print(d.name,next(x.strip() for x in log.read_text().splitlines() if "are proven and" in x))


def logic(revision):
    d=OUT/f"check-r{revision}"
    src=ROOT/f"experiments/v{revision}/ppe_engine.v"
    if not src.is_file() or not (d/"mapped.v").is_file():
        raise SystemExit(f"Missing r{revision} source or mapped artifact")
    verify(f"""read_verilog "{src}"
synth -flatten -noabc -top ppe_engine
rename ppe_engine gold
design -stash gold
read_liberty -ignore_miss_func -ignore_miss_data_latch "{LIB}"
read_verilog "{d}/mapped.v"
prep -top ppe_engine -flatten
techmap
opt
rename ppe_engine gate
design -copy-from gold gold
""",d)


def macro(supplied):
    a,b=models(supplied)
    iface=ROOT/"formal/sram_equiv.v"
    ys=f"""read_verilog "{iface}"
synth -top gold -flatten -noabc
design -stash gold
read_verilog -DFUNCTIONAL -DSYNTHESIS "{a}" "{b}" "{iface}"
synth -top gate -flatten -noabc
cd gate
"""
    # Name identical physical storage locations across representations. These
    # are compare points that Yosys must prove; no assume is added to the RTL.
    for i in range(256):
        ys+=f"rename \\macro.i_SRAM_1P_behavioral_bm_bist.memory[{i}] \\memory[{i}]\n"
    ys+="cd ..\ndesign -copy-from gold gold\n"
    verify(ys,OUT/"macro-equivalence")


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--logic",type=int,nargs="*",choices=(1,2,3),default=[])
    p.add_argument("--macro",action="store_true")
    p.add_argument("--models",type=Path)
    args=p.parse_args()
    if not args.logic and not args.macro: p.error("choose --logic and/or --macro")
    for n in args.logic: logic(n)
    if args.macro: macro(args.models)


if __name__=="__main__":
    main()
