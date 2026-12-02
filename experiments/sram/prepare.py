"""Prepare an isolated Tiny Tapeout candidate using the pinned official SRAM example."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
REF = "15ac9bc8560384d1ca7b24e5df0b7b82357d98db"
if len(sys.argv) not in (4, 5):
    sys.exit("usage: prepare.py NEW_OUTPUT_DIR TT_SUPPORT_TOOLS_CHECKOUT TT_SRAM_EXAMPLE_CHECKOUT [sram|sram_b|sram_c]")
out, tt, example = (Path(p).resolve() for p in sys.argv[1:4])
variant = sys.argv[4] if len(sys.argv) == 5 else "sram"
if variant not in ("sram","sram_b","sram_c"): sys.exit("unknown candidate")
out.mkdir(exist_ok=False, parents=True)
if subprocess.check_output(["git", "-C", example, "rev-parse", "HEAD"], text=True).strip() != REF:
    sys.exit("unexpected SRAM example revision")
for folder in ("src", "docs", "test"):
    (out/folder).mkdir()
for file in ("README.md","LICENSE","info.yaml","docs/info.md","test/tb.v","test/test.py","test/Makefile","test/requirements.txt"):
    shutil.copy2(ROOT/file, out/file)
for file in ("librelane_plugin_sram_pdn.py","odb_stripes.py","src/pdn_cfg.tcl","src/sram_bb.v"):
    shutil.copy2(example/file, out/file)
shutil.copytree(example/"test/sram_model",out/"test/sram_model")
shutil.copytree(ROOT/"tools",out/"tools",ignore=shutil.ignore_patterns("__pycache__"))
shutil.copy2(ROOT/"experiments/v3/project.v",out/"src/project.v")
shutil.copy2(ROOT/"experiments"/variant/"ppe_engine.v",out/"src/ppe_engine.v")
subprocess.run(["git","clone","-q",str(tt),str(out/"tt")],check=True)
config = json.loads((example/"src/config.json").read_text())
if variant in ("sram_b","sram_c"):
    config.update(RUN_POST_GRT_DESIGN_REPAIR=True, GRT_DESIGN_REPAIR_MAX_CAP_PCT=25, CTS_SINK_CLUSTERING_SIZE=8)
macro = next(iter(config["MACROS"].values()))
macro["instances"]["engine.sram"] = macro["instances"].pop("sram")
config["PDN_MACRO_CONNECTIONS"] = [s.replace("sram ", "engine.sram ") for s in config["PDN_MACRO_CONNECTIONS"]]
(out/"src/config.json").write_text(json.dumps(config,indent=2)+"\n")
p=out/"info.yaml"
p.write_text(p.read_text().replace('    - "ppe_engine.v"','    - "ppe_engine.v"\n    - "sram_bb.v"'))
if variant == "sram_c":
    shutil.copy2(ROOT/"experiments/filter/ppe_sample_filter.v",out/"src/ppe_sample_filter.v")
    p.write_text(p.read_text().replace('    - "sram_bb.v"', '    - "sram_bb.v"\n    - "ppe_sample_filter.v"'))
p=out/"test/Makefile"
s=p.read_text().replace("PROJECT_SOURCES = project.v ppe_engine.v", """PROJECT_SOURCES = project.v ppe_engine.v sram_bb.v
SRAM_MODEL = $(PWD)/sram_model/RM_IHPSG13_1P_256x16_c2_bm_bist.v $(PWD)/sram_model/RM_IHPSG13_1P_core_behavioral_bm_bist.v
VERILOG_SOURCES += $(SRAM_MODEL)
COMPILE_ARGS += -DFUNCTIONAL -DSIM""")
if variant == "sram_c": s=s.replace("ppe_engine.v sram_bb.v","ppe_engine.v sram_bb.v ppe_sample_filter.v")
p.write_text(s)
subprocess.run(["git","init","-qb","candidate"],cwd=out,check=True)
subprocess.run(["git","remote","add","origin","https://github.com/HaibaraAIsuki/ttihp-verilog-template"],cwd=out,check=True)
subprocess.run(["git","add","src","info.yaml","test","tools","librelane_plugin_sram_pdn.py","odb_stripes.py"],cwd=out,check=True)
subprocess.run(["git","-c","user.name=PPE-1","-c","user.email=local@localhost","commit","-qm","Isolated SRAM evaluation inputs"],cwd=out,check=True)
for p in sorted((out/"src").glob("*")):
    print(p.name,hashlib.sha256(p.read_bytes()).hexdigest())
