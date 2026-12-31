#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare a completed 2+2 run with the measured B601 optimized layout."""
import argparse
import hashlib
import json
import math
from pathlib import Path

# The digest check is an offline aid, independent of the hardening flow.
# A change requires new measurements, even if its ordinary CI checks pass.
REFERENCE = {
    "def/*.def": "9d9575842430cd7d960d478c7b24de1881612dd15f1950f5d17327069494a577",
    "nl/*.nl.v": "64756b486e18b09548a00a3b950878329ae98a2c37ea681a36cd1f466f94c75b",
    "sdc/*.sdc": "dd57b108efb6388d898a880bf2bea49751636ae7ec4ff407213edbdd7932899a",
    "spef/nom/*.spef": "d697f826e989668f5830bfd69bdca3974d767548900df30299543e9ddba90f38",
    "gds/*.gds": "b2732865d7602a9dadfd7203d95c20556a133164c53b4ae9c991d83e670cf848",
}


def digest(path):
    data = path.read_bytes()
    if path.suffix == ".spef":
        data = b"".join(x for x in data.splitlines(True) if not x.startswith(b"*DATE "))
    elif path.suffix == ".gds":
        data = bytearray(data)
        pos = 0
        while pos < len(data):
            size = int.from_bytes(data[pos:pos+2], "big")
            if size < 4 or size % 2 or pos + size > len(data):
                raise ValueError(f"Invalid GDS record at {pos}")
            if data[pos+2] in (1, 5):  # BGNLIB and BGNSTR timestamps only
                if size != 28 or data[pos+3] != 2:
                    raise ValueError(f"Unexpected GDS time record at {pos}")
                data[pos+4:pos+size] = bytes(24)
            pos += size
    return hashlib.sha256(data).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("final", type=Path, help="Path to runs/wokwi/final")
    folder = parser.parse_args().final
    differences = []
    for pattern, expected in REFERENCE.items():
        path, = folder.glob(pattern)
        result = digest(path)
        print(result, path)
        if result != expected:
            differences.append(pattern)
    metrics = json.loads((folder / "metrics.json").read_text())
    expected_zero = (
        "route__drc_errors", "antenna__violating__nets", "antenna__violating__pins",
        "design__disconnected_pin__count", "design__critical_disconnected_pin__count",
        "design__lvs_error__count", "design__xor_difference__count",
        "magic__illegal_overlap__count", "route__antenna_violation__count",
        "design__power_grid_violation__count", "design__power_grid_violation__count__net:VPWR",
        "design__power_grid_violation__count__net:VGND", "design__lint_error__count",
        "synthesis__check_error__count", "design__inferred_latch__count",
        "flow__errors__count", "design__violations",
    )
    for label in expected_zero:
        if metrics.get(label) != 0:
            differences.append(label)
    for kind in ("device_difference", "net_difference", "property_fail",
                 "unmatched_device", "unmatched_net", "unmatched_pin"):
        label = "design__lvs_" + kind + "__count"
        if metrics.get(label) != 0:
            differences.append(label)
    for c in ("", "nom_slow_1p08V_125C", "nom_fast_1p32V_m40C", "nom_typ_1p20V_25C"):
        suffix = "__corner:" + c if c else ""
        checks = ["timing__unannotated_net_filtered__count"]
        for kind in ("fanout", "slew", "cap"):
            checks.append("design__max_" + kind + "_violation__count")
        for kind, floor in (("setup", 2), ("hold", 0.080)):
            checks.extend("timing__" + kind + key
                          for key in ("__tns", "_vio__count", "_r2r_vio__count"))
            label = "timing__" + kind + "__ws" + suffix
            value = float(metrics.get(label, "nan"))
            if not math.isfinite(value) or value < floor:
                differences.append(label)
        for key in checks:
            if metrics.get(key + suffix) != 0:
                differences.append(key + suffix)
    if differences:
        raise SystemExit("Review changed views or metrics before reusing measurements: "
                         + ", ".join(differences))
    print("Matched optimized B601 design views and nominal 50 MHz screening checks.")


if __name__ == "__main__":
    main()
