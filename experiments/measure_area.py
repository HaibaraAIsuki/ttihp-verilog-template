"""Run from the project root using Python 3. All reports stay in runs/area."""
from pathlib import Path
import hashlib
import json
import re
import subprocess
from tempfile import TemporaryDirectory
from urllib.request import urlopen

revision = "e73adb4045731ddec21634146d536380057f6a26"
base = (f"https://raw.githubusercontent.com/IHP-GmbH/IHP-Open-PDK/{revision}/"
        "ihp-sg13cmos5l/libs.ref/sg13cmos5l_stdcell/")
out = Path("runs/area")
out.mkdir(exist_ok=True, parents=True)


def file_from_ihp(name, digest):
    path = out / Path(name).name
    if not path.exists():
        with urlopen(base + name, timeout=30) as stream:
            path.write_bytes(stream.read())
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise ValueError(f"Unexpected IHP library hash for {name}")
    return path


lib = file_from_ihp("lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib", "34163f3e7de9f854afac57332ba06f1739b78e7ac35660a8a5ddd39c570124ad")
lef = file_from_ihp("lef/sg13cmos5l_stdcell.lef", "c47c436758ae87288324aa1f5a84fcc8faf813bf19df1a400b32258fff4e1219")
sizes = {name: float(w)*float(h) for name, w, h in
         re.findall(r"^MACRO (\w+).*?SIZE ([.\d]+) BY ([.\d]+)", lef.read_text(), re.S | re.M)}
yosys = Path.home() / "opt/oss-cad-suite/bin/yosys"
original = Path("experiments/receiver/receiver.v")
template = original.read_text()


def widened(width):
    """Make area-only variants without changing the FPGA and formal baseline."""
    depth = 2**width
    edits = {
        "[4:0] image_length": f"[{width}:0] image_length",
        "[0:15]": f"[0:{depth-1}]",
        "[4:0] length, pc": f"[{width}:0] length, pc",
        "pc[3:0]": f"pc[{width-1}:0]",
        "length == 16": f"length == {depth}",
        "length <= 16": f"length <= {depth}",
        "length[3:0]": f"length[{width-1}:0]",
        "8'd0, length": f"{12-width}'d0, length",
        "arg[4:0]": f"arg[{width}:0]",
    }
    rtl = template
    for old, new in edits.items():
        if rtl.count(old) != 1:
            raise ValueError(f"Receiver source changed at {old}")
        rtl = rtl.replace(old, new)
    return rtl


def measure(src, top, label):
    stats_file = out / f"{label}.json"
    script = f"""
read_liberty -lib -ignore_miss_func {lib}
read_verilog "{src}"
synth -flatten -noabc -top {top}
dfflibmap -liberty {lib}
abc -liberty {lib}
clean
check -assert -mapped
stat -liberty {lib}
tee -o {stats_file} stat -json -liberty {lib}
"""
    with (out / f"{label}.log").open("w") as log:
        subprocess.run([yosys, "-p", script], stdout=log, stderr=subprocess.STDOUT, check=True)
    stats = json.loads(stats_file.read_text())["design"]
    counts = stats["num_cells_by_type"]
    lef_area = sum(count * sizes[name] for name, count in counts.items())
    print(label, stats["num_cells"], counts["sg13cmos5l_dfrbpq_1"],
          stats["area"], round(lef_area, 4))


gpio = Path("experiments/gpio/gpio_bank.v")
print(subprocess.check_output([yosys, "-V"]).decode().strip())
for source in (original, gpio):
    print(source, hashlib.sha256(source.read_bytes()).hexdigest())
print("design cells dfrbpq_1 lib_um2 lef_um2")
measure(original, "receiver", "receiver-16")
with TemporaryDirectory(prefix="ppe-area-") as tmp:
    for width in range(5, 9):
        src = Path(tmp) / "receiver.v"
        src.write_text(widened(width))
        measure(src, "receiver", f"receiver-{2**width}")
measure(gpio, "gpio_bank", "gpio")
