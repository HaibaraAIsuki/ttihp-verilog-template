# Verification and limitations

The [V10 verification guide](V10-verification.md) describes the current proofs, negative controls, timing experiments and hardware comparisons. The following checks retain coverage of earlier workloads.

Run from the extracted repository root. The controller upload and protocol handoffs use the top-level pins. The reference peer checks firmware-specific traces. With Python and Icarus installed, run the standalone tests first.

    sha256sum -c MANIFEST.sha256
    python3 -I -B test/smoke.py
    iverilog -g2012 -DPPE_PORTABLE_RAM -s window -o ppe-window.vvp src/ppe_sample_filter.v src/ppe_engine.v test/window.sv
    vvp -N ppe-window.vvp

The first test compares both Ethernet traces with frozen digests. The second observes a single engine internally. It checks all 256 possible one-word window ends, two positive DRIVE controls, a shorter replacement image and recovery after invalid program flow. It deliberately observes a speculative word and checks that no drive is committed from it.

The cocotb tests in the official template workflow use test/requirements.txt. Run make clean, make and python -m cocotb_tools.check_results results.xml in test/. The 10 Mbit/s fixture rejects a corrupt CRC before retry. The 100 Mbit/s fixture exercises a remapped interface. Both include transitions between programmable pins, streaming and framed transfer. For functional gate tests the workflow supplies the PDK and a generated netlist. These tests do not annotate SDF delays or prove a physical interface.

Review power connectivity after extension. The earlier generator checks
a partial grid before the macro stripes are added. The project rechecks VPWR
and VGND and stops on connectivity errors. Check routed timing, electrical
limits, antennas, LVS, illegal overlaps and the external precheck separately.
The V10 branch runs the build and checks. Only the default branch may publish the viewer.

AI assisted with the RTL experiments, firmware, tests, documentation, physical troubleshooting and evidence review. A human owner must review design choices, constraints, licensing and qualification before submission. This is an experimental validation branch. It does not include the entire external research test collection or demonstrate certification.
