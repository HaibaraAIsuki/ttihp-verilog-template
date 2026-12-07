# SPDX-License-Identifier: Apache-2.0
"""Placement-specific ECO. Reject unreviewed predecessor layouts."""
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
        physical_guard(state_in, self.expected, Path(__file__).resolve().parent)
        return super().run(state_in, **kwargs)

@Step.factory.register()
class Isolate(CheckedEdit):
    id = "Project.Isolate"
    name = "Buffer SRAM terminals"
    script = "isolate.tcl"
    expected = "6e4b1c9f163211858f2899a810bd9555447ed3fa33e6e93429d8af862549053f"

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

from librelane.steps.openroad import DetailedRouting

@Step.factory.register()
class Divide(CheckedEdit):
    id = "Project.Divide"
    name = "Split routed fanouts after antenna repair"
    script = "divide.tcl"
    expected = "bc42480b26fab73813d8aab70dec47a1c833a80bff43494bf682013674a146d3"

@Step.factory.register()
class RestoreRouting(DetailedRouting):
    id = "Project.RestoreRouting"
    name = "Repeat detailed routing and antenna repair after fanout changes"

# SPDX-License-Identifier: Apache-2.0
"""Use the dev8 OpenROAD executable and Python standard library only."""


def physical_fingerprint(state_in, project_root):
    """Hash all five views, canonicalizing only four Yosys source-path names."""
    from hashlib import sha256
    from pathlib import Path
    from subprocess import run
    from tempfile import TemporaryDirectory

    root = str(Path(project_root).absolute())
    if root == "/" or any(c in root for c in "\\\n\r\t "):
        raise ValueError("Unsupported project root")
    stem = "advance$func$"
    suffix = "/src/tt_um_haibara_ppe1_cplus.v:47$159.$result"
    names = {f"{stem}{root}{suffix}[{bit}]": f"{stem}{suffix}[{bit}]" for bit in (10, 11, 4, 9)}

    def escape(name):
        return name.replace("/", r"\/").replace("[", r"\[").replace("]", r"\]")

    escaped = {escape(old): escape(new) for old, new in names.items()}
    digest = sha256()
    for view in ("def", "nl", "pnl", "sdc"):
        data = Path(state_in[view]).read_bytes()
        if view != "sdc":
            for old, new in (escaped if view == "def" else names).items():
                if old.encode() not in data or new.encode() in data:
                    raise RuntimeError(f"Unexpected {view} source names")
                data = data.replace(old.encode(), new.encode())
        digest.update(sha256(data).digest())

    # OpenDB stores name hash buckets and links. Rename in a disposable copy.
    source = str(Path(state_in["odb"]).absolute())
    with TemporaryDirectory() as tmp:
        script = Path(tmp) / "fingerprint.py"
        canonical = Path(tmp) / "canonical.odb"
        script.write_text(f"""import odb, filecmp
db = odb.dbDatabase.create()
odb.read_db(db, {source!r})
odb.write_db(db, "roundtrip.odb")
if not filecmp.cmp({source!r}, "roundtrip.odb", shallow=False):
    raise RuntimeError("Non-reproducible ODB round trip")
block = db.getChip().getBlock()
for old, new in {escaped!r}.items():
    net = block.findNet(old)
    if not net or block.findNet(new) or not net.rename(new):
        raise RuntimeError("Unexpected ODB source names")
odb.write_db(db, "canonical.odb")
""")
        run(["openroad", "-no_init", "-no_splash", "-threads", "1", "-exit", "-python", str(script)],
            cwd=tmp, check=True, timeout=120)
        digest.update(sha256(canonical.read_bytes()).digest())
    return digest.hexdigest()


def physical_guard(state_in, expected, project_root):
    actual = physical_fingerprint(state_in, project_root)
    if actual != expected:
        raise RuntimeError(f"Unreviewed physical inputs, got {actual}")
