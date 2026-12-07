# SPDX-License-Identifier: Apache-2.0
"""Private placement-specific ECO. Reject unreviewed predecessor layouts."""
import hashlib
from pathlib import Path
from librelane.steps import Step
from librelane.state import DesignFormat
from librelane.steps.openroad import OpenROADStep, RepairAntennas

class CheckedEdit(OpenROADStep):
    outputs = [DesignFormat.ODB, DesignFormat.DEF, DesignFormat.NETLIST, DesignFormat.POWERED_NETLIST]

    def get_script_path(self):
        return str(Path(__file__).with_name(self.script))

    def run(self, state_in, **kwargs):
        path = Path(state_in[DesignFormat.ODB])
        actual = hashlib.sha256(path.read_bytes()).hexdigest()
        if actual != self.expected:
            raise RuntimeError(f"{self.id} requires a reviewed placement, got {actual}")
        return super().run(state_in, **kwargs)

@Step.factory.register()
class Strengthen(CheckedEdit):
    id = "Project.Strengthen"
    name = "Strengthen SRAM control and balance two short paths"
    script = "strengthen.tcl"
    expected = "7166760bf7bcd5ee4e23377c39ad1c82b1a97047c72052e625ebfc22b4e9bef9"

@Step.factory.register()
class Recheck(RepairAntennas):
    id = "Project.Recheck"
    name = "Repair antenna effects after control changes"

@Step.factory.register()
class Address(CheckedEdit):
    id = "Project.Address"
    name = "Balance address hold"
    script = "address.tcl"
    expected = "b8492db3776929138f6e9758b607942bf10e7e9b00205b3ad164664c32ccc236"

@Step.factory.register()
class Isolate(CheckedEdit):
    id = "Project.Isolate"
    name = "Buffer SRAM terminals"
    script = "isolate.tcl"
    expected = "b8594a39b386cb08c064ab6ebd2c813b8f2a1378223c48cc47cbdfa60363ae64"

from librelane.steps import StepError
from librelane.steps.openroad import DetailedRouting
from decimal import Decimal

@Step.factory.register()
class Divide(CheckedEdit):
    id = "Project.Divide"
    name = "Split three routed fanouts after diode insertion"
    script = "divide.tcl"
    expected = "91f0f34131e0945d364daba3bb4061dd80d92058f4c75380cca8b848a9c4c375"

@Step.factory.register()
class RestoreRouting(DetailedRouting):
    id = "Project.RestoreRouting"
    name = "Repeat stock DRT and antenna repair after fanout edits"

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
