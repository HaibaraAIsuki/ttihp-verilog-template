"""Compare project-pin fall arrival times using original post-route timing models.

Pass an isolated Tiny Tapeout physical directory and output directory. Requires
the same LibreLane Docker image as the original hardening. Only local files are
mounted, and the container has no network.
"""
import argparse
import json
from pathlib import Path
import re
import subprocess

ROOT=Path(__file__).resolve().parents[2]
DESIGN="tt_um_haibara_ppe1"
IMAGE="ghcr.io/librelane/librelane:3.1.0.dev4"


def run(physical, out):
    r=physical/"runs/wokwi"
    out.mkdir(parents=True,exist_ok=True)
    corners=sorted(r.glob("*-openroad-stapostpnr/nom_*"))
    if len(corners)!=3: raise RuntimeError("Three post-route corners required")
    results=[]
    for c in corners:
        logfile=(c/"sta.log").read_text()
        libs=re.findall(r"Reading cell library .*? at '([^']+)'",logfile)
        if len(libs)!=3: raise RuntimeError(f"Expected three corner libraries in {c}")
        net=r/"final/nl"/f"{DESIGN}.nl.v"
        sdc=next((r/"final/sdc").glob("*.sdc"))
        spef=next((r/"final/spef").rglob("*.spef"))
        sdf=next(c.glob("*.sdf"))
        for model in ("spef","sdf"):
            sub=out/f"{c.name}-{model}"
            sub.mkdir(exist_ok=True)
            tcl="\n".join([f"read_liberty {{{lib}}}" for lib in libs])
            tcl+=f"\nread_verilog {{{net}}}\nlink_design {DESIGN}\nread_sdc {{{sdc}}}\n"
            tcl+=f"read_{model} {{{spef if model=='spef' else sdf}}}\n"
            tcl+="set_propagated_clock [get_clocks clk]\n"
            for lane in range(4):
                for label,dest,edge in [("uio_out","uio_out","fall"),("uio_out_rise","uio_out","rise"),("uio_oe","uio_oe","fall")]:
                    for side in ["min","max"]:
                        f=sub/f"{label}-{lane}-{side}.rpt"
                        # Source restriction removes the direct ena/rst_n
                        # isolation paths. Only sequential launch paths qualify.
                        tcl+=(f"report_checks -path_delay {side} -from [all_registers -clock_pins] "
                              f"-{edge}_to [get_ports {{{dest}[{lane}]}}] -format full_clock_expanded "
                              f"-digits 6 > {{{f}}}\n")
            tcl+="exit\n"
            (sub/"query.tcl").write_text(tcl)
            with (sub/"sta.log").open("w") as f:
                subprocess.run(["docker","run","--rm","--network","none","-u",str(__import__('os').getuid()),
                                "-v",f"{ROOT}:{ROOT}:rw","-w",str(ROOT),IMAGE,
                                "sta","-no_splash","-exit",sub/"query.tcl"],stdout=f,stderr=subprocess.STDOUT,check=True)
            log=(sub/"sta.log").read_text()
            errors=[line for line in log.splitlines() if line.startswith("Error:")]
            if errors: raise RuntimeError(errors[:2])
            for lane in range(4):
                row={"corner":c.name,"model":model,"lane":lane}
                for label,dest,edge in [("uio_out","uio_out","fall"),("uio_out_rise","uio_out","rise"),("uio_oe","uio_oe","fall")]:
                    for side in ["min","max"]:
                        rpt=(sub/f"{label}-{lane}-{side}.rpt").read_text()
                        m=re.search(r"^\s*([\d.]+)\s+data arrival time\s*$",rpt,re.M)
                        if not m: raise ValueError(f"Arrival time missing {dest}[{lane}] {side}")
                        row[f"{label}_{side}"]=float(m[1])
                results.append(row)
    (out/"paths.json").write_text(json.dumps(results,indent=2)+"\n")
    print(f"Extracted {len(results)} corner/model/lane records")


if __name__=="__main__":
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("physical",type=Path)
    p.add_argument("output",type=Path)
    a=p.parse_args()
    run(a.physical.resolve(),a.output.resolve())
