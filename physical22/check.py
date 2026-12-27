#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Compare a completed 2+2 run with the measured local rfinal layout."""
import argparse
import hashlib
import json
from pathlib import Path

# The digest check is an offline aid, independent of the hardening flow.
# A change requires new measurements, even if its ordinary CI checks pass.
REFERENCE = {
    "def/*.def": "7a5fa2f3288aebec986192be8a403de7b86c5b476a654d01873dadb8aaa66df4",
    "nl/*.nl.v": "5d8b25dd7c60a50736e821d93833c1e8ea616060a10dcc3495280390dc966454",
    "sdc/*.sdc": "dd57b108efb6388d898a880bf2bea49751636ae7ec4ff407213edbdd7932899a",
    "spef/nom/*.spef": "cb60a551e7ee9ca541e726efe6f63433633326c1ea19ff67d926a61b60a17cfb",
    "gds/*.gds": "58d7f6098989891ed7b201043815a0b7dd80db5437ca462ac75a677c0f0da52c",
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
    for label in ("route__drc_errors", "antenna__violating__nets",
                  "antenna__violating__pins", "design__lvs_error__count",
                  "design__xor_difference__count", "design__disconnected_pin__count",
                  "design__critical_disconnected_pin__count"):
        if metrics.get(label) != 0:
            differences.append(label)
    for c in ("nom_slow_1p08V_125C", "nom_fast_1p32V_m40C", "nom_typ_1p20V_25C"):
        suffix = "__corner:" + c
        for kind in ("fanout", "slew", "cap"):
            label = "design__max_" + kind + "_violation__count" + suffix
            if metrics.get(label) != 0:
                differences.append(label)
        for kind, floor in (("setup", 2), ("hold", 0.080)):
            label = "timing__" + kind + "__ws" + suffix
            if not float(metrics[label]) >= floor:
                differences.append(label)
    if differences:
        raise SystemExit("Review changed views or metrics before reusing measurements: "
                         + ", ".join(differences))
    print("Matched rfinal design views and nominal 50 MHz screening checks.")


if __name__ == "__main__":
    main()
