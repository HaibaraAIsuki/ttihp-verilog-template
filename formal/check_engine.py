"""Reproduce the core ISA proofs, reference traces and functional mapped-cell tests.

Run python3 formal/check_engine.py --help from any directory. Outputs go under
runs/engine/check-rN and cell models are cached under runs/engine/libraries.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
from urllib.request import urlopen

ROOT = Path(__file__).resolve().parents[1]
FORMAL = ROOT / "formal"
LIBROOT = ROOT / "runs/engine/libraries"
PDK = "e73adb4045731ddec21634146d536380057f6a26"
BASE = (f"https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/{PDK}/"
        "ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell")
LIBS = {
    "lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib": "34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad",
    "verilog/sg13cmos5l_stdcell.v": "485945f1b167daa68354548f46c95bdbff7d931516fc5b4edd47f2e2cd555735",
    "verilog/sg13cmos5l_udp.v": "5491a3edf7468792b5222e7abe057e0583a407c01b2086d4fd44a55b6cf88055",
}


def get_models():
    LIBROOT.mkdir(parents=True, exist_ok=True)
    result = []
    for name, digest in LIBS.items():
        path = LIBROOT / Path(name).name
        if not path.exists():
            old = [ROOT / "runs" / area / path.name for area in ("area", "engine")]
            cache = next((p for p in old if p.is_file()), None)
            if cache:
                shutil.copyfile(cache, path)
            else:
                with urlopen(BASE + "/" + name, timeout=45) as f:
                    path.write_bytes(f.read())
        if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
            raise ValueError(f"Unexpected digest for {path.name}")
        result.append(path)
    return result


def run(*cmd, cwd=ROOT, log=None):
    args = [str(c) for c in cmd]
    print("+", *args, flush=True)
    if log:
        with log.open("w") as f:
            subprocess.run(args, cwd=cwd, check=True, stdout=f, stderr=subprocess.STDOUT)
    else:
        subprocess.run(args, cwd=cwd, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--revision", type=int, choices=(1, 2, 3), default=1)
    parser.add_argument("--tests", nargs="+", choices=("prove", "rtl", "gates"), default=["prove", "rtl"])
    parser.add_argument("--seeds", nargs="+", type=int, default=[1203, 57005, 31337, 65535])
    parser.add_argument("--trials", type=int, default=1500)
    args = parser.parse_args()
    revision, tests = args.revision, args.tests
    srcdir = ROOT / f"experiments/v{revision}"
    sbydir = srcdir
    src = srcdir / "ppe_engine.v"
    out = ROOT / f"runs/engine/check-r{revision}"
    out.mkdir(parents=True, exist_ok=True)
    if "prove" in tests:
        run("sby", "-f", "--prefix", out / "safety", "engine.sby", cwd=sbydir, log=out / "safety.log")
        for task in ["prove", "cover"]:
            print(task, (out / f"safety_{task}/status").read_text().strip())
    sims = {}
    trace_tb = FORMAL / "engine_trace_tb.sv"
    define = [] if revision < 3 else ["-DPPE_V3"]
    if "rtl" in tests:
        run("iverilog", "-g2012", *define, "-s", "engine_trace_tb", "-o", out / "rtl.vvp", trace_tb, src)
        sims["rtl"] = out / "rtl.vvp"
    if "gates" in tests:
        lib, cells, udp = get_models()
        ys = f"""read_liberty -lib -ignore_miss_func "{lib}"
read_verilog "{src}"
synth -flatten -noabc -top ppe_engine
dfflibmap -liberty "{lib}"
abc -liberty "{lib}"
clean
check -assert -mapped
tee -o "{out}/area.json" stat -json -liberty "{lib}"
write_verilog -noattr -noexpr -nohex -nodec "{out}/mapped.v"
"""
        (out / "map.ys").write_text(ys)
        run("yosys", "-Q", "-l", out / "map.log", "-s", out / "map.ys", log=out / "map.stdout")
        mod = json.loads((out / "area.json").read_text())["modules"]["\\ppe_engine"]
        print(f"Mapped {mod['num_cells']} cells, {mod['area']:.4f} square micrometres")
        run("iverilog", "-g2012", *define, "-s", "engine_trace_tb", "-o", out / "gates.vvp",
            trace_tb, out / "mapped.v", udp, cells)
        sims["gates"] = out / "gates.vvp"
    for seed in args.seeds if sims else []:
        vectors = out / f"vectors-{seed}.hex"
        run(sys.executable, "-B", FORMAL / "engine_vectors.py", vectors, "--revision", revision,
            "--seed", seed, "--trials", args.trials, log=out / f"generate-{seed}.log")
        for name, exe in sims.items():
            log = out / f"{name}-{seed}.log"
            run("vvp", exe, f"+vectors={vectors}", log=log)
            print(log.read_text().splitlines()[0])
    print("All requested checks passed.")


if __name__ == "__main__":
    main()
