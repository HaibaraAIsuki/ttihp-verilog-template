"""Install the optional, project-specific WEN sizing experiment in a local clone."""
import argparse
import json
from pathlib import Path
import shutil

p = argparse.ArgumentParser(description=__doc__)
p.add_argument("project", type=Path)
a = p.parse_args()
source = Path(__file__).resolve().parent
cfg = a.project / "src/config.json"
data = json.loads(cfg.read_text())
if "RM_IHPSG13_1P_256x16_c2_bm_bist" not in data.get("MACROS", {}):
    p.error("Expected the PPE-1 project configuration with the official 256x16 macro")
step = "+OpenROAD.RepairDesignPostGPL"
steps = data["meta"]["substituting_steps"]
if step in steps and steps[step] != "Project.SizeSramWriteEnable":
    p.error(f"Another custom step already follows {step}")
steps[step] = "Project.SizeSramWriteEnable"
data["PPE_WEN_TIMING_LIB"] = "pdk_dir::libs.ref/sg13cmos5l_stdcell/lib/sg13cmos5l_stdcell_typ_1p20V_25C.lib"
for name in ("librelane_plugin_wen.py", "odb_sram_wen.py"):
    absolute = a.project.resolve() / name
    if absolute.exists() and absolute.read_bytes() != (source / name).read_bytes():
        p.error(f"Refusing to overwrite a different implementation in {absolute}")
    shutil.copy2(source / name, absolute)
cfg.write_text(json.dumps(data, indent=2) + "\n")
