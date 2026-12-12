# SPDX-License-Identifier: Apache-2.0
from decimal import Decimal
from librelane.steps import Step, StepError
from librelane.state import DesignFormat

def check_electrical(metrics):
    corners = ['nom_fast_1p32V_m40C', 'nom_slow_1p08V_125C', 'nom_typ_1p20V_25C']
    for k in ['route__drc_errors', 'antenna__violating__nets', 'antenna__violating__pins',
              'design__critical_disconnected_pin__count', 'design__disconnected_pin__count']:
        if metrics.get(k) != 0:
            raise StepError(f"Routing metric {k} unavailable or nonzero")
    for suffix in [''] + ['__corner:' + c for c in corners]:
        for kind in ['fanout', 'slew', 'cap']:
            k = 'design__max_' + kind + '_violation__count' + suffix
            if metrics.get(k) != 0:
                raise StepError(f"Electrical metric {k} unavailable or nonzero")
        for kind in ['setup', 'hold']:
            k = 'timing__' + kind + '__ws' + suffix
            value = Decimal(str(metrics.get(k, 'NaN')))
            if not value.is_finite() or value < 0:
                raise StepError(f"Slack {k} unavailable or negative")

@Step.factory.register()
class Electrical(Step):
    id = "Project.Electrical"
    name = "Require extracted timing, fanout, slew and capacitance at all three corners"
    inputs = [DesignFormat.SPEF]
    outputs = []

    def run(self, state_in, **kwargs):
        check_electrical(state_in.metrics)
        return {}, {}

from pathlib import Path
from librelane.steps.openroad import OpenROADStep

@Step.factory.register()
class Isolate(OpenROADStep):
    id = "Project.Isolate"
    name = "Isolate SRAM terminals on the V9 placement"
    outputs = [DesignFormat.ODB, DesignFormat.DEF, DesignFormat.NETLIST, DesignFormat.POWERED_NETLIST]

    def get_script_path(self):
        return str(Path(__file__).with_name("isolate.tcl"))
