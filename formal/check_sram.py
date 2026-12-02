"""Compare the portable RAM and official macro functional model with the ISA reference."""
import argparse
import hashlib
from pathlib import Path
import subprocess
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
REV = "15ac9bc8560384d1ca7b24e5df0b7b82357d98db"
DIGEST = {"RM_IHPSG13_1P_256x16_c2_bm_bist.v": "645c475787b077da4dbd15856c68bbae46aa9846a155239eb895ed2de7511053",
          "RM_IHPSG13_1P_core_behavioral_bm_bist.v": "d0a6258f8e9c93d1d5b1f78c0a1d66f30d28b1ad8037e5e07f53d1a4e3670b12"}


def models(supplied):
    d = ROOT / "runs/engine/sram-model"
    d.mkdir(parents=True, exist_ok=True)
    models=[]
    for name, digest in DIGEST.items():
        p = d/name if supplied is None else supplied/name
        if not p.exists() and supplied is None:
            url=f"https://raw.githubusercontent.com/TinyTapeout/ttihp-cmos5l-sram-example/{REV}/test/sram_model/{name}"
            with urlopen(url,timeout=45) as f:
                p.write_bytes(f.read())
        if hashlib.sha256(p.read_bytes()).hexdigest()!=digest:
            raise RuntimeError(f"Incorrect vendor model SHA-256: {p}")
        models.append(p)
    return models


def run(args,log):
    print("+"," ".join(map(str,args)),flush=True)
    with log.open("w") as f:
        subprocess.run(args,cwd=ROOT,check=True,stdout=f,stderr=subprocess.STDOUT)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("--models",type=Path,help="Existing pinned test/sram_model directory")
    p.add_argument("--seeds",nargs="+",type=int,default=[1203,57005,31337,65535])
    p.add_argument("--revisions",nargs="+",choices=("4a","4b","4c","4d","5","6"),default=["4a","4b","4c"])
    p.add_argument("--rtl",type=Path,help="Engine source to check against a single chosen revision's ISA contract")
    p.add_argument("--filter",type=Path,help="Input-filter source for v4c/v4d/v5, defaults to the archived filter")
    p.add_argument("--output",type=Path,help="Optional evidence directory, with one subdirectory per revision")
    p.add_argument("--trials",type=int,default=500)
    p.add_argument("--exhaustive-crc",action="store_true",help="flip all 4096 bits separately for the first v4c seed")
    args=p.parse_args()
    if args.rtl and len(args.revisions)!=1:
        p.error("--rtl requires exactly one entry in --revisions")
    if args.filter and any(revision not in ("4c","4d","5","6") for revision in args.revisions):
        p.error("--filter applies only to v4c, v4d and v5")
    vendor=models(args.models)
    for revision in args.revisions:
        out=(args.output.resolve()/revision) if args.output else ROOT/f"runs/engine/check-{revision}"
        out.mkdir(parents=True,exist_ok=True)
        rtl=ROOT/{"4a":"experiments/sram","4b":"experiments/sram_b","4c":"experiments/sram_c","4d":"experiments/pad_release","5":"experiments/sram_idle","6":"experiments/forward"}[revision]/"ppe_engine.v"
        if args.rtl: rtl=args.rtl.resolve()
        filt=args.filter.resolve() if args.filter else ROOT/"experiments/filter/ppe_sample_filter.v"
        sources=[rtl]+([filt] if revision in ("4c","4d","5","6") else [])
        provenance="".join(f"{hashlib.sha256(src.read_bytes()).hexdigest()}  {src}\n" for src in sources)
        (out/"source.sha256").write_text(provenance)
        print(provenance,end="",flush=True)
        sims={}
        for variant in ("portable","vendor"):
            sim=out/variant
            opts=["-DPPE_PORTABLE_RAM"] if variant=="portable" else ["-DFUNCTIONAL",*vendor]
            if revision in ("4c","4d","5","6"): opts += [filt]
            run(["iverilog","-g2012","-DPPE_V3",*opts,"-s","engine_trace_tb","-o",sim,
                 ROOT/"formal/engine_trace_tb.sv",rtl],out/f"compile-{variant}.log")
            sims[variant]=sim
        for seed in args.seeds:
            trace=out/f"vectors-{seed}.hex"
            run([sys.executable,"-B",ROOT/"formal/sram_vectors.py",trace,"--revision",revision,
                 "--seed",str(seed),"--trials",str(args.trials)]+
                (["--all-bits"] if args.exhaustive_crc and revision in ("4c","4d","5","6") and seed==args.seeds[0] else []),
                out/f"generate-{seed}.log")
            for variant,sim in sims.items():
                log=out/f"{variant}-{seed}.log"
                run(["vvp",sim,f"+vectors={trace}"],log)
                print(log.read_text().splitlines()[0])
    print("All requested checks passed.")


if __name__=="__main__":
    main()
