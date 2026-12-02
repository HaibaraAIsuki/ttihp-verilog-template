"""Local, guarded CMOS5L implementation experiment for the SRAM write-enable net."""
from pathlib import Path as FSPath
from librelane.common import Path
from librelane.config import Variable
from librelane.steps import Step
from librelane.steps.odb import OdbpyStep


@Step.factory.register()
class SizeSramWriteEnable(OdbpyStep):
    id = "Project.SizeSramWriteEnable"
    name = "Size the Buffer Driving the SRAM Write Enable"
    config_vars = [Variable("PPE_WEN_TIMING_LIB", Path, "Typical standard-cell Liberty used to identify compatible buffer cells.")]

    def get_script_path(self):
        return str(FSPath(__file__).with_name("odb_sram_wen.py"))

    def get_command(self):
        return super().get_command() + ["--timing-lib", str(self.config["PPE_WEN_TIMING_LIB"])]
