# SPDX-License-Identifier: Apache-2.0
"""Repeat the stock power checks on the actual post-extension database."""
from pathlib import Path
from librelane.steps import Step, StepError
from librelane.steps.openroad import OpenROADStep, get_psm_error_count

@Step.factory.register()
class VerifyExtendedGrid(OpenROADStep):
    id = "Project.VerifyExtendedGrid"
    name = "Verify both supplies after SRAM stripe extension"
    outputs = []

    def get_script_path(self):
        return str(Path(__file__).with_name("verify_grid.tcl"))

    def run(self, state_in, **kwargs):
        views, metrics = super().run(state_in, **kwargs)
        key = "design__power_grid_violation__count"
        logs = list(Path(self.step_dir).glob("*.log"))
        if len(logs) != 1:
            raise StepError("Power grid verification needs exactly one OpenROAD log")
        log = logs[0].read_text()
        counts = {}
        for net in ("VPWR", "VGND"):
            report = Path(self.step_dir) / (net + "-grid-errors.rpt")
            with report.open() as stream:
                counts[net] = get_psm_error_count(stream)
            if counts[net] or f"[INFO PSM-0040] All shapes on net {net} are connected." not in log:
                raise StepError(f"Connectivity unconfirmed for {net}")
        for suffix, value in [("", sum(counts.values())), *(("__net:"+n,v) for n,v in counts.items())]:
            metrics["project__before_extension__count"+suffix] = state_in.metrics[key+suffix]
            metrics[key+suffix] = value
        return views, metrics
